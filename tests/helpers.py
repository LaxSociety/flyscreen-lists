"""A tiny pretend project, so tests run in moments and never touch the network."""

import json
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from blocklists.build import build

REAL = Path(__file__).resolve().parent.parent
NOW = datetime(2027, 1, 1, 13, 37, tzinfo=timezone.utc)

CONFIG = """
[limits]
max_shrink = 0.30
max_grow = 0.50
max_grow_list = 0.20
max_bad_share = 0.05
max_canaries = 2
max_bytes = 1000000
stale_after_days = 7

[guard]
site_files = ["allowlist/sites.txt"]
mistakes_file = "allowlist/mistakes.txt"
platform_file = "allowlist/platforms.txt"
suffix_file = "data/suffixes.txt"
never_file = "allowlist/never.txt"
important_file = "docs/important.txt"
min_sites = 2
min_platforms = 1
min_suffixes = 2
min_never = 1
min_important = 1
single_owner = ["one.test"]
"""

SOURCE = """
[[source]]
id = "{id}"
name = "{id} list"
category = "{category}"
level = "{level}"
licence = "MIT"
licence_url = "https://example.org/licence"
homepage = "https://example.org/{id}"
mistakes = "https://example.org/{id}/mistakes"
min_entries = 10
max_entries = 1000
urls = ["https://example.org/{id}.txt"]
"""


def names(prefix, count):
    return [f"{prefix}{number}.example" for number in range(count)]


class ProjectTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="blocklists-test-"))
        self.addCleanup(shutil.rmtree, self.root)
        self.out, self.work, self.raw = self.root / "dist", self.root / "work", self.root / "lists"
        sources = [("good", "scam", "block"), ("weak", "scam", "caution"), ("adverts", "ads", "block")]
        self.write("config/sources.toml", CONFIG + "".join(
            SOURCE.format(id=i, category=c, level=v) for i, c, v in sources))  # fmt: skip
        self.write("allowlist/sites.txt", "bank.test\nmail.test\npost.test\n")
        self.write("allowlist/mistakes.txt", "shop.test\n")
        self.write("allowlist/never.txt", "safe.test\npush.mail.test\n")
        self.write("docs/important.txt", "council.test\n")
        self.write("allowlist/platforms.txt", "host.test\npages.mail.test\n")
        self.write("data/suffixes.txt", "// rules\ncom.test\n*.region.test\n*.one.test\n!free.region.test\n")
        for file in ("LICENSE", "NOTICE"):
            self.write(file, file)
        shutil.copytree(REAL / "packs", self.root / "packs")
        self.lists = {
            "good": names("scam", 20),
            "weak": names("old", 20),
            "adverts": names("ad", 20),
        }

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")

    def build(self, previous=None, **options):
        for name, lines in self.lists.items():
            self.write(f"lists/{name}.txt", lines if isinstance(lines, str) else "\n".join(lines) + "\n")
        if previous:
            self.write("previous.json", json.dumps(previous))
            previous = self.root / "previous.json"
        options.setdefault("now", NOW)
        return build(self.root, self.out, self.work, raw=self.raw, previous=previous, log=lambda _: None, **options)

    def listed(self, name):
        return [line for line in (self.out / f"{name}.txt").read_text().splitlines() if line[0] not in "#!"]
