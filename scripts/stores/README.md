# The phone apps to the stores, without the owner's Mac

`.github/workflows/stores.yml` brings a finished version of the iPhone and Android app to Apple's and Google's review. It never starts by itself: a cloud thread or the owner starts it (Actions › Phone apps to the stores › Run workflow). The app itself is in the private project `feedesk-ios`; here is only what sends it.

| What | It does | It sends |
|---|---|---|
| `iphone-look` | says what is on sale and what is with Apple | nothing |
| `iphone-draft` | finds the build that Xcode Cloud made of `commit`, makes the version, writes "What's New" and the first paragraph of the review notes, attaches the build | nothing |
| `iphone-submit` | the same, then sends this one version to App Review | the version; it goes on sale by itself once approved |
| `android-look` | says what is on Google Play and what is in review | nothing |
| `android-try` | tests, builds, checks and signs the app at `commit`, uploads it into a draft, lets Google check it, throws the draft away | nothing |
| `android-send` | the same, then sends it to Google's review | the version; it goes live by itself once approved |

Every step can be started again. It stops, and says why, when a version is already with Apple or Google, when a version was refused (its reason goes to the owner first), when the number was used, when the file holds other fee lists than `site/data`, and when a text is too long or names the other store. A stop changes nothing, or leaves a draft that nobody outside sees.

The iPhone app is built by Xcode Cloud, not here: a push to the branch `iphone-release` of the app project starts it (README.md there).

## Keys

Encrypted secrets of the environment `stores`, which only the branch `main` may use. The originals stay with the owner.

| Secret | For |
|---|---|
| `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY` | App Store Connect |
| `ANDROID_UPLOAD_KEY`, `ANDROID_UPLOAD_PASSWORD` | the signature that Google Play expects on an update (`base64` of the .p12 file, and its password) |
| `FEEDESK_IOS_KEY` | reading the private app project, nothing else |

Google Play needs no stored key. GitHub vouches for the job, Google Cloud accepts that only from this repository's environment `stores` on `main`, and lends a robot account for half an hour. In Play Console that account may release Fee Desk and nothing else. `google-side.sh` made that side in Google Cloud: it runs once in [Cloud Shell](https://shell.cloud.google.com/?show=terminal), and a second run repairs what is missing. To take everything back: delete the secrets, delete the read-only key in the app project's settings, remove the robot account in Play Console, revoke the key in App Store Connect.

This repository is public, and so are the logs. Nothing in these steps may print a key, a contact, the review notes or a file of the app. The app is built in a job without the store keys, because a build runs programs of others.

## Tests

`node --test tests/stores/*.mjs` runs every step against stand-ins for Apple and Google, without a network and without a real key.
