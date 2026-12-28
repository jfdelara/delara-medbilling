"""The Northwest Territories tariff: codes that only its Preamble prints (special visits, after hours, BMI, unlisted services), words that belong to the
right code when rows touch, headings that hold others, and the notes a doctor needs to choose between codes that look alike."""
import importlib.util, json, os, re, sys, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', 'provinces', name + '.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
nt, sl = load('nt'), load('second_look')
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'NT.json'), encoding='utf-8') as f: NT = json.load(f)
ROW = {r['c']: {**r, 's': NT['secs'][r['s']], 'h': NT['subs'][r['h']]} for r in NT['rows']}
said = lambda c, k: ' '.join(NT['meta']['notes'][i] for i in ROW[c].get(k, []))

UNLISTED = '''E.14    Unlisted Services
        Provision of a medically necessary service for which there is no service code or
        value in the Insured Services Tariff may be claimed using the code K-500.
        A claim of K-500 will lead to an assessment by the Medical Advisor and decision.
        It is anticipated that the physician submitting a claim of K-500 will also ask.
Types of Services                                                                             30
'''
PREMIUMS = ['''F        Modifiers
Index to Modifiers
F.1      Eligibility for Special Visit Premiums                                       31
F.2      General Practice Special Visit Premiums                                      31
F.1      Eligibility for Special Visit Premiums
         Special visit premiums are based on the time of a request for a service.
F.2      General Practice Special Visit Premiums
         For General Practice, special visit premiums are available, as follows:
      1. When specially called from home or office from 08:00 to 17:00:
         SV-001         $1,095.00
      2. Repeat visit when patient previously seen same day in Emergency or Outpatient
         Department or office:
         SV-002         $35.00
Modifiers                                                                                    31
''', '''F.3      Consultations and Procedures Special Visit Premiums
         For consultations and procedures, special visit premiums may be
         claimed, as follows:
      a. Special visit premium when the service request is placed between 17:00 and
         00:00, for the first service
         only:
         SV-004          $95.00
F.4      Consultations and Procedures After Hours Premiums
      a. After hours premiums may be claimed for the provision of non-elective
         consultations.
      b. The after hours premiums are based on the time of day that an eligible non-
         elective service is initiated, applying the following codes:
                 i.      17:00 to 00:00
                         AH-001           50%
Modifiers                                                                                32
''', '''               ii.    00:00 to 08:00
                      AH-002           75%
F.5     Body Mass Index Premium
        For surgical and anaesthetic services that are performed in the operating room, a
        body mass index (BMI) modifier may be claimed if the BMI exceeds 40. The
        premium is an additional 20% applied to the surgical, anaesthetic, and surgical
        assistant fees, using the code BP-001 for surgical and surgical assisting
        claims.
Modifiers                                                                                 33
''']

class Reader(unittest.TestCase):
    def test_codes_that_only_the_preamble_prints(self):
        got = nt.modifiers(['a page', UNLISTED] + PREMIUMS + ['another page'])
        self.assertEqual({r['c']: (r['f'], r['p']) for r in got}, {'SV-001': (1095.0, 3), 'SV-002': (35.0, 3), 'SV-004': (95.0, 4), 'AH-001': ('50%', 4), 'AH-002': ('75%', 5),
                                                                  'BP-001': ('20%', 5), 'K-500': ('Assessment by the Medical Advisor', 2)})
        by = {r['c']: r for r in got}
        self.assertEqual(by['SV-002']['d'], 'Special visit premium, General Practice: repeat visit when patient previously seen same day in Emergency or Outpatient Department or office')
        self.assertEqual(by['SV-004']['d'], 'Special visit premium when the service request is placed between 17:00 and 00:00, for the first service only')
        self.assertEqual(by['AH-002']['d'], 'After hours premium: eligible non-elective service initiated from 00:00 to 08:00')
        self.assertEqual(by['SV-001']['n'][0], 'For General Practice, special visit premiums are available.'); self.assertIn('eligible non-elective service is initiated', by['AH-001']['n'][1])
        self.assertFalse(any(re.search(r'Modifiers|\b3[0-3]\b', ' '.join([r['d'], *r['n']])) for r in got), 'no page footer in the wording')

    def test_a_preamble_with_other_words_needs_a_person(self):
        changed = [t.replace('if the BMI exceeds 40', 'if the BMI is 35 or more') for t in PREMIUMS]
        with self.assertRaises(ValueError): nt.modifiers([UNLISTED] + changed)
        with self.assertRaises(ValueError): nt.modifiers([UNLISTED.replace('may be claimed using the code K-500', 'is not payable')] + PREMIUMS)

    def test_wording_goes_to_the_code_beside_its_middle(self):
        # EM-012A has six lines and EM-012B three, with no gap between them (page 17 of the tariff)
        lines = [334.7, 344.3, 353.9, 363.5, 373.1, 382.7, 395.6, 404.8, 414.8]
        self.assertEqual(nt.share(lines, [358.5, 404.8]), [0] * 6 + [1] * 3)
        self.assertEqual(nt.share([10, 20, 30], [10, 25]), [0, 1, 1]); self.assertIsNone(nt.share([10], [10, 20]))

    def test_a_heading_stands_in_the_middle_of_its_column(self):
        line = lambda a, b: {'w': [(a, 0, a + 20, 9, 'x'), (b - 20, 0, b, 9, 'y')]}
        self.assertTrue(nt.heading(line(109.8, 290.5), 104.5, 295.7)); self.assertTrue(nt.heading(line(185.2, 215.2), 104.5, 295.7))
        self.assertFalse(nt.heading(line(104.5, 290.5), 104.5, 295.7)); self.assertFalse(nt.heading(line(62.8, 348.7), 104.5, 295.7))

    def test_a_heading_in_smaller_type_right_below_a_larger_one_is_a_part_of_it(self):
        cell = lambda x, y, h, t: [(x + 5 * len(' '.join(t.split()[:i])) + 5 * bool(i), y, x + 5 * len(' '.join(t.split()[:i + 1])), y + h, w) for i, w in enumerate(t.split())]
        middle = lambda y, h, t: cell(196.2 - 2.5 * len(t), y, h, t); page, y = cell(196.2 - 91.7, 60, 8, 'x' * 30 + ' ' + 'x' * 5), 60          # the widest line: the column goes from 104.5 to 287.9
        for l in ('SECTION GS GENERAL SURGERY', '# Breast', 'GS-001 Biopsy', '# Integumentary System', '. Cysts', 'GS-002 One', '. Nail Surgery', 'GS-003 One', '# Lymphatic System', 'GS-004 Biopsy', '. Others', 'GS-005 Any',
                  '. Where the total is $200 or greater,', '| additional benefits for the surgeon are:', 'GS-006 One'):
            kind, text = l.split(' ', 1); y += 10 if kind == '|' else 30
            page += cell(62, y, 7, kind) + cell(104.5, y, 7, text) + cell(330, y, 7, '10.00') if kind.startswith('GS-') else middle(y, 8.1 if kind in ('#', 'SECTION') else 6.8, l if kind == 'SECTION' else text)
        with mock.patch.object(nt, 'words', lambda pdf: [(600, [])] * 55 + [(600, page)]): _, rows, problems = nt.extract('')
        self.assertEqual({r['c']: r['h'] for r in rows}, {'GS-001': 'Breast', 'GS-002': 'Integumentary System › Cysts', 'GS-003': 'Integumentary System › Nail Surgery', 'GS-004': 'Lymphatic System', 'GS-005': 'Others', 'GS-006': 'Others'})
        self.assertEqual({r['s'] for r in rows}, {'Section GS – General Surgery'}); self.assertEqual([p[1:3] for p in problems], [('text without code', 'Where the total is $200 or greater, additional benefits for the surgeon are:')])

    def test_a_low_figure_belongs_to_the_word_before_it(self):
        ws = [(260, 121.2, 270, 128, 'alveolar'), (280, 121.2, 291, 128, 'CO'), (291.1, 124.4, 293.6, 128.9, '2'), (300, 200, 304, 207, '2')]
        self.assertEqual([w[4] for w in nt.subscripts(ws)], ['alveolar', 'CO2', '2'])

class App(unittest.TestCase):
    def test_every_code_the_second_reading_found_is_in_the_app(self):
        self.assertEqual(set(ROW), sl.before('NT')); self.assertEqual(NT['meta']['counts'], {'rows': len(ROW), 'codes': len(ROW), 'skipped': 0})
        self.assertTrue(all(re.match(NT['meta']['codeRe'], c) for c in ROW))

@quoted.from_document(*quoted.NORTHWEST)
class ExamplesFromTheTariff(unittest.TestCase):
    def test_the_eleven_codes_of_the_preamble(self):
        self.assertEqual({c: ROW[c]['f'] for c in ROW if ROW[c]['s'].startswith('Preamble')}, {'SV-001': 95.0, 'SV-002': 35.0, 'SV-003': 95.0, 'SV-004': 95.0, 'SV-005': 125.0, 'SV-006': 95.0,
            'AH-001': '50%', 'AH-002': '75%', 'AH-003': '50%', 'BP-001': '20%', 'K-500': 'Assessment by the Medical Advisor'})
        self.assertIn('hospital visits to Emergency and Outpatient Departments', said('SV-001', 'nt')); self.assertIn('not to both', said('SV-004', 'nt'))
        self.assertEqual(ROW['SV-004']['l'], '32 of the Preamble')

    def test_repaired_names(self):
        self.assertTrue(ROW['EM-012A']['d'].endswith('two or more hours after the initial assessment')); self.assertTrue(ROW['EM-012B']['d'].startswith('Repeat assessment of a patient'))
        for c in ('NP-012', 'NP-012F'):
            self.assertTrue(ROW[c]['d'].startswith('Multidisciplinary team meetings')); self.assertEqual(ROW[c]['h'], 'Monitoring of Advanced Renal Insufficiency or Dialysis')
        self.assertTrue(ROW['DT-020']['d'].endswith('alveolar CO2')); self.assertFalse([c for c, r in ROW.items() if re.match(r'[a-z]', r['d'])])

    def test_hours_and_levels_of_emergency_visits(self):
        for n in range(1, 13):
            c = f'EM-{n:03d}'; level = 'I' * ((n - 1) // 4 + 1)
            self.assertIn('Day 08:00 – 18:00; Evening 18:00 – 24:00; Night 24:00 – 08:00', said(c, 'mt')); self.assertTrue(said(c, 'nt').startswith(f'Level {level} visits'), c)

    def test_a_service_listed_twice_names_the_other_code_and_price(self):
        twins = [c for c in ROW if c.endswith('F') and c[:-1] in ROW]; self.assertEqual(len(twins), 30)
        for c in twins:
            for a, b in ((c, c[:-1]), (c[:-1], c)): self.assertIn(f'also lists this service as {b}, at ${ROW[b]["f"]:,.2f}.', said(a, 'mt'), a)
        self.assertIn('Designated procedure', said('OB-041', 'mt'))      # and the meaning of its (+) stays

    def test_what_stands_above_a_group(self):
        words = 'Under “Procedural Benefits for Surgery”: Where the total surgical benefit is $200 or greater, additional anaesthetic procedural benefits are: AN-008 to AN-024.'
        self.assertEqual([c for c in ROW if words == said(c, 'nt')], [f'AN-{n:03d}' for n in range(8, 25)])
        self.assertEqual([c for c, r in ROW.items() if r['h'].startswith('Integumentary System › ')], [f'GS-{n:03d}' for n in range(28, 67)])
        self.assertEqual([ROW[c]['h'] for c in ('GS-027', 'GS-028', 'GS-041', 'GS-066', 'GS-067', 'DI-001', 'LP-026')], ['Diagnostic Procedures', 'Integumentary System › Verrucae - Keratoses - Naevi', 'Integumentary System › Cysts',
                         'Integumentary System › Nail Surgery', 'Lymphatic System', 'Head', 'Miscellaneous Procedures'])

    def test_the_limit_on_ct_scans(self):
        ct = [c for c, r in ROW.items() if r['h'].startswith('Computerized Tomography')]; self.assertGreater(len(ct), 5)
        for c in ct: self.assertIn('Maximum of 2 CT scans may be claimed per patient per day', said(c, 'mt'))

if __name__ == '__main__': unittest.main()
