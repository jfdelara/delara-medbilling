"""Alberta's lettered codes (laboratory E and F, imaging X, radiotherapy Y), its maximum amounts, and the notes printed under headings.
The snippets are lines of the lists of 16 Nov 2026. All of Alberta is compared with the official PDFs by a second, independent
reader, which needs those PDFs: python3 scripts/alberta_second_look.py"""
import importlib.util, json, os, re, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

def load():
    spec = importlib.util.spec_from_file_location('update_data', os.path.join(ROOT, 'scripts', 'update-data.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
ud = load()
def data(name):
    with open(os.path.join(ROOT, 'site', 'data', name), encoding='utf-8') as f: return json.load(f)

PRICE = '''          X 43         45.75  AGE  L13           Increase Base To              130%   T
                              CALL CALL13
                                   1             For Each Call Pay Base At     130%
                                   2-2           For Each Call Pay Base At      65%
                              XRAY CINE     Y    Increase Base To              150%
 Classification: Public\f RG120                              ALBERTA HEALTH CARE INSURANCE PLAN                             Page 744
                                        Schedule of Medical Benefits
  Generated 2026/11/17                       Part C - Price List                           As of 2026/11/16
                              ---------------------- MODIFIER ---------------------
          HSC      BASE RATE  TYPE CODE   EXPLCT ACTION                      AMOUNT   CAT
          X 43    (cont'd)    XRAY STEREO   Y    Increase By                  17.62
          --------------------------------------------------------------------------------------------------
          X 43A        13.14  AGE  L13           Increase Base To              130%   T
                              LVP  ADD      Y    Replace Base                  100%
          --------------------------------------------------------------------------------------------------
          13.99K       86.49  CALL M15                                                V
                                   1-20          For Each Call Pay Base At     100%
                                   MAX                                      1729.80
          --------------------------------------------------------------------------------------------------
          E  1         18.53                                                          T
'''
HEAD = '''RG120                                 ALBERTA HEALTH CARE INSURANCE PLAN                                 Page {n}
                                          Schedule of Medical Benefits
Generated 2026/11/17                        Part B - Procedure List                              As of 2026/11/16
'''
PROCEDURES = '\f' * 5 + HEAD.format(n=1) + '''
                               I.  CERTAIN DIAGNOSTIC AND THERAPEUTIC PROCEDURES

                                                                                                   BASE          ANE
  16.3  Excision or destruction of lesion of spinal cord and spinal meninges

        Thoracic or lumbar laminectomy
        16.3 A  With removal of tumor  . . . . . . . . . . . . . . . . . . . . . . . . . . .   1,659.38       402.18
                NOTE:  Instrumentation may be claimed in addition.
\f''' + HEAD.format(n=2) + '''
                                              DIAGNOSTIC RADIOLOGY

                   NOTE:  1. As stated in G.R. 11.1.1, claims for services in the Diagnostic
                              Radiology section will not be payable unless the physician has
                                   been approved by the CPSA to provide those services.

  Lower extremity

                                                                                                   BASE          ANE
        X 43    Knee . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .      45.75
                NOTE:  May not be claimed in addition to HSCs X 54A and X 54B.

      Skyline or tunnel view of knee
        X 43A   Additional benefit . . . . . . . . . . . . . . . . . . . . . . . . . . . . .      13.14
''' + '\f' + HEAD.format(n=3) + '''
                                              DIAGNOSTIC RADIOLOGY

                   NOTE:  1. As stated in G.R. 11.1.1, claims for services in the Diagnostic
                              Radiology section will not be payable unless the physician has
                                   been approved by the CPSA to provide those services. (cont'd)

  Lower extremity (cont'd)

      Skyline or tunnel view of knee (cont'd)
                                                                                                   BASE          ANE
        X 45    Femur or thigh . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .      39.95
'''
EXPLANATIONS = '\f\f\f' + '''                 RG131                         ALBERTA HEALTH CARE INSURANCE PLAN                      Page 1

                                                        EXPLANATORY CODES                     As of 2026/11/16

                                               ACRONYMS AND SPECIAL PROCESSING CODES

                         RVRSL REVERSAL

                                This is a reversal of a previously assessed item.

                                                       PATIENT REGISTRATION

                         01     NOT REGISTERED

                                We have no record of this person registered with this PHN.
'''

class Readers(unittest.TestCase):
    def test_price_list_reads_lettered_codes_and_goes_on_over_the_page(self):
        P = ud.parse_price(PRICE); self.assertEqual(list(P), ['X43', 'X43A', '13.99K', 'E1'])
        self.assertEqual([P[c]['base'] for c in P], [45.75, 13.14, 86.49, 18.53]); self.assertEqual(P['X43']['display'], 'X 43')
        self.assertEqual([(m['type'], m['code'], m['explicit'], m['amount']) for m in P['X43']['mods']],
                         [('AGE', 'L13', False, '130%'), ('CALL', 'CALL13', False, ''), ('XRAY', 'CINE', True, '150%'), ('XRAY', 'STEREO', True, '17.62')])
        self.assertEqual([m['code'] for m in P['X43A']['mods']], ['L13', 'ADD'])

    def test_the_most_that_all_calls_pay_is_kept(self):
        self.assertEqual([(c['range'], c['amount']) for c in ud.parse_price(PRICE)['13.99K']['mods'][0]['calls']], [('1-20', '100%'), ('MAX', '1729.80')])

    def test_procedure_list_reads_headings_and_their_notes(self):
        P = ud.parse_procedures(PROCEDURES, ud.parse_price(PRICE)); self.assertEqual(list(P), ['16.3A', 'X43', 'X43A', 'X45'])
        self.assertEqual({c: (p['section'], p['sub']) for c, p in P.items() if c[0] == 'X'}, dict.fromkeys(['X43', 'X43A', 'X45'], ('Diagnostic Radiology', 'Lower extremity')))
        self.assertEqual(P['X43']['notes'], 'NOTE: May not be claimed in addition to HSCs X 54A and X 54B.')
        self.assertEqual([p['base'] for p in P.values()], [1659.38, 45.75, 13.14, 39.95]); self.assertEqual(P['16.3A']['ane'], 402.18)
        note = 'NOTE: 1. As stated in G.R. 11.1.1, claims for services in the Diagnostic Radiology section will not be payable unless the physician has been approved by the CPSA to provide those services.'
        for c in ('X43', 'X43A', 'X45'): self.assertEqual(P[c]['above'], [['Diagnostic Radiology', note]], c)   # it counts for every code below, also on the next page

    def test_wording_names_the_heading_it_depends_on(self):
        P = ud.parse_procedures(PROCEDURES, ud.parse_price(PRICE))
        self.assertEqual([ud.wording(c, P[c]) for c in P], ['Thoracic or lumbar laminectomy — With removal of tumor', 'Knee — Diagnostic Radiology - Lower extremity',
                                                             'Skyline or tunnel view of knee — Additional benefit', 'Femur or thigh — Diagnostic Radiology - Lower extremity'])

    def test_a_small_heading_that_nobody_has_read_is_asked_about(self):
        ask = lambda text, known: ud.headings_to_read(ud.parse_procedures(text, ud.parse_price(PRICE)), known); have = {'16.3A', 'X43', 'X43A', 'X45'}
        self.assertEqual(ask(PROCEDURES, have), [])                                                        # X 45 stands below "Skyline or tunnel view" on the next page: read before
        new_code, = ask(PROCEDURES, have - {'X45'}); self.assertRegex(new_code, 'page 3, small heading “Skyline or tunnel view of knee” above X45: ')
        new_heading, = ask(PROCEDURES.replace('Skyline or tunnel view', 'Merchant view'), have); self.assertRegex(new_heading, 'page 2, small heading “Merchant view of knee” above X43A, X45: ')

    def test_explanation_codes_can_be_words(self):
        self.assertEqual([(e['code'], e['title'], e['text'], e['group']) for e in ud.parse_explanatory(EXPLANATIONS)],
                         [('RVRSL', 'REVERSAL', 'This is a reversal of a previously assessed item.', 'Acronyms And Special Processing Codes'),
                          ('01', 'NOT REGISTERED', 'We have no record of this person registered with this PHN.', 'Patient Registration')])

    def test_codes_are_sorted_numbers_first(self):
        self.assertEqual(sorted(['X320', 'E10', 'E1', 'X43A', '98.12J', 'X43', '01.01A', 'E92A'], key=ud.code_key), ['01.01A', '98.12J', 'E1', 'E10', 'E92A', 'X43', 'X43A', 'X320'])


class Data(unittest.TestCase):
    """What must hold for every edition, so no counts of one edition here."""
    @classmethod
    def setUpClass(cls):
        cls.codes = data('codes.json'); cls.by = {c['code']: c for c in cls.codes}; cls.meta = data('meta.json')
        cls.tests = [c for c in cls.codes if c['code'][0].isalpha()]

    def test_laboratory_imaging_and_radiotherapy_codes_are_there(self):
        n = {k: sum(c['code'][0] == k for c in self.tests) for k in 'EFXY'}
        self.assertGreater(n['E'], 300); self.assertGreater(n['X'], 180); self.assertGreaterEqual(n['F'], 1); self.assertGreaterEqual(n['Y'], 1)
        for c in self.tests:
            self.assertRegex(c['code'], r'^[EFXY]\d{1,3}[A-Z]{0,2}$'); self.assertTrue(c['section'], c['code']); self.assertTrue(c.get('desc'), c['code'])
            self.assertTrue(c.get('base') or c.get('byAssess'), c['code']); self.assertTrue(c['plPage'] and c['pricePage'], c['code'])

    def test_every_code_has_wording_and_no_code_is_there_twice(self):
        self.assertEqual([c['code'] for c in self.codes if not c.get('desc')], []); self.assertEqual(len(self.by), len(self.codes))
        self.assertEqual(self.meta['counts']['codes'], len(self.codes))
        self.assertEqual([c['code'] for c in self.codes], sorted(self.by, key=ud.code_key))

    def test_no_page_heading_is_left_in_any_text(self):
        page = re.compile(r"Classification: Public|Generated \d{4}/|\bRG1\d\d\b|ALBERTA HEALTH CARE INSURANCE PLAN +Page|\(cont['’]d\)|As of \d{4}/\d\d/\d\d|(?:\. ){4}")
        found = [(n, x.get('code') or x.get('id')) for n in ('codes', 'rules', 'explanatory') for x in data(n + '.json') if page.search(json.dumps(x, ensure_ascii=False))]
        self.assertEqual(found, []); self.assertIsNone(page.search(json.dumps(self.meta['headingNotes'], ensure_ascii=False)))
        self.assertLess(max(len(c.get('notes', '')) for c in self.codes), 6000)   # 99.09V once held the rest of the document, 86,000 characters

    def test_notes_under_headings_are_all_used_and_all_there(self):
        used = {k for c in self.codes for k in c.get('hn', [])}
        self.assertEqual(used, set(self.meta['headingNotes'])); self.assertGreater(len(used), 20)
        for k, (heading, note) in self.meta['headingNotes'].items(): self.assertTrue(heading and len(note) > 10, k)

    def test_maximum_amounts_are_amounts(self):
        rows = [(c['code'], m[5]) for c in self.codes for m in c.get('mods') or [] if any(r[0] == 'MAX' for r in m[5] or [])]
        self.assertGreater(len(rows), 50)
        for c, calls in rows:   # printed after the calls it limits
            self.assertEqual([r[0] == 'MAX' for r in calls], [False] * (len(calls) - 1) + [True], c); self.assertRegex(calls[-1][2], r'^\d+\.\d\d$', c)

    def test_the_words_used_as_explanation_codes_are_there(self):
        self.assertLessEqual({'INFRC', 'RTRF', 'RVRSL'}, {e['code'] for e in data('explanatory.json')})

if __name__ == '__main__': unittest.main()
