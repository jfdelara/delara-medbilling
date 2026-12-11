# Medibrisa standing rules (for every person and every Claude session working on this app)

Set by Jose (owner, Medibrisa Software Ltd.) on 24 Nov 2026. These apply automatically — nobody needs to be reminded.

1. **Google Drive is the library.** Everything about this app lives in Google Drive › My Drive › Medibrisa Software Ltd. › <Medibrisa app name> (account dr.delara@gmail.com):
   - `Source code/` — a zip snapshot (no node_modules/Pods/build) after every meaningful change: `<App>-source-<branch>-<commit>.zip`
   - `Builds/` — every build you make (App Store/Play upload, .dmg, .exe, .apk, .aab): `<App>-<version>-<platform>.<ext>`
   - `<App> — Overview & Architecture` doc — update it when store status, version, price, name, bundle ID or architecture changes.
   Read "00 READ ME — Medibrisa App Library & Rules" in that folder first.
2. **medibrisa.com is kept in step.** Every new app, new version, name change or price change is added to www.medibrisa.com (home page, /apps/ and the app's page) the same day it is built or submitted. Website source: Mac ~/Developer/medibrisa-site/public; publish with Deploy-Website.command.
3. **Names start with "Medibrisa"** everywhere (stores, websites, desktop, phone icon label), and every app says it is from Medibrisa Software Ltd., contact admin@medibrisa.com.
4. Report what you did to the Chief of Staff project register (claude.ai Project "Chief of Staff (manager of all projects)").

5. **Medibrisa Pass (ad-free codes, Jose 6 Dec 2026).** Every Medibrisa app version that shows ads *outside* the App Store and Google Play (Mac, Windows, web, direct-download .apk) must accept Medibrisa Pass codes: include `medibrisa-pass-verify.js` with Jose's public key, hide ads when `hasPass('<app id>')` is true, and add a Settings field "Enter Medibrisa Pass". Never put the private key anywhere. Never add code unlocks to App Store / Google Play builds (Apple 3.1.1, Google payments policy): there, use Apple offer codes / Google promo codes. Jose's public key (made 11 Dec 2026): `a_WwgC9J2Vu4mAV1zoI1efAAazQJiB5uNdeE1Me5cPU`. Toolkit: Drive › Medibrisa Software Ltd. › Medibrisa Company & Websites › Medibrisa-Pass-Toolkit.zip.

6. **Ads never cover content (Jose 10 Dec 2026).** If an app shows a banner ad (usually at the bottom of the screen), no text, button, field or other content may ever sit under it. Reserve the ad's height plus the phone's safe area (home indicator / navigation bar) as padding at the bottom of every scrolling screen and above every fixed bottom bar (tab bar, Save/Sign bar, keyboard toolbar), so the last line can always be scrolled fully into view above the ad. Check it on the smallest supported phone and on a tablet, in portrait and landscape, with the keyboard open, and on every screen that shows the ad, before any build is uploaded. When the ad is hidden (ad-free subscription or Medibrisa Pass), remove the reserved space too.

7. **Clinical Resources menu in every medical app (Jose 11 Dec 2026).** Every Medibrisa medical app (Fee Desk, MedBilling Logs, EMR + AI Scribe, OB-GYN, Nursing Compass, the nursing tools apps, LinguaMed and any future medical app) has a "Clinical Resources" screen built from the shared list `clinical-resources.json` (kept next to this file and in Drive › Medibrisa Company & Websites): same sections and order, each item a plain text link that opens in the device's browser, with a small label "Free", "Your subscription" or "AHS staff sign-in". Never embed these sites, copy their content, use their logos, or put patient information in a link. Items marked `verify: true` must have their exact address confirmed before shipping. Keep the list in step: when it changes, update every app at its next build.

A nightly scheduled task (23:00 Edmonton) checks for anything missed and fills it in.
