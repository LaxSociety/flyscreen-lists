"""The sites we must never block, and how we recognise them."""

import re
from pathlib import Path

from . import StopRelease
from .domains import parents, to_ascii

SUFFIX_URL = "https://publicsuffix.org/list/public_suffix_list.dat"
SUFFIX_HEADER = """\
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.
//
// Rules from the Public Suffix List, https://publicsuffix.org/list/
// Version {version}. Changed from the original: comments removed,
// names with non-English letters written in their xn-- form.
"""
NEVER, SITE, PLATFORM, SUFFIX = "never blocked name", "protected site", "shared platform", "public suffix"


def read_names(path):
    names = []
    for number, line in enumerate(Path(path).read_text("utf-8").splitlines(), 1):
        name = line.split("#")[0].strip()
        if not name:
            continue
        # A single part such as "sbi" is allowed: some banks own a whole ending.
        if name != name.lower() or not all(part.replace("-", "").isalnum() for part in name.split(".")):
            raise StopRelease(f"{path}, line {number}: '{name}' is not a plain lower-case domain name.")
        names.append(name)
    repeats = {name for name in names if names.count(name) > 1}
    if repeats:
        raise StopRelease(f"{path}: listed twice: {', '.join(sorted(repeats))}")
    return names


def read_suffixes(path):
    """Public Suffix List rules: endings such as com.au or github.io that many people share."""
    return {
        line for line in Path(path).read_text("utf-8").splitlines() if line and not line.startswith("//")
    }


def tidy_suffixes(text):
    """Keep only the rules. The original's comments hold people's email addresses."""
    version = re.search(r"^// VERSION: (\S+)", text, re.M)
    rules = [line.split()[0] for line in text.splitlines() if line.strip() and not line.startswith("//")]
    if not version or not {"com.au", "co.in", "github.io"} <= set(rules):
        raise StopRelease("That does not look like the Public Suffix List.")
    return SUFFIX_HEADER.format(version=version[1]) + "".join(to_ascii(rule) + "\n" for rule in rules)


class Guard:
    def __init__(self, sites, platforms, suffixes=(), single_owner=(), mistakes=(), never=(), important=()):
        self.never = set(never)
        # Sites that a finished list must not hold, in any of their usual forms. They are checked at the end, see check.py.
        self.important = set(important) | self.never
        self.canaries = set(sites)
        self.sites = self.canaries | set(mistakes)
        self.platforms = set(platforms)
        both = self.sites & self.platforms
        if both:
            raise StopRelease(f"On both the site and the platform list: {', '.join(sorted(both))}")
        # Blocking something above a protected name would block the name too.
        above = {p for name in self.sites | self.platforms | self.never for p in parents(name)}
        self.above_canaries = {p for name in self.canaries for p in parents(name)}
        self.exceptions = {rule[1:] for rule in suffixes if rule.startswith("!")}
        self.wildcards = {rule[2:] for rule in suffixes if rule.startswith("*.")} - set(single_owner)
        self.exact = dict.fromkeys((rule for rule in suffixes if rule[0] not in "!*"), SUFFIX)
        self.exact |= dict.fromkeys(self.platforms, PLATFORM)
        self.exact |= dict.fromkeys(above | self.sites, SITE)

    @classmethod
    def load(cls, root, settings):
        root = Path(root)
        sites = []
        for name in settings["site_files"]:
            sites += read_names(root / name)
        mistakes = read_names(root / settings["mistakes_file"])
        repeats = {name for name in sites + mistakes if (sites + mistakes).count(name) > 1}
        if repeats:
            raise StopRelease(f"On more than one site list: {', '.join(sorted(repeats))}")
        platforms = read_names(root / settings["platform_file"])
        suffixes = read_suffixes(root / settings["suffix_file"])
        never = read_names(root / settings["never_file"])
        important = read_names(root / settings["important_file"])
        # If one of these files was emptied by accident, the safety net is gone.
        for what, have, need in (
            ("protected sites", len(sites), settings["min_sites"]),
            ("shared platforms", len(platforms), settings["min_platforms"]),
            ("public suffixes", len(suffixes), settings["min_suffixes"]),
            ("names that are never blocked", len(never), settings["min_never"]),
            ("important sites", len(important), settings["min_important"]),
        ):
            if have < need:
                raise StopRelease(f"Only {have} {what} loaded, expected at least {need}.")
        return cls(sites, platforms, suffixes, settings["single_owner"], mistakes, never, important)

    def is_canary(self, name):
        """Is this the front door of a protected site, or something above it?

        A good source never lists one, so more than a few means the source is broken.
        """
        return name in self.above_canaries or name.removeprefix("www.") in self.canaries

    def why_protected(self, name, whole_site=True):
        """Say why a name must not be blocked, or return None.

        whole_site=False is for the ad list, where ads.example.com may be blocked
        while example.com itself may not. What is never blocked is safe with all
        that is under it, on both lists.
        """
        if name in self.never or any(parent in self.never for parent in parents(name)):
            return NEVER
        for form in (name, name[4:]) if name.startswith("www.") else (name,):
            if form in self.exact:
                return self.exact[form]
            if form.partition(".")[2] in self.wildcards and form not in self.exceptions:
                return SUFFIX
        if whole_site:
            for parent in parents(name):
                if parent in self.platforms:
                    return None  # one person's page on a shared platform
                if parent in self.sites:
                    return SITE
        return None
