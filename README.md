# Flyscreen lists

Fresh lists of scam sites and ad servers, checked and signed every day, for phones and browsers. It also holds small rule packs for India and Australia.

*The lists behind Flyscreen, a free blocker by Lax Society that is still being built.*

## The files

| File | What it is | Entries | Size |
|---|---|---:|---:|
| `scam.txt` | Scam, phishing and malware sites. Safe to block. | 486,581 | 9.3 MB |
| `scam-filter.txt` | The same list for browser ad blockers | 486,581 | 12.7 MB |
| `caution.txt` | Older or unconfirmed reports. Warn, don't block. | 361,705 | 10.2 MB |
| `ads.txt` | Ads and trackers | 123,472 | 2.6 MB |
| `scam.bin`, `caution.bin`, `ads.bin` | The same three lists, packed small for a phone | as above | 2.2, 1.7 and 0.8 MB |
| `pack-in.json`, `pack-au.json` | Rules and advice for India and Australia | | 10 KB |
| `never-block.txt` | What a phone can't do without, such as emergency services, banks and sign-in pages. Never on any list. | 318 | 6 KB |
| `manifest.json`, `manifest.json.sig` | What is in the release, and the signature that proves it is ours | | 6 KB |
| `flyscreen-lists.zip` | What the phone app needs, in one file. For the app without internet: download it, then add it on the Privacy page. | | 4 MB |

Counts are from 1 January 2027 and change daily.

Each entry covers that site and everything under it, so `example.com` also covers `www.example.com`.

**Why is there a caution list?** One of our sources keeps sites for years. Many of its entries are small businesses and schools that were hacked once and have since been cleaned up. Names that only this source knows go on the caution list, so an app can say "be careful" without blocking a real business.

## Use it in your browser

**uBlock Origin Lite** (Chrome, Edge, Firefox)

1. Open its settings and go to **Filter lists**.
2. Choose **Add filter list…**
3. Paste `https://github.com/LaxSociety/flyscreen-lists/releases/latest/download/scam-filter.txt`

It takes up to about 20 seconds to load, then updates itself daily.

**AdGuard**

Add the same address as a custom filter in the AdGuard app for Windows, Mac or Android, or in its Firefox extension. Don't use it in AdGuard's Chrome extension. That one only applies [5,000 extra rules](https://adguard.com/kb/adguard-browser-extension/mv3-version/), so most of the list would be ignored.

**Pi-hole and AdGuard Home** can use `scam.txt` and `ads.txt` as they are.

## Check that a download is really ours

Every release is signed. With Python 3.11 or newer and a copy of this project, put the release files in a folder and run:

```sh
python3 -m blocklists verify path/to/folder
```

Or use OpenSSL 3, then compare the SHA-256 of each file with `manifest.json`:

```sh
openssl pkeyutl -verify -rawin -pubin -inkey keys/lists-public-key.pem \
  -in manifest.json -sigfile manifest.json.sig
```

The OpenSSL that comes with a Mac is a different version and can't do this. App makers: see [docs/FORMAT.md](docs/FORMAT.md).

## A good site is blocked

Sorry about that. Please open an issue and choose **A good site is blocked**. Issues are public, so leave out anything personal.

We add real sites to `allowlist/known-mistakes.txt`, and the fix goes out with the next daily release. It helps everyone if you tell the source too. This command shows which one listed the site:

```sh
python3 -m blocklists build
python3 -m blocklists why example.com
```

## Your privacy

We collect nothing about you. There are no accounts, no tracking and no server of ours. An app downloads the whole list and looks sites up on your own device, so nobody learns what you open. GitHub hosts the files and can see that a download happened, as with any website.

## How it stays safe

Each run downloads the sources, tidies them, takes out sites that must never be blocked, then reads the finished files back and checks them again. If anything looks wrong, nothing is published and the last good release stays up. It stops when:

- a source is missing, empty, cut short or not a list
- a source shrinks by more than 30% or grows by more than 50%, or a finished list grows by more than 20%
- more than 1% of a source's lines are not site names
- a source lists more than three protected sites, which suggests it is broken or tampered with
- a protected site, a shared ending such as `com.au`, or a whole shared platform such as `github.io` is in the finished files
- one of about 2,800 important sites, or its `www`, `login`, `mail` and the like, is on the finished scam or ads list
- a country pack breaks a rule

A single bad page on a shared platform can still be blocked by its full address. The platform itself can't.

No list catches everything. Brand-new scam sites will not be here yet, so stay careful with links you did not expect.

## Help out

You need Python 3.11 or newer, and OpenSSL 3 for the signing tests. There is nothing to install.

```sh
python3 -m blocklists check   # config, allowlists and country packs
python3 -m unittest           # all the tests, a few seconds
python3 -m blocklists build   # a real build into dist/, under a minute
```

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to add a site or a country. [docs/SETUP.md](docs/SETUP.md) is for the owner.

## Licences and thanks

- The published lists are under **GPL-3.0** ([LICENSE](LICENSE)), because HaGeZi's lists are.
- Our own code, allowlists and country packs are under the **MIT License** ([LICENSE-CODE](LICENSE-CODE)).
- `data/public_suffix_rules.txt` is under the Mozilla Public License 2.0.

These lists exist because of [HaGeZi](https://github.com/hagezi/dns-blocklists), [Destroylist](https://github.com/phishdestroy/destroylist) and [Phishing.Database](https://github.com/Phishing-Database/Phishing.Database). Credits are in [NOTICE](NOTICE), and what we read before using each one is in [SOURCES.md](SOURCES.md).

A name on a list is a technical guess based on reports, not a claim that anyone did something wrong. There is no warranty.
