import zipfile

from blocklists import StopRelease, phone, signing
from blocklists.check import check_files

from .helpers import ProjectTest


class PhoneZip(ProjectTest):
    def setUp(self):
        super().setUp()
        self.manifest = self.build()
        (self.out / "manifest.json.sig").write_bytes(b"s" * 64)
        self.zip = self.out / phone.NAME

    def test_holds_what_the_app_reads_and_the_notices(self):
        self.assertEqual(phone.make(self.out), self.zip)
        with zipfile.ZipFile(self.zip) as file:
            self.assertEqual(file.namelist(), [
                "manifest.json", "manifest.json.sig", "LICENSE.txt", "NOTICE.txt",
                "caution.bin", "pack-au.json", "pack-in.json", "scam.bin",
            ])  # fmt: skip
            for name in file.namelist():
                self.assertEqual(file.read(name), (self.out / name).read_bytes(), name)
        phone.check(self.out, check_files(self.out))

    def test_same_release_gives_the_same_zip(self):
        first = phone.make(self.out).read_bytes()
        self.assertEqual(phone.make(self.out).read_bytes(), first)

    def test_needs_the_signature(self):
        (self.out / "manifest.json.sig").unlink()
        with self.assertRaisesRegex(StopRelease, "Sign the manifest first"):
            phone.make(self.out)
        self.assertFalse(self.zip.exists())

    def test_notices_another_release_an_extra_file_and_damage(self):
        phone.make(self.out)
        (self.out / "manifest.json.sig").write_bytes(b"t" * 64)
        with self.assertRaisesRegex(StopRelease, "does not match this release"):
            phone.check(self.out, self.manifest)
        phone.make(self.out)
        with zipfile.ZipFile(self.zip, "a") as file:
            file.writestr("extra.txt", "x")
        with self.assertRaisesRegex(StopRelease, "does not match this release"):
            phone.check(self.out, self.manifest)
        self.zip.write_bytes(b"not a zip")
        with self.assertRaisesRegex(StopRelease, "cannot be read"):
            phone.check(self.out, self.manifest)


class WithTheCommands(ProjectTest):
    def test_sign_zip_verify(self):
        import contextlib
        import io

        from blocklists.__main__ import main

        self.build()
        private, public = self.root / "throwaway.pem", self.root / "throwaway-public.pem"
        signing.new_key(private, public)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            main(["sign", str(private), "--folder", str(self.out), "--key", str(public)])
            main(["zip", str(self.out)])
            main(["verify", str(self.out), "--key", str(public)])
        self.assertIn(phone.NAME, said.getvalue())
        (self.out / phone.NAME).write_bytes(b"damaged")
        with self.assertRaises(StopRelease):
            main(["verify", str(self.out), "--key", str(public)])
