import gzip
import io
import unittest
import urllib.error

from blocklists import StopRelease
from blocklists.fetch import HttpsOnly, fetch, get, unpack

SOURCE = {"name": "Test list", "urls": ["https://one.example/a", "https://two.example/a"]}


class Reply(io.BytesIO):
    def __init__(self, body, **headers):
        super().__init__(body)
        self.headers = {key.replace("_", "-"): value for key, value in headers.items()}


class Opener:
    def __init__(self, reply):
        self.reply = reply

    def open(self, request, timeout):
        self.request = request
        return self.reply


class Fetch(unittest.TestCase):
    def fetch(self, answers):
        answers, self.asked, self.waited = iter(answers), [], []

        def fake(url, limit):
            self.asked.append(url)
            answer = next(answers)
            if isinstance(answer, Exception):
                raise answer
            return answer

        return fetch(SOURCE, 1000, get=fake, sleep=self.waited.append, log=lambda _: None)

    def test_first_try(self):
        self.assertEqual(self.fetch([b"a.com"]), (b"a.com", SOURCE["urls"][0]))

    def test_tries_again_then_uses_the_mirror(self):
        problems = [OSError("down")] * 3
        self.assertEqual(self.fetch([*problems, b"a.com"]), (b"a.com", SOURCE["urls"][1]))
        self.assertEqual(self.waited, [0, 5, 20, 0])

    def test_gives_up_loudly(self):
        with self.assertRaisesRegex(StopRelease, "Test list could not be downloaded.*down"):
            self.fetch([urllib.error.URLError("down")] * 6)


class Get(unittest.TestCase):
    def test_gzip(self):
        body = gzip.compress(b"a.com\n" * 100)
        opener = Opener(Reply(body, Content_Length=str(len(body)), Content_Encoding="gzip"))
        self.assertEqual(get("https://one.example", 1000, opener), b"a.com\n" * 100)
        self.assertEqual(opener.request.get_header("User-agent"), "blocklist-builder/1.0")

    def test_cut_short(self):
        with self.assertRaisesRegex(OSError, "cut short"):
            get("https://one.example", 1000, Opener(Reply(b"a.com", Content_Length="50")))
        with self.assertRaisesRegex(OSError, "cut short"):
            unpack(gzip.compress(b"a.com" * 50)[:-9], "gzip", 1000)

    def test_too_big_even_when_packed_small(self):
        with self.assertRaisesRegex(OSError, "bigger than"):
            unpack(gzip.compress(bytes(10_000_000)), "gzip", 1000)
        with self.assertRaisesRegex(OSError, "bigger than"):
            get("https://one.example", 10, Opener(Reply(b"a" * 50)))

    def test_never_leaves_https(self):
        with self.assertRaisesRegex(urllib.error.URLError, "not https"):
            HttpsOnly().redirect_request(None, None, 302, "", {}, "http://one.example/")
