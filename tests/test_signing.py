import subprocess
import unittest
from pathlib import Path

from blocklists import StopRelease, ed25519, signing
from blocklists.check import check_files

from .helpers import REAL, ProjectTest

# From RFC 8032, section 7.1: public key, message, signature.
VECTORS = [
    (
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46b"
        "d25bf5f0595bbe24655141438e7a100b",
    ),
    (
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c"
        "387b2eaeb4302aeeb00d291612bb0c00",
    ),
    (
        "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
        "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc659"
        "4a7c15e9716ed28dc027beceea1ec40a",
    ),
]  # fmt: skip


class Ed25519(unittest.TestCase):
    def test_published_examples(self):
        for key, message, signature in VECTORS:
            key, message, signature = map(bytes.fromhex, (key, message, signature))
            self.assertTrue(ed25519.verify(key, message, signature))
            self.assertFalse(ed25519.verify(key, message + b"x", signature))
            self.assertFalse(ed25519.verify(key, message, signature[:5] + b"\0" + signature[6:]))
            self.assertFalse(ed25519.verify(key[::-1], message, signature))

    def test_refuses_a_second_form_of_the_same_signature(self):
        key, message, signature = map(bytes.fromhex, VECTORS[1])
        s = int.from_bytes(signature[32:], "little") + ed25519.L
        self.assertFalse(ed25519.verify(key, message, signature[:32] + s.to_bytes(32, "little")))

    def test_wrong_lengths(self):
        self.assertFalse(ed25519.verify(b"", b"", b""))
        self.assertFalse(ed25519.verify(bytes(31), b"", bytes(64)))


class Signing(ProjectTest):
    """Uses throwaway keys made fresh for each test and deleted straight after."""

    def setUp(self):
        super().setUp()
        self.build()
        self.manifest = self.out / "manifest.json"
        self.private, self.public = self.root / "throwaway.pem", self.root / "throwaway-public.pem"
        self.key = signing.new_key(self.private, self.public)

    def test_sign_then_check(self):
        signature = signing.sign(self.manifest, self.private, self.key)
        self.assertEqual(signature.stat().st_size, 64)
        signing.check_signature(self.manifest, self.key)
        check_files(self.out)

    def test_openssl_agrees(self):
        signature = signing.sign(self.manifest, self.private, self.key)
        command = ["pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", self.public, "-in", self.manifest]
        self.assertIn(b"Success", signing.openssl(*command, "-sigfile", signature))
        self.manifest.write_bytes(self.manifest.read_bytes() + b" ")
        with self.assertRaises(StopRelease):
            signing.openssl(*command, "-sigfile", signature)

    def test_changed_manifest_fails(self):
        signing.sign(self.manifest, self.private, self.key)
        self.manifest.write_bytes(self.manifest.read_bytes().replace(b'"format": 1', b'"format": 2'))
        with self.assertRaisesRegex(StopRelease, "does not match"):
            signing.check_signature(self.manifest, self.key)

    def test_changed_list_fails(self):
        signing.sign(self.manifest, self.private, self.key)
        path = self.out / "scam.txt"
        path.write_bytes(path.read_bytes().replace(b"scam1.example", b"bank1.example"))
        signing.check_signature(self.manifest, self.key)  # the manifest itself is still fine
        with self.assertRaisesRegex(StopRelease, "scam.txt does not match"):
            check_files(self.out)

    def test_wrong_key_fails(self):
        other = signing.new_key(self.root / "other.pem", self.root / "other-public.pem")
        signing.sign(self.manifest, self.private, self.key)
        with self.assertRaisesRegex(StopRelease, "does not match"):
            signing.check_signature(self.manifest, other)
        (self.out / "manifest.json.sig").unlink()
        with self.assertRaisesRegex(StopRelease, "does not match the public key"):
            signing.sign(self.manifest, self.private, other)
        self.assertFalse((self.out / "manifest.json.sig").exists())

    def test_missing_signature_fails(self):
        with self.assertRaisesRegex(StopRelease, "missing"):
            signing.check_signature(self.manifest, self.key)

    def test_private_key_is_kept_safe(self):
        self.assertEqual(self.private.stat().st_mode & 0o777, 0o600)
        with self.assertRaisesRegex(StopRelease, "already exists"):
            signing.new_key(self.private, self.root / "new.pem")
        (self.root / "project" / ".git").mkdir(parents=True)
        with self.assertRaisesRegex(StopRelease, "inside a Git project"):
            signing.new_key(self.root / "project" / "oops.pem", self.root / "new.pem")
        with self.assertRaisesRegex(StopRelease, "not an Ed25519 public key"):
            signing.read_public_key(self.private)


@unittest.skipUnless((REAL / ".git").exists(), "needs a Git checkout")
class NothingPrivateInTheProject(unittest.TestCase):
    def test_no_private_keys_or_email_addresses(self):
        import re

        listed = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=REAL, capture_output=True, check=True,
        ).stdout  # fmt: skip
        email = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
        for name in filter(None, listed.decode().split("\0")):
            path = Path(REAL, name)
            if path.is_file():
                data = path.read_bytes()
                self.assertNotIn(b"PRIVATE " + b"KEY-----", data, name)
                self.assertIsNone(email.search(data), name)
