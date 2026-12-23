"""Guards for three phone layout faults (23 Dec 2026): in Codes > Diagnosis the ☆ / Copy / More about this condition buttons
must be able to wrap under the description instead of squeezing it into a narrow column; a favourites group's ⋯ button
must sit inside its card instead of on the card's clipped rounded edge; and a saved row whose label has a long word must
not push its ☆ and ⋯ out of the row (the card cut them off), so fitRows() in app.js gives such rows .snug or .tight."""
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


class PhoneLayout(unittest.TestCase):
    def test_diagnosis_buttons_wrap_under_the_description(self):
        row, desc, btns = rule('.icdrow'), rule('.icdrow>div:first-child'), rule('.icdrow .btns')
        self.assertIsNotNone(row)
        self.assertIn('flex-wrap:wrap', row)
        self.assertIsNotNone(desc)
        self.assertRegex(desc, r'flex:1 1 \d+px')   # the description keeps a minimum width beside the buttons
        self.assertIn('min-width:0', desc)
        self.assertIsNotNone(btns)
        self.assertIn('flex-wrap:wrap', btns)
        self.assertNotIn('flex-shrink:0', btns)     # the old rule that let the buttons crowd out the text

    def test_group_menu_sits_inside_its_card(self):
        self.assertIn('overflow:hidden', rule('.favgrp'))   # the card clips anything drawn on its rounded edge ...
        menu = rule('.fgh .fgmenu')
        self.assertIsNotNone(menu)                          # ... so the ⋯ keeps a margin from it
        self.assertRegex(menu, r'margin:4px 4px 4px 0')

    def test_rows_that_do_not_fit_get_snug_then_tight(self):
        snug = rule('#results .hit.compact.snug')
        self.assertIsNotNone(snug)                          # first: the tighter spacing M1-e uses for linked-code rows
        self.assertIn('gap:4px', snug)
        self.assertIn('padding-left:6px', snug)
        tight = rule('#results .hit.compact.tight')
        self.assertIsNotNone(tight)                         # then: price, linked codes, ☆ and ⋯ move under the label
        self.assertIn('flex-wrap:wrap', tight)
        brk = rule("#results .hit.compact.tight::before")
        self.assertIsNotNone(brk)
        self.assertIn('flex:0 0 100%', brk)                 # the forced line break after the code and label ...
        self.assertIn('order:1', brk)
        self.assertEqual(rule('#results .hit.compact.tight>.cdesc~*'), 'order:2')   # ... with everything after the label below it
        label = rule('#results .hit.compact.tight>.cdesc')
        self.assertIsNotNone(label)
        self.assertIn('min-width:0', label)                 # the label may take the whole first line, never more
        chips = rule('html #results .hit.compact.tight>.cdesc~.lnks')
        self.assertIsNotNone(chips)                         # linked codes wrap among themselves, so ☆ and ⋯ stay together
        self.assertIn('flex:1 1 0', chips)

    def test_rows_are_fitted_after_every_render_and_resize(self):
        self.assertTrue('function fitRows()' in JS, 'fitRows() is missing from app.js')
        self.assertGreaterEqual(between('function renderSaved()', 'const refreshSaved').count('fitRows();'), 2,
                                'renderSaved() must fit the rows in both of its render paths')
        self.assertTrue('fitRows()' in between('function onFavFilter(', 'function toggleGroup('), 'the favourites filter must fit the rows')
        self.assertTrue('fitRows()' in between('function toggleGroup(', '// ---- Sheets'), 'opening a group must fit its rows')
        self.assertTrue(re.search(r'new ResizeObserver\(\(\) => \{[^}]*fitRows[^}]*\}\)\.observe\(box\)', JS),
                        'the rows must be fitted again whenever the list changes width')


if __name__ == '__main__':
    unittest.main()
