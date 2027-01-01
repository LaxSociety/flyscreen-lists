"""The last look before publishing: reads the finished files the way an app would."""

import hashlib
import json
from pathlib import Path

from . import StopRelease, phone
from .compact import CompactSet
from .compact import build as build_compact
from .domains import DOMAIN, is_listed


# What people type and apps ask for under an important site. "" is the site itself.
FORMS = ("", "www.", "login.", "mail.", "secure.", "m.", "id.", "my.", "online.", "accounts.", "auth.", "pay.")
REALLY_A_TRACKER = {"id.google.com"}  # looked at by a person


def check_files(folder):
    """Every file the manifest names is there, and is exactly what the manifest says."""
    folder = Path(folder)
    try:
        manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
        files = manifest["files"]
    except (OSError, ValueError, KeyError) as problem:
        raise StopRelease(f"The manifest cannot be read: {problem}") from None
    extra = {path.name for path in folder.iterdir()} - set(files) - {*phone.SIGNED, phone.NAME}
    if extra:
        raise StopRelease(f"Files the manifest does not know about: {', '.join(sorted(extra))}")
    for name, item in files.items():
        if "/" in name or "\\" in name or name.startswith("."):
            raise StopRelease(f"Unsafe file name in the manifest: {name}")
        path = folder / name
        if not path.is_file():
            raise StopRelease(f"{name} is missing.")
        data = path.read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise StopRelease(f"{name} does not match the manifest. It was changed or damaged.")
    if (folder / phone.NAME).exists():
        phone.check(folder, manifest)
    return manifest


def read_list(path, count):
    lines = Path(path).read_text("ascii").splitlines()
    names = [line for line in lines if not line.startswith(("#", "!"))]
    for name in names:
        if not DOMAIN.match(name):
            raise StopRelease(f"{Path(path).name}: bad line {name[:100]!r}")
    if len(names) != count:
        raise StopRelease(f"{Path(path).name}: {len(names)} entries, but the manifest says {count}.")
    if any(first >= second for first, second in zip(names, names[1:])):
        raise StopRelease(f"{Path(path).name}: not sorted, or has repeats.")
    return names


def check_release(folder, guard):
    folder = Path(folder)
    manifest = check_files(folder)
    files = manifest["files"]
    for name in ("scam", "caution", "ads"):
        if f"{name}.txt" not in files or f"{name}.bin" not in files:
            raise StopRelease(f"The {name} list is missing.")
        count = files[f"{name}.txt"]["entries"]
        if not count:
            raise StopRelease(f"The {name} list is empty.")
        names = read_list(folder / f"{name}.txt", count)
        as_set = set(names)
        packed = CompactSet((folder / f"{name}.bin").read_bytes())

        # Ask the lists about every site that must never be blocked.
        for site in sorted(guard.sites | guard.platforms):
            for address in (site, "www." + site):
                if is_listed(address, as_set) or is_listed(address, packed):
                    raise StopRelease(f"{name}: {address} would be blocked. It must never be.")
        # And about a few thousand important ones, but only the lists that block. If a source suddenly holds one of them,
        # nobody knows what else is wrong in it. So nothing goes out before a person has looked.
        if name != "caution":
            hits = [form + site for site in sorted(guard.important | guard.sites) for form in FORMS
                    if form + site not in REALLY_A_TRACKER and is_listed(form + site, as_set)]  # fmt: skip
            if hits:
                raise StopRelease(
                    f"{name}: {len(hits)} important addresses would be blocked ({', '.join(hits[:8])}). Look at the source."
                    " If it is a mistake, add the site to allowlist/known-mistakes.txt or allowlist/never-block.txt."
                )
        # Then ask the allowlist about every entry.
        for entry in names:
            reason = guard.why_protected(entry, whole_site=name != "ads")
            if reason:
                raise StopRelease(f"{name}: {entry} is a {reason} and must not be listed.")
        # Looking up a million names is slow, so rebuild the file to compare and look up every tenth.
        if packed.data != build_compact(names) or not all(entry in packed for entry in names[::10]):
            raise StopRelease(f"{name}.bin does not hold every entry of {name}.txt.")

        if name == "scam":
            rules = (folder / "scam-filter.txt").read_text("ascii").splitlines()
            rules = [rule for rule in rules if not rule.startswith("!")]
            if rules != [f"||{entry}^$all" for entry in names]:
                raise StopRelease("scam-filter.txt does not match scam.txt.")
    return manifest
