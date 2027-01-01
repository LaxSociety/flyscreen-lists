"""One file with everything the phone app needs, for people who add newer lists by hand."""

import json
import zipfile
from datetime import datetime
from pathlib import Path

from . import StopRelease

NAME = "flyscreen-lists.zip"
SIGNED = ("manifest.json", "manifest.json.sig")


def contents(manifest):
    """The manifest first. The notices go along because the lists are made from other people's work."""
    phone = {"scam.bin", "caution.bin", "LICENSE.txt", "NOTICE.txt"}
    return [*SIGNED, *sorted(name for name in manifest["files"] if name in phone or name.startswith("pack-"))]


def make(folder):
    """Write the zip. Only after signing, because the signature has to be in it."""
    folder = Path(folder)
    if not (folder / SIGNED[1]).is_file():
        raise StopRelease("Sign the manifest first. The phone refuses lists without a signature.")
    manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
    made = datetime.strptime(manifest["built_at"], "%Y-%m-%dT%H:%M:%SZ")
    with zipfile.ZipFile(folder / NAME, "w") as file:
        for name in contents(manifest):
            # A fixed time and mode, so the same release always gives the same zip.
            item = zipfile.ZipInfo(name, made.timetuple()[:6])
            item.external_attr = 0o644 << 16
            file.writestr(item, (folder / name).read_bytes(), zipfile.ZIP_DEFLATED, 9)
    return folder / NAME


def check(folder, manifest):
    """The zip holds exactly the files of this release, and nothing else."""
    folder = Path(folder)
    try:
        with zipfile.ZipFile(folder / NAME) as file:
            good = file.namelist() == contents(manifest) and all(
                file.read(name) == (folder / name).read_bytes() for name in file.namelist()
            )
    except (OSError, zipfile.BadZipFile) as problem:
        raise StopRelease(f"{NAME} cannot be read: {problem}") from None
    if not good:
        raise StopRelease(f"{NAME} does not match this release. Make it again with: python3 -m blocklists zip")
