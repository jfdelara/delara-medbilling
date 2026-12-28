"""Alberta's three schedules of anaesthetic rates (dentistry, podiatry, podiatric surgery): which files, how the lists are read, the data, and the second reading.
The snippets are lines of the official lists (November 16, 2026). The whole lists are compared with the official PDFs by scripts/alberta_anaesthetic_look.py, which needs them."""
import collections, importlib.util, json, os, re, sys, types, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', file)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
ud, an, look = load('update_data', 'update-data.py'), load('alberta_anaesthetic', 'alberta_anaesthetic.py'), load('alberta_anaesthetic_look', 'alberta_anaesthetic_look.py')
def data(name):
    with open(os.path.join(ROOT, 'site', 'data', name), encoding='utf-8') as f: return json.load(f)
CODES = data('codes.json'); LIST = {c['code']: c for c in CODES if c.get('list')}

HEAD = '''RG111                                 Alberta Health Care Insurance Plan                                   Page %d
                              Schedule Of Anaesthetic Rates Applicable To Podiatry
Generated 2026/11/17                        Part D - Procedure List                              As of 2026/11/16
'''
PROCEDURES = [HEAD.replace('%d', 'i') + '''
         98.0 Incision of skin                                                          7
''', HEAD % 1 + '''
17 OPERATIONS ON CRANIAL AND PERIPHERAL NERVES
  17.4  Cranial or peripheral nerve graft
        Peripheral nerve reconstruction utilizing microsurgical technique
        17.4 AB Minor, single cable  . . . . . . . . . . . . . . . . . . . . . . . . . . . .                  299.71
                               XVII.  OPERATIONS ON SKIN AND SUBCUTANEOUS TISSUE
98 OPERATIONS ON SKIN AND SUBCUTANEOUS TISSUE
  98.0  Incision of skin and subcutaneous tissue
     93.03  Other incision with drainage of skin and subcutaneous tissue
                                                                                                   BASE          ANE
        98.03PA Abscess, subcutaneous  . . . . . . . . . . . . . . . . . . . . . . . . . . .                  113.54
                That for deep ulcers
  98.1  Excision of skin and subcutaneous tissue
        NOTE:  Only one benefit may be claimed per operation.
     98.12  Local excision or destruction of lesion or tissue of skin and
            subcutaneous tissue
Classification: Public
''', HEAD % 2 + '''
                           XVII.  OPERATIONS ON SKIN AND SUBCUTANEOUS TISSUE (cont'd)
98 OPERATIONS ON SKIN AND SUBCUTANEOUS TISSUE (cont'd)
  98.1  Excision of skin and subcutaneous tissue
        NOTE:  Only one benefit may be claimed per operation. (cont'd)
     98.12  Local excision or destruction of lesion or tissue of skin and
            subcutaneous tissue (cont'd)
                                                                                                   BASE          ANE
        98.12AH Excision of soft tissue tumor (subcutaneous) up to 30 minutes of operating
                time . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .                  113.54
       WARTS OR KERATOSES
             NOTE:  1. Items 98.12AJ, 98.12AK and 98.12AL may only be claimed
                       for the following: plantar warts.
        98.12AJ Removal or excision, first lesion  . . . . . . . . . . . . . . . . . . . . .                  113.64
                NOTE:  Maximums apply, refer to Price List.
     98.96  Removal of nail, nailbed, or nailfold
        98.96AB Radical excision . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .                  113.64
99 Procedures not elsewhere classified
  99.0  Ill-defined operations
     99.09  Surgical procedures NOS
        99.09AA Unlisted procedures, Nervous system  . . . . . . . . . . . . . . . . . . . .              By Assess
Classification: Public
''']
AMOUNTS = {'17.4 AB': '299.71', '98.03PA': '113.54', '98.12AH': '113.54', '98.12AJ': '113.64', '98.96AB': '113.64', '99.09AA': None}
def price(code, amount):
    by_time = '''                              ROLE ANEST    Y    Replace Base                 19.13
                              ANU  ANU
                                   1             For Each Call Pay Base At     100%
                                   2-150         For Each Call Increase By    19.13
'''
    return (f'          {code}  0.00       BMI  BMIANE   Y    Increase By                    25%   {7 if code == "98.96AB" else 14}\n'
            + (f'                              ROLE ANE      Y    Replace Base                {amount}\n' if amount else '') + by_time)
PRICES = '''RG121                                 Alberta Health Care Insurance Plan                                   Page 1
''' + ('          ' + '-' * 98 + '\n').join(price(c, a) for c, a in AMOUNTS.items())

def built(medical=(), before=(), **change):
    texts = {'anaes_podiatry_price': PRICES, 'anaes_podiatry_procedure': '\f'.join(PROCEDURES)}; texts.update(change)
    out, notes, remarks = an.entries(texts, ud.parse_price, ud.pages_of, set(medical), before); return {c['code']: c for c in out}, notes, remarks

class Files(unittest.TestCase):
    def test_the_six_files_are_found_in_an_edition_also_with_its_misspelt_name(self):
        names = ['Medical price list as of 16 November 2026', 'Schedule of anaesthetic rates applicable to podiatric surgey - price list as of 16 November 2026',
                 'Schedule of anaesthetic rates applicable to podiatry - procedure list as of 16 November 2026', 'Schedule of anaesthetic rates applicable to dentistry - price list as of 16 November 2026',
                 'Podiatry price list as of 16 November 2026']
        got = an.resources([{'name': n, 'url': f'https://open.alberta.ca/x/{i}.pdf', 'created': 'x'} for i, n in enumerate(names)])
        self.assertEqual([(r['key'], r['file']) for r in got], [('anaes_podiatric_price', '1.pdf'), ('anaes_podiatry_procedure', '2.pdf'), ('anaes_dental_price', '3.pdf')])

    def test_the_files_the_app_links_to_are_the_ones_the_data_was_built_from(self):
        with open(os.path.join(ROOT, 'data-sources.lock.json'), encoding='utf-8') as f: lock = json.load(f)['sources']
        files = {r['key']: r['file'] for r in data('meta.json')['sources']}
        for k in an.LISTS:
            for part in ('price', 'procedure'): self.assertRegex(lock[files[f'{k}_{part}']], '^[0-9a-f]{64}$')

class Reading(unittest.TestCase):
    def test_wording_headings_notes_and_amounts(self):
        got, notes, remarks = built(); say = lambda c: got[c]['desc'].removeprefix('Anaesthetic for podiatry: ')
        self.assertEqual(list(got), ['17.4AB', '98.03PA', '98.12AH', '98.12AJ', '98.96AB', '99.09AA'])
        self.assertEqual(say('17.4AB'), 'Minor, single cable \u2014 Peripheral nerve reconstruction utilizing microsurgical technique')
        self.assertEqual(say('98.12AH'), 'Excision of soft tissue tumor (subcutaneous) up to 30 minutes of operating time \u2014 Local excision or destruction of lesion or tissue of skin and subcutaneous tissue')
        self.assertEqual(say('98.12AJ'), 'Removal or excision, first lesion \u2014 Warts or keratoses'); self.assertEqual(got['98.12AJ']['notes'], 'Maximums apply, refer to Price List.')
        self.assertEqual((got['98.12AJ']['ane'], got['98.12AJ']['base'], got['98.12AJ']['list']), (113.64, None, 'anaes_podiatry'))
        self.assertEqual((got['99.09AA']['ane'], got['99.09AA']['byAssess'], got['98.96AB']['byAssess']), (None, True, False))
        self.assertEqual(got['98.12AJ']['hn'], ['anaes_podiatry 98.1', 'anaes_podiatry Warts or keratoses'])   # a note printed again on the next page is one note
        self.assertEqual(notes['anaes_podiatry 98.1'], ['98.1 Excision of skin and subcutaneous tissue', 'Only one benefit may be claimed per operation.'])
        self.assertEqual(notes['anaes_podiatry Warts or keratoses'][1], '1. Items 98.12AJ, 98.12AK and 98.12AL may only be claimed for the following: plantar warts.')
        self.assertEqual(remarks, ['the schedule of anaesthetic rates applicable to dentistry is not in this edition: its 0 codes stay as they were', 'the schedule of anaesthetic rates applicable to podiatric surgery is not in this edition: its 0 codes stay as they were'])

    def test_a_misprinted_heading_number_is_not_shown_and_a_remark_under_the_code_is(self):
        got = built()[0]['98.03PA']
        self.assertEqual((got['sub'], got['group']), ('98.0 Incision of skin and subcutaneous tissue', '')); self.assertIn('Abscess, subcutaneous (that for deep ulcers)', got['desc'])

    def test_a_category_is_not_read_as_an_amount(self):
        got = built()[0]
        self.assertEqual([got[c]['cat'] for c in ('98.96AB', '98.12AJ')], ['7', '14'])
        self.assertEqual({(m['action'], m['amount']) for c in got.values() for m in c['mods'] if m['code'] == 'BMIANE'}, {('Increase By', '25%')})

    def test_a_missing_list_keeps_its_codes_and_a_code_of_the_medical_list_is_not_overwritten(self):
        old = [{'code': '36.6A', 'list': 'anaes_dental', 'desc': 'Anaesthetic for dentistry: x', 'short': 'Anaesthetic for dentistry: x', 'mods': [['ROLE', 'ANE', 1, 'Replace Base', '291.06', None]]}, {'code': '03.03A', 'desc': 'medical'}]
        got, _, remarks = built(medical=['98.96AB'], before=old)
        self.assertEqual((got['36.6A']['mods'], got['36.6A']['short']), (old[0]['mods'], old[0]['short'])); self.assertNotIn('98.96AB', got); self.assertNotIn('03.03A', got)
        self.assertIn('the schedule of anaesthetic rates applicable to dentistry is not in this edition: its 1 codes stay as they were', remarks)
        self.assertIn('98.96AB is in the medical list and in the schedule of anaesthetic rates applicable to podiatry: the medical one is shown', remarks)

    def test_two_files_that_disagree_are_reported(self):
        remarks = built(anaes_podiatry_price=PRICES.replace('                113.64', '                114.64', 1))[2]
        self.assertIn('98.12AJ: the price list says 114.64, the procedure list 113.64 (schedule of anaesthetic rates applicable to podiatry)', remarks)
        got, _, remarks = built(anaes_podiatry_price=PRICES.replace('98.12AJ', '98.12AZ'))
        for c in ('98.12AJ', '98.12AZ'): self.assertIn(c + ' is in only one of the two files of the schedule of anaesthetic rates applicable to podiatry', remarks); self.assertNotIn(c, got)
        self.assertNotIn('98.12AJ', got['98.96AB']['desc'])   # it isn't taken for a heading either

def boxes(text, left, top):
    """The words of a printed page with their places: a character is 4.8 points wide, a line 9.1 points high."""
    return [(left + 4.8 * m.start(), top + 9.1 * i, m[0]) for i, line in enumerate(text.strip('\n').split('\n')) for m in re.finditer(r'\S+', line)]

class AnotherPrint(unittest.TestCase):
    """The same lists as April 1, 2026 printed them. Some pages have a wider margin and begin a line lower, some codes stand with all their lines one space
    further to the right than the others, a table can go down to the foot, and the letters of the label there are torn apart. Both readings must cope."""
    TOP = '''
 1RG121                              ALBERTA HEALTH CARE INSURANCE PLAN                              Page 16
                            Schedule of Anaesthetic Rates Applicable to Podiatry
  Generated 2026/03/17                       Part D - Price List                           As of 2026/04/01


                              ---------------------- MODIFIER ---------------------
          HSC      BASE RATE  TYPE CODE   EXPLCT ACTION                      AMOUNT   CAT

          --------------------------------------------------------------------------------------------------
          93.49AB  0.00       BMI  BMIANE   Y    Increase By                    25%   8
                              ROLE ANE      Y    Replace Base                226.10
                              ANU  ANU
                                   1             For Each Call Pay Base At     100%
                                   2-150         For Each Call Increase By    18.81
           --------------------------------------------------------------------------------------------------
           95.03AA  0.00       BMI  BMIANE   Y    Increase By                    25%   4
                               ROLE ANE      Y    Replace Base                111.71
                               ANU  ANU
                                    1             For Each Call Pay Base At     100%
'''
    LAST = '                                    2-150         For Each Call Increase By    18.81'
    LABEL = [(20.0, 762.7, 'Cla'), (33.7, 765.8, 'ssi\ufb01cat'), (55.7, 762.7, 'ion:'), (75.4, 762.7, 'Public')]

    def page(self, left): return boxes(self.TOP, left, 34.9) + boxes(self.LAST, left, 761.6)

    def first(self, words):
        out = '<page width="612.0" height="792.0">\n' + ''.join(f'<word xMin="{x:.4f}" yMin="{y:.4f}" xMax="{x + 4.8 * len(t):.4f}" yMax="{y + 6.3:.4f}">{t}</word>\n' for x, y, t in words) + '</page>'
        with mock.patch.object(ud.subprocess, 'run', return_value=types.SimpleNamespace(stdout=out)): text = ud.bbox_text('x.pdf', *ud.BBOX['anaes_podiatry_price'])
        return text, {c: [[m['type'], m['code'], m['amount'], [(k['range'], k['amount']) for k in m.get('calls', [])]] for m in p['mods']] for c, p in ud.parse_price(text).items()}

    def second(self, words):
        block = lambda w: 1 if w in self.LABEL else 0   # PyMuPDF makes a block of its own of the label
        page = types.SimpleNamespace(rect=types.SimpleNamespace(height=792.0), get_text=lambda what: [(x, y, x + 4.8 * len(t), y + 8.2, t, block((x, y, t)), 0, 0) for x, y, t in words])
        codes, odd = look.price_list([page]); return odd, {c: [[r[0], r[1], r[4], [(k[0], k[2]) for k in r[5]]] for r in p['rows']] for c, p in codes.items()}

    WANT = {c: [['BMI', 'BMIANE', '25%', []], ['ROLE', 'ANE', fee, []], ['ANU', 'ANU', '', [('1', '100%'), ('2-150', '18.81')]]] for c, fee in (('93.49AB', '226.10'), ('95.03AA', '111.71'))}

    def test_both_readings_get_every_line_whatever_the_margin_is(self):
        for left in (13.2, 18.0):
            words = self.page(left) + self.LABEL; text, got = self.first(words)
            self.assertEqual(got, self.WANT, left); self.assertEqual(self.second(words), ([], self.WANT), left)
            self.assertNotIn('Public', text); self.assertNotIn('cat', text)

    def test_the_label_is_taken_out_in_the_corner_only(self):
        words = [(20.0, 400.0, 'Classification:'), (100.0, 400.0, 'Public'), (20.0, 765.8, 'Classi\ufb01ca\u019fon:'), (66.1, 765.8, 'Public'), (300.0, 765.8, 'Public'), (30.0, 755.0, 'Public')]
        self.assertEqual(self.first(words)[0].split(), ['Classification:', 'Public', 'Public', 'Public'])

    def test_the_head_of_an_empty_page_on_the_last_line_of_a_list(self):
        got = built(anaes_podiatry_procedure='\f'.join(PROCEDURES).replace('By Assess\n', 'By AssessRG111\n                  Alberta Health Care Insurance Plan                       Page i\n'))
        self.assertEqual(got, built()); self.assertTrue(got[0]['99.09AA']['byAssess'])

    def test_an_amount_that_cannot_be_read_is_reported(self):
        got, _, remarks = built(anaes_podiatry_procedure='\f'.join(PROCEDURES).replace('By Assess\n', 'By As\n'))
        self.assertIn('99.09AA: the end of its line in the procedure list could not be read (schedule of anaesthetic rates applicable to podiatry)', remarks); self.assertIn('99.09AA', got)

    def test_the_second_reading_of_a_procedure_list(self):
        label = [(20.0, 583.6, 'Classi\ufb01ca\u019fon:'), (84.2, 583.6, 'Public')]
        def page(n, text, top):
            words = [(*w, 0) for w in boxes(text.replace('Classification: Public', '').replace('By Assess', 'By AssessRG111'), 23.3, top)] + [(*w, 1) for w in label]
            return types.SimpleNamespace(number=n, rect=types.SimpleNamespace(height=612.0), get_text=lambda what: [(x, y, x + 4.8 * len(t), y + 8.2, t, block, 0, 0) for x, y, t, block in words])
        for top in (25.8, 43.9):
            got, printed = look.procedure_list([page(i, p, top) for i, p in enumerate(PROCEDURES)])
            self.assertEqual({c: (x['amount'], x['assess']) for c, x in got.items()}, {c.replace(' ', ''): (float(a) if a else None, not a) for c, a in AMOUNTS.items()}, top)
            self.assertEqual(got['98.12AH']['at']['98.12'], {'name': 'Local excision or destruction of lesion or tissue of skin and subcutaneous tissue', 'note': ''})   # not the label below it
            self.assertFalse([t for _, t, _ in printed if 'Classi' in t or 'RG111' in t])

class Data(unittest.TestCase):
    @quoted.from_document(*quoted.ALBERTA)
    def test_every_code_of_the_three_lists_is_there(self):
        self.assertEqual(collections.Counter(c['list'] for c in LIST.values()), {'anaes_dental': 220, 'anaes_podiatry': 109, 'anaes_podiatric': 101})
        self.assertEqual((len(CODES), len({c['code'] for c in CODES})), (3524, 3524)); self.assertEqual(data('meta.json')['counts']['codes'], 3524)

    @quoted.from_document(*quoted.ALBERTA)
    def test_amounts(self):
        self.assertEqual({c: LIST[c].get('ane') for c in ('35.0DA', '36.6A', '88.29N', '39.41', '91.36AA', '91.36PA')}, {'35.0DA': 113.64, '36.6A': 291.06, '88.29N': 1471.32, '39.41': 114.8, '91.36AA': 163.48, '91.36PA': 191.51})
        self.assertEqual(sorted(c for c, x in LIST.items() if 'ane' not in x), ['07.53PD', '07.53PE', '07.53PJ', '99.09AA', '99.09AP', '99.09AR', '99.09PP', '99.09PR', '99.09S'])
        for c, x in LIST.items():
            self.assertNotIn('base', x, c); role = {m[1]: m[4] for m in x['mods'] if m[0] == 'ROLE'}
            self.assertEqual(role.get('ANE'), None if 'ane' not in x else f"{x['ane']:.2f}", c); self.assertTrue(role.get('ANEST') == '19.13' or role.get('2ANES') == '22.96' or 'ane' in x, c)   # without an amount: by time (GR 12.5)

    def test_modifiers_are_defined_and_amounts_are_amounts(self):
        known = {(t['type'], c['code']) for t in data('modifiers.json') for c in t['codes']} | {(t['type'], t['type']) for t in data('modifiers.json')}
        for c, x in LIST.items():
            for m in x['mods']: self.assertIn((m[0], m[1]), known, c); self.assertRegex(m[4], r'^([\d,]+\.\d{1,2}|\d+%)?$', c)   # April 2026 printed "18.8" once

    def test_the_wording_says_whose_fee_it_is(self):
        for c, x in LIST.items(): self.assertTrue(x['desc'].startswith(f"Anaesthetic for {an.LISTS[x['list']]}: ") and x['short'].startswith(f"Anaesthetic for {an.LISTS[x['list']]}: "), c)

    @quoted.from_document(*quoted.ALBERTA)
    def test_the_short_names_differ(self):
        same = collections.defaultdict(list)
        for c, x in LIST.items(): same[x['short'].lower()].append(c)
        self.assertEqual([v for v in same.values() if len(v) > 1], [['88.29CA', '88.29DA']])   # the official list prints the same words for both
        self.assertEqual(LIST['36.3D']['short'], 'Anaesthetic for dentistry: Malignant soft tissue, excision of dental lesion of jaw')

    @quoted.from_document(*quoted.ALBERTA)
    def test_the_medical_codes_are_untouched(self):
        medical = {c['code']: c for c in CODES if not c.get('list')}
        self.assertEqual(len(medical), 3094); self.assertEqual((medical['35.0A']['base'], medical['03.04A']['cat']), (69.23, medical['03.04A']['cat'])); self.assertFalse(any('short' in c for c in medical.values()))

class SecondReading(unittest.TestCase):
    def setUp(self):
        self.app = {'36.6A': {'code': '36.6A', 'list': 'anaes_dental', 'desc': 'Anaesthetic for dentistry: Arch bars \u2014 Appliance', 'short': 'Anaesthetic for dentistry: Arch bars', 'ane': 291.06, 'cat': '14', 'notes': 'Sole procedure.',
                              'chapter': '36 Teeth', 'sub': '36.6 Appliance', 'mods': [['ROLE', 'ANE', 1, 'Replace Base', '291.06', None]]}}
        self.price = {'36.6A': {'base': 0.0, 'cat': '14', 'rows': [['ROLE', 'ANE', 1, 'Replace Base', '291.06', []]]}}
        at = {'36': {'name': 'TEETH', 'note': ''}, '36.6': {'name': 'Appliance', 'note': ''}}
        self.lists = {'36.6A': {'text': 'Arch bars', 'note': 'Sole procedure.', 'amount': 291.06, 'assess': False, 'at': at, 'page': 9}}
    def out(self, printed=()): return look.differences('anaes_dental', self.price, self.lists, printed, self.app, {})

    def test_nothing_is_said_when_both_agree(self): self.assertEqual(self.out([(9, 'Arch bars', ''), (9, 'NOTE: Sole procedure.', '')]), [])

    def test_a_missing_and_an_invented_code(self):
        self.app['36.7A'] = dict(self.app['36.6A'], code='36.7A'); self.price['36.8A'] = self.price['36.6A']; out = self.out()
        self.assertIn('36.7A: in the app, not printed (anaes_dental)', out); self.assertIn('36.8A: printed in the price list, not in the app (anaes_dental)', out)

    def test_every_kind_of_difference_is_found_and_begins_with_the_code(self):
        for key, wrong in (('ane', 291.60), ('cat', '4'), ('desc', 'Anaesthetic for dentistry: Arch bar \u2014 Appliance'), ('notes', 'Sole procedures.'), ('sub', '36.6 Appliances'), ('byAssess', True), ('base', 12.0), ('mods', [['ROLE', 'ANE', 1, 'Replace Base', '291.60', None]]), ('short', 'Anaesthetic for dentistry: Arch wires')):
            right = dict(self.app['36.6A']); self.app['36.6A'][key] = wrong; out = self.out(); self.app['36.6A'] = right
            self.assertTrue(out and all(o.startswith('36.6A: ') for o in out), key)

    def test_a_printed_line_that_is_not_in_the_app(self): self.assertEqual(self.out([(9, 'NOTE: Twice a year at most.', '')]), ['page 9 of the procedure list (anaes_dental): a printed line is not in the app:  Twice a year at most.'])

if __name__ == '__main__': unittest.main()
