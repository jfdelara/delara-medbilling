"""Guards for the search-result long-label fault (23 Dec 2026): on phones a search result's short label stays on one line (v42),
so a label longer than the room beside the code ran under the ☆ and past the card, and the page scrolled sideways
(e.g. "Professional communication/discussion"). fitHits() in app.js gives such rows .wrapl (the label wraps between words
beside the code) and, when the longest word still doesn't fit there, .under (the label takes its own line under the code)."""
import re, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
CSS = (ROOT / 'site/css/app.css').read_text(encoding='utf-8')
JS = (ROOT / 'site/js/app.js').read_text(encoding='utf-8')


def rule(selector):
    m = re.search(r'(?m)^' + re.escape(selector) + r'\{([^}]*)\}', CSS)
    return m.group(1) if m else None


def between(start, end):
    a = JS.index(start)
    return JS[a:JS.index(end, a)]


class SearchLongWords(unittest.TestCase):
    def test_long_labels_wrap_beside_the_code(self):
        wrap = rule('#results .hit.wrapl .row1 .hshort')
        self.assertIsNotNone(wrap)
        self.assertIn('white-space:normal', wrap)          # overrides the phone rule that keeps the label on one line

    def test_labels_with_a_long_word_move_under_the_code(self):
        lft = rule('#results .hit.under .row1 .lft')
        self.assertIsNotNone(lft)
        self.assertIn('flex-wrap:wrap', lft)
        self.assertIn('min-width:0', lft)
        label = rule('#results .hit.under .row1 .hshort')
        self.assertIsNotNone(label)
        self.assertIn('flex:1 1 100%', label)              # its own line, the full width of the card
        self.assertIn('min-width:0', label)

    def test_rows_are_fitted_after_every_search_and_resize(self):
        self.assertTrue('function fitHits()' in JS, 'fitHits() is missing from app.js')
        self.assertTrue('fitHits();' in between('function doSearch(', 'function fitHits()'), 'doSearch() must fit the rows it draws')
        self.assertTrue(re.search(r'new ResizeObserver\(\(\) => \{[^}]*fitHits[^}]*\}\)\.observe\(box\)', JS),
                        'the rows must be fitted again whenever the list changes width')


if __name__ == '__main__':
    unittest.main()
