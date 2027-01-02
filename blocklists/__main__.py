"""Command line: python3 -m blocklists <command>. Add --help to any command."""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import StopRelease, fetch, phone, signing
from .build import build, load_config
from .check import check_files, check_release
from .domains import normalise, parents, parse
from .guard import SUFFIX_URL, Guard, tidy_suffixes
from .packs import load_all

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_KEY = ROOT / "keys" / "lists-public-key.pem"
BRISBANE = timezone(timedelta(hours=10))  # no daylight saving


def may_publish(now):
    """False on weekdays from 6 am to 8 pm in Brisbane, when nothing should go out by itself."""
    local = now.astimezone(BRISBANE)
    return local.weekday() >= 5 or not 6 <= local.hour < 20


def old_releases(tags, keep):
    """Release tags we made ourselves, beyond the newest `keep`."""
    ours = [t for t in tags if t.startswith("lists-") and len(t) == 18 and t[6:].isdigit()]
    return sorted(ours, reverse=True)[keep:]


def summary(manifest, canary_hits):
    """A short report in Markdown. GitHub shows it on the page of each run."""
    lines = [f"Lists version {manifest['version']}", "", "| File | Entries | Size |", "|---|---:|---:|"]
    for name, item in manifest["files"].items():
        lines.append(f"| {name} | {item.get('entries', ''):,} | {item['bytes'] / 1e6:.2f} MB |"
                     if "entries" in item else f"| {name} | | {item['bytes'] / 1e3:.1f} KB |")  # fmt: skip
    lines += ["", "| Taken out | Scam | Caution | Ads |", "|---|---:|---:|---:|"]
    removed = manifest["removed"]
    for reason in ("never_blocked_name", "protected_site", "shared_platform", "public_suffix", "already_covered"):
        cells = " | ".join(f"{removed[name].get(reason, 0):,}" for name in ("scam", "caution", "ads"))
        lines.append(f"| {reason.replace('_', ' ').capitalize()} | {cells} |")
    lines += ["", "Protected sites a source listed by their main address (taken out):"]
    for source, names in canary_hits.items():
        lines.append(f"- {source}: {', '.join(names)}")
    if not canary_hits:
        lines.append("- none")
    versions = [f"{app} {number}" for app, number in manifest.get("newest_versions", {}).items()]
    lines += ["", f"Newest versions of our apps: {', '.join(versions) or 'none could be read'}"]
    return "\n".join(lines)


def why(name, raw):
    """Who lists this name, and does our allowlist step in? For looking into a wrong block."""
    wanted = normalise(name)
    if not wanted:
        raise StopRelease(f"'{name}' is not a domain name. Leave out https:// and anything after a slash.")
    config, found = load_config(ROOT), False
    for source in config["source"]:
        path = Path(raw) / f"{source['id']}.txt"
        if not path.exists():
            raise StopRelease(f"{path} is missing. Run the build first.")
        names = parse(path.read_bytes(), source["name"]).names
        for entry in [wanted, *parents(wanted)]:
            if entry in names:
                found = True
                print(f"{source['name']} lists {entry}. Report a mistake at {source['mistakes']}")
    if not found:
        print(f"No source lists {wanted}.")
    guard = Guard.load(ROOT, config["guard"])
    print(f"Our allowlist: {guard.why_protected(wanted) or 'does not protect this name'}.")


def main(arguments=None):
    parser = argparse.ArgumentParser(prog="python3 -m blocklists", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    c = commands.add_parser("build", help="download, check and write the lists")
    c.add_argument("--out", default="dist")
    c.add_argument("--work", default="work", help="scratch folder for downloads and the report")
    c.add_argument("--raw", help="use lists already downloaded to this folder")
    c.add_argument("--previous", help="manifest.json of the last release, to compare sizes")
    c.add_argument("--accept-size-change", action="store_true", help="you checked a big change and it is right")
    c.add_argument("--repo", default="", help="owner/name on GitHub, for links in the files")
    c.add_argument("--newest", help="folder with GitHub's answers about the latest release of each app")

    c = commands.add_parser("verify", help="check a folder of released files")
    c.add_argument("folder", nargs="?", default="dist")
    c.add_argument("--key", default=str(PUBLIC_KEY), help="public key file")
    c.add_argument("--unsigned", action="store_true", help="skip the signature, before signing")

    c = commands.add_parser("sign", help="sign manifest.json")
    c.add_argument("private_key")
    c.add_argument("--folder", default="dist")
    c.add_argument("--key", default=str(PUBLIC_KEY))

    c = commands.add_parser("zip", help="put what the phone app needs into one file, after signing")
    c.add_argument("folder", nargs="?", default="dist")

    c = commands.add_parser("new-key", help="make the signing key, once")
    c.add_argument("private_key", help="where to save the private half, outside this project")
    c.add_argument("--public", default=str(PUBLIC_KEY))

    commands.add_parser("refresh-suffixes", help="fetch the newest Public Suffix List, about once a month")
    commands.add_parser("check", help="check the config, allowlists and country packs")
    c = commands.add_parser("why", help="find out why a site is blocked")
    c.add_argument("name")
    c.add_argument("--raw", default="work/raw")
    commands.add_parser("may-publish", help="fails on weekdays from 6 am to 8 pm in Brisbane")
    c = commands.add_parser("old-releases", help="read tags on standard input, print the ones to delete")
    c.add_argument("--keep", type=int, default=30)

    a = parser.parse_args(arguments)
    if a.command == "build":
        manifest = build(
            ROOT, a.out, a.work, raw=a.raw, previous=a.previous,
            accept_size_change=a.accept_size_change, repo=a.repo, newest=a.newest,
        )  # fmt: skip
        report = json.loads((Path(a.work) / "report.json").read_text("utf-8"))
        text = summary(manifest, report["main_sites_listed_by_sources"])
        (Path(a.work) / "summary.md").write_text(text + "\n", "utf-8")
        print(text)
    elif a.command == "verify":
        if not a.unsigned:
            signing.check_signature(Path(a.folder) / "manifest.json", signing.read_public_key(a.key))
        guard = Guard.load(ROOT, load_config(ROOT)["guard"])
        manifest = check_release(a.folder, guard) if a.unsigned else check_files(a.folder)
        print(f"Good. Version {manifest['version']}, {len(manifest['files'])} files match.")
    elif a.command == "sign":
        if not Path(a.key).exists():
            raise StopRelease(f"{a.key} is missing. Make the signing key first: see docs/SETUP.md.")
        print(f"Signed: {signing.sign(Path(a.folder) / 'manifest.json', a.private_key, signing.read_public_key(a.key))}")
    elif a.command == "zip":
        print(f"One file for the phone: {phone.make(a.folder)}")
    elif a.command == "new-key":
        key = signing.new_key(a.private_key, a.public)
        print(f"Private key: {a.private_key}  Keep it secret. Never commit it.")
        print(f"Public key:  {a.public}  Commit this one.")
        print(f"For the phone app, in hex: {key.hex()}")
    elif a.command == "refresh-suffixes":
        config = load_config(ROOT)
        text = tidy_suffixes(fetch.get(SUFFIX_URL, config["limits"]["max_bytes"]).decode("utf-8"))
        (ROOT / config["guard"]["suffix_file"]).write_text(text, "utf-8")
        print("Updated. Run the tests, then commit the change.")
    elif a.command == "check":
        config = load_config(ROOT)
        guard = Guard.load(ROOT, config["guard"])
        packs = load_all(ROOT / "packs")
        print(f"Good. {len(config['source'])} sources, {len(guard.sites)} protected sites,"
              f" {len(guard.platforms)} platforms, {len(packs)} country packs.")  # fmt: skip
    elif a.command == "why":
        why(a.name, a.raw)
    elif a.command == "may-publish":
        if not may_publish(datetime.now(timezone.utc)):
            raise StopRelease(
                "It is a weekday between 6 am and 8 pm in Brisbane. To publish anyway, press Run workflow"
                " and tick the second box."
            )
        print("Fine to publish now.")
    elif a.command == "old-releases":
        for tag in old_releases(sys.stdin.read().split(), a.keep):
            print(tag)


if __name__ == "__main__":
    try:
        main()
    except StopRelease as reason:
        sys.exit(f"Stopped: {reason}")
