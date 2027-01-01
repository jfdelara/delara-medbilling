"""Manitoba: what the reader (scripts/provinces/mb.py) must get right in the Physician's Manual, checked on the committed data and on small printed
samples. No network and no PDF. Run: python3 -m unittest discover -s tests/pipeline -v"""
import importlib.util, json, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
spec = importlib.util.spec_from_file_location('mb', os.path.join(ROOT, 'scripts', 'provinces', 'mb.py')); mb = importlib.util.module_from_spec(spec); spec.loader.exec_module(mb)
ANESTHESIA = 'Anesthesiology (10)'

class ManitobaData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.D = json.load(open(os.path.join(ROOT, 'site', 'data', 'prov', 'MB.json'), encoding='utf-8'))
        cls.rows = [dict(r, s=cls.D['secs'][r['s']], h=cls.D['subs'][r['h']], note=cls.D['meta']['markNotes'].get(r.get('mk'), '')) for r in cls.D['rows']]
    def shown(self, code, specialty=None):
        """The row the app shows (pickRow in site/js/app.js): the chosen specialty's, else the first of a general section, else the first."""
        rs = [r for r in self.rows if r['c'] == code]
        return next((r for r in rs if r['s'] == specialty), None) or next((r for r in rs if not mb.VISITS.search(r['s'])), rs[0])
    def test_no_imaging_tariff_has_one_fee_called_benefit(self):
        # printed in two columns, TEC and PRO: one of them alone, called "Benefit", is the wrong fee for half of the claims
        self.assertEqual([r['c'] for r in self.rows if re.match('7[01]', r['c']) and re.search('Radiological|Nuclear', r['s']) and isinstance(r.get('f'), float)], [])
    @quoted.from_document(*quoted.MANITOBA)
    def test_an_imaging_tariff_shows_both_fees(self):
        for code, tec, pro in (('7001', 26.3, 13.72), ('7152', 101.7, 61.14), ('7104', None, 35.89)):
            r = self.shown(code); self.assertEqual((r.get('tec'), r.get('pro'), r.get('f')), (tec, pro, None), code)
    @quoted.from_document(*quoted.MANITOBA)
    def test_anaesthetic_units_stand_beside_the_benefit(self):
        self.assertEqual((self.shown('0352')['f'], self.shown('0352')['au']), (84.74, 21.375))
        self.assertGreater(sum('au' in r for r in self.rows), 2600)
        self.assertEqual({r['au'] for r in self.rows if 'au' in r}, {20.0, 21.375, 22.75, 25.5, 26.875})       # the five levels of Section C, Rule 2 d
        self.assertIn('$2.302', self.D['meta']['unitNote'])
    @quoted.from_document(*quoted.MANITOBA)
    def test_tariffs_with_a_mark_five_digits_or_a_percentage(self):
        for code, f in (('8644', 80.0), ('8640', 70.0), ('0583', 1667.01), ('0605', 2074.56), ('40000', 4.13), ('5530', '20%'), ('2727', '30%'), ('8665', 60.29)):
            self.assertEqual(self.shown(code)['f'], f, code)
        self.assertIn('harvesting of bone', self.shown('0583')['note'])
        self.assertTrue(re.match(self.D['meta']['codeRe'], '40000'))
    def test_no_name_is_only_a_word_like_total(self):
        self.assertEqual([(r['c'], r['d']) for r in self.rows if re.fullmatch(r'(?i)(?:total|professional component|technical component|bilateral|unilateral|initial|subsequent|each additional.{0,20})', r['d'])], [])
    @quoted.from_document(*quoted.MANITOBA)
    def test_names_make_sense_on_their_own(self):
        for code, name in (('2472', 'Arteriotomy, for removal of embolus — aorta'), ('0874', 'Femur, intertrochanteric, open reduction'), ('1166', 'Arthrodesis — Shoulder'),
                           ('8813', 'Forced expiration measuring FVC, FEV/1, FEV/1/FVC and MMEFR — repeat after drug administration, add — Professional component'),
                           ('0626', 'Hypertelorism correction, subcranial U osteotomies'), ('8006', 'General Practitioner to psychiatrist telephone consultation — Referring General Practitioner')):
            self.assertEqual(self.shown(code)['d'], name)
        self.assertNotEqual(self.shown('0123')['d'], self.shown('0127')['d'])
    def test_two_amounts_for_one_tariff_are_never_silent(self):
        visits, places = {r['c'] for r in self.rows if mb.VISITS.search(r['s']) and not r['h'].startswith('Section C')}, {}
        for r in self.rows:
            if not r['h'].startswith('Section C'): places.setdefault((r['c'], r['s'] if r['c'] in visits else ''), []).append(r)
        two = {k: rs for k, rs in places.items() if len({(r.get('f'), r.get('tec'), r.get('pro')) for r in rs}) > 1}
        self.assertEqual([k for k, rs in two.items() if not all('amounts for this tariff' in r['note'] for r in rs)], [])
    @quoted.from_document(*quoted.MANITOBA)
    def test_two_amounts_are_named_with_their_pages(self):
        self.assertIn('$75.79 (page A-18) and $74.30 (page A-20)', self.shown('8502', 'Rheumatology Medicine (01-3)')['note'])
        self.assertIn('PRO $61.14 (page T-7)', self.shown('7152')['note'])
    @quoted.from_document(*quoted.MANITOBA)
    def test_the_anaesthetist_sees_units_and_everyone_else_dollars(self):
        r = self.shown('5312', ANESTHESIA); self.assertEqual(r['f'], '30 units'); self.assertIn('$69.06', r['note'])
        r = self.shown('5312'); self.assertEqual(r['f'], 67.71); self.assertIn('Anaesthetists are paid 30 units', r['note'])
        for code, f in (('8550', '72 units'), ('8515', '12 units'), ('8570', '21 units per 15 minutes'), ('2615', '70 units'), ('5557', '75%'), ('8210', 60.04), ('6999', '21.375 units per 15 minutes')):
            self.assertEqual(self.shown(code, ANESTHESIA)['f'], f, code)
        self.assertEqual(self.shown('8210')['fl'], 'per hour')
    @quoted.from_document(*quoted.MANITOBA)
    def test_benefits_set_in_the_text(self):
        for specialty, f in (('Paediatrics (02)', 195.4), ('Obstetrics and Gynaecology (09)', 106.47), ('General Practice (11)', 103.2), (ANESTHESIA, 166.01)): self.assertEqual(self.shown('8416', specialty)['f'], f)
        self.assertEqual(self.shown('8480')['f'], 'Consultation rate')
    @quoted.from_document(*quoted.MANITOBA)
    def test_what_january_2027_changed(self):
        # a supplement that paediatricians may claim too, back to December 1, 2024, and a modifier that no longer asks for a Cell Saver run by the anaesthetist, since November 1, 2026
        self.assertEqual([(r['f'], r['l']) for r in self.rows if r['c'] == '8700' and r['s'] == 'Paediatrics (02)'], [(31.21, 'A-63')]); self.assertEqual(sum(r['c'] == '8700' for r in self.rows), 15)
        r = self.shown('2617', ANESTHESIA); said = [r['d']] + [self.D['meta']['notes'][i] for i in r['nt']]; self.assertEqual((r['f'], [x for x in said if 'Cell Saver' in x]), ('50 units', []))
        self.assertTrue(r['d'].endswith('and with respiratory insufficiency requiring endotracheal intubation'), r['d'])
    def test_the_counts_of_the_manual(self):
        self.assertEqual(self.D['meta']['counts'], {'rows': len(self.rows), 'codes': len({r['c'] for r in self.rows})})
        self.assertGreater(len({r['c'] for r in self.rows}), 3500)

class ManitobaReader(unittest.TestCase):
    def test_marks_around_a_tariff(self):
        for line, code, mark in (('  0583+   Lefort II', '0583', '+'), ('  5312*     Intercostal', '5312', '*'), ('  ~8644   Extended Visit', '8644', ''), ('  40000   Local injections', '40000', '')):
            m = mb.CODE.match(line); self.assertEqual((m[2], m[3]), (code, mark))
        self.assertIsNone(mb.CODE.match('                  1700 to 2359 hours'))
    def test_a_tariff_of_the_index_that_is_not_read_stops_the_build(self):
        index = '\n'.join(f'{n:04d} ............... A-1' for n in range(3000)) + '\n0583 ............... F-4\n4307 ............... C-32'
        pages = [index] + [''] * 40 + ['Visits/Examinations—Internal Medicine (01)\n  0583+   Lefort II .......... 1,667.01', 'Appendices\n  4307   20.000']
        with self.assertRaisesRegex(SystemExit, '0583'): mb.check_index(pages, [{'c': '0001'}])
        mb.check_index(pages, [{'c': '0583'}])
        with self.assertRaises(SystemExit): mb.check_index([''] + pages[1:], [{'c': '0583'}])          # no index at all
    def test_other_words_in_section_c_stop_the_build(self):
        with self.assertRaises(SystemExit): mb.section_c([''] * 101 + ['Anesthesia\nNothing here reads as before.\nC-3     April 1, 2026'], [])
    def test_two_amounts_become_a_note(self):
        rows = [{'c': c, 's': s, 'l': l, 'f': f} for c, s, l, f in (('1595', 'Musculoskeletal System', 'F-19', 455.69), ('1595', 'Musculoskeletal System', 'F-29', 464.8), ('8550', 'Neurology (01-1)', 'A-7', 203.79),
                ('8550', 'Paediatrics (02)', 'A-60', 195.4), ('8869', 'x', 'G-11', 37.14), ('8870', 'x', 'G-11', 61.41), ('8871', 'x', 'G-11', '98. (as printed)'))]
        mb.add_notes(rows, [], 2.302)
        self.assertIn('$455.69 (page F-19) and $464.80 (page F-29). The higher one is exactly 2% more', rows[0]['note']); self.assertEqual(rows[0]['note'], rows[1]['note'])
        self.assertNotIn('note', rows[2]); self.assertIn('$98.55', rows[6]['note'])

if __name__ == '__main__': unittest.main()
