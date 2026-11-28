"""Guards for the mobile zoom / tap fix: pinch-zoom must stay allowed, taps keep the shared tap look."""
import re, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
PAGES = ['site/index.html', 'site/privacy.html', 'site/terms.html', 'site/support.html', 'site/licences.html', 'landing/index.html']

class ZoomAndTaps(unittest.TestCase):
    def test_viewport_allows_pinch_zoom(self):
        for p in PAGES:
            html = (ROOT / p).read_text(encoding='utf-8')
            m = re.search(r'<meta[^>]+name="viewport"[^>]+content="([^"]+)"', html)
            self.assertIsNotNone(m, p)
            c = m.group(1).replace(' ', '').lower()
            self.assertNotIn('user-scalable=no', c, p)
            self.assertNotIn('user-scalable=0', c, p)
            self.assertNotIn('maximum-scale', c, p)

    def test_no_zoom_blocking_code(self):
        for p in ['site/js/app.js', 'site/js/search.js', 'site/css/app.css', 'site/css/tap.css']:
            t = (ROOT / p).read_text(encoding='utf-8')
            self.assertNotRegex(t, r'gesturestart|gesturechange|touch-action\s*:\s*(none|pan-)', p)

    def test_tap_css_wired(self):
        self.assertIn('css/tap.css', (ROOT / 'site/index.html').read_text(encoding='utf-8'))
        sw = (ROOT / 'site/sw.js').read_text(encoding='utf-8')
        self.assertIn("'css/tap.css'", sw)
        css = (ROOT / 'site/css/tap.css').read_text(encoding='utf-8')
        self.assertIn('min-height:44px', css)
        self.assertIn(':active', css)
        self.assertIn('touch-action:manipulation', css)

    def test_fields_16px_for_ios(self):
        css = (ROOT / 'site/css/tap.css').read_text(encoding='utf-8')
        self.assertRegex(css, r'select,textarea\{font-size:16px\}')

if __name__ == '__main__':
    unittest.main()
