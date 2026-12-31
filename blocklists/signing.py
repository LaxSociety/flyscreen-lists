"""Making keys and signing the manifest. Uses the OpenSSL command line tool."""

import base64
import os
import subprocess
from pathlib import Path

from . import StopRelease, ed25519

KEY_PREFIX = bytes.fromhex("302a300506032b6570032100")  # says "this is an Ed25519 public key"


def openssl(*arguments):
    tool = os.environ.get("OPENSSL", "openssl")
    try:
        done = subprocess.run([tool, *map(str, arguments)], capture_output=True, check=False)
    except FileNotFoundError:
        raise StopRelease("OpenSSL is not installed. Signing needs OpenSSL 3.") from None
    if done.returncode:
        message = done.stderr.decode(errors="replace").strip()
        raise StopRelease(f"OpenSSL said no (needs OpenSSL 3, not LibreSSL): {message}")
    return done.stdout


def read_public_key(path):
    """Return the 32 raw key bytes from a PEM file."""
    lines = Path(path).read_text("ascii").split("-----")
    try:
        der = base64.b64decode("".join(lines[2].split()), validate=True)
    except (IndexError, ValueError):
        raise StopRelease(f"{path} is not a public key file.") from None
    if "PUBLIC KEY" not in lines[1] or "PRIVATE" in lines[1] or len(der) != 44 or der[:12] != KEY_PREFIX:
        raise StopRelease(f"{path} is not an Ed25519 public key.")
    return der[12:]


def new_key(private_path, public_path):
    private_path, public_path = Path(private_path).expanduser().resolve(), Path(public_path)
    for folder in private_path.parents:
        if (folder / ".git").exists():
            raise StopRelease(f"{private_path} is inside a Git project. Pick a place outside it.")
    for path in (private_path, public_path):
        if path.exists():
            raise StopRelease(f"{path} already exists. Move it first if you really want a new key.")
    os.close(os.open(private_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    private_path.write_bytes(openssl("genpkey", "-algorithm", "ed25519"))
    public_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.write_bytes(openssl("pkey", "-in", private_path, "-pubout"))
    return read_public_key(public_path)


def sign(manifest_path, private_path, public_key):
    """Write manifest.json.sig, then check it against the public key before anyone relies on it."""
    manifest_path = Path(manifest_path)
    signature_path = manifest_path.with_name(manifest_path.name + ".sig")
    signature = openssl("pkeyutl", "-sign", "-rawin", "-inkey", private_path, "-in", manifest_path)
    if not ed25519.verify(public_key, manifest_path.read_bytes(), signature):
        raise StopRelease("The private key does not match the public key in keys/. Nothing was signed.")
    signature_path.write_bytes(signature)
    return signature_path


def check_signature(manifest_path, public_key):
    manifest_path = Path(manifest_path)
    signature_path = manifest_path.with_name(manifest_path.name + ".sig")
    if not signature_path.exists():
        raise StopRelease(f"{signature_path} is missing, so the manifest cannot be trusted.")
    if not ed25519.verify(public_key, manifest_path.read_bytes(), signature_path.read_bytes()):
        raise StopRelease("The signature does not match. Do not use these files.")
