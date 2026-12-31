import hashlib
import struct
import unittest

from blocklists.compact import HEADER, CompactSet, build, false_match_rate


class Compact(unittest.TestCase):
    names = [f"site{number}.example" for number in range(5000)]

    def test_finds_every_name_and_nothing_else(self):
        packed = CompactSet(build(self.names))
        self.assertEqual(packed.count, 5000)
        self.assertTrue(all(name in packed for name in self.names))
        self.assertFalse(any(f"other{number}.example" in packed for number in range(20000)))

    def test_layout_is_what_the_docs_say(self):
        data = build(["example.com"])
        digest = hashlib.sha256(b"example.com").digest()
        bucket = int.from_bytes(digest[:2], "big")
        self.assertEqual(data[:8], b"DHS1" + struct.pack(">I", 1))
        self.assertEqual(struct.unpack_from(">2I", data, 8 + 4 * bucket), (0, 1))
        self.assertEqual(data[HEADER:], digest[2:6])
        self.assertEqual(HEADER, 262156)

    def test_order_and_repeats_do_not_matter(self):
        self.assertEqual(build(self.names), build(self.names[::-1] + self.names[:9]))

    def test_empty(self):
        self.assertNotIn("example.com", CompactSet(build([])))

    def test_damaged_file_is_refused(self):
        data = build(self.names)
        for bad in (b"", b"nope" + data[4:], data[:-1], data + b"\0", data[:100]):
            with self.assertRaises(ValueError):
                CompactSet(bad)

    def test_false_match_rate(self):
        self.assertLess(false_match_rate(500_000), 1 / 500_000_000)
