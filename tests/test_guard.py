import unittest

from blocklists import StopRelease
from blocklists.build import load_config
from blocklists.guard import NEVER, PLATFORM, SITE, SUFFIX, Guard, read_names, tidy_suffixes

from .helpers import REAL, ProjectTest

GUARD = Guard(
    sites=["bank.com", "gov.au", "mail.com", "sbi"],
    platforms=["host.app", "files.mail.com", "sho.rt"],
    suffixes=["com", "com.au", "gov.au", "qld.gov.au", "host.app", "*.region.net", "!free.region.net", "*.one.net"],
    single_owner=["one.net"],
    mistakes=["shop.com"],
    never=["push.mail.com", "calls.net"],
)


class WhyProtected(unittest.TestCase):
    def check(self, expected, *names, **options):
        for name in names:
            self.assertEqual(GUARD.why_protected(name, **options), expected, name)

    def test_sites_and_everything_under_them(self):
        self.check(SITE, "bank.com", "www.bank.com", "login.bank.com", "my.gov.au", "x.qld.gov.au", "online.sbi", "shop.com")

    def test_lookalikes_are_not_protected(self):
        self.check(None, "mybank.com", "bank.com.evil.net", "bank.co", "gov.au.evil.net", "shop.com.evil.net")

    def test_platform_is_safe_but_one_bad_page_is_not(self):
        self.check(PLATFORM, "host.app", "www.host.app", "sho.rt", "files.mail.com")
        self.check(None, "bad.host.app", "bad.files.mail.com")
        self.check(SITE, "other.mail.com")

    def test_shared_endings(self):
        self.check(SUFFIX, "com.au", "www.com.au", "north.region.net")
        self.check(None, "bad.com.au", "bad.north.region.net", "free.region.net", "server7.one.net")

    def test_ad_list_may_block_part_of_a_site(self):
        self.check(None, "ads.bank.com", "tracker.my.gov.au", whole_site=False)
        self.check(SITE, "bank.com", "www.bank.com", "gov.au", whole_site=False)
        self.check(PLATFORM, "host.app", whole_site=False)

    def test_never_blocked_wins_on_both_lists_with_all_that_is_under_it(self):
        for whole_site in (True, False):
            self.check(NEVER, "push.mail.com", "a.push.mail.com", "calls.net", "ims.mnc001.calls.net", whole_site=whole_site)
        self.check(None, "ads.mail.com", "notcalls.net", "calls.net.evil.net", whole_site=False)

    def test_anything_above_a_protected_name(self):
        guard = Guard(sites=["my.shop.example"], platforms=["a.b.example"])
        self.assertEqual(guard.why_protected("shop.example"), SITE)
        self.assertEqual(guard.why_protected("b.example"), SITE)

    def test_canary_is_the_front_door_only(self):
        for name in ("bank.com", "www.bank.com", "gov.au"):
            self.assertTrue(GUARD.is_canary(name), name)
        for name in ("old.bank.com", "shop.com", "host.app", "evil.net"):
            self.assertFalse(GUARD.is_canary(name), name)


class Files(ProjectTest):
    def test_emptied_allowlist_stops(self):
        for file in ("allowlist/sites.txt", "allowlist/platforms.txt", "data/suffixes.txt", "allowlist/never.txt", "docs/important.txt"):
            with self.subTest(file):
                old = (self.root / file).read_text()
                self.write(file, "# nothing left\n" if "allow" in file else "")
                with self.assertRaisesRegex(StopRelease, "Only 0"):
                    self.build()
                self.write(file, old)

    def test_bad_allowlist_lines_stop(self):
        for text, message in (
            ("https://bank.test/\n", "not a plain"),
            ("Bank.test\n", "not a plain"),
            ("a.test\na.test\n", "listed twice"),
        ):
            self.write("allowlist/sites.txt", text)
            with self.assertRaisesRegex(StopRelease, message):
                read_names(self.root / "allowlist/sites.txt")

    def test_site_and_platform_clash_stops(self):
        with self.assertRaisesRegex(StopRelease, "both"):
            Guard(sites=["a.com"], platforms=["a.com"])


class Refresh(unittest.TestCase):
    def test_keeps_rules_and_drops_comments(self):
        text = "// VERSION: 2027-01-01\n// Submitted by A Person <person" + "@" + "mail.test>\ncom.au\nco.in\ngithub.io\n*.ck\n公司.cn\n"
        tidy = tidy_suffixes(text)
        self.assertNotIn("Person", tidy)
        self.assertIn("Version 2027-01-01.", tidy)
        self.assertTrue(tidy.endswith("com.au\nco.in\ngithub.io\n*.ck\nxn--55qx5d.cn\n"))

    def test_refuses_anything_else(self):
        with self.assertRaisesRegex(StopRelease, "does not look like"):
            tidy_suffixes("<html>busy</html>")


class RealAllowlist(unittest.TestCase):
    """The things this project exists to get right."""

    guard = Guard.load(REAL, load_config(REAL)["guard"])

    def test_important_sites(self):
        for name in (
            "my.gov.au", "www.ato.gov.au", "servicesaustralia.gov.au", "health.qld.gov.au", "www.commbank.com.au",
            "netbank.commbank.com.au", "online.westpac.com.au", "telstra.com.au", "auspost.com.au", "medibank.com.au",
            "uidai.gov.in", "incometax.gov.in", "irctc.co.in", "www.onlinesbi.sbi", "netbanking.hdfcbank.com",
            "sbi.bank.in", "jio.com", "www.airtel.in", "www.1mg.com", "bluedart.com", "google.com", "mail.google.com",
            "docs.google.com", "play.google.com", "apps.apple.com", "outlook.live.com", "web.whatsapp.com",
        ):  # fmt: skip
            self.assertTrue(self.guard.why_protected(name), name)

    def test_what_must_get_through_even_if_an_ad_source_lists_it(self):
        for name in (
            "mtalk.google.com", "alt3-mtalk.google.com", "fcm.googleapis.com", "accounts.google.com", "play.google.com",
            "connectivitycheck.gstatic.com", "courier.push.apple.com", "captive.apple.com", "netbank.commbank.com.au",
            "ib.nab.com.au", "login.anz.com", "retail.onlinesbi.sbi", "upi.npci.org.in", "secure.paytm.in", "my.gov.au",
            "my.health.gov.au", "triplezero.gov.au", "112.gov.in", "www.nic.in", "g.whatsapp.net", "recaptcha.net",
            "ims.mnc001.mcc505.pub.3gppnetwork.org", "api.nordvpn.com", "controlplane.tailscale.com", "my.telstra.com.au",
            # How four banks see that it is your phone. They were on the ad list until January 2027.
            "log-2ffe60ee.westpac.com.au", "wup-2ffe60ee.westpac.com.au", "log-analytics.anz.com", "wup-analytics.anz.com",
            "bcdn-analytics.anz.com", "collect.nab.com.au", "log-185a61e7.bendigobank.com.au", "h.online-metrix.net",
        ):  # fmt: skip
            self.assertEqual(self.guard.why_protected(name, whole_site=False), NEVER, name)

    def test_adverts_of_the_same_companies_can_still_be_blocked(self):
        for name in ("adservice.google.com", "iadsdk.apple.com", "app-measurement.com", "ads.yahoo.com", "ads.linkedin.com"):
            self.assertIsNone(self.guard.why_protected(name, whole_site=False), name)

    def test_shared_endings_and_platforms(self):
        for name in (
            "com.au", "co.in", "firm.in", "5g.in", "github.io", "pages.dev", "vercel.app", "bit.ly", "t.co",
            "s3.amazonaws.com", "storage.googleapis.com", "nyc3.digitaloceanspaces.com",
        ):  # fmt: skip
            self.assertTrue(self.guard.why_protected(name), name)
            self.assertIsNone(self.guard.why_protected("one-bad-page." + name), name)

    def test_lookalikes_can_still_be_blocked(self):
        for name in ("commbank-login.com", "my-gov-au.com", "auspost.com.au.track.xyz", "sbi-kyc.in", "google.com.evil.ru"):
            self.assertIsNone(self.guard.why_protected(name), name)
