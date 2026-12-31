# Helping out

Thank you. Small, clear changes are the easiest to check.

## A good site is on a list

Add one line to `allowlist/known-mistakes.txt`, under the source that listed it. Say in the pull request how you know the site is good. An official page or a business register entry is ideal.

Banks, government, phone companies, health services and other sites that many people rely on belong in `australia.txt`, `india.txt` or `global.txt`. [allowlist/README.md](allowlist/README.md) explains the difference.

## A scam site is missing

Please report it to one of our sources. They check reports, and we pick the site up from them. We don't keep our own list of scam sites.

- [Phishing.Database](https://github.com/Phishing-Database/phishing)
- [HaGeZi](https://github.com/hagezi/dns-blocklists/issues)

## A new country, or a better rule

See [docs/PACKS.md](docs/PACKS.md).

## Before you open a pull request

```sh
python3 -m blocklists check
python3 -m unittest
```

Please:

- use only Python's standard library
- keep real phone numbers, message texts, names and email addresses out of every file
- never open a listed site to test it
- write docs in plain Australian English

By contributing, you agree that your change is under the MIT License.
