#!/usr/bin/env python3
"""Build the public website for feedesk.medibrisa.com and the GitHub Pages copy: landing/ + site/ -> dist-landing/.

Layout:
  /          "Get the app" page (landing/) plus legal pages and icons copied from site/
  /web/      full Fee Desk web app (site/), free with no end date (JF, 25 Dec 2026); landing/web-preview.* add its banner
             and the page shown only if it is closed on purpose, which a Medibrisa Pass still opens (landing/web-pass.js)

Native app builds still vendor site/ only; they do not include the /web/ timer.
landing/sw.js replaces the old root offline web app's service worker: it clears its caches and unregisters.

With WEB_ADS_SLOT set, /web/ also shows one Google ad (landing/web-ads.*) and the privacy wording is changed to match.

Every page gets a "Medibrisa home" link to https://medibrisa.com/ at the end of its header (owner's rule, 24 Dec 2026). It is added
here and in landing/, never in site/, so the iPhone and Android apps, which are built from site/, do not show it.

To omit the web app at /web/ from the public site entirely, set INCLUDE_WEB_PREVIEW = False. /web/data/ stays: the phone apps read
their new fee lists there (scripts/phone_lists.py).
To close the app at /web/ on purpose while leaving the URL up (closed notice), set WEB_PREVIEW_ENABLED = false
in landing/web-preview.js. Nothing closes it by date.

Usage: python3 scripts/landing-bundle.py [--out dist-landing]
"""
import argparse, datetime, importlib.util, json, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Set False to omit /web/ from the public bundle (also strips the landing-page link).
# WEB_PREVIEW_ENABLED in landing/web-preview.js only hides the UI; the files stay published.
INCLUDE_WEB_PREVIEW = True

# The ad on /web/ (landing/web-ads.*). Off while WEB_ADS_SLOT is empty. Once AdSense has approved medibrisa.com, put in the number
# of the ad unit and the day the ads go on; that day becomes "Last updated" on the privacy policy and the terms.
WEB_ADS_CLIENT = 'ca-pub-4400728693104323'
WEB_ADS_SLOT = ''    # the ad unit "Fee Desk web banner" is '2046026364'
WEB_ADS_DATE = ''    # e.g. 'January 15, 2027'
# Google supports only a policy as open as this one on pages with its ads (support.google.com/adsense/answer/16283098).
# landing/web-ads.js puts the strict policy back for everyone who gets no ad.
WEB_ADS_CSP = "script-src 'self' 'unsafe-inline' 'unsafe-eval' https: http:; object-src 'none'; base-uri 'self'"

PREVIEW_JS_TAG = '<script src="js/web-preview.js"></script>'
PREVIEW_CSS_TAG = '<link rel="stylesheet" href="css/web-preview.css">'
ASSETS_NEEDLE = "'css/app.css'"
ASSETS_WITH_PREVIEW = "'css/app.css', 'css/web-preview.css', 'js/web-preview.js', 'js/web-pass.js', 'js/medibrisa-pass-verify.js'"
CSP_META_RE = re.compile(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n')
MOVE_CSS = '<link rel="stylesheet" href="css/shared/move.css">'
HEADER_END = '</header>\n<nav class="tabs'
OG_URL = '<meta property="og:url" content="https://feedesk.medibrisa.com/">'
OG_URL_WEB = '<meta property="og:url" content="https://feedesk.medibrisa.com/web/">'
LANDING_WEBNOTE_RE = re.compile(r'\n<p class="webnote">.*?</p>', re.S)
REDIRECTS = '# Trailing slash so relative css/js/data URLs resolve under /web/.\n/web /web/ 308\n'
# The way back to medibrisa.com that every page needs (owner's rule, 24 Dec 2026). The app header and the closed page
# style it in landing/web-preview.css; the plain pages (Get the app, privacy, terms, support, licences) get PLAIN_HOME_CSS.
HOME_LINK = '<a class="mbhome" href="https://medibrisa.com/">Medibrisa home</a>'
PLAIN_HEADER_RE = re.compile(r'Medibrisa Fee Desk(</(?:a|span)>)</header>')
# The header keeps its height (64px, 68px on the licences page); the name gives way on a narrow screen, and with very large text
# the link's two words go on two lines rather than off the screen.
PLAIN_HOME_CSS = ('header{display:flex;align-items:center;gap:12px;box-sizing:border-box;min-height:calc(64px + env(safe-area-inset-top))}'
    'header>:first-child{min-width:0}header .mbname{display:block;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}'
    'header a.mbhome{flex:0 0 auto;max-width:calc(100% - 60px);box-sizing:border-box;margin-left:auto;position:relative;display:inline-flex;'
    'align-items:center;justify-content:center;min-height:28px;padding:3px 12px;border:1px solid rgba(255,255,255,.75);border-radius:999px;'
    'color:#fff;font-size:.85em;font-weight:600;line-height:1.15;text-align:center;text-decoration:none}'
    'header a.mbhome::after{content:"";position:absolute;left:0;right:0;top:50%;height:44px;transform:translateY(-50%)}'
    'header a.mbhome:hover{background:rgba(255,255,255,.14)}header a.mbhome:focus-visible{outline:2px solid #fff;outline-offset:2px}'
    '@media (max-width:400px){header{gap:8px}header a.mbhome{padding:3px 9px;font-size:.78em}}')

def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(os.path.dirname(os.path.abspath(__file__)), file))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def _must_replace(text, old, new, where):
    if text.count(old) != 1:
        raise SystemExit(f'landing-bundle: expected {old!r} exactly once in {where}')
    return text.replace(old, new, 1)

def _read(path):
    return open(path, encoding='utf-8').read()

def _write(path, text):
    open(path, 'w', encoding='utf-8').write(text)

def _add_home_link(path):
    """The "Medibrisa home" link at the end of a plain page's header. On a narrow screen the app's name gives way, not the link."""
    html, n = PLAIN_HEADER_RE.subn(r'<span class="mbname">Medibrisa Fee Desk</span>\1' + HOME_LINK + '</header>', _read(path))
    if n != 1:
        raise SystemExit(f'landing-bundle: expected one header ending in the app name in {path}')
    _write(path, _must_replace(html, '</style>', PLAIN_HOME_CSS + '</style>', path))

def _install_web_preview(web, landing):
    js_src = os.path.join(landing, 'web-preview.js')
    css_src = os.path.join(landing, 'web-preview.css')
    banner = _read(os.path.join(landing, 'web-preview-banner.html')).strip() + '\n'
    gate = _read(os.path.join(landing, 'web-preview-gate.html')).strip() + '\n'
    shutil.copy(js_src, os.path.join(web, 'js', 'web-preview.js'))
    shutil.copy(css_src, os.path.join(web, 'css', 'web-preview.css'))
    shutil.copy(os.path.join(landing, 'web-pass.js'), os.path.join(web, 'js'))
    checker = _read(os.path.join(ROOT, 'medibrisa-pass-verify.js'))
    _write(os.path.join(web, 'js', 'medibrisa-pass-verify.js'), re.sub(r'^//.*\n', '', checker, flags=re.M))   # its notes are for developers

    index_path = os.path.join(web, 'index.html')
    html = _read(index_path)
    m = CSP_META_RE.search(html)
    if not m:
        raise SystemExit('landing-bundle: Content-Security-Policy meta not found in web/index.html')
    html = html[:m.end()] + PREVIEW_JS_TAG + '\n' + html[m.end():]
    html = _must_replace(html, MOVE_CSS, MOVE_CSS + '\n' + PREVIEW_CSS_TAG, 'web/index.html stylesheets')
    html = _must_replace(html, OG_URL, OG_URL_WEB, 'web/index.html og:url')
    html = _must_replace(html, '<body>\n', '<body>\n' + gate, 'web/index.html <body>')
    html = _must_replace(html, HEADER_END, '  ' + HOME_LINK + '\n</header>\n' + banner + '<nav class="tabs', 'web/index.html header')
    html = _must_replace(html, '</body>', '<script type="module" src="js/web-pass.js"></script>\n</body>', 'web/index.html </body>')
    _write(index_path, html)

    sw_path = os.path.join(web, 'sw.js')
    sw = _read(sw_path)
    sw = _must_replace(sw, ASSETS_NEEDLE, ASSETS_WITH_PREVIEW, 'web/sw.js ASSETS')
    sw, n = re.subn(r"^(const V = '[^']+)';", r"\1-webpreview';", sw, count=1, flags=re.M)
    if n != 1:
        raise SystemExit('landing-bundle: could not suffix the web/sw.js cache name')
    _write(sw_path, sw)

def _install_web_ads(out, landing):
    if not re.fullmatch(r'ca-pub-\d{16}', WEB_ADS_CLIENT) or not re.fullmatch(r'\d{10}', WEB_ADS_SLOT):
        raise SystemExit('landing-bundle: WEB_ADS_CLIENT or WEB_ADS_SLOT is not a valid AdSense ID')
    web = os.path.join(out, 'web')
    day = lambda s: datetime.datetime.strptime(s, '%B %d, %Y')
    day(WEB_ADS_DATE)

    # wording that ads would make untrue, in the app and in both copies of the legal pages
    for w in json.loads(_read(os.path.join(landing, 'web-ads-wording.json'))):
        for folder in (out, web):
            path = os.path.join(folder, w['file'])
            if folder == web or (w['file'] != 'index.html' and os.path.exists(path)):
                _write(path, _must_replace(_read(path), w['old'], w['new'], os.path.relpath(path, out)))
    for folder in (out, web):
        for f in ('privacy.html', 'terms.html'):
            path = os.path.join(folder, f)
            text, n = re.subn(r'( · Last updated: )([^<]+)', lambda m: m[1] + max(m[2], WEB_ADS_DATE, key=day), _read(path))
            if n != 1:
                raise SystemExit(f'landing-bundle: "Last updated" not found once in {f}')
            _write(path, text)

    shutil.copy(os.path.join(landing, 'web-ads.js'), os.path.join(web, 'js'))
    shutil.copy(os.path.join(landing, 'web-ads.css'), os.path.join(web, 'css'))

    path = os.path.join(web, 'index.html')
    page = _read(path)
    policy = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', page)[1]
    slot = _read(os.path.join(landing, 'web-ads-slot.html')).format(client=WEB_ADS_CLIENT, slot=WEB_ADS_SLOT, policy=policy)
    page = _must_replace(page, policy, WEB_ADS_CSP, 'web/index.html policy')
    page = _must_replace(page, PREVIEW_CSS_TAG, PREVIEW_CSS_TAG + '\n<link rel="stylesheet" href="css/web-ads.css">', 'web/index.html stylesheets')
    page = _must_replace(page, '</main>\n', '</main>\n' + slot, 'web/index.html </main>')
    about = '    <div class="spset"><h3>About &amp; legal</h3>'
    page = _must_replace(page, about, _read(os.path.join(landing, 'web-ads-pass.html')) + about, 'web/index.html Settings')
    page = _must_replace(page, '</body>', '<script type="module" src="js/web-ads.js"></script>\n</body>', 'web/index.html </body>')
    _write(path, page)

    path = os.path.join(web, 'sw.js')
    sw = _must_replace(_read(path), ASSETS_WITH_PREVIEW, ASSETS_WITH_PREVIEW + ", 'css/web-ads.css', 'js/web-ads.js'", 'web/sw.js ASSETS')
    _write(path, _must_replace(sw, "-webpreview';", "-webpreview-ads';", 'web/sw.js cache name'))

def build(out_rel='dist-landing'):
    out = out_rel if os.path.isabs(out_rel) else os.path.join(ROOT, out_rel)
    landing = os.path.join(ROOT, 'landing')
    site = os.path.join(ROOT, 'site')
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    landing_index = _read(os.path.join(landing, 'index.html'))
    if not INCLUDE_WEB_PREVIEW:
        landing_index, n = LANDING_WEBNOTE_RE.subn('', landing_index, count=1)
        if n != 1:
            raise SystemExit('landing-bundle: expected the free-web-preview note in landing/index.html')
    _write(os.path.join(out, 'index.html'), landing_index)
    shutil.copy(os.path.join(landing, 'sw.js'), out)
    for f in ('privacy.html', 'terms.html', 'support.html', 'licences.html', 'og.jpg'):
        shutil.copy(os.path.join(site, f), out)
    shutil.copytree(os.path.join(site, 'icons'), os.path.join(out, 'icons'))
    open(os.path.join(out, '.nojekyll'), 'w').close()

    if INCLUDE_WEB_PREVIEW:
        _write(os.path.join(out, '_redirects'), REDIRECTS)
        cf = _load('cf_bundle', 'cf-bundle.py')
        cf.build(site, os.path.join(out, 'web'))
        _install_web_preview(os.path.join(out, 'web'), landing)
        if WEB_ADS_SLOT:
            _install_web_ads(out, landing)
    else:
        shutil.copytree(os.path.join(site, 'data'), os.path.join(out, 'web', 'data'))   # the phone apps read their new fee lists here, with or without a web version
    if _load('phone_lists', 'phone_lists.py').write(os.path.join(out, 'web', 'data')): print('landing-bundle: data/lists.json did not fit the lists and was made new', file=sys.stderr)

    for page in ('index.html', 'privacy.html', 'terms.html', 'support.html', 'licences.html'):
        _add_home_link(os.path.join(out, page))
        if INCLUDE_WEB_PREVIEW and page != 'index.html':
            _add_home_link(os.path.join(out, 'web', page))

    for f in ('data', 'js', 'css', 'manifest.webmanifest'):
        if os.path.exists(os.path.join(out, f)):
            sys.exit(f'landing-bundle: {f} must not be published at the site root')
    return out

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default='dist-landing'); a = ap.parse_args()
    out = build(a.out)
    print('landing-bundle:', out, sorted(os.listdir(out)))
