# Medibrisa Fee Desk

Alberta SOMB billing lookup — static web app (installable PWA).

Live: https://feedesk.medibrisa.com/ (Get the app) · https://feedesk.medibrisa.com/web/ (free web version, no end date)

`landing/` is the public home page. `site/` is the Fee Desk app (native builds vendor it; `scripts/landing-bundle.py` also publishes it at `/web/`). Push to `main` publishes the public build to the `gh-pages` branch (`.github/workflows/pages.yml`; also served by GitHub Pages). feedesk.medibrisa.com (Cloudflare Pages project `medibrisa-feedesk`) is what the branch `live` holds: Cloudflare publishes each push to it within a minute, without a stored key. Nothing pushes to `live` by itself; a release copies the finished gh-pages build there. From the Mac, `~/Developer/medibrisa-site/subsites/Deploy-Subsites.command` with `--branch live` does the same by hand.

The phone apps go to the App Store and Google Play with `.github/workflows/stores.yml`: [scripts/stores/README.md](scripts/stores/README.md).

## The check of the official sources

`scripts/data-pipeline.py` reads every official source (fee schedules, bulletins, explanation codes and Alberta's diagnostic codes), rebuilds what changed, compares it with a second, independent reading and writes a notice of what was added, removed or changed. Each region stands on its own: a source that cannot be read, or a change that a check questions, never stops the others, and the app keeps what it has. [docs/monthly-check.md](docs/monthly-check.md) says how it works, what to do when something is held back, and what is special about each region.

`.github/workflows/friday-data-update.yml` runs it every Friday, on the 15th of every month, and on the day a new edition takes effect that was published early. GitHub starts scheduled work hours late (on 25 December 2026 the 6 AM check started at noon, outside the only hour it accepted, so it never ran), so the workflow looks twice a day whether a check is due and repeats it until every source was read. A change goes to the branch `data/auto` with a pull request; this repo does not let GitHub Actions open pull requests, so it opens an issue with a one-click pull-request link instead. It publishes nothing and uses no stored key: an update goes live only after somebody has read its pull request, merged it and published it as above. Each scheduled start also re-enables the workflow, because GitHub switches off scheduled workflows in public repos after 60 days without repository activity.

The web version has no end date (JF, 25 Dec 2026: keep it online, free with an ad or ad-free for a premium fee). Until then it was set to close itself after 23 May 2027. May 2027 is now only when the ad-free plan (CA$49.99 a year) goes on sale; nothing ends then. To close it on purpose (a page that says it is closed, app UI blocked in the browser), set `WEB_PREVIEW_ENABLED = false` in `landing/web-preview.js`. That is a client-side flag, not access control: the app files remain in the bundle until you omit `/web/` entirely.

While it is closed that way, a Medibrisa Pass still opens `/web/`. The page that says it is closed has a field for the pass, and the browser remembers it (`landing/web-pass.js`). `site/` stays free of this, because App Store and Google Play builds must not accept Medibrisa Pass codes.

To omit the web app at `/web/` from the public site, set `INCLUDE_WEB_PREVIEW = False` in `scripts/landing-bundle.py` (this also removes the landing-page link). `/web/data/` stays, because the phone apps fetch their new fee lists there.

Every page of feedesk.medibrisa.com has a "Medibrisa home" link to https://medibrisa.com/ at the end of its header, and the page shown if the web version is ever closed has one in its top bar (owner's rule, 24 Dec 2026; medibrisa.com's daily check reports any web app without it). `scripts/landing-bundle.py` adds it (`HOME_LINK`, styled by `PLAIN_HOME_CSS` and `landing/web-preview.css`), so `site/` and the iPhone and Android apps built from it do not show it. It has its own place in the header row, so it never covers the fees, a warning or the ad, and the header keeps its height; on a narrow phone the app's name gives way. Tests: `tests/pipeline/test_medibrisa_home.py` and `tests/browser/medibrisa-home.test.mjs`.

## Bulletins, explanation codes and "What changed" for every region

Alberta's bulletins and explanatory codes come from `scripts/update-data.py`. For the other regions `scripts/provinces/bulletins.py` reads the official lists and documents:

| Region | Bulletins (`site/data/bull/`) | Explanation codes (`site/data/expl/`) |
|---|---|---|
| Manitoba | Billing Bulletins and Physician's Manual update notices | Explanation of Benefit codes |
| Saskatchewan | Physicians' Newsletters, Billing Bulletins, Operations Bulletins | chapter of the Payment Schedule |
| Newfoundland and Labrador | MCP newsletters | none published (MCP prints them on each remittance statement) |
| Northwest Territories, Yukon | none found; the tab says so and links to the official page | none found |

`site/data/changes.json` holds what each official edition added, removed or changed against the edition before it (`scripts/edition_changes.py`). The app shows it at the top of the Bulletins tab, marks new codes with "New", and says so when somebody searches for a removed code. Corrections of our own lists do not go in that file.

`scripts/provinces/second_look.py` is the second, independent reading of the fee documents: no removed code, new code or changed amount is published unless it agrees. `data-printed.json` keeps which codes each official schedule prints, so a code our reader had missed is not announced as new.

`scripts/alberta_second_look.py` does the same for all of Alberta: it reads the official PDFs with another program (`pip install pymupdf`) and compares every code, amount, modifier, note, rule and explanation with `site/data`. It ends with an error when anything differs, or when the documents print something the app does not have.

`scripts/alberta_icd9_look.py` reads Alberta's diagnosis codes a second time in the same way: number of codes, names, notes and the heading of each code. It prints one line for each difference and nothing when all agree.

An edition of Alberta's schedule also has three "Schedules of Anaesthetic Rates": what the anaesthetist is paid when a dentist, a podiatrist or a podiatric surgeon operates (430 codes). `scripts/alberta_anaesthetic.py` reads their price and procedure lists for `scripts/update-data.py`; in `codes.json` these codes have the field `list` and no `base`, and their wording begins with "Anaesthetic for dentistry:". `scripts/alberta_anaesthetic_look.py` reads the six files a second time by the position of the words on the page and prints one line for each difference. If a list is missing from an edition, its codes stay as they were and the update says so. In the search they never move a physician's own code: they come last, or among the others when the words ask for an anaesthetic, a dentist or a podiatrist, or the specialty is anaesthesia.

Alberta's laboratory (E, F), imaging (X) and radiotherapy (Y) codes are a letter and a number. In the app they are found by number ("X43A") and by the words people type ("knee x-ray", "cbc"); notes that Alberta prints under a heading are kept once in `meta.json` (`headingNotes`) and shown on every code below that heading.

The diagnoses suggested on a code's page are our own; no authority publishes such a list. `suggestIcd` in `site/js/app.js` looks at the name of the code and the headings above it: first the usual reason of the procedure (tables `REASON` and `REASON_ABOVE`), then diagnoses of the same part of the body. Tests, premiums and assistants' fees get none, and the page says so. The older table `SITE_RULES` was made for Alberta's names and serves Alberta only. When you add a line to a table, look at what it changes in all regions, Alberta too: Alberta's list has only the shorter code, which can mean something else. Search patterns must not look behind (`(?<!`, `(?<=`): Safari before iOS 16.4 cannot read a file that has one. `tests/browser/diagnoses-that-fit.test.mjs` checks this.

A search looks through the whole list, whatever the specialty. In Alberta the sections and diagnoses of the chosen specialty rank higher (`SKILL_SECTIONS`, `ICD_SCOPE` and `FIRST` in `site/js/app.js`; `findCodes` and `findIcd` take the best results of all and the best of the specialty's own); the tables are our own, not Alberta Health's. Until v121 a specialty saw its own sections only, and a new user in Alberta counted as an obstetrician. A new user is now asked once for the specialty (`askPanel`, in the regions that pay by specialty) and a fee that depends on it says whose it is (`whoseFee`). Until a specialty is chosen the app shows the obstetric fees (in Saskatchewan the specialist's) and favours no specialty in Alberta's searches and suggestions.

## New fee lists for the phone apps

The iPhone and Android apps carry a copy of `site/data`. Versions from January 2027 on also fetch newer lists from https://feedesk.medibrisa.com/web/data/ (owner's decision, 25 December 2026): only lists, never code. `site/data/lists.json` names every list with its SHA-256 and its size. An app downloads the lists that differ from its own, checks them, and takes over the whole edition or nothing of it.

Nobody has to remember that file. The check of the official sources writes it, `.github/workflows/pages.yml` puts it right on `main` after any other change in `site/data`, and `scripts/landing-bundle.py` publishes no website without one that fits. To do it by hand: `python3 scripts/phone_lists.py`. The app project gets a copy of the whole `site/data` folder, that file included; never write it there, because phones take over only lists with a later date than their own. What must not change because released apps depend on it is written at the top of that script.

## The ad on `/web/`

One small Google ad can show under the fee information on `/web/`. It is off: `WEB_ADS_SLOT` in `scripts/landing-bundle.py` is empty and nothing about ads is published. The code is in `landing/web-ads.*`; `site/` must stay free of it, because the phone apps are built from `site/` (they use AdMob, and must not accept Medibrisa Pass codes).

To turn it on:

1. Wait until AdSense (admin@medibrisa.com) shows medibrisa.com as **Ready** under Sites.
2. In `scripts/landing-bundle.py` set `WEB_ADS_SLOT` to `'2046026364'` and `WEB_ADS_DATE` to the day it goes live. The build then also changes the wording that ads would make untrue (`landing/web-ads-wording.json`) and the "Last updated" dates.
3. Run `python3 -m unittest discover -s tests/pipeline` and `node --test tests/browser/*.test.mjs` (needs Google Chrome).
4. Publish to feedesk.medibrisa.com with `~/Developer/medibrisa-site/subsites/Deploy-Subsites.command` (run it with `--check` first). The same day, the privacy page of medibrisa.com needs a line about the ad, because it says the site uses no advertising tools. App work cannot change that page itself (rule 2 in `MEDIBRISA-RULES.md`: never deploy `medibrisa-site`, and an app record has no field for it), so ask the owner for that line, ideally before publishing.

In AdSense keep Auto ads, Auto optimize and the "similar sized display ads" option off, so only this one ad can show.

Who sees no ad: Medibrisa Pass holders, the Saskatchewan, Yukon and Northwest Territories schedules (non-commercial use only, see `meta.licence` in `site/data/prov`), visitors outside the Americas (Europe needs a consent pop-up first), and the installed app window. Google does not allow AdSense in desktop apps, so Mac and Windows users get the ad in their browser. To turn it off again, empty `WEB_ADS_SLOT` and publish.

## Switching the web address

The app-code constant is `window.APP_URL` in `site/js/move-config.js` (used by the About links in `site/js/app.js`).
These other places hard-code the address and must change in the same commit when the site moves
(now `https://feedesk.medibrisa.com/`):

- `site/index.html`: og:image, og:url, twitter:image (meta, lines ~18-21); Settings "About & legal" links (~143); footer legal links (~154)
- `site/privacy.html` line ~45 and `site/terms.html` line ~45 (web-version link and its visible text)
- `site/support.html` line ~89 (visible text)
- `site/js/move-config.js`: `MOVING_TO_URL` (set on the last build at the old address to turn on the "moving" banner)
- `site/js/app.js`: pick-mode `okReturn()` only accepts Medibrisa MedBilling Logs on the **same origin** at `/medbilling-logs/`;
  with separate hosts (feedesk / logs) it must accept `https://logs.medibrisa.com/` instead
- `site/js/shared/move.js`: `APPS` map and the export "from" origin; export/import between the two apps assumes each app's own origin
- `.github/workflows/pages.yml` (GitHub Pages deploy) if hosting moves to Cloudflare Pages
- `site/sw.js`: bump the cache name `V` on any of the above
- the phone apps take the address for new fee lists from `APP_URL` too (`native/fresh-lists.js` in the app project). Released versions keep asking the old address, so `/web/data/` must stay reachable there
- the iOS/Android wrapper `server.url` / `www` copies, and Medibrisa MedBilling Logs (its Fee Desk link and pick-mode return URL)

## Legal go-live date

The date shown as "Effective date" and "Last updated" in `site/privacy.html` and `site/terms.html` comes from `GO-LIVE-DATE` (repo root). Edit that file, run `python3 scripts/set-go-live-date.py`, commit. It is currently a stand-in (November 2, 2026) and must be reset to the real go-live date in the final package commit.

> Medibrisa standing rules: see [MEDIBRISA-RULES.md](MEDIBRISA-RULES.md).
