# For app makers: reading the files

## Get a release safely

1. Download `manifest.json` and `manifest.json.sig` from `https://github.com/LaxSociety/flyscreen-lists/releases/latest/download/`.
2. Check the signature over the exact bytes of `manifest.json`, before reading anything in it. If it fails, try once more, because a new release may have landed between the two downloads. If it fails again, keep the lists you have.
3. Refuse a manifest whose `version` is lower than the last one you accepted. This stops someone feeding you an old list.
4. For each file you need, compare its `sha256` with your copy. If it is different, download it from `download_from` plus the file name. That address points at this exact release, so files never get mixed.
5. Check the size and SHA-256 before you use a file. Swap it in only when it passes.
6. If the time is past `stale_after`, tell the person the lists are old.

## Get it as one file

`flyscreen-lists.zip` is for apps that can't use the internet. The person downloads it and picks it in the app. It holds `manifest.json`, `manifest.json.sig`, `scam.bin`, `caution.bin`, the `pack-*.json` files, and the two notices. It isn't in the manifest, because the manifest is inside it. So check what is inside exactly like a download, steps 2 to 6. A zip from anywhere can be huge when unpacked: stop at a sensible size.

## The signature

Plain Ed25519 (RFC 8032) over the bytes of `manifest.json`. The `.sig` file is the raw 64-byte signature. Build the public key into the app. Never download it.

**On Android:** the platform documents `Signature.getInstance("Ed25519")` [from Android 13](https://developer.android.com/reference/java/security/Signature) (API 33). There are developer reports that loading the public key with `KeyFactory` fails on some devices. Test it on a real phone, or use a library such as Tink or Bouncy Castle, which also covers older versions. We checked signatures with Java 17, OpenSSL 3.6 and OpenSSL 4.0, but not on an Android device.

## The manifest

| Field | Meaning |
|---|---|
| `format` | Version of this layout. Refuse a number you don't know. |
| `version` | Build time in UTC as a number, such as `202701011337`. Always goes up. |
| `release_tag`, `download_from` | Where this exact release lives |
| `built_at`, `stale_after` | Times in UTC |
| `newest_versions` | The newest version of our own apps. Can be missing. See below. |
| `files` | For each file: `kind`, `category`, `level`, `entries`, `bytes`, `sha256` |
| `removed` | How many names the allowlist took out of each list, and why |
| `sources` | Each source with its licence, count, size and SHA-256 |

`level` is `block` or `caution`. Show something gentle for `caution`, such as "An older report mentions this site. Take care." Don't block it.

Ignore any field you don't know. New ones can come without a new `format`.

### The newest version of our apps

```json
"newest_versions": {
  "flyscreen_chrome": "2027.102.21",
  "flyscreen_android": "0.5.0"
}
```

- `flyscreen_chrome` is [Flyscreen for Chrome](https://github.com/LaxSociety/flyscreen-browser/releases/latest), `flyscreen_android` is [Flyscreen for Android](https://github.com/LaxSociety/flyscreen/releases/latest).
- Each is three whole numbers with dots between them, from 0 to 99999. Compare them one by one as numbers, not as text: `0.10.0` is newer than `0.9.0`.
- One line, or all of it, can be missing. Then say nothing.
- Take only the number from here. Build the address of the download page into the app.

**Where it comes from.** The daily build asks GitHub for the latest release of each app. Drafts and pre-releases don't count. If there is no good answer, or the number looks odd, that line is left out and the lists go out as usual.

**Who can change it.** Only someone who can publish a release in that app's own project, or who can change this project. An app that follows the rules above can't be led anywhere else by it: the worst a wrong number can do is say "New version" and open our own download page.

## Plain lists

One name per line, lower case, sorted, with `#` notes at the top. International names are in their `xn--` form. Each name covers itself and everything under it.

`scam-filter.txt` holds the same names as `||example.com^$all`. The `$all` matters: in uBlock Origin Lite, a rule without it does not stop the page itself from opening.

## Phone files (`.bin`)

A sorted set of short hashes. Each name becomes the first 48 bits of its SHA-256. The top 16 bits choose one of 65,536 buckets, and the file stores the other 32.

All numbers are big-endian, which is the default for Java's `ByteBuffer`.

| Offset | Size | What |
|---:|---:|---|
| 0 | 4 | The letters `DHS1` |
| 4 | 4 | `n`, how many hashes |
| 8 | 262,148 | 65,537 numbers of 4 bytes. Bucket `b` runs from number `b` up to, but not including, number `b + 1`. |
| 262,156 | 4 × `n` | The hashes, sorted within each bucket as unsigned numbers |

To look up one name:

```java
// file is a ByteBuffer of the whole .bin, which can be memory-mapped
static boolean has(ByteBuffer file, String name) throws Exception {
    byte[] digest = MessageDigest.getInstance("SHA-256").digest(name.getBytes("US-ASCII"));
    ByteBuffer hash = ByteBuffer.wrap(digest);
    int bucket = hash.getShort() & 0xffff, wanted = hash.getInt();
    int low = file.getInt(8 + 4 * bucket), high = file.getInt(12 + 4 * bucket);
    while (low < high) {
        int middle = (low + high) >>> 1;
        int order = Integer.compareUnsigned(file.getInt(262156 + 4 * middle), wanted);
        if (order == 0) return true;
        if (order < 0) low = middle + 1; else high = middle;
    }
    return false;
}
```

To check a link, take the host name, make it lower case and `xn--`, and drop any dot at the end. Look it up, then remove the first part and try again, until only one part is left. For `a.b.example.com`, try `a.b.example.com`, `b.example.com`, then `example.com`.

Check `never-block.txt` first. If the name or anything above it is in there, leave it alone. Then check `scam`, then `caution`.

`never-block.txt` is a plain list of what a phone can't do without, such as emergency services, banks, sign-in pages and the addresses that bring calls and messages. None of it is in the three lists. Check it all the same, and build a copy into the app, so that a mistake of ours can't cut someone off.

### Why this and not a Bloom filter

| | Size for 486,581 names | Chance that a good name looks listed |
|---|---:|---:|
| Plain text | 9.3 MB | none |
| **This format** | **2.2 MB** | **about 1 in 580 million** |
| Bloom filter, same accuracy | about 2.6 MB | about 1 in 580 million |
| Bloom filter, one in a million | about 1.8 MB | 1 in 1,000,000 |

It is smaller than a Bloom filter of the same accuracy, needs one hash per name, and can be read straight from storage. A link check tries about three names, so a wrong warning from the format itself is about a 1 in 190 million event. Mistakes in the sources are far more likely.

In a test with Java 17, all 971,758 names in the three files were found, and none of 1,000,000 made-up names matched any of them. A lookup took about 1 microsecond on a Mac.
