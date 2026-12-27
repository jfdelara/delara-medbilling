"""Newfoundland and Labrador: scripts/provinces/nl.py puts a value under a column only when it stands there. A number of the wording at the end of a
line and a percentage printed in front of the columns were shown as the surgical assistant's fee (codes 90930, 91162 and 96890)."""
import importlib.util, json, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
spec = importlib.util.spec_from_file_location('nl', os.path.join(ROOT, 'scripts', 'provinces', 'nl.py')); nl = importlib.util.module_from_spec(spec); spec.loader.exec_module(nl)
def data(j):
    with open(os.path.join(ROOT, 'site', 'data', 'prov', j + '.json'), encoding='utf-8') as f: return json.load(f)

def line(y, *words, tall=8.3):
    """Words with the place where they begin; a letter is 5 points wide, as on the page."""
    return [(x, y, x + 5 * len(t), y + tall, t) for x, t in words]
PAGE = (line(60, (200, 'SURGICAL'), (250, 'PROCEDURES')) + line(80, (200, 'These'), (230, 'Listings'))
    + line(100, (77, 'Code'), (437, 'Assist'), (484, 'Spec.'), (518, 'Anaes.'))
    + line(120, (77, '10001'), (113, 'Removal'), (150, 'of'), (165, 'plaster'), (375, 'within'), (408, '4'))
    + line(130, (142, 'weeks'), (170, 'of'), (185, 'treatment'), (235, '…………'), (484, '15.41'))
    + line(150, (77, '10002'), (113, 'Skin'), (140, 'grafts'), (175, '…………'), (395, 'add'), (415, '30%'))
    + line(170, (77, '10003'), (113, 'Fusion'), (150, '…………'), (439, '64.80'), (479, '435.59'), (537, '7'))
    + line(190, (77, '10004'), (113, 'CO')) + line(193.6, (123, '2'), tall=5.5) + line(190, (131, 'laser'), (160, '…………'), (450, 'IC'), (494, 'IC'), (537, 'IC'))
    + line(200, (113, 'Repair')) + line(212, (77, '10006'), (113, 'Otoplasty'), (175, '…………'), (439, '46.29'), (479, '372.97'), (537, '5'))
    + line(222, (113, 'Note: Otoplasty for correction of outstanding ears is insured for patients of')) + line(232, (113, '0-17'), (140, 'years.'), (175, 'Not for'), (370, 'patients'), (411, '18'))
    + line(250, (77, '10005'), (113, 'Meatoplasty'), (175, '…………'), (439, '46.29'), (479, '290.16'), (537, '5'))
    + line(270, (77, '10007'), (113, 'Anterior'), (155, 'packing'), (195, '…………'), (486, 'VF'), (537, '4'))
    + line(290, (77, '10008'), (113, 'Clavicle'), (155, '-'), (162, 'open'), (190, '…………'), (439, '37.03'), (479, '398.12'), (537, '6')) + line(300, (142, '-'), (149, 'no'), (163, 'reduction'), (215, '…………'), (486, 'VF'))
    + line(700, (300, 'M-2')))

class TheReader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        real = nl.pages_of; nl.pages_of = lambda pdf: [PAGE]
        try: cls.rows = {r['c']: r for r in nl.extract('')[1]}
        finally: nl.pages_of = real
    def values(self, code): return {k: self.rows[code][k] for k in ('as', 'f', 'an') if k in self.rows[code]}
    def test_a_number_of_the_wording_is_no_fee(self):
        self.assertEqual(self.rows['10001']['d'], 'Removal of plaster within 4 weeks of treatment'); self.assertEqual(self.values('10001'), {'f': 15.41})
    def test_a_percentage_in_front_of_the_columns_is_the_rate_of_the_code(self):
        self.assertEqual(self.rows['10002']['d'], 'Skin grafts add'); self.assertEqual(self.values('10002'), {'f': '30%'})
    def test_values_stay_in_their_columns(self):
        self.assertEqual(self.values('10003'), {'as': 64.8, 'f': 435.59, 'an': '7'}); self.assertEqual(self.values('10004'), {'as': 'IC', 'f': 'IC', 'an': 'IC'})
    def test_a_visit_fee_is_a_value_like_an_amount(self):
        """"VF" stands in the column of the fee: 94352 showed only its anaesthesia units. The same service may be printed without a code, below one: it is no part of that code."""
        self.assertEqual(self.rows['10007']['d'], 'Anterior packing'); self.assertEqual(self.values('10007'), {'f': 'VF', 'an': '4'})
        self.assertEqual(self.rows['10008']['d'], 'Clavicle - open'); self.assertEqual(self.values('10008'), {'as': 37.03, 'f': 398.12, 'an': '6'})
    def test_small_print_belongs_to_its_word(self): self.assertEqual(self.rows['10004']['d'], 'CO2 laser')
    def test_a_line_of_a_note_is_no_heading(self): self.assertEqual(self.rows['10005']['h'], 'Repair'); self.assertEqual(self.values('10005'), {'as': 46.29, 'f': 290.16, 'an': '5'})

class TheLists(unittest.TestCase):
    def test_no_fee_is_a_bare_number(self):
        """The documents print cents ("15.41"), a percentage or a word. A bare "4" under a fee is a number of something else."""
        fees = ('f', 'fp', 'sp', 'gp', 'ref', 'nr', 'tec', 'pro', 'int', 'tot', 'as')
        for j in ('MB', 'NL', 'NT', 'SK', 'YT'):
            self.assertEqual([(r['c'], k, r[k]) for r in data(j)['rows'] for k in fees if isinstance(r.get(k), str) and re.fullmatch(r'\d+(\.\d)?', r[k])], [], j)
    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_the_three_codes_read_as_printed(self):
        at = {r['c']: r for r in data('NL')['rows']}
        self.assertEqual((at['90930']['f'], at['90930'].get('as')), (15.41, None)); self.assertIn('within 4 weeks of initial treatment', at['90930']['d'])
        for code, rate in (('91162', '30%'), ('96890', '25%')): self.assertEqual((at[code]['f'], at[code].get('as')), (rate, None), code)
        self.assertEqual((at['92060']['as'], at['92060']['f'], at['92060']['an']), (64.8, 435.59, '7')); self.assertIn('PCO2 by the rebreathing method', at['58320']['d'])
        self.assertEqual((at['94352']['f'], at['94352'].get('as'), at['94352']['an']), ('VF', None, '4')); self.assertEqual([r['c'] for r in data('NL')['rows'] if re.search(r'\bV\.?F\.?$', r['d'])], [])

if __name__ == '__main__': unittest.main()
