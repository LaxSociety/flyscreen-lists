import unittest

from blocklists import StopRelease
from blocklists.domains import drop_covered, is_listed, normalise, parse


class Normalise(unittest.TestCase):
    def test_tidies(self):
        for given, expected in {
            "Example.COM": "example.com",
            "  example.com.  ": "example.com",
            "*.example.com": "example.com",
            "a_b.example.com": "a_b.example.com",
            "xn--bcher-kva.example": "xn--bcher-kva.example",
            "bücher.example": "xn--bcher-kva.example",
            "example.рф": "example.xn--p1ai",
        }.items():
            self.assertEqual(normalise(given), expected, given)

    def test_keeps_sharp_s_a_different_name(self):
        # The old rule in Python's idna codec would turn this into fass.example, someone else's site.
        self.assertEqual(normalise("faß.example"), "xn--fa-hia.example")

    def test_refuses(self):
        for bad in (
            "", "com", "1.2.3.4", "a..b.com", "-a.com", "a-.com", "a b.com", "http://a.com", "a.com/x",
            "||a.com^", "a.com^", "0.0.0.0 a.com", "a.123", "x" * 64 + ".com", "a." * 130 + "com", "a.com\x00",
        ):  # fmt: skip
            self.assertIsNone(normalise(bad), bad)


class Parse(unittest.TestCase):
    def test_counts_everything(self):
        text = "\ufeff# comment\r\n! comment\r\n\r\na.com\r\nA.com\r\nb.com\r\n1.2.3.4\r\n2001:db8::1\r\nnot a name\r\n"
        result = parse(text.encode(), "test")
        self.assertEqual(result.names, {"a.com", "b.com"})
        self.assertEqual((result.lines, result.duplicates, result.addresses), (6, 1, 2))
        self.assertEqual(result.bad, ["not a name"])

    def test_broken_bytes_count_as_a_bad_line(self):
        self.assertEqual(len(parse(b"a.com\nb\xff.com\n", "test").bad), 1)

    def test_empty_stops(self):
        for data in (b"", b"  \n\n"):
            with self.assertRaisesRegex(StopRelease, "empty"):
                parse(data, "test")

    def test_web_page_or_json_stops(self):
        for data in (b"<!DOCTYPE html><html>", b'{"error": 1}', b'["a.com"]'):
            with self.assertRaisesRegex(StopRelease, "web page or JSON"):
                parse(data, "test")

    def test_cut_short_list_stops(self):
        parse(b"# Number of entries: 2\na.com\nb.com\n", "test")
        with self.assertRaisesRegex(StopRelease, "cut short"):
            parse(b"# Number of entries: 3\na.com\nb.com\n", "test")


class Covered(unittest.TestCase):
    def test_drops_names_under_a_listed_one(self):
        self.assertEqual(drop_covered({"a.com", "x.a.com", "y.x.a.com", "ba.com"}), {"a.com", "ba.com"})

    def test_drops_names_another_list_has(self):
        self.assertEqual(drop_covered({"a.com", "x.b.com", "c.com"}, also={"a.com", "b.com"}), {"c.com"})

    def test_is_listed_follows_whole_parts_only(self):
        self.assertTrue(is_listed("x.a.com", {"a.com"}))
        self.assertFalse(is_listed("xa.com", {"a.com"}))
        self.assertFalse(is_listed("a.com.evil.org", {"a.com"}))
