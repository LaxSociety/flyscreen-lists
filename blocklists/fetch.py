"""Downloads. What comes back is untrusted: it is only ever read as text."""

import time
import urllib.error
import urllib.request
import zlib

from . import StopRelease

AGENT = "blocklist-builder/1.0"
TIMEOUT = 60
WAITS = (0, 5, 20)  # seconds before each try


class HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        if not new_url.startswith("https://"):
            raise urllib.error.URLError(f"refused to follow a link that is not https: {new_url}")
        return super().redirect_request(request, fp, code, message, headers, new_url)


def unpack(body, encoding, max_bytes):
    """Undo gzip without letting a tiny file grow into a huge one."""
    if encoding == "gzip":
        unpacker = zlib.decompressobj(wbits=31)
        body = unpacker.decompress(body, max_bytes + 1)
        if len(body) <= max_bytes and not unpacker.eof:
            raise OSError("the download was cut short")
    elif encoding not in ("", "identity"):
        raise OSError(f"unexpected encoding {encoding}")
    if len(body) > max_bytes:
        raise OSError(f"bigger than the {max_bytes} byte limit")
    return body


def get(url, max_bytes, opener=None):
    opener = opener or urllib.request.build_opener(HttpsOnly)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    with opener.open(request, timeout=TIMEOUT) as reply:
        body = reply.read(max_bytes + 1)
        expected = reply.headers.get("Content-Length")
        if expected and len(body) < min(int(expected), max_bytes):
            raise OSError("the download was cut short")
        return unpack(body, reply.headers.get("Content-Encoding", "").lower(), max_bytes)


def fetch(source, max_bytes, get=get, sleep=time.sleep, log=print):
    """Try each address in turn, a few times each. Give up loudly."""
    problems = []
    for url in source["urls"]:
        for wait in WAITS:
            sleep(wait)
            try:
                return get(url, max_bytes), url
            except (OSError, zlib.error, ValueError) as problem:
                problems.append(f"{url}: {problem}")
                log(f"  {problems[-1]}")
    raise StopRelease(f"{source['name']} could not be downloaded. " + "; ".join(problems[-2:]))
