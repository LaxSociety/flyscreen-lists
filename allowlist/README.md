# The sites we must never block

| File | What goes in it |
|---|---|
| `global.txt`, `australia.txt`, `india.txt` | Sites that people rely on: banks, government, phone companies, health, delivery, search, mail, app stores |
| `never-block.txt` | What a phone can't do without: emergency, health, government, banks and payments, calls and messages, sign-in and security, app stores |
| `known-mistakes.txt` | Good sites that a source has listed by mistake. Wrong-block reports end up here. |
| `platforms.txt` | Shared platforms and link shorteners, where many unrelated people use one address |

Write one plain name per line, such as `example.com`. Leave out `https://` and `www.`. Anything after `#` is a note.

## What a line does

**A site** is protected along with everything under it. `commbank.com.au` also protects `netbank.commbank.com.au`. Lookalikes such as `commbank-login.com` are not protected and can still be blocked.

On the ads list, only the site's main address is protected. `ads.example.com` can be blocked while `example.com` can't.

**A name in `never-block.txt`** is protected along with everything under it, on every list, also on the ads list. It wins over every other rule here, and over every source. Put a name in only when a block would leave someone without a call, a payment, a sign-in or help. A bank's fraud check counts, even though an ads source may call it a tracker. A plain advert server doesn't.

**A platform** is protected, but pages under it are not. `github.io` can never be blocked. `one-bad-page.github.io` can, when a source names it.

If a platform sits inside a protected site, the platform rule wins for pages under it. That is how `google.com` stays safe while `bad-bucket.storage.googleapis.com` can be blocked.

Thousands more shared endings come from the Public Suffix List.

## The alarm

The first three files also work as an alarm. A good source never lists the main address of a bank. If one source lists more than three of these sites, we treat it as broken and publish nothing.

`known-mistakes.txt` doesn't raise the alarm, because we already know about those. Neither does `never-block.txt`.

There is a second alarm at the end. `docs/official-hosts.txt` and the first three files hold about 2,800 important sites. If the finished scam list or ads list would block the main address of one of them, or its `www`, `login`, `secure`, `mail`, `api` and the like, nothing is published. Look at the source first. If it is a mistake, add the site to `known-mistakes.txt` or `never-block.txt`.
