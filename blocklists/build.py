"""Download, check, tidy, filter, write. Nothing replaces the old files until every check passes."""

import hashlib
import json
import shutil
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import StopRelease, compact, packs
from .apps import newest_versions
from .check import check_release
from .domains import drop_covered, parse
from .fetch import fetch
from .guard import Guard

LICENCE = "GPL-3.0-only"
LISTS = {
    # file name: (title, what it is for)
    "scam": ("Scam, phishing and malware sites", "Good enough to block."),
    "caution": ("Older or unconfirmed phishing reports", "Warn about these, do not block them."),
    "ads": ("Ads and trackers", "Good enough to block."),
}


def load_config(root):
    with open(Path(root) / "config" / "sources.toml", "rb") as file:
        config = tomllib.load(file)
    ids = [source["id"] for source in config["source"]]
    if len(ids) != len(set(ids)):
        raise StopRelease("config/sources.toml: two sources share an id.")
    for source in config["source"]:
        if source["category"] not in ("scam", "ads") or source["level"] not in ("block", "caution"):
            raise StopRelease(f"{source['id']}: unknown category or level.")
        if not source["urls"] or not all(url.startswith("https://") for url in source["urls"]):
            raise StopRelease(f"{source['id']}: every address must start with https://")
    return config


def group_of(source):
    """Which list a source feeds."""
    return "caution" if source["level"] == "caution" else source["category"]


def check_change(label, now, before, limits, max_grow=None):
    """Stop when a list is suddenly far smaller or bigger than last time."""
    if not before:
        return
    change = (now - before) / before
    if change < -limits["max_shrink"] or change > (max_grow or limits["max_grow"]):
        raise StopRelease(
            f"{label} went from {before:,} to {now:,} entries ({change:+.0%}). That is too big a jump to"
            " trust. If you checked and it is right, run again and accept the size change."
        )


def check_source(source, parsed, guard, limits, before, accept_size_change):
    label, count = source["name"], len(parsed.names)
    if not source["min_entries"] <= count <= source["max_entries"]:
        raise StopRelease(
            f"{label} has {count:,} entries, outside the sensible range of"
            f" {source['min_entries']:,} to {source['max_entries']:,}."
        )
    if len(parsed.bad) > limits["max_bad_share"] * parsed.lines:
        raise StopRelease(
            f"{label}: {len(parsed.bad):,} of {parsed.lines:,} lines are not domain names,"
            f" for example {parsed.bad[:3]}."
        )
    if not accept_size_change:
        check_change(label, count, before, limits)
    canaries = sorted(name for name in parsed.names if guard.is_canary(name))
    if len(canaries) > limits["max_canaries"]:
        raise StopRelease(
            f"{label} lists {len(canaries)} sites that must never be blocked ({', '.join(canaries[:8])})."
            " The source looks broken or tampered with."
        )
    return canaries


def filter_names(names, guard, whole_site):
    """Split names into the ones we keep and the ones the allowlist takes out."""
    keep, removed = set(), {}
    for name in names:
        reason = guard.why_protected(name, whole_site)
        if reason:
            removed.setdefault(reason, []).append(name)
        else:
            keep.add(name)
    return keep, removed


def header(mark, title, use, version, built, count, sources, homepage):
    lines = [f"Title: {title}"]
    if homepage:
        lines.append(f"Homepage: {homepage}")
    lines += [
        "Expires: 1 day",
        f"Version: {version}",
        f"Last modified: {built:%Y-%m-%dT%H:%M:%SZ}",
        f"Number of entries: {count}",
        f"Licence: {LICENCE}",
        f"Use: {use}",
        "Made from: " + "; ".join(f"{s['name']} ({s['licence']}) {s['homepage']}" for s in sources),
    ]
    return "".join(f"{mark} {line}\n" for line in lines)


def describe(data, **more):
    return {**more, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def build(root, out, work, *, raw=None, previous=None, accept_size_change=False, repo="", newest=None, now=None, log=print):
    root, out, work = Path(root), Path(out), Path(work)
    now = (now or datetime.now(timezone.utc)).replace(microsecond=0)
    version = int(f"{now:%Y%m%d%H%M}")
    config = load_config(root)
    limits = config["limits"]
    guard = Guard.load(root, config["guard"])
    pack_files = packs.load_all(root / "packs")
    previous = json.loads(Path(previous).read_text("utf-8")) if previous else {}
    old_sources = {source["id"]: source["entries"] for source in previous.get("sources", [])}
    old_files = {name: item.get("entries") for name, item in previous.get("files", {}).items()}
    if previous and previous["version"] >= version:
        raise StopRelease("The last release is newer than this build. Check the clock.")

    # 1. Download into a fresh, empty folder, then read each source.
    if raw is None:
        raw = work / "raw"
        shutil.rmtree(raw, ignore_errors=True)
        raw.mkdir(parents=True)
        for source in config["source"]:
            log(f"Downloading {source['name']}")
            data, _ = fetch(source, limits["max_bytes"], log=log)
            (raw / f"{source['id']}.txt").write_bytes(data)
    raw = Path(raw)

    groups = {name: set() for name in LISTS}
    source_info, canary_hits = [], {}
    for source in config["source"]:
        path = raw / f"{source['id']}.txt"
        if not path.exists():
            raise StopRelease(f"{source['name']} is missing.")
        data = path.read_bytes()
        parsed = parse(data, source["name"])
        hits = check_source(source, parsed, guard, limits, old_sources.get(source["id"]), accept_size_change)
        if hits:
            canary_hits[source["id"]] = hits
        groups[group_of(source)] |= parsed.names
        keys = ("id", "name", "category", "level", "homepage", "licence", "licence_url", "mistakes")
        source_info.append(
            describe(
                data,
                **{key: source[key] for key in keys},
                entries=len(parsed.names),
                skipped={
                    "duplicates": parsed.duplicates,
                    "ip_addresses": parsed.addresses,
                    "bad_lines": len(parsed.bad),
                },
            )
        )
        log(f"Read {len(parsed.names):,} names from {source['name']}")

    # 2. Take out protected sites, then names already covered by a shorter one.
    lists, removed, details = {}, {}, {}
    for name in LISTS:
        keep, out_names = filter_names(groups[name], guard, whole_site=name != "ads")
        lists[name] = drop_covered(keep, also=lists["scam"] if name == "caution" else frozenset())
        removed[name] = {reason.replace(" ", "_"): len(found) for reason, found in sorted(out_names.items())}
        removed[name]["already_covered"] = len(keep) - len(lists[name])
        details[name] = {reason: sorted(found) for reason, found in out_names.items()}
        if not lists[name]:
            raise StopRelease(f"The {name} list came out empty.")
        if not accept_size_change:
            check_change(f"The {name} list", len(lists[name]), old_files.get(f"{name}.txt"), limits, limits["max_grow_list"])

    # 3. Write everything to a side folder.
    staging = out.with_name(out.name + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    homepage = f"https://github.com/{repo}" if repo else ""
    files = {}

    def write(file_name, data, **more):
        (staging / file_name).write_bytes(data)
        files[file_name] = describe(data, **more)

    for name, (title, use) in LISTS.items():
        names = sorted(lists[name])
        level = "caution" if name == "caution" else "block"
        made_from = [s for s in config["source"] if group_of(s) == name]
        head = (title, use, version, now, len(names), made_from, homepage)
        about = {"category": "ads" if name == "ads" else "scam", "level": level, "entries": len(names)}
        write(f"{name}.txt", (header("#", *head) + "\n".join(names) + "\n").encode("ascii"), kind="domains", **about)
        packed = compact.build(names)
        write(f"{name}.bin", packed, kind="hashes", **about, false_match_rate=compact.false_match_rate(len(names)))
        if name == "scam":
            rules = "\n".join(f"||{item}^$all" for item in names)
            write("scam-filter.txt", (header("!", *head) + rules + "\n").encode("ascii"), kind="filter", **about)
    for file_name, data in pack_files.items():
        write(f"pack-{file_name}", data, kind="pack", category="pack")
    # The app carries a copy of this one. Whoever builds the app compares the two.
    write("never-block.txt", (root / config["guard"]["never_file"]).read_bytes(), kind="never", category="never")
    for file_name in ("LICENSE", "NOTICE"):
        write(f"{file_name}.txt", (root / file_name).read_bytes(), kind="licence", category="licence")

    tag = f"lists-{version}"
    versions = newest_versions(newest, log) if newest else {}
    manifest = {
        "format": 1,
        "version": version,
        "release_tag": tag,
        "download_from": f"{homepage}/releases/download/{tag}/" if homepage else "",
        "built_at": f"{now:%Y-%m-%dT%H:%M:%SZ}",
        "stale_after": f"{now + timedelta(days=limits['stale_after_days']):%Y-%m-%dT%H:%M:%SZ}",
        "licence": LICENCE,
        **({"newest_versions": versions} if versions else {}),
        "files": files,
        "removed": removed,
        "sources": source_info,
    }
    (staging / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", "utf-8")

    # 4. Read it all back from disk and check it again, then swap the folders.
    check_release(staging, guard)
    work.mkdir(parents=True, exist_ok=True)
    report = {"version": version, "main_sites_listed_by_sources": canary_hits, "removed_names": details}
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    old = out.with_name(out.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if out.exists():
        out.rename(old)
    staging.rename(out)
    shutil.rmtree(old, ignore_errors=True)
    return manifest
