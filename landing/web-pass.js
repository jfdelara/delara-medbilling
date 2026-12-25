/* A Medibrisa Pass opens the web version of Fee Desk if it is ever closed on purpose (WEB_PREVIEW_ENABLED in web-preview.js;
   nothing closes it by date).
   Public site only: scripts/landing-bundle.py adds this file to /web/. The phone apps never get it, because App Store and
   Google Play builds must not accept Medibrisa Pass codes (rule 5). */
import { applyPass, hasPass } from './medibrisa-pass-verify.js';

const APP = 'feedesk';
const WHY = {
  format: 'That is not a Medibrisa Pass. A pass starts with MBP1.',
  revoked: 'That pass has been cancelled.',
  'other-app': 'That pass is for a different Medibrisa app.',
};
export const whyNot = r => WHY[r.reason] || 'That pass could not be checked. Copy all of it and try again, or update your browser.';

// The app was opened because a pass is saved here. Close it again if that pass is not valid.
if (window.WEB_PREVIEW_OVER && !window.WEB_PREVIEW_ENDED) {
  hasPass(APP).then(ok => { if (!ok) document.documentElement.classList.add('web-preview-ended'); });
}

// "Enter Medibrisa Pass" on the page that says the web version is closed
document.getElementById('gatePass').addEventListener('submit', async e => {
  e.preventDefault();
  const r = await applyPass(document.getElementById('gatePassCode').value, { app: APP });
  if (r.ok) location.reload(); else document.getElementById('gatePassSay').textContent = whyNot(r);
});
