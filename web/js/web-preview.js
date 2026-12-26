/* The web version of Medibrisa Fee Desk at feedesk.medibrisa.com/web/. It is free and has no end date (JF, 25 Dec 2026:
   keep the web version online). Public site only (copied into the build's web/ by scripts/landing-bundle.py). Not used by the
   native app.

   To close it on purpose (the page that says it is closed): set WEB_PREVIEW_ENABLED = false and publish. A Medibrisa Pass still
   opens it then (landing/web-pass.js). To remove /web/ from the public site entirely: set INCLUDE_WEB_PREVIEW = False in
   scripts/landing-bundle.py. Nothing closes it by date. */
(function () {
  'use strict';
  var WEB_PREVIEW_ENABLED = true;
  window.WEB_PREVIEW_ENABLED = WEB_PREVIEW_ENABLED;

  var over = !WEB_PREVIEW_ENABLED;
  // A saved Medibrisa Pass opens the app here at once; web-pass.js then checks it, and closes the app if it is not valid.
  var pass = null;
  try { pass = localStorage.getItem('medibrisa-pass'); } catch (e) {}
  var ended = over && !pass;
  window.WEB_PREVIEW_OVER = over;
  window.WEB_PREVIEW_ENDED = ended;
  if (ended) document.documentElement.classList.add('web-preview-ended');
  else if (!over) document.documentElement.classList.add('web-preview-live');

  var path = location.pathname;
  if (path && !path.endsWith('/') && !/\.[a-z0-9]+$/i.test(path)) {
    location.replace(path + '/' + location.search + location.hash);
    return;
  }

  if (ended && 'serviceWorker' in navigator) {
    navigator.serviceWorker.getRegistrations().then(function (regs) {
      regs.forEach(function (r) { r.unregister(); });
    }).catch(function () {});
  }
})();
