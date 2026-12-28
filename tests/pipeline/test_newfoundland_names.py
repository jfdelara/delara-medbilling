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
        for c, n in SHORT.items(): same[re.sub(r'[^a-z0-9<>½¼¾%+]+', ' ', n.lower()).strip()].append(c); self.assertLessEqual(len(n), 136 if ' / ' in n else 116, c); self.assertEqual(n.count('('), n.count(')'), c)
        self.assertEqual([v for v in same.values() if len(v) > 1], [])

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_short_names_keep_what_is_billed(self):
        for code, name in {'101': 'Consultation · Office', '301': 'Consultation · Hospital In-Patient', '90310': 'Suture of Laceration, up to 5 cm.', '90312': 'Suture of Laceration, up to 5 cm, face, tying of bleeders and/or closure in layers',
            '72630': 'Soft tissue mass, other than neck or limb, interpretation, single mass · Diagnostic Ultrasound', '97390': 'Dilation of stricture, male, dilation under local anaesthetic', '91354': 'Finger, open · Reduction - Dislocations',
            '94232': 'Nasal polyp, Excision under local anaesthetic, multiple (unilateral)', '96130': 'Without resection, adult · Intestinal Obstruction', '650314': 'On-call Health Sciences Centre Urology',
            # the same service in two chapters, with two fees
            '71927': 'Special visit, radiology: Mon–Fri, daytime', '75227': 'Special visit, nuclear medicine: Mon–Fri, daytime', '91212': 'Tenoplasty, each additional (add) · Hand and Wrist', '91640': 'Tenoplasty, each additional (add) · Elbow and Forearm',
            '93684': 'Removal of prosthesis without replacement, listed after “Revision total arthroplasty ankle”', '93702': 'Removal, prosthesis without replacement, listed after “Metatarsophalangeal, multiple”'}.items(): self.assertEqual(SHORT[code], name, code)

    def test_a_short_name_is_true_for_every_listing_of_its_code(self):
        """The schedule lists a code under several specialties and in several places: 401 for out-patients and for the physician on duty in an emergency department, 501 for 16 specialties by telemedicine, and
        139 is an after-hours clinic of a family doctor and an interview by a psychiatrist. A short name that has only the first of them sends the others past their code."""
        words = lambda t: {re.sub(r'(ies|y|es|s)$', '', w) for w in re.findall(r'\w{3,}|\d+', t.lower().replace('-', ' ')) if w not in ('and', 'the', 'for', 'with', 'per')}; checked = 0
        for c, rs in BY.items():
            if len(rs) == 1: continue
            services = [s.split(' · ') for s in SHORT[c].split(' / ')]; last = services[-1][1:]; services = [(s[0], s[1:] or last) for s in services]                      # "A / B · Office": both in the office
            for r in rs:
                said = words(r['d'] + ' ' + NL['subs'][r['h']] + ' ' + NL['secs'][r['s']]) | ({'same', 'visit'} if 'WorkplaceNL' in r['d'] else set())
                place = lambda at: all(any(words(p) <= said for p in h.split(' or ')) for part in at for h in part.split(', '))                                           # "Home or Long-Term Care Facility"
                name = lambda s: words(s) <= said or re.sub(r'\W', '', s.lower()) in re.sub(r'\W', '', r['d'].lower())
                self.assertTrue(any(name(s) and place(at) for s, at in services), f"{c} is called {SHORT[c]!r}, but one of its listings is {r['d']!r} below {NL['subs'][r['h']]!r}"); checked += 1
        self.assertGreater(checked, 500)

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_names_of_codes_with_several_listings(self):
        for code, name in {'401': 'Consultation · Hospital Out-Patient or Emergency', '416': 'Complex assessment · Hospital Out-Patient or Emergency', '501': 'Consultation · Telemedicine', '502': 'Reassessment / Partial assessment · Telemedicine',
            '505': 'Psychotherapy: Individual, per ½ hour · Telemedicine, Psychiatry', '511': 'Psychotherapy: Individual, per ½ hour / Interview with child or adolescent, per ½ hour · Telemedicine',
            '228': 'Comprehensive Geriatric / Specific neurocognitive assessment · Home or Long-Term Care Facility', '102': 'Major medical / Major neurological consultation · Office',
            '139': 'Patients seen in scheduled after hours clinics (add) / Interview with child or adolescent, per ½ hour · Office',
            '290': '“Non-elective” nursing home visit midnight–8 a.m. / Geriatric surcharge for patients 65 years of age and older · Home'}.items(): self.assertEqual(SHORT[code], name, code)

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_conditions(self):
        said = lambda c: [NOTES[i] for i in BY[c][0]['nt']]
        self.assertEqual(said('90370')[-2:], ['(c) 2.5 cm – rest of body', 'The listings are only to be used where the dissection meets the criteria above, whether the advancement involves one or both sides of the wound. '
            'If the wound can be closed in a straight line, 5 cm or less in length, a tissue advancement flap should not ordinarily be required'])
        self.assertEqual(said('94314')[-1], 'Cleft lip reconstruction (95510, 95511, 95512, 95514) is not eligible for payment with 94314'); self.assertTrue(said('75001')[-1].endswith('claims for “computer data manipulation.”'))
        self.assertEqual(said('91984'), ['“Clavicle - no reduction” has no code of its own: visit fee (VF)']); self.assertIn('Single or multiple sites, uni or bilateral (Includes biopsy of each lesion)', said('90266'))
        self.assertTrue(any(t.startswith('Scan B-mode – Implies a two-dimensional') for t in said('72500'))); self.assertFalse(any(t.startswith('A-mode') for t in said('72500')))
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
        entries, blocks = names.read(None, L=[{'p': 1, 'said': [], 'sec': list(sec), 'rows': [line(*r) for r in rows]}]); names.name(entries, self.said.append); self.beside = [(b['after'], b['t']) for b in blocks]; return {r['c']: r['d'] for r in entries}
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

    def test_a_service_without_a_code_and_a_heading_without_codes_are_asked_about(self):
        """The schedule prints "- no reduction ... VF" beside the codes of the other treatments: without a word about it the app would send a doctor to one of those."""
        got = self.names((113, 'Reduction', '', (), True), (113, 'Clavicle', ''), (131, '- no reduction', '', ['VF']), (131, '- open', '91986', ['398.12']), (113, 'Suture', '', (), True, 20), (113, 'Repair', '', (), True, 20), (113, 'Acromion', '91990', ['300.00']))
        self.assertEqual(got, {'91986': 'Clavicle - open (Reduction)', '91990': 'Acromion (Repair)'})
        self.assertEqual(self.beside, [('', ['“Clavicle - no reduction” has no code of its own: visit fee (VF)']), ('91986', ['Suture'])])

class ShortNames(unittest.TestCase):
    def give(self, *rows):
        rows = [{'c': str(i), 'd': d, 'at': list(at)} for i, (d, *at) in enumerate(rows)]; self.left = short.give(rows); return [r['n'] for r in rows]

    def test_codes_that_would_share_a_name_get_the_words_that_differ(self):
        a, b = self.give(('Resection of the tumour of the chest wall for recurrent disease of the ribs, sternum and adjoining soft tissues of the chest - first stage',), ('Resection of the tumour of the chest wall for recurrent disease of the ribs, sternum and adjoining soft tissues of the chest - second stage',))
        self.assertEqual((a, b), ('Resection of the tumour of the chest wall, first stage', 'Resection of the tumour of the chest wall, second stage')); self.assertEqual(self.left, [])
    def test_then_the_heading(self):
        self.assertEqual(self.give(('Tenotomy of flexor tendon', 'Hand', 'Repair'), ('Tenotomy of flexor tendon', 'Foot', 'Repair')), ['Tenotomy of flexor tendon · Hand', 'Tenotomy of flexor tendon · Foot'])
        self.assertEqual(self.give(('Biopsy', 'Hand', 'Excision'), ('Suture', 'Hand', 'Repair')), ['Biopsy · Hand, Excision', 'Suture · Hand, Repair'])                                                  # one word says too little
        self.assertEqual(self.give(('Tenoplasty - 1', 'Hand and Wrist', 'Reconstruction – Tendon'), ('Tenoplasty - single', 'Elbow and Forearm', 'Reconstruction – Tendons')), ['Tenoplasty, 1 · Hand and Wrist', 'Tenoplasty, single · Elbow and Forearm'])      # a reader takes them for one name
        two = ['Partial cystectomy for tumour, with reimplantation of ' + w for w in ('ureter', 'ureters')]; self.assertEqual(self.give(*[(t, 'Bladder', 'Excision') for t in two]), two); self.assertEqual(self.left, [])                       # below the same heading no more can be said
        self.give(('Tenotomy of tendon', 'Hand'), ('Tenotomy of tendon', 'Hand')); self.assertEqual(len(self.left[0]), 2)                    # nothing tells them apart: the build says so
    def test_a_code_listed_twice_says_only_what_both_listings_say(self):
        def one(*listings):
            rows = [{'c': '1', 'd': d, 'at': at, 'say': say} for d, say, *at in listings]; self.assertEqual(short.give(rows), []); self.assertEqual([('n' in r) for r in rows].count(True), 1); return next(r['n'] for r in rows if 'n' in r)
        self.assertEqual(one(('Consultation', 0, 'Telemedicine', 'Dermatology'), ('Consultation', 0, 'Telemedicine', 'Psychiatry')), 'Consultation · Telemedicine')                                 # the place that both have
        self.assertEqual(one(('Consultation', -1, 'Office'), ('Consultation', -1, 'Home')), 'Consultation')                                                                                           # none
        self.assertEqual(one(('Consultation', -1, 'Office'), ('Diagnostic Radiology Consultation', -1, 'Office')), 'Consultation · Office')                                                            # one kind of the same service
        self.assertEqual(one(('Interview with a child', None, 'Office'), ('Add on fee for clinics', None, 'Office'), ('Add on fee for clinics', None, 'Office')), 'Add on fee for clinics / Interview with a child · Office')     # another service; the one with most listings first
        self.assertEqual(one(('Major medical consultation', 0, 'Office'), ('Major neurological consultation', 0, 'Office')), 'Major medical / Major neurological consultation · Office')                # their place and the word they share once
        self.assertEqual(one(('Nursing home visit', 0, 'Facility'), ('Geriatric surcharge', 0, 'Office')), 'Nursing home visit · Facility / Geriatric surcharge · Office')                              # or each has its own
    def test_a_service_that_a_code_shares_with_another_code_is_told_apart(self):
        rows = [{'c': c, 'd': d, 'at': at} for c, d, *at in [('1', 'Individual psychotherapy', 'Telemedicine', 'Family Medicine'), ('1', 'Interview with a child', 'Telemedicine', 'Psychiatry'), ('2', 'Individual psychotherapy', 'Telemedicine', 'Psychiatry')]]
        self.assertEqual(short.give(rows), []); self.assertEqual([r.get('n') for r in rows], ['Individual psychotherapy / Interview with a child · Telemedicine', None, 'Individual psychotherapy · Telemedicine, Psychiatry'])
    def test_no_cut_changes_the_meaning(self):
        long = 'Repair of defect of the anterior abdominal wall '
        for words in ('with or without insertion of a prosthetic mesh', 'Saturdays, Sundays or Statutory Holidays after midnight'):
            n = self.give((long + words,), (long + 'by laparoscope',))[0]; self.assertNotRegex(n, r'(with|or|Saturdays|Sundays)$')
    def test_punctuation_does_not_make_two_names(self): self.assertNotEqual(*[re.sub(r'\W+', ' ', n).strip() for n in self.give(('Laceration - up to 5 cm.', 'Skin'), ('Laceration - up to 5 cm', 'Face'))])

if __name__ == '__main__': unittest.main()
