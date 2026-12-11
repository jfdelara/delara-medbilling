// Medibrisa Pass — in-app check (browser, Electron, Capacitor web layer). No network, no dependencies.
// Contains only the PUBLIC key: it can check codes but can never make them.
// Usage:
//   import { applyPass, hasPass } from './medibrisa-pass-verify.js';
//   const r = await applyPass(userTypedCode, { app: 'claimshot' });  // r.ok, r.name
//   if (await hasPass('claimshot')) hideAds();
export const MEDIBRISA_PASS_PUBLIC_KEY = 'a_WwgC9J2Vu4mAV1zoI1efAAazQJiB5uNdeE1Me5cPU';
// Codes cancelled by Jose (their "id"); add here and ship an update to revoke a leaked code.
export const MEDIBRISA_PASS_REVOKED = [];
const STORE_KEY = 'medibrisa-pass';

const fromB64u = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0));

export async function checkPass(code, { app = '*', publicKey = MEDIBRISA_PASS_PUBLIC_KEY, revoked = MEDIBRISA_PASS_REVOKED } = {}) {
  try {
    const parts = String(code || '').trim().split('.');
    if (parts.length !== 3 || parts[0] !== 'MBP1') return { ok: false, reason: 'format' };
    const key = await crypto.subtle.importKey('raw', fromB64u(publicKey), { name: 'Ed25519' }, false, ['verify']);
    const ok = await crypto.subtle.verify({ name: 'Ed25519' }, key, fromB64u(parts[2]), new TextEncoder().encode('MBP1.' + parts[1]));
    if (!ok) return { ok: false, reason: 'signature' };
    const p = JSON.parse(new TextDecoder().decode(fromB64u(parts[1])));
    if (revoked.includes(p.id)) return { ok: false, reason: 'revoked' };
    if (!(p.a.includes('*') || p.a.includes(app))) return { ok: false, reason: 'other-app' };
    if (!p.f.includes('adfree')) return { ok: false, reason: 'feature' };
    return { ok: true, name: p.n, id: p.id, issued: p.t };
  } catch { return { ok: false, reason: 'invalid' }; }
}

export async function applyPass(code, opts = {}) {
  const r = await checkPass(code, opts);
  if (r.ok) try { localStorage.setItem(STORE_KEY, String(code).trim()); } catch {}
  return r;
}

// Re-checked on every start, so a revoked code stops working after the update that revokes it.
export async function hasPass(app = '*') {
  let code = null;
  try { code = localStorage.getItem(STORE_KEY); } catch {}
  return code ? (await checkPass(code, { app })).ok : false;
}

export function removePass() { try { localStorage.removeItem(STORE_KEY); } catch {} }
