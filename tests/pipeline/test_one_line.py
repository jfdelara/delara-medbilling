"""Printed lines put together to one text. Until December 2026 about seventy texts of the lists had a blank where the document only begins a new line ("post- operative",
"adoles- cence", "634- 638"), and a few had a sign that most devices show as an empty box. oneline.py joins the lines the same way for every list."""
import glob, json, os, re, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'provinces')); from oneline import on, raised; from bulletins import touching   # noqa: E402
def data(name):
    with open(os.path.join(ROOT, 'site', 'data', name), encoding='utf-8') as f: return json.load(f)
def region(name):
    """{code: [its names, notes and rules in the list]}"""
    d = data(f'prov/{name}.json'); out = {}
    for r in d['rows']: out.setdefault(r['c'], []).extend([r['d'], r.get('u', '')] + [d['meta']['notes'][i] for k in ('nt', 'mt') for i in r.get(k, [])])
    return out


class TheRule(unittest.TestCase):
    def test_what_is_divided_at_the_end_of_a_line_comes_together(self):
        for a, b, one in [('the first three days of post-', 'operative care', 'the first three days of post-operative care'), ('ectopic pregnancy (634-', '638)', 'ectopic pregnancy (634-638)'),
                          ('paid for pre-and/', 'or post-operative care', 'paid for pre-and/or post-operative care'), ('tissue oxygen concentrations', '/saturations', 'tissue oxygen concentrations/saturations'),
                          ('maximum duration—', 'ninety (90) minutes', 'maximum duration—ninety (90) minutes')]: self.assertEqual(on(a, b), one)

    def test_two_words_stay_two_words(self):
        for a, b in [('Benefit includes', 'visit'), ('paid as pre-', 'and post-operative care'), ('one or more sites, uni-', 'or bilateral'), ('Sigmoidoscopy -', 'with biopsy'), ('Consultation –', 'in hospital'), ('forty (40)', '- each additional')]:
            self.assertEqual(on(a, b), a + ' ' + b)
        self.assertEqual(on('', 'Visit'), 'Visit')

    def test_pieces_that_touch_are_one_word(self):
        self.assertEqual([t for *_, t in touching([(75.0, 86.2, 'Ex'), (86.2, 113.1, 'ceeds'), (115.6, 160.3, 'maximum')])], ['Exceeds', 'maximum'])
        self.assertEqual([t for *_, t in touching([(75.0, 85.1, '11'), (85.2, 92.0, 'th'), (94.6, 130.0, 'Avenue')])], ['11th', 'Avenue'])
        self.assertEqual([t for *_, t in touching([(75.0, 95.0, 'Visit'), (95.0, 160.0, '........'), (161.0, 180.0, '49.62')])], ['Visit', '........', '49.62'])

    def test_raised_letters_stay_with_their_number(self):          # Manitoba's manual of January 2027 prints "st" a hair's breadth away from "1"
        for a, b in [('to obtain 1 st pathological evaluation ..... 523.71', 'to obtain 1st pathological evaluation ..... 523.71'), ('2 nd, 3 rd, 4 th and 21 st', '2nd, 3rd, 4th and 21st')]: self.assertEqual(raised(a), b)
        for same in ('11 stitches', '2 ndash', '1 day', '4 the', '3 St. Boniface', '5 TH'): self.assertEqual(raised(same), same)


class TheApp(unittest.TestCase):
    @quoted.from_document(*quoted.ALBERTA)
    def test_alberta(self):
        codes = {c['code']: c for c in data('codes.json')}
        for c, words in {'03.01R': 'advice or follow-up where', '03.05JB': 'discussions post-procedure with', '03.08NZ': 'by a non-radiologist physician', '08.19CW': 'ongoing multi-disciplinary team', '97.43': 'post-mastectomy'}.items():
            self.assertIn(words, codes[c]['notes'])
        self.assertIn('neuro- ophthalmology', codes['03.08H']['desc'])          # printed so, inside a line

    @quoted.from_document(*quoted.DIAGNOSES)
    def test_diagnoses(self):
        notes = {i['code']: i['excl'] for i in data('icd9.json')}          # this list divides words between two syllables: no hyphen stays
        for c, words in {'311': 'childhood and adolescence, with', '429': 'due to hypertension (402.-)', '655.5': 'drug administration (656.3)', '719.8': "{Costen's Syndrome}", '276.9': '(634-638 with fourth', '299.9': '(295.0-295.8)', '650': '(669.5-669.7)'}.items():
            self.assertIn(words, notes[c])

    @quoted.from_document(*quoted.MANITOBA)
    def test_manitoba(self):
        said = region('MB')
        for c, words in {'8667': 'minimum of forty-five (45) minutes', '5898': 'immunotherapy pre-nephrectomy, and', '5871': 'post-operative care', '8582': 'duration—ninety (90)', '8700': 'vii. Senile dementia, presenile dementia viii. Child psychoses'}.items():
            self.assertTrue(any(words in t for t in said[c]), c)

    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_saskatchewan(self):
        said = region('SK')
        for c, words in {'272D': 'concentrations/saturations', '272L': 'cholecystectomy/choledochoscopy', '55D': '55D-57D is billable', '61S': 'is insured when: • The deformity'}.items(): self.assertTrue(any(words in t for t in said[c]), c)
        codes = {i['c']: i['x'] for i in data('expl/SK.json')['items']}; self.assertTrue(codes['VH'].startswith('Exceeds maximum')); self.assertIn('2130 11th Avenue', codes['AR'])

    def test_saskatchewan_newsletters(self):          # printed once: a new edition doesn't change them
        said = {(i['id'], e.get('c')): e['x'] for i in data('bull/SK.json')['items'] for e in i.get('ch', [])}
        self.assertTrue(said['news60', '350D'].endswith('kidney transplant follow-up use 308R')); self.assertTrue(said['news56', '483L'].endswith('2nd to 5th polyp'))

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_newfoundland(self):
        said = region('NL')
        for c, words in {'58040': 'FEV/FVC, V30, V25)', '58220': 'ventilation, VO2, VCO2, BP, ECG', '54060': 'the In-Hospital Diagnostic'}.items(): self.assertTrue(any(words in t for t in said[c]), c)

    @quoted.from_document(*quoted.NORTHWEST)
    def test_northwest(self):
        said = region('NT'); self.assertIn('sub-fascial ligation', said['GS-087'][0]); self.assertIn('metatarsal-phalangeal, or', said['OR-287'][0])

    def test_no_sign_of_a_type_that_only_the_document_has(self):
        for f in glob.glob(os.path.join(ROOT, 'site', 'data', '**', '*.json'), recursive=True):
            with open(f, encoding='utf-8') as g: found = re.findall(r'.{0,30}[\ue000-\uf8ff\ufffd].{0,20}', g.read())
            self.assertEqual(found, [], os.path.relpath(f, ROOT))


if __name__ == '__main__': unittest.main()
