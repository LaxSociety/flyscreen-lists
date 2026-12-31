"""The small phone file: a sorted set of short hashes. See docs/FORMAT.md."""

import hashlib
import struct
from collections import Counter
from itertools import accumulate

MAGIC = b"DHS1"
BUCKETS = 65536
HEADER = 8 + 4 * (BUCKETS + 1)


def _hash(name):
    """First 48 bits of SHA-256. The top 16 pick the bucket, the other 32 are stored."""
    return int.from_bytes(hashlib.sha256(name.encode("ascii")).digest()[:6], "big")


def build(names):
    hashes = sorted({_hash(name) for name in names})
    sizes = Counter(value >> 32 for value in hashes)
    starts = accumulate((sizes[bucket] for bucket in range(BUCKETS)), initial=0)
    return (
        MAGIC
        + struct.pack(">I", len(hashes))
        + struct.pack(f">{BUCKETS + 1}I", *starts)
        + struct.pack(f">{len(hashes)}I", *(value & 0xFFFFFFFF for value in hashes))
    )


class CompactSet:
    def __init__(self, data):
        if data[:4] != MAGIC or len(data) < HEADER:
            raise ValueError("not a compact list")
        self.count = struct.unpack_from(">I", data, 4)[0]
        if len(data) != HEADER + 4 * self.count:
            raise ValueError("compact list has the wrong length")
        self.data = data

    def __contains__(self, name):
        bucket, rest = divmod(_hash(name), 2**32)
        low, high = struct.unpack_from(">2I", self.data, 8 + 4 * bucket)
        while low < high:
            middle = (low + high) // 2
            value = struct.unpack_from(">I", self.data, HEADER + 4 * middle)[0]
            if value == rest:
                return True
            if value < rest:
                low = middle + 1
            else:
                high = middle
        return False


def false_match_rate(count):
    """Chance that one name that is not on the list looks as if it is."""
    return count / 2**48
