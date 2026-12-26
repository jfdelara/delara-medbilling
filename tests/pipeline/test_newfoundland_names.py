"""Newfoundland and Labrador: what a code is for. The schedule prints "- open" or "Subsequent" below the words it belongs to, so nl_names.py reads the place of every
word on the page and gives each code its whole name and its conditions; row_names.py makes the short name for a list of results, a different one for every code.
The amounts are not touched by either (second_look.py and spotcheck.py compare those with the document)."""
import collections, importlib.util, json, os, re, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); HERE = os.path.join(ROOT, 'scripts', 'provinces')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + '.py')); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
names, short = load('nl_names'), load('row_names')
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'NL.json'), encoding='utf-8') as f: NL = json.load(f)
with open(os.path.join(HERE, 'nl_remarks.json'), encoding='utf-8') as f: REMARKS = json.load(f)
NOTES, BY = NL['meta']['notes'], collections.defaultdict(list)
for r in NL['rows']: BY[r['c']].append(r)
SHORT = {r['c']: r['n'] for r in NL['rows'] if 'n' in r}

class TheApp(unittest.TestCase):
    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_names_as_read_on_the_pages(self):
        for code, name in {
            '101': 'Consultation (Office)', '54254': 'Exchange transfusions - multiple (Blood Transfusions)', '84500': 'Osteotomy, with “Interpositional Graft” - using bone',
            '91354': 'Finger - open (Hand and Wrist: Reduction - Dislocations)', '91352': 'Finger - closed - each additional (add) (Hand and Wrist: Reduction - Dislocations)',      # "- open" stands a little to the right of "- closed", not below it
            '98184': 'Craniotomy plus removal - infratentorial (Brain: Spontaneous Intracerebral Haemorrhage)', '96722': 'Herniotomy - Inguinal or femoral - single (Abdomen, Peritoneum and Omentum: Repair)',
            '98048': 'Adrenalectomy or exploration - bilateral, with or without oophorectomy (Parathyroid, Thymus and Adrenal Glands: Excision)',                                          # "Adrenalectomy or exploration, unilateral" above it
            '97396': 'Dilation of urethra, female - dilation under general anaesthetic (Manipulation)', '75075': 'Single site (listed after “Bone marrow scintigraphy”) (Hematopoietic System)'}.items():
            self.assertIn(name, {r['d'] for r in BY[code]}, code)

    def test_no_name_is_a_fragment(self):
        for r in NL['rows']: self.assertRegex(r['d'], r'^[^\s–-].*[^\s,;:–-]$', r['c']); self.assertNotRegex(r['d'], r'  |…{2}|\badd$(?<!Management add)|[a-z]- [a-z]{3,}(?<!and)(?<!or) ', r['c'])

    def test_every_code_has_a_short_name(self):
        named = [r for r in NL['rows'] if 'n' in r]; self.assertEqual(len(named), len(BY)); self.assertEqual({r['c'] for r in named}, set(BY))
        for r in named:                                                                                    # it stands on the row whose name the app shows for the code
            n = collections.Counter(q['d'] for q in BY[r['c']]); self.assertEqual(r['d'], max(n, key=lambda d: n[d]), r['c'])

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_no_two_codes_share_a_short_name(self):
        """In a later edition the build names such codes ("NL: these codes have the same short name"), and that does not stop its fees."""
        same = collections.defaultdict(list)
        for c, n in SHORT.items(): same[re.sub(r'[^a-z0-9<>½¼¾%+]+', ' ', n.lower()).strip()].append(c); self.assertLessEqual(len(n), 116, c); self.assertEqual(n.count('('), n.count(')'), c)
        self.assertEqual([v for v in same.values() if len(v) > 1], [])

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_short_names_keep_what_is_billed(self):
        for code, name in {'101': 'Consultation · Office', '301': 'Consultation · Hospital In-Patient', '90310': 'Suture of Laceration, up to 5 cm.', '90312': 'Suture of Laceration, up to 5 cm, face, tying of bleeders and/or closure in layers',
            '72630': 'Soft tissue mass, other than neck or limb, interpretation, single mass · Diagnostic Ultrasound', '97390': 'Dilation of stricture, male, dilation under local anaesthetic', '91354': 'Finger, open · Reduction - Dislocations',
            '94232': 'Nasal polyp, Excision under local anaesthetic, multiple (unilateral)', '96130': 'Without resection, adult · Intestinal Obstruction', '650314': 'On-call Health Sciences Centre Urology'}.items(): self.assertEqual(SHORT[code], name, code)

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_conditions(self):
        said = lambda c: [NOTES[i] for i in BY[c][0]['nt']]
        self.assertEqual(said('90370')[-2:], ['(c) 2.5 cm – rest of body', 'The listings are only to be used where the dissection meets the criteria above, whether the advancement involves one or both sides of the wound. '
            'If the wound can be closed in a straight line, 5 cm or less in length, a tissue advancement flap should not ordinarily be required'])
        self.assertEqual(said('94314')[-1], 'Cleft lip reconstruction (95510, 95511, 95512, 95514) is not eligible for payment with 94314'); self.assertTrue(said('75001')[-1].endswith('claims for “computer data manipulation.”'))
        used = {i for r in NL['rows'] for i in r.get('nt', [])}; self.assertEqual(used - set(range(len(NOTES))), set()); self.assertGreater(len(used), 390)
        for i in used: self.assertRegex(NOTES[i], r'^\S.*\S$|^\S$'); self.assertNotRegex(NOTES[i], r'^Notes?\b *:|  |\\u|\uf0b7')

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_the_remarks_that_were_read_belong_to_codes_of_the_app(self):
        self.assertGreater(len(REMARKS), 160)
        for q in REMARKS:
            codes = q['codes'].split() + [c for k in ('also', 'only') for v in q.get(k, {}).values() for c in v.split()]; self.assertEqual([c for c in codes if c not in BY], [], q['begins']); self.assertLessEqual(set(q), {'below', 'begins', 'codes', 'also', 'only', 'drop', 'text'})

class ThePage(unittest.TestCase):
    """nl_names.read() with pages made by hand: (x, words, code, amounts, bold, gap above)"""
    def names(self, *rows, sec=('SURGICAL PROCEDURES', 'OPERATIONS ON THE BRAIN')):
        def line(x, text, code='', v=(), bold=False, gap=10.3):
            w = []
            for t in text.split(): w.append((x, x + 5 * len(t), t)); x += 5 * len(t) + 3
            return {'gap': gap, 'code': code, 'w': w, 'bold': bold, 'v': list(v)}
        entries, blocks = names.read(None, L=[{'p': 1, 'said': [], 'sec': list(sec), 'rows': [line(*r) for r in rows]}]); names.name(entries, self.said.append); return {r['c']: r['d'] for r in entries}
    def setUp(self): self.said = []

    def test_a_dash_belongs_to_the_words_left_of_it(self):
        got = self.names((113, 'Hand', '', (), True), (113, 'Finger - closed - 1', '91350', ['57.50']), (187, '- each additional add', '91352', ['10.25']), (149, '- open', '91354', ['196.50']), (113, 'Thumb', '91360', ['20.00']))
        self.assertEqual([got[c].split(' (Brain')[0] for c in ('91350', '91352', '91354', '91360')], ['Finger - closed - 1 (Hand)', 'Finger - closed - each additional (add) (Hand)', 'Finger - open (Hand)', 'Thumb (Hand)'])

    def test_a_heading_names_the_codes_below_it_until_the_next(self):
        got = self.names((113, 'Excision', '', (), True), (113, 'Tumour of the skull', ''), (131, '- small', '98001', ['10.00']), (131, '- large', '98002', ['20.00']), (113, 'Repair', '', (), True, 20), (113, 'Skull plate', '98003', ['30.00']))
        self.assertIn('Tumour of the skull - large', got['98002']); self.assertNotIn('Tumour', got['98003']); self.assertIn('Repair', got['98003'])

    def test_a_line_printed_differently_is_reported_and_left_as_printed(self):
        got = self.names((113, 'Removal of the prosthesis only', '90984', ['30.00'])); self.assertIn('Removal of the prosthesis only', got['90984']); self.assertIn('90984 is printed differently now', self.said[0])
        self.said.clear(); self.assertIn('Wrist - total', self.names((113, 'Removal only', '90984', ['30.00']))['90984']); self.assertEqual(self.said, [])

class ShortNames(unittest.TestCase):
    def give(self, *rows):
        rows = [{'c': str(i), 'd': d, 'at': list(at)} for i, (d, *at) in enumerate(rows)]; self.left = short.give(rows); return [r['n'] for r in rows]

    def test_codes_that_would_share_a_name_get_the_words_that_differ(self):
        a, b = self.give(('Resection of the tumour of the chest wall for recurrent disease of the ribs, sternum and adjoining soft tissues of the chest - first stage',), ('Resection of the tumour of the chest wall for recurrent disease of the ribs, sternum and adjoining soft tissues of the chest - second stage',))
        self.assertEqual((a, b), ('Resection of the tumour of the chest wall, first stage', 'Resection of the tumour of the chest wall, second stage')); self.assertEqual(self.left, [])
    def test_then_the_heading(self):
        self.assertEqual(self.give(('Tenotomy of flexor tendon', 'Hand', 'Repair'), ('Tenotomy of flexor tendon', 'Foot', 'Repair')), ['Tenotomy of flexor tendon · Hand', 'Tenotomy of flexor tendon · Foot'])
        self.assertEqual(self.give(('Biopsy', 'Hand', 'Excision'), ('Suture', 'Hand', 'Repair')), ['Biopsy · Hand, Excision', 'Suture · Hand, Repair'])                                                  # one word says too little
        self.give(('Tenotomy of tendon', 'Hand'), ('Tenotomy of tendon', 'Hand')); self.assertEqual(len(self.left[0]), 2)                    # nothing tells them apart: the build says so
    def test_no_cut_changes_the_meaning(self):
        long = 'Repair of defect of the anterior abdominal wall '
        for words in ('with or without insertion of a prosthetic mesh', 'Saturdays, Sundays or Statutory Holidays after midnight'):
            n = self.give((long + words,), (long + 'by laparoscope',))[0]; self.assertNotRegex(n, r'(with|or|Saturdays|Sundays)$')
    def test_punctuation_does_not_make_two_names(self): self.assertNotEqual(*[re.sub(r'\W+', ' ', n).strip() for n in self.give(('Laceration - up to 5 cm.', 'Skin'), ('Laceration - up to 5 cm', 'Face'))])

if __name__ == '__main__': unittest.main()
