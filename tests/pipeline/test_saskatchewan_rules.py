"""Saskatchewan: the rules that the schedule prints above, between and below its codes. Until December 2026 the app said only the remarks right below a code: not what a visit includes,
not that hospital care after an operation is part of the surgical fee, nor which operations count as medium complexity for an anesthetic. sk_notes.py brings each text, in the words of the
schedule, to every code it is about; notes.py reads the schedule a second time with another program. Codes and amounts are not touched."""
import collections, importlib.util, json, os, re, sys, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', 'provinces', name + '.py')); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
sk, second = load('sk'), load('notes'); notes = sk.sk_notes
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'SK.json'), encoding='utf-8') as f: SK = json.load(f)
TEXTS = SK['meta']['notes']
AT, ROW = collections.defaultdict(list), {}
for r in SK['rows']: ROW[r['c']] = r; AT[r['c']] += [TEXTS[i] for i in r.get('nt', [])]
WHERE = re.compile(r'^(?:Below (\d+[A-Z])|Under “(.*?)”|On page (\d+)(?:, “.*?”)?): ')


class TheApp(unittest.TestCase):
    maxDiff = None

    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_rules_as_read_on_the_pages(self):
        for code, begin in {
            # its own remarks, then what stands above it
            '3B': ['a) pertinent family history; b) patient history;', 'Visit age supplement for patients 55 years of age and older: 1. These supplements'],
            '27K': ['Under “Hospital Care – Payable on the day of admission”: Hospital care is billable by the physician responsible', 'Under “Hospital Care – Payable on the day of admission”: Post-operative hospital care is included in the surgical fee',
                    'Under “Hospital Care – Payable on the day of admission”: Hospital care may be billed for short term acute care', 'Under “Hospital Care – Payable on the day of admission”: Physicians may not use hospital care to cover'],
            '453L': ['(Considered an inclusion when performed same day as 448L or 408L).', 'Under “Endoscopy”: 1. Base fees include full endoscopic exam with or without biopsies. 2.'],
            # a rule at the foot of a table names its codes, or stands below the last of them
            '880L': [], '175L': ['Below 180L: a) *If saphenous vein graft - add 769L. b) Unlisted'], '684N': ['Codes 684N and 685N are for removal of lesions', 'Below 685N: For excision of malignant skin lesions with skin graft'],
            # of three rules on scars and one on keloids each code gets its own; the keloids are injected in another section
            '290N': ['On page 246: Revision of scars due to trauma, disease, or surgery is insured.'], '292N': ['On page 246: Revision of scars due to trauma', 'On page 247: Scar revision is insured if scars cause a functional disability'],
            '120F': ['Note: See Section N', 'On page 247: 2. The injection of keloids is only insured when symptomatic'],
            # a table with crosses, for the codes that say "large bone", "long bone"
            '93M': ['On page 225: Classification of Bones for Payment Purposes: Long: Clavicle, Humerus, Radius, Ulna, Femur, Tibia, Fibula. Short: Metacarpals'], '126M': [],
            # a table of operations that a second surgeon may bill: at the rule all of them, at each of them that it is one
            '57K': ['On page 182, “Codes for optional billing of 332J or 333J, 334J”: 1. The following procedures, because of their complexity, may require the services of two'],
            '102K': [], '60C': [], '39R': []}.items():
            self.assertEqual([n[:len(b)] for n, b in zip(AT[code], begin)], begin, code); self.assertEqual(len(AT[code]), len(begin), code)

    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_what_counts_as_low_medium_and_high_complexity(self):
        for code in ('500H', '501H', '502H', '503H', '504H', '505H'):
            said = [WHERE.sub('', n) for n in AT[code]]
            self.assertEqual([n[:9] for n in said[-7:]], ['1. HEAD L', '2. NECK M', '3. THORAX', '4. SPINE ', '5. ABDOME', '6. PERINE', '7. EXTREM'], code)
            self.assertIn('d) Low complexity cases lasting longer than 90 minutes but less than 4 hours.', said[-8]); self.assertIn('C. High Complexity: a) All multiple trauma cases lasting longer than 4 hours.', said[-8])
        self.assertNotIn('1. HEAD', ' '.join(AT['506H'] + AT['580H']))

    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_a_rule_reaches_its_codes_and_no_other(self):
        def having(words): return sorted((c for c, said in AT.items() if any(words in n for n in said)), key=lambda c: (c[-1], int(c[:-1])))
        self.assertEqual(having('Herniotomy with orchidopexy, only the larger fee'), ['262L', '263L']); self.assertEqual(having('Codes 281L to 284L only apply'), ['281L', '282L', '283L', '284L'])
        self.assertEqual(having('BMI supplements are not payable to the surgical assistant'), ['180M', '580N', '580P', '581P', '580R'])
        self.assertEqual(having('Classification of Bones'), ['93M', '94M', '95M', '96M', '100M', '101M', '103M', '104M', '124M', '125M'])
        self.assertLessEqual(set('JKLMNPR'), {c[-1] for c in having('may require the services of two specialist surgeons')})

    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_names_headings_and_conditions_that_were_wrong(self):
        place = lambda code: SK['subs'][ROW[code]['h']]; said = lambda code: [TEXTS[i] for i in ROW[code].get('mt', [])]
        self.assertTrue(place('126P').startswith('Gynecology › Cervix and Uterus › Hysterectomy -- laparoscopic or laparoscopic assisted'))          # its heading is not in bold: it stood below "Hysterectomy – open"
        for code in ('122P', '123P', '124P', '125P'): self.assertTrue(place(code).startswith('Gynecology › Cervix and Uterus › Hysterectomy – open'), code)
        self.assertRegex(ROW['131V']['d'], r'from the following menu add: - Acetaminophen - Albumin .* - Uric Acid|from the following menu add: - Acetaminophen - Albumin '); self.assertEqual(ROW['131V']['d'].count(' - '), 31)
        for code in ('8K', '14K'): self.assertIn('8K and 14K are billable on the date that the approval is granted', ' '.join(said(code)), code)
        self.assertIn('CT guided', ROW['102K']['d']); self.assertRegex(' '.join(said('14B')), r'^\* .*@ Payment approved for physicians with additional post-graduate training/qualifications .+: .+')

    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_the_rules_tab_links_what_holds_for_many_codes(self):
        self.assertEqual([(r['p'], r['t']) for r in SK['rules'] if r['g'] == 's' and r['t'].startswith('Section ')], [
            (87, 'Section A – Pediatric Age Supplement for Procedural Fees'), (88, 'Section A – Pediatric Visit Age Supplement for patients 0 to 5 years of age'), (88, 'Section A – Specialist Visit Supplement for patients 65 years of age and older'),
            (89, 'Section A – Out-of-Hours Premiums'), (91, 'Section A – After-Hours-Clinic Premium For General Practitioners'), (92, 'Section A – Emergency Room Coverage'),
            (164, 'Section H – Anesthesia Categories by Surgical Procedure'), (225, 'Section M – Classification of Bones for Payment Purposes'), (246, 'Section N – Surgery of Appearance')])

    def test_a_rule_reads_like_a_sentence(self):
        for said in AT.values():
            for at, n in enumerate(said):
                self.assertNotRegex(WHERE.sub('', n), r'^\W*$|\.{4}|\s{2}|\s[.,;](?:\s|$)|\bPage \d+\b.*\b20\d\d\b', n[:80])
                if at or len(said) > 1 or WHERE.match(n): self.assertRegex(n, r'[.!?:;]["”)\]]*$|: \[\d+ codes, this one among them\]$', n[:80])          # a remark that stands alone at its code may end as it is printed

    def test_no_text_is_lost_or_said_twice(self):
        self.assertEqual({i for r in SK['rows'] for i in r.get('nt', []) + r.get('mt', [])}, set(range(len(TEXTS)))); self.assertEqual(len(TEXTS), len(set(TEXTS)))
        twice = [r['c'] for r in SK['rows'] if len({second.letters(second.OURS.sub('', TEXTS[i])) for i in r.get('nt', [])}) < len(r.get('nt', []))]; self.assertEqual(twice, [])

    def test_the_codes_and_pages_that_it_names_are_in_the_list(self):
        pages = [r['p'] for r in SK['rows']]
        for code, said in AT.items():
            for m in filter(None, map(WHERE.match, said)):
                if m[1]: self.assertEqual(ROW[m[1]]['s'], ROW[code]['s'], (code, m[0]))
                if m[2]: self.assertIn(m[2], SK['subs'][ROW[code]['h']], code)
                if m[3]: self.assertLessEqual(min(pages), int(m[3])); self.assertLessEqual(int(m[3]), max(pages))


def page(section, *lines):
    """A printed page made by hand: '10M a service' (with its amounts), '= a heading' (bold), '. a text without a code'."""
    out = [(93, 60, 60, True, 'S E C T I ON'), (170, 60, 100, True, section), (410, 60, 40, True, 'Specialist'), (470, 60, 40, True, 'General'), (470, 60, 50, True, 'Practitioner')]
    for y, l in enumerate(lines, 4):
        kind, text = l.split(' ', 1); code = kind if kind[0].isdigit() else ''
        out += [(40, 20 * y, 5 * len(code), False, code), (93, 20 * y, 5 * len(text), kind == '=', text)] + ([(410, 20 * y, 30, False, '$10.00'), (470, 20 * y, 30, False, '$9.00')] if code else [])
    return out


class TheReader(unittest.TestCase):
    """sk.read() and sk_notes.add() with pages made by hand and a table of their own."""
    def rules(self, table, *pages, heads=()):
        log = []
        with mock.patch.object(notes, 'TABLE', '\n'.join(table) or '# M'), mock.patch.object(notes.sk_heads, 'TABLE', [notes.sk_heads.entry(h) for h in heads]): rows = sk.read([[]] * sk.FIRST + list(pages), log)
        return {r['c']: r.get('rules', []) for r in rows if r.get('rules')}, log, {r['c']: r['n'] for r in rows if r['n']}

    CASTS = page('M – Orthopedic Surgery', '10M Arm', '= Casts', '. Casts are paid once.', '11M Leg', '12M Hip', '. It is billed once.', '= Braces', '13M Knee')
    def test_only_the_table_knows_what_a_rule_is_about(self):
        got, log, own = self.rules([], self.CASTS); self.assertEqual((got, log, own), ({}, ['SK: sk_notes.py: page 61 of the PDF: which codes is this about? "Casts are paid once."'], {'12M': ['It is billed once.']}))
        for says, want in {'below': {'11M': 'Under “Casts”: ', '12M': 'Under “Casts”: '}, 'rest': {'11M': 'Under “Casts”: ', '12M': 'Under “Casts”: ', '13M': 'On page 61: '}, '-': {},
                           'section': {'10M': 'On page 61: ', '11M': 'Under “Casts”: ', '12M': 'Under “Casts”: ', '13M': 'On page 61: '}, '10-11': {'10M': 'On page 61: ', '11M': 'Under “Casts”: '}}.items():
            got, log, own = self.rules(['# M', 'Casts are paid = ' + says], self.CASTS); self.assertEqual((got, log), ({c: [w + 'Casts are paid once.'] for c, w in want.items()}, []), says)
            self.assertEqual(own, {'12M': ['It is billed once.']})

    def test_a_rule_below_a_code_is_about_more_than_that_code(self):
        rows = '= Casts', '10M Arm', '11M Leg', '. A cast is paid once.', '. Also at night.', '12M Hip'
        got, log, own = self.rules([], page('M – Orthopedic Surgery', *rows)); self.assertEqual((got, log, own), ({}, [], {'11M': ['A cast is paid once.', 'Also at night.']}))
        got, log, own = self.rules(['# M', 'A cast is paid = 10-12'], page('M – Orthopedic Surgery', *rows)); said = 'A cast is paid once. Also at night.'
        self.assertEqual((got, log, own), ({'10M': ['Below 11M: ' + said], '11M': [said], '12M': ['Under “Casts”: ' + said]}, [], {}))
        got, _, own = self.rules(['# M', 'Also at night = 10'], page('M – Orthopedic Surgery', *rows)); self.assertEqual((got, own), ({'10M': ['Below 11M: Also at night.']}, {'11M': ['A cast is paid once.']}))

    def test_a_rule_that_names_a_code_needs_no_place_and_one_of_another_section_says_the_page(self):
        got, log, _ = self.rules(['# M', 'Codes 10M and 11M = 10-12 20L'], page('L – General Surgery', '20L Skin'), page('M – Orthopedic Surgery', '10M Arm', '11M Leg', '. Codes 10M and 11M are paid once.', '12M Hip'))
        said = 'Codes 10M and 11M are paid once.'; self.assertEqual((got, log), ({'20L': ['On page 62: ' + said], '10M': [said], '11M': [said], '12M': ['On page 62: ' + said]}, []))

    def test_a_rule_ends_at_the_next_code_the_next_heading_and_the_next_rule(self):
        table = ['# M', '1. Casts = below', '1. Braces = 12-13']
        got, log, _ = self.rules(table, page('M – Orthopedic Surgery', '= Casts', '. 1. Casts are paid once. 2. Also at night. 1. Braces are not.', '11M Leg', '= Braces', '12M Knee', '13M Ankle'))
        self.assertEqual((got, log), ({'11M': ['Under “Casts”: 1. Casts are paid once. 2. Also at night.'], '12M': ['On page 61: Braces are not.'], '13M': ['On page 61: Braces are not.']}, []))

    def test_a_table_that_a_rule_introduces(self):
        pages = page('M – Orthopedic Surgery', '10M Arm', '. Two surgeons may bill these.', '= Codes for two'), page('M – Orthopedic Surgery', '11M Leg', '12M Hip', '13M Knee', '14M Skin')
        with mock.patch.object(notes, 'listed', lambda rule, order: ['11M', '12M to 13M']): got, log, _ = self.rules(['# M', 'Two surgeons may bill = 10 list'], *pages)
        self.assertEqual((got, log), ({'10M': ['Two surgeons may bill these. 11M, 12M to 13M.'], **{c: ['On page 61, “Codes for two”: Two surgeons may bill these. [3 codes, this one among them]'] for c in ('11M', '12M', '13M')}}, []))
        order = [('H', 'Two surgeons', True), ('N', 'Two surgeons may bill these.', 61, ''), ('C', {'c': '11M', 'd': 'Leg'}), ('C', {'c': '12M', 'd': '13M (see 99M), 14M to 16M Hip'}), ('C', {'c': '17M', 'd': 'Arm', 'sp': 10.0}), ('S', 'Section N'), ('C', {'c': '1N', 'd': 'x'})]
        self.assertEqual(notes.listed({'at': 1}, order), ['11M', '12M', '13M', '14M to 16M'])

    def test_a_line_of_the_table_that_finds_nothing_is_reported(self):
        _, log, _ = self.rules(['# M', 'Casts are paid = 11 77', 'Never printed = below'], self.CASTS)
        self.assertEqual(log, ['SK: sk_notes.py: nothing found in section M for "77" of "Casts are paid = 11 77"', 'SK: sk_notes.py: nothing found in section M for "Never printed = below"'])

    def test_a_heading_that_is_not_in_bold(self):
        rows = '= Hysterectomy – open', '122P Subtotal', '. Hysterectomy -- laparoscopic', '126P Total'
        with mock.patch.object(notes, 'TABLE', '# P'), mock.patch.object(notes.sk_heads, 'TABLE', [notes.sk_heads.entry(h) for h in ('P 6 hysterectomy - open = 122', 'P 6p hysterectomy -- laparoscopic = 126')]):
            log = []; got = {r['c']: r['h'] for r in sk.read([[]] * sk.FIRST + [page('P – Obstetrics', *rows)], log)}
        self.assertEqual((got, log), ({'122P': 'Hysterectomy – open', '126P': 'Hysterectomy -- laparoscopic'}, []))

    def test_a_text_as_the_app_says_it(self):
        for printed, said in {'1. Once a day': 'Once a day.', '1. Once. 2. Twice.': '1. Once. 2. Twice.', 'a) Only here': 'Only here.', 'a) here; b) there': 'a) here; b) there.', '• Single or multiple': 'Single or multiple.', '1. HEAD Low complexity: a) All': '1. HEAD Low complexity: a) All.',
                              'See “Rules.”': 'See “Rules.”', 'the 12- month period, 600D- 603D': 'the 12-month period, 600D-603D.', 'Regina 123456789 Saskatoon': 'Regina 123456789; Saskatoon.'}.items(): self.assertEqual(notes.shown(printed), said)
        self.assertEqual(notes.remarks(['includes: a) one;', 'c) three;', 'b) two;', 'd) four.']), 'includes: a) one; b) two; c) three; d) four.'); self.assertEqual(notes.remarks(['a) one; c) three']), 'a) one; c) three')

    def test_a_list_in_columns_and_a_table_with_crosses(self):
        cell = lambda x, y, t: (x, y, False, t)
        self.assertEqual(sk.menu([cell(93, 80, 'Albumin'), cell(93, 100, 'Alkaline'), cell(100, 110, 'phosphatase'), cell(93, 120, 'ALT'), cell(200, 80, 'Lipase')]), '- Albumin - Alkaline phosphatase - ALT Lipase')
        self.assertEqual(sk.crossed([cell(150, 80, 'Long'), cell(200, 80, 'Short'), cell(93, 100, 'Humerus'), cell(155, 100, 'X'), cell(93, 120, 'Phalanges'), cell(204, 120, 'X'), cell(93, 140, 'Femur'), cell(152, 140, 'X')]), 'Long: Humerus, Femur. Short: Phalanges.')

    def test_a_condition_that_goes_on_in_a_list(self):
        row = lambda y, *cells: [(40, y, 0, False, '')] + [(x, y, 5 * len(t), b, t) for x, t, b in cells]
        got = sk.conditions(row(80, (93, '@', False), (110, 'Payment approved for physicians with training in:', False)) + row(100, (110, 'Cardiology', False)) + row(120, (93, '**', False), (110, 'From the date of the approval.', False)))
        self.assertEqual(got, {'@': ['Payment approved for physicians with training in: Cardiology'], '**': ['From the date of the approval.']})


class TheSecondLook(unittest.TestCase):
    PAGES = [['Section L – General Surgery', '10L Repair of a vein 42 $100.00 $90.00 42 L', 'A cast is paid once a day by one physician only.', '11L Repair of an artery', 'with a graft 42 $200.00 By Report', 'October 1, 2026 Page 61']]
    LIST = {'meta': {'notes': ['Under “Veins”: A cast is paid once a day by one physician only.']}, 'subs': ['Veins'], 'rows': [{'c': '10L', 'd': 'Repair of a vein', 'p': 61, 'h': 0}, {'c': '11L', 'd': 'Repair of an artery with a graft', 'p': 61, 'h': 0}]}
    def look(self, listed=None, left_out='', pages=None): return second.unsaid(listed or self.LIST, second.read(pages or self.PAGES, 'SK'), 61, left_out)

    def test_every_printed_line_is_in_the_list(self):
        self.assertEqual(self.look(), []); silent = {**self.LIST, 'meta': {'notes': []}}; line = 'A cast is paid once a day by one physician only.'
        self.assertEqual(self.look(silent), [(61, line)]); self.assertEqual(self.look(silent, left_out=line + '\n'), [])
        self.assertEqual(self.look(pages=[self.PAGES[0] + ['Not payable with 10L.']]), [(61, 'Not payable with 10L.')])
        short = {**self.LIST, 'rows': [self.LIST['rows'][0], {**self.LIST['rows'][1], 'd': 'Repair of an artery'}]}; self.assertEqual(self.look(short), [(61, 'with a graft 42 $200.00 By Report')])          # half a name

    def test_a_name_stands_on_its_own_page(self):
        far = {**self.LIST, 'rows': [{**r, 'p': 90} for r in self.LIST['rows']]}; self.assertEqual([l[:3] for _, l in self.look(far)], ['10L', '11L', 'wit'])

    def test_every_text_of_the_list_is_printed(self):
        pages = second.read(self.PAGES, 'SK'); self.assertEqual(second.misread(self.LIST['meta']['notes'], pages), [])
        for wrong in ('once a week', 'twice a day'): self.assertEqual(len(second.misread(['A cast is paid once a day by one physician only.'.replace('once a day', wrong)], pages)), 1, wrong)

    def test_what_is_left_out_on_purpose_is_a_list_of_printed_lines(self):
        with open(second.SK_LEFT_OUT, encoding='utf-8') as f: lines = f.read().splitlines()
        self.assertEqual(len(lines), len(set(lines))); self.assertEqual([l for l in lines if not l.strip()], [])
        said = second.letters(' '.join(TEXTS)); self.assertEqual([l for l in lines if len(second.letters(l)) > 40 and second.letters(l) in said], [])          # a line that a code says now is taken out of the file


if __name__ == '__main__': unittest.main()
