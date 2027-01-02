"""The newest version of each of our apps. It goes into the manifest, so an app can quietly say that there is a new one.

GitHub's answers are saved before the build. If one is missing or looks odd, its line is left out, and the lists go out
as usual."""

import json
import re
from pathlib import Path

APPS = ("flyscreen_chrome", "flyscreen_android")
NUMBER = r"(?:0|[1-9][0-9]{0,4})"
TAG = re.compile(rf"v({NUMBER}\.{NUMBER}\.{NUMBER})")


def newest_versions(folder, log=print):
    """Reads <folder>/<app>.json, each GitHub's answer about the latest release of that app."""
    found = {}
    for app in APPS:
        try:
            release = json.loads((Path(folder) / f"{app}.json").read_text("utf-8"))
            tag = TAG.fullmatch(release["tag_name"])
            if release["draft"] is not False or release["prerelease"] is not False or not tag:
                raise ValueError("not an ordinary release with a plain number")
            found[app] = tag[1]
        except (OSError, ValueError, KeyError, TypeError) as problem:
            log(f"No newest version of {app} this time: {type(problem).__name__}. Its line is left out.")
    return found
