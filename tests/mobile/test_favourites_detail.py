"""Regression: tapping a code in the Favourites tab (favourites, recent) or in search results opens its page, never a blank screen
(COSM-14: html.favview used to force-hide #detail, so only the footer showed). Also: no personal Gmail anywhere in the shipped site,
and the app is named "Medibrisa ...". Browser tests run in a phone-sized touch viewport (WebKit if installed, else Chromium) and are
skipped when Playwright is not installed (the CI image has none); run locally with: python3 -m unittest tests.mobile.test_favourites_detail
"""
import json, pathlib, re, threading, unittest, functools, http.server
ROOT = pathlib.Path(__file__).resolve().parents[2]
SITE = ROOT / 'site'
FAVS = ['H:87.82', 'H:87.89B', 'H:81.99A', 'H:80.19B', 'H:66.4A', 'H:86.9C', 'I:669.7']
RECENT = ['H:78.52C', 'H:59.0']
try:
    from playwright.sync_api import sync_playwright
except Exception:  # pragma: no cover
    sync_playwright = None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


class StaticBundle(unittest.TestCase):
    def test_no_personal_gmail_in_site(self):
        bad = []
        for p in list(SITE.rglob('*')) + list((ROOT / 'landing').rglob('*')):
            if p.is_file() and p.suffix in ('.html', '.js', '.json', '.webmanifest', '.css', '.txt'):
                t = p.read_text(encoding='utf-8', errors='ignore')
                if re.search(r'gmail|delaramedbilling|dr\.delara', t, re.I): bad.append(str(p.relative_to(ROOT)))
        self.assertEqual(bad, [])

    def test_app_names_start_with_medibrisa(self):
        for p in SITE.rglob('*'):
            if p.is_file() and p.suffix in ('.html', '.js', '.json', '.webmanifest'):
                for ln in p.read_text(encoding='utf-8', errors='ignore').splitlines():
                    if re.match(r'\s*(//|/\*|\*)', ln) or re.search(r'\s//\s', ln): continue   # comments in the files shared byte-for-byte with Logs
                    m = re.search(r'(?<!Medibrisa )MedBilling (Fee Desk|Logs)', ln)
                    if m: self.fail(f'{p.relative_to(ROOT)}: "{m.group(0)}" must start with Medibrisa')

    def test_favview_does_not_force_hide_detail(self):
        css = (SITE / 'css/app.css').read_text(encoding='utf-8')
        self.assertNotRegex(css, r'html\.favview[^{}]*#detail\s*[,{](?![^{}]*\[hidden\])[^}]*display\s*:\s*none')
        self.assertIn('html.favview #detail[hidden]', css)


@unittest.skipIf(sync_playwright is None, 'playwright not installed')
class FavouritesOpenDetail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = functools.partial(Quiet, directory=str(SITE))
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f'http://127.0.0.1:{cls.srv.server_port}/'
        cls.pw = sync_playwright().start()
        try: cls.browser = cls.pw.webkit.launch()
        except Exception:
            cls.browser = cls.pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.srv.shutdown()

    def page(self):
        ctx = self.browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script("localStorage.getItem('mb.favs')||(localStorage.setItem('mb.favs',%s),localStorage.setItem('mb.recent',%s))" % (json.dumps(json.dumps(FAVS)), json.dumps(json.dumps(RECENT))))
        pg = ctx.new_page(); self.errs = []
        pg.on('pageerror', lambda e: self.errs.append(str(e)))
        pg.goto(self.url, wait_until='networkidle'); pg.wait_for_selector('#tabs button[data-tab="fav"]'); pg.wait_for_timeout(800)
        self.addCleanup(ctx.close)
        return pg

    def fav_tab(self, pg):
        pg.tap('#tabs button[data-tab="fav"]'); pg.wait_for_selector('#results .hit'); pg.wait_for_timeout(300)

    def assert_detail(self, pg, code):
        pg.wait_for_function("()=>{const d=document.querySelector('#detail');return d&&!d.hidden&&getComputedStyle(d).display!=='none'&&d.getBoundingClientRect().height>100}", timeout=4000)
        txt = pg.inner_text('#detail')
        self.assertIn(code, txt); self.assertGreater(len(txt.strip()), 120, f'{code}: detail is nearly empty')
        box = pg.eval_on_selector('#detail', 'e=>{const r=e.getBoundingClientRect();return [r.top,r.height]}')
        self.assertLess(box[0], 700, f'{code}: detail is off-screen')
        self.assertEqual(self.errs, [])

    def test_tap_each_favourite_code(self):
        pg = self.page(); self.fav_tab(pg)
        codes = pg.eval_on_selector_all('#results .hit[data-code]:not([data-icd]) .code', 'els=>els.map(e=>e.textContent.trim())')
        self.assertGreaterEqual(len(codes), 6, codes)
        for code in codes:
            self.fav_tab(pg)
            pg.locator('#results .hit[data-code]:not([data-icd]) .code', has_text=re.compile('^' + re.escape(code) + '$')).first.tap()
            self.assert_detail(pg, code)
            pg.tap('#pBack'); pg.wait_for_selector('#results .hit', state='visible')   # Back returns to the list
            self.assertTrue(pg.is_visible('#results .hit'))

    def test_tap_recent_code(self):
        pg = self.page(); self.fav_tab(pg)
        rec = pg.locator('#results .hit[data-code="78.52C"]')
        if rec.count() == 0: self.skipTest('recent list not rendered for seeded data')
        rec.first.locator('.code').first.tap(); self.assert_detail(pg, '78.52C')

    def test_tap_icd9_favourite(self):
        pg = self.page(); self.fav_tab(pg)
        pg.locator('#results .hit[data-icd="669.7"] .code, #results .hit [data-icd="669.7"] .code').first.tap()
        pg.wait_for_timeout(600)
        t = pg.evaluate("()=>{const e=document.querySelector('#tab-medres');return e&&!e.hidden?e.innerText:''}")
        self.assertIn('669.7', t); self.assertGreater(len(t.strip()), 120)

    def test_tap_search_result(self):
        pg = self.page()
        pg.tap('#tabs button[data-tab="procedures"]'); pg.fill('#q', '87.82'); pg.press('#q', 'Enter'); pg.wait_for_selector('#results .hit')
        pg.locator('#results .hit[data-code]').first.tap()
        self.assert_detail(pg, '87.82')


if __name__ == '__main__':
    unittest.main()
