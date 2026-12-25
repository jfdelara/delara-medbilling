// Drives an installed Google Chrome (or Chromium) over its DevTools port. Nothing to install: needs Node 22+ and a browser.
// Each page gets its own private profile, and no page can reach the internet: requests are answered by route() or refused.
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const PLACES = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome',
  '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/opt/pw-browsers/chromium'];
export const findChrome = () => PLACES.find(p => p && existsSync(p)) || null;
const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function launch() {
  const dir = mkdtempSync(join(tmpdir(), 'mb-chrome-'));
  const child = spawn(findChrome(), ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions', '--mute-audio', '--hide-scrollbars',
    // no name can be looked up and no proxy is used: a service worker's own requests do not pass through route(), and must not reach the live site either
    '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE localhost , EXCLUDE 127.0.0.1', ...(process.platform === 'linux' ? ['--no-sandbox'] : []), 'about:blank'], { stdio: 'ignore' });
  const portFile = join(dir, 'DevToolsActivePort');
  for (let i = 0; i < 150 && !existsSync(portFile); i++) await sleep(100);
  await sleep(100);
  const [port, path] = readFileSync(portFile, 'utf8').trim().split('\n');
  const ws = new WebSocket(`ws://127.0.0.1:${port}${path}`);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('could not connect to Chrome')); });
  let seq = 0; const waiting = new Map(), listeners = new Map();
  ws.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.id) { const w = waiting.get(d.id); waiting.delete(d.id); if (w) d.error ? w.no(new Error(`${w.method}: ${d.error.message}`)) : w.ok(d.result); return; }
    for (const f of listeners.get(d.sessionId) || []) f(d.method, d.params);
  };
  const send = (method, params = {}, sessionId) => new Promise((ok, no) => { const id = ++seq; waiting.set(id, { ok, no, method }); ws.send(JSON.stringify({ id, method, params, sessionId })); });

  async function newPage({ width = 1280, height = 800, scale = 1, mobile = false, timezone, ua, route, initScript } = {}) {
    const { browserContextId } = await send('Target.createBrowserContext');
    const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const s = (m, p) => send(m, p, sessionId);
    const page = { errors: [], blocked: [], requests: [] };
    listeners.set(sessionId, [async (method, p) => {
      if (method === 'Runtime.exceptionThrown') page.errors.push(p.exceptionDetails.exception?.description || p.exceptionDetails.text);
      if (method === 'Log.entryAdded' && /Content Security Policy|Content-Security-Policy/.test(p.entry.text)) page.blocked.push(p.entry.text);
      if (method === 'Fetch.requestPaused') {
        const url = p.request.url; page.requests.push(url);
        const a = route ? await route(url, p.request) : null;
        try {
          if (!a) await s('Fetch.failRequest', { requestId: p.requestId, errorReason: 'NameNotResolved' });
          else await s('Fetch.fulfillRequest', { requestId: p.requestId, responseCode: a.status || 200, body: Buffer.from(a.body).toString('base64'),
            responseHeaders: Object.entries({ 'content-type': a.type || 'text/plain', 'access-control-allow-origin': '*', ...a.headers }).map(([name, value]) => ({ name, value })) });
        } catch { /* the page went away while the answer was on its way */ }
      }
    }]);
    await s('Page.enable'); await s('Runtime.enable'); await s('Log.enable');
    await s('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
    const size = async (w, h) => s('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: scale, mobile, screenWidth: w, screenHeight: h });
    await size(width, height);
    if (mobile) await s('Emulation.setTouchEmulationEnabled', { enabled: true });
    if (timezone) await s('Emulation.setTimezoneOverride', { timezoneId: timezone });
    if (ua) await s('Emulation.setUserAgentOverride', { userAgent: ua });
    if (initScript) await s('Page.addScriptToEvaluateOnNewDocument', { source: initScript });
    page.cdp = s; page.resize = size;
    page.eval = async expr => {
      const r = await s('Runtime.evaluate', { expression: typeof expr === 'function' ? `(${expr})()` : expr, awaitPromise: true, returnByValue: true, userGesture: true });
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
      return r.result.value;
    };
    page.waitFor = async (expr, ms = 8000) => {
      const end = Date.now() + ms;
      for (;;) { let v; try { v = await page.eval(expr); } catch { v = false; } if (v) return v; if (Date.now() > end) throw new Error('timed out waiting for ' + expr); await sleep(40); }
    };
    page.goto = async url => { await s('Page.navigate', { url }); await page.waitFor(`document.readyState === 'complete' && location.href !== 'about:blank'`, 15000); };
    page.shot = async (file, full = false) => { const r = await s('Page.captureScreenshot', { format: 'png', captureBeyondViewport: full }); writeFileSync(file, Buffer.from(r.data, 'base64')); };
    page.close = async () => { listeners.delete(sessionId); await send('Target.closeTarget', { targetId }); await send('Target.disposeBrowserContext', { browserContextId }).catch(() => {}); };
    return page;
  }
  return { newPage, sleep, close: async () => { try { await send('Browser.close'); } catch { child.kill(); } await new Promise(r => { child.once('exit', r); setTimeout(r, 3000); }); rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } };
}
