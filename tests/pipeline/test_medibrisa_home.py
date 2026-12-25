"""The "Medibrisa home" link (owner's rule, 24 Dec 2026): every page of the website, and only the website, links back to medibrisa.com
from its header. No network. Run: python3 -m unittest discover -s tests/pipeline -v
How it looks on phones and computers is in tests/browser/medibrisa-home.test.mjs."""
import importlib.util, os, shutil, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LINK = '<a class="mbhome" href="https://medibrisa.com/">Medibrisa home</a>'
PAGES = ['index.html', 'licences.html', 'privacy.html', 'support.html', 'terms.html',
         'web/index.html', 'web/licences.html', 'web/privacy.html', 'web/support.html', 'web/terms.html']

def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as f: return f.read()

class MedibrisaHome(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.out = os.path.join(self.tmp, 'dist')
        spec = importlib.util.spec_from_file_location('landing_bundle_home', os.path.join(ROOT, 'scripts', 'landing-bundle.py'))
        self.lb = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.lb)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def build(self, slot='', date=''):
        self.lb.WEB_ADS_SLOT, self.lb.WEB_ADS_DATE = slot, date
        shutil.rmtree(self.out, ignore_errors=True); self.lb.build(self.out)
        return sorted(os.path.relpath(os.path.join(b, n), self.out).replace(os.sep, '/') for b, _, ns in os.walk(self.out) for n in ns if n.endswith('.html'))

    def test_every_page_links_back_to_medibrisa_com_from_its_header(self):
        for slot, date in (('', ''), ('1234567890', 'January 15, 2027')):   # without and with the ad
            self.assertEqual(self.build(slot, date), PAGES)
            for page in PAGES:
                html = read(self.out, page)
                header = html[html.index('<header'):html.index('</header>')]
                self.assertEqual(header.count(LINK), 1, f'{page}: the link, once, in the header')
                # the web app has a second one on the page shown once the preview is over
                self.assertEqual(html.count('href="https://medibrisa.com/"'), 2 if page == 'web/index.html' else 1, page)

    def test_the_web_app_keeps_it_once_the_preview_is_over(self):
        self.build()
        html = read(self.out, 'web', 'index.html')
        self.assertIn(LINK, html[html.index('<div id="web-preview-gate"'):html.index('<div class="wpgate-card">')])
        self.assertIn(LINK, html[html.index('<header class="top">'):html.index('</header>')])
        # it takes its own place in the header row, so it never lies over the fees, a warning or the ad
        self.assertRegex(read(self.out, 'web', 'css', 'web-preview.css'), r'(?m)^\.mbhome\{flex:0 0 auto;')
        self.assertNotRegex(read(self.out, 'web', 'css', 'web-preview.css'), r'\.mbhome[^{]*\{[^}]*position:(fixed|sticky)')

    def test_the_phone_apps_do_not_get_it(self):
        # the iPhone and Android apps are built from site/ (scripts/build-web.py in feedesk-ios), so the link lives only in landing/ and the build
        for base, _, names in os.walk(os.path.join(ROOT, 'site')):
            for n in names:
                if n.endswith(('.html', '.js', '.css')):
                    self.assertNotIn('mbhome', read(base, n), os.path.join(base, n))

if __name__ == '__main__':
    unittest.main()
