# Medibrisa Fee Desk

Alberta SOMB billing lookup — static web app (installable PWA).

Live: https://feedesk.medibrisa.com/ (Get the app) · https://feedesk.medibrisa.com/web/ (free web preview through 23 May 2027)

`landing/` is the public home page. `site/` is the Fee Desk app (native builds vendor it; `scripts/landing-bundle.py` also publishes it at `/web/`). Push to `main` publishes the public build to the `gh-pages` branch (`.github/workflows/pages.yml`; also served by GitHub Pages). feedesk.medibrisa.com (Cloudflare Pages project `medibrisa-feedesk`) is published from the Mac with `~/Developer/medibrisa-site/subsites/Deploy-Subsites.command`, which uploads that gh-pages build (run it with `--check` first to compare with the live site).

## Weekly data update

`.github/workflows/friday-data-update.yml` runs every Friday at 06:00 Edmonton time. It checks the official sources (Alberta SOMB lists, AHCIP bulletins, ICD-9 and the live province/territory schedules). When one changed, it rebuilds `site/data`, commits to a `data/auto-*` branch and opens a pull request; this repo does not let GitHub Actions open pull requests, so it opens an issue with a one-click pull-request link instead. Cloudflare secrets are deliberately not stored in GitHub (Medibrisa rule 9), so the workflow does not publish: after merging, publish from the Mac and release the apps (the steps are listed in the pull request). A failed run means a source could not be fetched or the rebuilt data failed its checks; nothing was changed. The first run after 19 Dec 2026 also creates `data-sources.lock.json`, the baseline later runs compare against. Each scheduled run also re-enables the workflow, because GitHub switches off scheduled workflows in public repos after 60 days without repository activity.

To hide `/web/` early (ended notice, app UI blocked in the browser), set `WEB_PREVIEW_ENABLED = false` in `landing/web-preview.js`. That is a client-side flag, not access control: the app files remain in the bundle until you omit `/web/` entirely.

To omit `/web/` from the public site, set `INCLUDE_WEB_PREVIEW = False` in `scripts/landing-bundle.py` (this also removes the landing-page link). Then drop the `/web/` smoke checks in `.github/workflows/friday-data-update.yml` before the next main deploy.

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
- the iOS/Android wrapper `server.url` / `www` copies, and Medibrisa MedBilling Logs (its Fee Desk link and pick-mode return URL)

## Legal go-live date

The date shown as "Effective date" and "Last updated" in `site/privacy.html` and `site/terms.html` comes from `GO-LIVE-DATE` (repo root). Edit that file, run `python3 scripts/set-go-live-date.py`, commit. It is currently a stand-in (November 2, 2026) and must be reset to the real go-live date in the final package commit.

> Medibrisa standing rules: see [MEDIBRISA-RULES.md](MEDIBRISA-RULES.md).
