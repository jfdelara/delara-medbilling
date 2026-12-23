"""Guards for two phone layout faults (23 Dec 2026): in Codes > Diagnosis the ☆ / Copy / More about this condition buttons
must be able to wrap under the description instead of squeezing it into a narrow column, and a favourites group's ⋯ button
must sit inside its card instead of on the card's clipped rounded edge."""
import re, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
CSS = (ROOT / 'site/css/app.css').read_text(encoding='utf-8')


def rule(selector):
    m = re.search(r'(?m)^' + re.escape(selector) + r'\{([^}]*)\}', CSS)
    return m.group(1) if m else None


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


if __name__ == '__main__':
    unittest.main()
