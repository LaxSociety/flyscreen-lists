# Country packs

A pack is one JSON file with rules and plain advice for one country. The layout is in [packs/schema.json](../packs/schema.json), with a description for each field. `python3 -m blocklists check` reads that same file to check every pack.

## What a rule can do

| Action | What happens |
|---|---|
| `leave_alone` | No pack, list or country block touches it, unless the person chooses to |
| `warn` | It is shown with a message |
| `silence` | No sound |
| `hide` | No notification. The text or call is still on the phone. |

There is no delete, and the checker refuses one. Any rule can be wrong, and a hidden bank code can be found again. A deleted one can't.

When two rules match, `leave_alone` wins, then the gentler action.

## Sender rules

They compare the sender's name with plain text: `equals`, `starts_with` or `ends_with`, ignoring capitals. There is no pattern language, so a rule means the same thing in every app and can't be written to run slowly.

Each rule needs made-up examples that should and should not match. The checker tries them.

## Number rules

`starts_with` is the first digits as dialled inside the country, without spaces or the country code. `digits` is how long the whole number can be.

## India: why 140 and 1600 are left alone

- **1600 and 1601** are for real services: banks, insurers, government, utilities, couriers. Silencing them could hide a fraud alert from someone's bank.
- **140** is for registered promotional calls. People can choose to receive some of them through Do Not Disturb.
- India's telecom regulator, TRAI, [said in July 2026](https://trai.gov.in/sites/default/files/2026-07/PR_No91of2026.pdf) that 1600 calls may not be tagged, blocked or filtered, and that 140 calls may only be stopped through Do Not Disturb.
- The [September 2026 rules](https://www.trai.gov.in/sites/default/files/2026-09/Regulation_18092026.pdf) apply this to call apps that let people report spam. They also say people stay free to block any call on their own phone.

So the pack never touches these numbers by default, and the checker refuses a pack that tries. An app may still let someone block them for themselves. We don't know whether the rule reaches a small free app. This is the careful reading, not legal advice.

## Australia: what Unverified means

Since 1 July 2026, a business name that isn't on the national register is replaced with the word "Unverified". [ACMA says](https://www.acma.gov.au/getting-text-messages-businesses-and-organisations) it "may be a scam, or it may be from a real business or organisation that hasn't registered their sender ID yet".

So the rule warns and never hides.

## Adding a country

1. Copy `packs/au.json` to the two-letter code in lower case, such as `packs/nz.json`.
2. Use official sources where you can, and open each one yourself. `read_on` is the date you did.
3. Start with few rules. Prefer `warn`. Use `hide` only for a group that is officially marked as advertising.
4. Protect the numbers and names that carry bank, health, delivery and government messages.
5. Run `python3 -m blocklists check`.

Use made-up sender names in examples. Never paste real messages or phone numbers.
