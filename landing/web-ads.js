/* One small Google ad on the web version of Fee Desk (feedesk.medibrisa.com/web/).
   Public site only: scripts/landing-bundle.py adds this file when WEB_ADS_SLOT is set. The phone apps never get it. They use
   AdMob, and App Store and Google Play builds must not accept Medibrisa Pass codes (rule 5).

   The ad is part of the page, under the fee information. It is not pinned to the bottom of the screen like the phone apps'
   banner, because Google lets a site pin its own ad on desktop only, 300px wide at most (support.google.com/adsense/answer/10734935). */
import { applyPass, hasPass, removePass } from './medibrisa-pass-verify.js';

const APP = 'feedesk';
const $ = id => document.getElementById(id);
const box = $('webad'), spot = $('webadSpot');

// ---- who gets an ad ----
// Google allows its ads in an ordinary browser tab, not in an installed app window (adsense/answer/1346295).
const inTab = () => matchMedia('(display-mode: browser)').matches && !navigator.standalone;
// In Europe even a non-personalised ad needs a cookie consent pop-up first, so the ad is for the Americas only.
// The French territories there follow the European rules.
const inAmericas = () => {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  return zone.startsWith('America/') && !/(Cayenne|Guadeloupe|Marigot|Martinique)$/.test(zone);
};
const mayShow = async () => location.hostname === 'feedesk.medibrisa.com' && !window.WEB_PREVIEW_ENDED && inTab() && inAmericas()
  && innerWidth >= 320 && !await hasPass(APP);
// These governments let their fee schedules be copied for non-commercial use only (see the licence lines in data/prov/*.json).
// Take one off this list once it has given written permission. Changing province reloads the page, so one check is enough.
const NON_COMMERCIAL = ['SK', 'YT', 'NT'];

// No ad for this visitor: put back the app's own strict policy, so nothing from another site can run in the page.
function lockPage() {
  const m = document.createElement('meta');
  m.httpEquiv = 'Content-Security-Policy'; m.content = box.dataset.policy;
  document.head.append(m);
}

// ---- the ad ----
// Google does not allow ads on screens without content, so nothing loads until a result, a code or a list is showing.
const INFO = '.tab.on :is(.hit, .icdrow, .rule, .modrow, .bul, .card:not(.soon), td.fee, #detail:not([hidden]))';
function whenInfoShows(then) {
  const look = () => { if (document.querySelector(INFO)) { watch.disconnect(); then(); } };
  const watch = new MutationObserver(look);
  watch.observe($('main'), { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden'] });
  look();
}

function showAd() {
  if (NON_COMMERCIAL.includes(document.documentElement.dataset.jur)) { lockPage(); return; }
  // A phone can be turned or folded after the ad has loaded, so choose a size that fits it either way.
  const room = matchMedia('(pointer: coarse)').matches ? Math.min(innerWidth, screen.width, screen.height) : innerWidth;
  const [w, h] = room >= 760 ? [728, 90] : [320, 100];
  spot.style.minHeight = h + 'px';
  box.hidden = false;   // the space opens together with the fee information, so nothing moves when the ad arrives
  const idle = window.requestIdleCallback || (f => setTimeout(f, 600));
  idle(() => loadAd(w, h), { timeout: 4000 });
}

function loadAd(w, h) {
  if (!box.isConnected) return;
  document.querySelector('meta[name=referrer]').content = 'strict-origin-when-cross-origin';   // Google needs to see which site is asking
  const ad = document.createElement('ins');
  ad.className = 'adsbygoogle';
  ad.style.cssText = `display:inline-block;width:${w}px;height:${h}px`;
  ad.dataset.adClient = box.dataset.client; ad.dataset.adSlot = box.dataset.slot;
  spot.append(ad);
  const queue = window.adsbygoogle = window.adsbygoogle || [];
  queue.requestNonPersonalizedAds = 1;   // the same as in the phone apps
  queue.push({});

  // Google sets data-ad-status once it has answered. With no answer 15 seconds after the space came into view, give up.
  let giveUp = 0;
  const seen = new IntersectionObserver(([e]) => { if (e.isIntersecting) { seen.disconnect(); giveUp = setTimeout(removeAd, 15000); } });
  seen.observe(box);
  new MutationObserver(() => { seen.disconnect(); clearTimeout(giveUp); if (ad.dataset.adStatus === 'unfilled') removeAd(); })
    .observe(ad, { attributeFilter: ['data-ad-status'] });
  addEventListener('resize', () => { if (innerWidth < w) removeAd(); });

  const s = document.createElement('script');
  s.async = true; s.crossOrigin = 'anonymous'; s.onerror = removeAd;
  s.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + box.dataset.client;
  document.head.append(s);
}

// Ads are removed, never hidden: Google does not allow hiding one (adsense/answer/1354736). The empty space closes once it is
// off the screen, so the page does not jump under the reader.
function removeAd() {
  spot.replaceChildren(); box.classList.add('empty');
  new IntersectionObserver(([e], o) => { if (!e.isIntersecting) { o.disconnect(); box.remove(); } }).observe(box);
}

// ---- Settings: Enter Medibrisa Pass ----
const form = $('passForm'), field = $('passCode'), say = $('passSay'), off = $('passOff');
const WHY = {
  format: 'That is not a Medibrisa Pass. A pass starts with MBP1.',
  revoked: 'That pass has been cancelled.',
  'other-app': 'That pass is for a different Medibrisa app.',
};
function passIsOn(on, text) { form.hidden = on; off.hidden = !on; say.textContent = text; }
form.addEventListener('submit', async e => {
  e.preventDefault();
  const r = await applyPass(field.value, { app: APP });
  if (!r.ok) { say.textContent = WHY[r.reason] || 'That pass could not be checked. Copy all of it and try again, or update your browser.'; return; }
  field.value = ''; box.remove();
  passIsOn(true, 'Medibrisa Pass is on. This browser shows no ads.');
});
off.addEventListener('click', () => { removePass(); passIsOn(false, 'Pass removed. The ad comes back the next time you open Fee Desk.'); });

// Google does not allow ads on settings screens, so opening Settings takes the ad away until the next visit.
const settings = $('tab-settings');
new MutationObserver(() => { if (settings.classList.contains('on') && !box.hidden) box.remove(); }).observe(settings, { attributeFilter: ['class'] });

hasPass(APP).then(on => { if (on) passIsOn(true, 'Medibrisa Pass is on. This browser shows no ads.'); });
mayShow().then(ok => ok ? whenInfoShows(showAd) : lockPage());
