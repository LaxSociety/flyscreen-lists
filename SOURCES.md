# Where the lists come from

We read each project's licence and terms on 1 January 2027, before using it. This is our plain reading, not legal advice. Web addresses, sizes and limits for each source are in [config/sources.toml](config/sources.toml).

## What we use

### HaGeZi: Threat Intelligence Feeds (medium) and Multi PRO (mini)

- **Licence:** GPL-3.0. We read the LICENSE file, the README disclaimer and section 16 of the FAQ.
- **What it asks:** pass the lists on only under GPL-3.0, include a copy of the licence, and say what changed. No permission is needed and business use is allowed. Credit is welcome.
- **Fair use:** fetch once and hand out copies, rather than sending every user's device to them. Once a day is enough. That is how we work.
- **What we do:** the merged lists are GPL-3.0, and each release includes LICENSE.txt and NOTICE.txt.
- **Worth knowing:** HaGeZi builds on many other lists and says it checked only the licence each one states for itself. Its sources page names an MIT-licensed copy of PhishTank data. We don't use PhishTank ourselves, but some of its entries may reach us this way.

### Destroylist: curated (primary) list

- **Licence:** MIT. We read the LICENSE file and the README.
- **What it asks:** keep the copyright and licence notice. It is in NOTICE.
- **What we do:** we use only the curated list. We leave out the larger community list, which mixes in 13 or more other feeds with their own terms.
- **Worth knowing:** it describes itself as a non-commercial volunteer project. The MIT licence has no such limit. It also compares its names with VirusTotal and Google Safe Browsing. It does not say that names are copied from them.

### Phishing.Database: active domains

- **Licence:** MIT. We read the LICENSE file and the README.
- **What it asks:** keep the copyright and licence notice. It is in NOTICE.
- **Fair use:** about 6 requests a minute. Apps should download once and share from their own server. We make one request a day.
- **Worth knowing:** it says it keeps no record of where each entry came from, so it can't promise that none fall under someone else's terms.
- **Why it only feeds the caution list:** "active" means the site still exists, not that it is still a scam. Of its 387,806 names, about 349,000 are not backed up by either of the other two scam sources. In a random sample of 100 of those that were whole sites, about a third looked like ordinary businesses. It also lists `name.com`, `mercadolibre.com.ar` and `amazon.ie`.

### Public Suffix List

- **Licence:** Mozilla Public License 2.0. We read its header.
- **What we do:** we use it only while building, to recognise shared endings such as `com.au` and `github.io`. It is not part of the published lists. Our copy has the comments removed, because they hold people's email addresses.

## What we don't use

abuse.ch URLhaus and ThreatFox, OpenPhish, PhishTank and Google Safe Browsing. Our earlier research found that their terms don't fit a free list that anyone can copy and reuse. We did not read those terms again for this build.

## Before adding a source

1. Read its licence and terms yourself, and write down here what you read and when.
2. Check that it can be passed on under GPL-3.0.
3. Look at 50 random entries. Decide whether it is good enough to block, or only to warn.
4. Add it to `config/sources.toml` with sensible size limits.
5. Credit it in NOTICE.
