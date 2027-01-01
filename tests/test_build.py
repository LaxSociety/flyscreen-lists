import json
from datetime import timedelta

from blocklists import StopRelease
from blocklists.build import load_config
from blocklists.check import check_release
from blocklists.guard import Guard

from .helpers import NOW, ProjectTest, names


class GoodBuild(ProjectTest):
    def test_writes_every_file_and_a_true_manifest(self):
        manifest = self.build(repo="someone/somewhere")
        on_disk = {path.name for path in self.out.iterdir()}
        self.assertEqual(on_disk, set(manifest["files"]) | {"manifest.json"})
        self.assertEqual(json.loads((self.out / "manifest.json").read_text()), manifest)
        self.assertEqual(manifest["version"], 202701011337)
        self.assertEqual(manifest["download_from"],
                         "https://github.com/someone/somewhere/releases/download/lists-202701011337/")  # fmt: skip
        self.assertEqual(manifest["stale_after"], "2027-01-08T13:37:00Z")
        self.assertEqual(manifest["files"]["scam.txt"]["entries"], 20)
        self.assertIn("||scam0.example^$all", (self.out / "scam-filter.txt").read_text())

    def test_duplicates_across_and_within_sources(self):
        self.lists["weak"] += ["scam1.example", "deep.scam2.example", "old3.example"]
        self.lists["good"] += ["SCAM1.example", "www.scam4.example"]
        manifest = self.build()
        self.assertEqual(len(self.listed("scam")), 20)
        self.assertEqual(len(self.listed("caution")), 20)
        self.assertEqual(manifest["removed"]["scam"]["already_covered"], 1)
        self.assertEqual(manifest["removed"]["caution"]["already_covered"], 2)
        self.assertEqual(manifest["sources"][0]["skipped"]["duplicates"], 1)

    def test_weak_source_never_reaches_the_block_list(self):
        self.build()
        self.assertFalse([name for name in self.listed("scam") if name.startswith("old")])
        self.assertNotIn("old", (self.out / "scam-filter.txt").read_text().split("||", 1)[1])

    def test_allowlist_takes_names_out(self):
        self.lists["good"] += ["login.bank.test", "shop.test", "host.test", "bad.host.test", "com.test", "www.post.test"]
        self.lists["adverts"] += ["ads.bank.test", "bank.test"]
        manifest = self.build()
        self.assertEqual([n for n in self.listed("scam") if n.endswith(".test")], ["bad.host.test"])
        self.assertEqual([n for n in self.listed("ads") if n.endswith(".test")], ["ads.bank.test"])
        self.assertEqual(
            manifest["removed"]["scam"],
            {"already_covered": 0, "protected_site": 3, "public_suffix": 1, "shared_platform": 1},
        )
        report = json.loads((self.work / "report.json").read_text())
        self.assertEqual(report["main_sites_listed_by_sources"], {"good": ["www.post.test"], "adverts": ["bank.test"]})

    def test_same_input_gives_the_same_files(self):
        self.build()
        first = {path.name: path.read_bytes() for path in self.out.iterdir()}
        self.build()
        self.assertEqual(first, {path.name: path.read_bytes() for path in self.out.iterdir()})


class SafetyStops(ProjectTest):
    """Each one must raise, and must leave the last good files exactly as they were."""

    def stops(self, message, previous=None, **options):
        before = {path.name: path.read_bytes() for path in self.out.iterdir()}
        with self.assertRaisesRegex(StopRelease, message):
            self.build(previous, now=NOW + timedelta(days=1), **options)
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.out.iterdir()})

    def setUp(self):
        super().setUp()
        self.good = self.build()

    def test_missing_source(self):
        (self.raw / "good.txt").unlink()
        del self.lists["good"]
        self.stops("good list is missing")

    def test_empty_source(self):
        self.lists["good"] = ""
        self.stops("good list: the list is empty")

    def test_only_comments(self):
        self.lists["good"] = "# nothing today\n"
        self.stops("has 0 entries, outside")

    def test_too_small(self):
        self.lists["good"] = names("scam", 9)
        self.stops("has 9 entries, outside")

    def test_too_big(self):
        self.lists["good"] = names("scam", 1001)
        self.stops("has 1,001 entries, outside")

    def test_shrinks_too_much(self):
        self.lists["good"] = names("scam", 13)
        self.stops("good list went from 20 to 13", self.good)

    def test_grows_too_much(self):
        self.lists["adverts"] = names("ad", 31)
        self.stops("adverts list went from 20 to 31", self.good)

    def test_finished_list_changes_too_much_even_if_sources_do_not(self):
        self.lists["good"] = names("scam", 12) + [f"x{n}.scam1.example" for n in range(8)]
        self.stops("The scam list went from 20 to 12", self.good)

    def test_finished_list_suddenly_holds_many_more_names(self):
        self.lists["adverts"] = names("ad", 25)  # a source may grow by half, but phones take the finished list unseen
        self.stops("The ads list went from 20 to 25", self.good)

    def test_an_important_site_is_listed(self):
        for name in ("council.test", "login.council.test", "www.council.test"):
            for source in ("good", "adverts"):
                with self.subTest(name, source=source):
                    old = self.lists[source]
                    self.lists[source] = [*old, name]
                    self.stops("important addresses would be blocked .*council.test", self.good, accept_size_change=True)
                    self.lists[source] = old

    def test_names_that_are_never_blocked_are_taken_out_of_every_list(self):
        for source in ("good", "weak", "adverts"):
            self.lists[source] = [*self.lists[source], "netbank.safe.test", "safe.test", "a.push.mail.test"]
        made = self.build(self.good, now=NOW + timedelta(days=1))
        for name in ("scam", "caution", "ads"):
            self.assertEqual([line for line in self.listed(name) if "safe" in line or "push" in line], [], name)
            self.assertEqual(made["removed"][name]["never_blocked_name"], 3)
        self.assertEqual((self.out / "never-block.txt").read_text(), (self.root / "allowlist/never.txt").read_text())

    def test_normal_change_is_fine(self):
        self.lists["good"] = names("scam", 15)
        self.lists["adverts"] = names("ad", 24)
        self.build(self.good, now=NOW + timedelta(days=1))

    def test_owner_can_accept_a_size_change_but_nothing_else(self):
        later = {"now": NOW + timedelta(days=1), "accept_size_change": True}
        self.lists["good"] = names("scam", 100)
        self.assertEqual(self.build(self.good, **later)["files"]["scam.txt"]["entries"], 100)
        self.lists["good"] = names("scam", 100) + ["bank.test", "mail.test", "post.test"]
        with self.assertRaisesRegex(StopRelease, "must never be blocked"):
            self.build(self.good, **later)

    def test_bad_syntax(self):
        self.lists["good"] += ["oops oops", "||rule.example^"]
        self.stops("2 of 22 lines are not domain names")

    def test_source_full_of_protected_sites(self):
        self.lists["weak"] += ["bank.test", "www.mail.test", "post.test"]
        self.stops("lists 3 sites that must never be blocked")

    def test_older_than_last_release(self):
        self.stops("Check the clock", {**self.good, "version": 209901010000})

    def test_broken_country_pack(self):
        pack = json.loads((self.root / "packs/in.json").read_text())
        pack["sender_rules"][0]["action"] = "delete"
        self.write("packs/in.json", json.dumps(pack))
        self.stops("should be one of leave_alone, warn, silence, hide")


class LastLook(ProjectTest):
    """Damage the finished files and make sure the final check notices."""

    def setUp(self):
        super().setUp()
        self.build()
        self.guard = Guard.load(self.root, load_config(self.root)["guard"])

    def damage(self, message, name, change, fix_manifest=True):
        import hashlib

        path = self.out / name
        data = change(path.read_bytes())
        path.write_bytes(data)
        if fix_manifest:  # pretend our own build wrote it this way
            manifest = json.loads((self.out / "manifest.json").read_text())
            item = manifest["files"][name]
            item.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            if name.endswith(".txt"):
                item["entries"] = sum(line[:1] not in (b"#", b"!") for line in data.splitlines())
            (self.out / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(StopRelease, message):
            check_release(self.out, self.guard)

    def test_untouched_release_passes(self):
        check_release(self.out, self.guard)

    def test_protected_site_present(self):
        self.damage("bank.test would be blocked", "scam.txt", lambda data: data.replace(b"scam0.example", b"bank.test"))

    def test_never_blocked_name_present(self):
        self.damage("login.safe.test would be blocked|login.safe.test is a never blocked name|important addresses", "ads.txt",
                    lambda data: data.replace(b"ad9.example", b"login.safe.test"))  # fmt: skip

    def test_page_of_a_protected_site_present(self):
        self.damage("login.bank.test is a protected site", "caution.txt",
                    lambda data: data.replace(b"old0.example", b"login.bank.test"))  # fmt: skip

    def test_shared_ending_present(self):
        # ad9 sorts last, so the swapped name keeps the list in order.
        self.damage("com.test is a public suffix", "ads.txt", lambda data: data.replace(b"ad9.example", b"com.test"))

    def test_bad_line(self):
        self.damage("bad line", "scam.txt", lambda data: data + b"not a name\n")

    def test_unsorted(self):
        self.damage("not sorted", "scam.txt", lambda data: data + b"aaa.example\n")

    def test_phone_file_differs(self):
        self.damage("scam.bin does not hold", "scam.bin", lambda data: data[:-4] + b"\0\0\0\1")

    def test_filter_differs(self):
        self.damage("does not match scam.txt", "scam-filter.txt", lambda data: data.replace(b"^$all\n", b"^\n", 1))

    def test_changed_after_the_manifest(self):
        self.damage("does not match the manifest", "ads.bin", lambda data: data + b"x", fix_manifest=False)

    def test_missing_and_extra_files(self):
        (self.out / "extra.txt").write_text("hello")
        with self.assertRaisesRegex(StopRelease, "does not know about: extra.txt"):
            check_release(self.out, self.guard)
        (self.out / "extra.txt").unlink()
        (self.out / "scam.bin").unlink()
        with self.assertRaisesRegex(StopRelease, "scam.bin is missing"):
            check_release(self.out, self.guard)
