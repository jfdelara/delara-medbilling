"""The web version stays online (JF, 25 Dec 2026: keep the Fee Desk web version online). Nothing in the public build closes it
by date, and no page says the free version ends. No network. Run: python3 -m unittest discover -s tests/pipeline -v
How it behaves in a browser, long after the old end date of 23 May 2027, is in tests/browser/web-stays-online.test.mjs."""
import importlib.util, os, re, shutil, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# What the pages used to say about the end (the web version closed itself after 23 May 2027 until 25 Dec 2026)
ENDS = re.compile(r'(?i)may 23, 2027|23 may 2027|2027-05-2[34]|temporary|web preview|preview has ended|after that date|no longer available')
LEGAL = ['privacy.html', 'support.html', 'web/privacy.html', 'web/support.html']

def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as f: return f.read()

class WebStaysOnline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.out = os.path.join(self.tmp, 'dist')
        spec = importlib.util.spec_from_file_location('landing_bundle_online', os.path.join(ROOT, 'scripts', 'landing-bundle.py'))
        self.lb = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.lb)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def build(self, slot='', date=''):
        self.lb.WEB_ADS_SLOT, self.lb.WEB_ADS_DATE = slot, date
        shutil.rmtree(self.out, ignore_errors=True); self.lb.build(self.out)

    def test_nothing_closes_the_web_version_by_date(self):
        for slot, date in (('', ''), ('1234567890', 'January 15, 2027')):   # without and with the ad
            self.build(slot, date)
            js = read(self.out, 'web', 'js', 'web-preview.js')
            self.assertIn('var WEB_PREVIEW_ENABLED = true;', js)
            self.assertIn('var over = !WEB_PREVIEW_ENABLED;', js)   # closed only by that switch
            self.assertNotRegex(js, r'Date\.|EXPIRES|2027|web_preview_now')

    def test_no_page_says_the_free_version_ends(self):
        for slot, date in (('', ''), ('1234567890', 'January 15, 2027')):
            self.build(slot, date)
            checked = 0
            for base, _, names in os.walk(self.out):
                for n in names:
                    if n.endswith('.html') or n in ('web-preview.js', 'web-pass.js', 'web-ads.js'):
                        rel = os.path.relpath(os.path.join(base, n), self.out)
                        self.assertIsNone(ENDS.search(read(base, n)), rel); checked += 1
            self.assertGreaterEqual(checked, 13 if slot else 12)   # the 10 pages, web-preview.js, web-pass.js (and web-ads.js with the ad)

    def test_the_pages_call_it_the_free_web_version(self):
        self.build()
        self.assertIn('<p class="webnote">Or use the <a href="web/">free web version</a> in your browser.</p>', read(self.out, 'index.html'))
        # May 2027 is when the ad-free plan goes on sale (JF, 25 Dec 2026), never an end date for the free version
        self.assertIn('Fee Desk Ad-Free goes on sale in May 2027 (3 months free, then CA$49.99 a year). It is not available to purchase yet.', read(self.out, 'index.html'))
        for base, _, names in os.walk(self.out):
            for n in names:
                if n.endswith(('.html', '.js', '.css')):
                    text = read(base, n)
                    for m in re.finditer(r'\b2027\b', text):        # the year on its own: every copy made in 2027 has it in its name (sw.js, "mb-v123-20270101-data")
                        self.assertTrue(text[:m.start()].endswith('goes on sale in May '), (n, text[max(0, m.start() - 80):m.end()]))
        self.assertIn('This is the free web version.', read(self.out, 'web', 'index.html'))
        for page in LEGAL:
            html = read(self.out, page)
            self.assertIn('free web version', html, page)
            self.assertIn('href="https://feedesk.medibrisa.com/web/"', html, page)
        # the page shown only if the web version is closed on purpose no longer talks about a preview ending
        gate = read(self.out, 'web', 'index.html')
        gate = gate[gate.index('<div id="web-preview-gate"'):gate.index('</form>')]
        self.assertIn('<h1>The web version is closed</h1>', gate)

if __name__ == '__main__':
    unittest.main()
