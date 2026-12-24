"""Guards for the wide-phone search fault (24 Dec 2026): on a phone or tablet 900 px or wider (held sideways: Android
tablets, Pixel-size phones, iPhone Plus and Pro Max), every search opened the first result by itself, as the laptop layout
does. The phone layout shows one pane at a time, so the results list was hidden behind that code, which sat in the 420 px
list column of the laptop layout. Tapping "< Results" was the only way to see the list."""
import re, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
CSS = (ROOT / 'site/css/app.css').read_text(encoding='utf-8')
JS = (ROOT / 'site/js/app.js').read_text(encoding='utf-8')


def between(start, end):
    a = JS.index(start)
    return JS[a:JS.index(end, a)]


class WidePhoneSearch(unittest.TestCase):
    def test_only_the_laptop_layout_opens_the_first_result_by_itself(self):
        search = between('function doSearch(', 'function fitHits()')
        opens = [l for l in search.splitlines() if 'showCode(hits[0]' in l]
        self.assertEqual(len(opens), 1, 'doSearch() should open the first result in one place only')
        self.assertIn('!phone', opens[0], 'the phone layout must keep the results list after a search, at any width')
        self.assertIn("matchMedia('(min-width:900px)')", opens[0])

    def test_an_open_code_takes_the_whole_column_in_the_phone_layout(self):
        m = re.search(r'(?m)^html\.phone \.split\.showing\{([^}]*)\}', CSS)
        self.assertIsNotNone(m, 'html.phone .split.showing needs its own one-column grid')
        self.assertIn('grid-template-columns:minmax(0,760px)!important', m.group(1))   # beats the Favourites tab's two columns
        self.assertIn('html.phone .split.showing #results{display:none}', CSS)           # the phone layout still shows one pane


if __name__ == '__main__':
    unittest.main()
