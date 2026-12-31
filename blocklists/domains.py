"""Reading and tidying lists of domain names."""

import re
import unicodedata
from dataclasses import dataclass, field

from . import StopRelease

# Letters, digits, hyphens (and underscores, which real host names do use),
# at least two parts, and a last part that is not a number.
DOMAIN = re.compile(
    r"(?=.{4,253}\Z)"
    r"(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+"
    r"(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})\Z"
)
IP_ADDRESS = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}\Z|[0-9a-f:]*:[0-9a-f:]*:[0-9a-f:.]*\Z")
DECLARED_COUNT = re.compile(r"^[#!]\s*Number of entries:\s*(\d+)\s*$", re.M | re.I)


@dataclass
class Parsed:
    names: set = field(default_factory=set)
    lines: int = 0  # lines that should hold a name
    addresses: int = 0  # bare IP addresses, which we do not publish
    duplicates: int = 0
    bad: list = field(default_factory=list)


def to_ascii(name):
    """Turn a name with non-English letters into its xn-- form.

    Python's own "idna" codec follows an old rule that turns one real domain into
    another (a German sharp s becomes ss), so each part is encoded directly.
    """
    parts = []
    for part in unicodedata.normalize("NFC", name).split("."):
        parts.append(part if part.isascii() else "xn--" + part.encode("punycode").decode("ascii"))
    return ".".join(parts)


def normalise(line):
    """Return the tidy form of one line, or None if it is not a domain name."""
    name = line.strip().lower().rstrip(".")
    name = name.removeprefix("*.")
    if not name.isascii():
        # Real names use letters, marks and digits. Anything else is damage or a trick.
        if any(unicodedata.category(c)[0] not in "LMN" for c in name if not c.isascii()):
            return None
        name = to_ascii(name)
    return name if DOMAIN.match(name) else None


def parse(data, label):
    """Read a downloaded list: one name per line, # or ! for comments."""
    text = data.decode("utf-8", errors="replace").removeprefix("\ufeff")
    if not text.strip():
        raise StopRelease(f"{label}: the list is empty.")
    if text.lstrip()[0] in "<{[":
        raise StopRelease(f"{label}: got a web page or JSON instead of a list.")
    result = Parsed()
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "#!":
            continue
        result.lines += 1
        name = normalise(line)
        if name is None:
            if IP_ADDRESS.match(line):
                result.addresses += 1
            else:
                result.bad.append(line[:100])
        elif name in result.names:
            result.duplicates += 1
        else:
            result.names.add(name)
    declared = DECLARED_COUNT.search(text[:5000])
    if declared and int(declared[1]) != result.lines:
        raise StopRelease(
            f"{label}: the list says it has {declared[1]} entries but {result.lines} arrived."
            " The download may be cut short."
        )
    return result


def parents(name):
    """example: a.b.com gives b.com, com"""
    while "." in name:
        name = name.split(".", 1)[1]
        yield name


def is_listed(name, names):
    """True when the name or anything above it is in the set. This is how every app reads our lists."""
    return name in names or any(parent in names for parent in parents(name))


def drop_covered(names, also=frozenset()):
    """Remove names already covered by a shorter name in the same set, or by the `also` set."""
    return {
        name
        for name in names
        if name not in also and not any(p in names or p in also for p in parents(name))
    }
