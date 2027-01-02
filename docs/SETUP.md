# For the owner: going live and keeping it running

## The one step before the first release: make the signing key

The key proves that a list really came from you. Make it once, on your own computer. You need OpenSSL 3, and the one that comes with a Mac won't do. `brew install openssl@3` gets it.

```sh
python3 -m blocklists new-key ~/lists-signing-key.pem
gh secret set LISTS_SIGNING_KEY < ~/lists-signing-key.pem
git add keys/lists-public-key.pem && git commit -m "Add the public signing key"
```

Then save `lists-signing-key.pem` in your password manager and delete the file. Never commit it or send it to anyone.

The first command also prints the public key in hex. The phone app needs that.

Until this is done, the daily run still builds and checks the lists, but it stops before publishing and says why.

**If the key ever leaks,** make a new one the same way, after moving the old public key out of `keys/`. Phones trust the key inside the app, so they also need an app update. Consider putting a second, spare public key in the app from the start.

## When it runs

- **Every day at 11:37 pm Brisbane time.** GitHub can start late when it is busy. There are more than six hours to spare before 6 am.
- **Whenever you press the button.** Go to Actions, choose **Build lists**, then **Run workflow**.

Nothing is published on a weekday between 6 am and 8 pm Brisbane time, even if a run is late. A manual run in those hours still builds and checks, then stops. Tick **Publish even though it is a weekday…** if you really mean it.

## GitHub turns the daily run off after 60 quiet days

GitHub [says](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) that in a public repository, scheduled runs are "automatically disabled when no repository activity has occurred in 60 days". It doesn't say what counts as activity. Don't assume our daily releases count.

**To keep it on,** make a real change about once a month. Refreshing the Public Suffix List is useful and takes a minute:

```sh
python3 -m blocklists refresh-suffixes
python3 -m unittest
git commit -am "Refresh the public suffix list"
git push
```

Set a monthly reminder on your phone.

**If it does turn off,** go to Actions, choose **Build lists**, then **Enable workflow**. You can also run `gh workflow enable lists.yml`. Then run it once by hand.

Please don't add a "keep alive" action. They exist only to get around this rule, and there are reports that GitHub removed a popular one for that reason.

If the lists do go stale, the manifest says so: apps should warn once the `stale_after` date passes, 7 days after each build.

## When a run stops

A stopped run is the safety net working. The last good release stays up. Open the run to see the reason.

| It says | What to do |
|---|---|
| could not be downloaded | Usually passes by itself. Wait for the next day. |
| went from … to … entries | Look at the source's own page. If the change is real, run again and tick **I checked a big change in size**. |
| lists … sites that must never be blocked | The source may be broken or tampered with. Wait, and check its issues page. Don't loosen the limit. |
| outside the sensible range | As above. If the list has truly changed for good, update the limits in `config/sources.toml`. |
| There is no signing key yet | Do the step at the top of this page. |

If a source stays broken for a week, remove it from `config/sources.toml`, or set its level to `caution`.

## When you publish an app

Nothing to do here. The next daily run sees the new release of Flyscreen for Chrome or Android and puts its number into the manifest, so that the apps can say "New version". It only counts when it is an ordinary release, marked as the latest, with a tag like `v0.5.0`. The summary of each run shows which numbers it found.

Everyone who can publish a release in those two projects can change that number. So give that right to nobody who shouldn't have it, and give no workflow there write access without need.

## Housekeeping

- Each release is about 40 MB. The newest 30 are kept and older ones are deleted. Only tags that look like `lists-202701011337` are ever touched.
- Use this repository only for lists. Another release marked "latest" would hide them.
- Once a month GitHub may suggest updates to the three actions we use. Each is pinned to an exact version, so nothing changes until you accept.
