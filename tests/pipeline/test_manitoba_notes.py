"""Manitoba: what the manual prints below its tariffs and above their groups. Until December 2026 the app said none of it, only "notes are on the linked page": not that
1448 may only be added to a hip or knee arthroplasty, nor that 3055 may not be claimed on the day of a dilatation. mb_notes.py brings each text, in the words of the
manual, to every tariff it is about; notes.py reads the manual a second time with another program."""
import collections, importlib.util, json, os, re, sys, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', 'provinces', name + '.py')); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
mb, second = load('mb'), load('notes'); notes = mb.mb_notes
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'MB.json'), encoding='utf-8') as f: MB = json.load(f)
TEXTS = MB['meta']['notes']
AT = collections.defaultdict(list)          # (tariff, page) -> its notes
for r in MB['rows']: AT[r['c'], r['l']] += [TEXTS[i] for i in r.get('nt', [])]


class TheApp(unittest.TestCase):
    @quoted.from_document(*quoted.MANITOBA)
    def test_notes_as_read_on_the_pages(self):
        for (code, page), begin in {
            # its own note; a note below another tariff that names it; one for "the above" tariffs
            ('9312', 'W-1'): ['Tariff 9312 should only be ordered when clinically indicated.', 'Under “Hematology”: For two (2) or more of the following hematology procedures done on automated equipment', 'Under “Hematology”: Claims are to be made under the tariff numbers',
                              'Under “Laboratory Procedures (Short List)”: Claims for the following procedures will be accepted only from physicians who have been approved'],
            ('3055', 'J-8'): ['Below tariffs 3049, 3047 and 3048: Tariffs 3055, 3063, 3057, 3065, 3121, 3122, 3123 and other endoscopic procedures may not be claimed in addition on the same day.'],
            ('0651', 'F-6'): ['Below tariff 0652: 1) Payable only as add-ons to maxillo-facial procedures', 'Benefits include the application of first cast or traction device and subsequent casts required for three (3) weeks.'],
            # a tariff in two places says what is printed at the other one too
            ('1448', 'F-22'): ['Tariffs 1440, 1442, 1444, 1446 and 1448 are add-ons that apply to Hip Arthroplasty only.', 'Under “Hip Arthroplasty”: 1) All arthroplasty fees include', 'Under “Hip Arthroplasty”: 1) Repair of periprosthetic femoral fracture',
                               'On page F-23: Tariffs 1440, 1442, 1444, 1448 and 1449 are add-ons that apply to Knee Arthroplasty only.'],
            ('5319', 'C-36'): ['On page Q-7, under “Nerve Blocks”: Are paid as benefits only when', 'On page Q-7: Tariff 5319 may be claimed for major nerve blocks', 'On page Q-7, under “Nerve Blocks”: The benefit includes whatever number of injections'],
            # rules above a group: one heading, and one level of it
            ('8303', 'A-72'): ['Under “Neonatal Intensive Care”: These fees apply to physicians providing intensive care', 'Under “Neonatal Intensive Care”: Level B Infants requiring full monitoring',
                               'Hospital Care Premium: A 15% premium will automatically be applied to the following tariffs, [72 tariffs, this one among them] when rendered'],
            # and ends where the next line is another tariff, also one without an amount (8416, "See General Schedule")
            ('8516', 'A-121'): ['For other anesthetic services—See Section C.'],
            ('0347', 'D-14'): ['Below tariffs 0348 and 0379: Benefits for revision will be calculated on the basis of $234.25 per hour.'], ('4907', 'O-1'): []}.items():
            self.assertEqual([n[:len(b)] for n, b in zip(AT[code, page], begin)], begin, code); self.assertEqual(len(AT[code, page]), len(begin), code)

    @quoted.from_document(*quoted.MANITOBA)
    def test_a_rule_reaches_its_tariffs_and_no_other(self):
        def having(words): return sorted({c for (c, _), said in AT.items() if any(words in n for n in said)})
        self.assertEqual(having('are add-ons that apply to Hip Arthroplasty only'), ['1440', '1442', '1444', '1446', '1448'])
        self.assertEqual(having('Level A Infants'), ['8300', '8301', '8302']); self.assertEqual(having('$234.25 per hour'), ['0347', '0348', '0378', '0379'])
        self.assertEqual(having('Detention time means the doctor'), ['8565', '8572', '8573', '8574', '8630'])

    def test_a_note_reads_like_a_sentence(self):
        for n in TEXTS:
            words = second.OURS.sub('', n)
            self.assertNotRegex(words, r'^(?:Notes?|NOTES?):|^\W*$|\.{4}|\s{2}|\s[.,;](?:\s|$)|These benefits cannot be correctly|\b(?:January|April|October) 1, 20\d\d [A-Z]-\d', n[:80]); self.assertRegex(n, r'[.!?:;]["”)\]]*$')

    def test_no_text_is_lost_or_said_twice(self):
        self.assertEqual({i for r in MB['rows'] for i in r.get('nt', [])}, set(range(len(TEXTS)))); self.assertEqual(len(TEXTS), len(set(TEXTS)))
        self.assertEqual([k for r in MB['rows'] if r.get('nt') for k in [r['c']] if len({second.letters(second.OURS.sub('', TEXTS[i])) for i in r['nt']}) < len(r['nt'])], [])

    def test_the_tariffs_and_pages_that_a_note_names_are_in_the_list(self):
        codes, pages = {r['c'] for r in MB['rows']}, {r['l'] for r in MB['rows']}
        for n in TEXTS:
            m = re.match(r'(?:On page ([\w-]+)(?:, |: ))?(?:below tariffs? ([\d, and]+): )?', n, re.I)
            self.assertLessEqual(set(re.findall(r'\d+', m[2] or '')), codes, n[:80]); self.assertIn(m[1] or MB['rows'][0]['l'], pages)


def page(*lines, even=False):
    """A printed page made by hand: '14 HEADING' (bold), '1234 a tariff .... 1.00', '- a note' (further in), '. a paragraph at the margin', 's a footnote in small type'. The first line names the section."""
    out = []
    for y, l in enumerate(lines):
        kind, text = l.split(' ', 1) if y else ('9', l); tariff = re.fullmatch(r'\d{4}', kind)
        size = 10 if tariff or kind in '-.' else 8 if kind == 's' else int(kind)
        out.append({'y': y * 20, 'x': (126 if kind == '-' else 54) + 36 * even, 'size': size, 'bold': not tariff and kind.isdigit() and y > 0, 'italic': kind == '-', 'text': l if tariff else text})
    return out


class TheReader(unittest.TestCase):
    """mb_notes.add() with pages made by hand and a table of its own."""
    def notes(self, table, *pages, visits=()):
        rows = [{'c': l['text'][:4], 'd': l['text'][5:].split(' ..')[0], 'p': n, 's': p[0]['text'], 'l': f'X-{n}'} for n, p in enumerate(pages, 1) for l in p if re.match(r'\d{4} ', l['text']) and not l['italic']]
        with mock.patch.object(notes, 'TABLE', '\n'.join(table)), mock.patch.object(notes.mb_heads, 'PLACES', ''): lost = notes.add(rows, list(pages), set(visits))
        return [(r['c'], r['n']) for r in rows if 'n' in r], lost

    def test_a_note_belongs_to_the_tariff_above_it(self):
        got, lost = self.notes([], page('X', '14 VEINS', '1000 a ..... 1.00', '- Note: Once a day', '1001 b ..... 1.00', '1002 a name', '- that goes on ..... 1.00', '1003 d ..... 1.00', '- 1) Only this.'))
        self.assertEqual((got, lost), ([('1000', ['Once a day.']), ('1003', ['Only this.'])], []))

    def test_it_goes_on_over_lines_and_pages_but_not_into_the_footer(self):
        got, _ = self.notes([], page('X', '1000 a ..... 1.00', '- Note: 1) Once a day,', '- also at night.', 's These benefits are explained elsewhere', 's X-1'), page('X', '- 2) Twice a week.', '1001 b ..... 1.00', even=True))
        self.assertEqual(got, [('1000', ['1) Once a day, also at night. 2) Twice a week.'])])
        got, _ = self.notes([], page('X', '1000 a ..... 1.00', '- Note: Once a day.', '- Note: By a specialist.')); self.assertEqual(got, [('1000', ['Once a day.', 'By a specialist.'])])

    def test_a_note_that_names_its_tariffs(self):
        rows = ['1000 a ..... 1.00', '1001 b ..... 1.00', '1002 c ..... 1.00', '1003 d ..... 1.00']
        for said, own, others in (('Tariffs 1001 and 1003 include the graft.', '1003', {'1001'}), ('Tariffs 1000 to 1002 may not be claimed with 1003.', '1003', {'1000', '1001', '1002'}),
                                  ('The above tariffs include the graft.', '1003', {'1000', '1001', '1002'}), ('May not be claimed with 1000.', '1003', set())):
            got, lost = self.notes([], page('X', '14 VEINS', *rows, '- Note: ' + said)); self.assertEqual(lost, [])
            self.assertEqual({c: n for c, n in got}, {own: [said], **{c: [said if c in said else f'Below tariff {own}: {said}'] for c in others}}, said)
        got, _ = self.notes([], page('X', *rows, '- Note: This applies only to tariff 1001.')); self.assertEqual(got, [('1001', ['Below tariff 1003: This applies only to tariff 1001.'])])

    def test_above_ends_at_the_heading(self):
        got, _ = self.notes([], page('X', '14 VEINS', '1000 a ..... 1.00', '14 ARTERIES', '1001 b ..... 1.00', '1002 c ..... 1.00', '- Note: The above procedures include the graft.'))
        self.assertEqual([c for c, _ in got], ['1001', '1002'])

    def test_a_note_below_a_heading_is_about_the_tariffs_below_it(self):
        got, lost = self.notes([], page('X', '14 VEINS', '- Note: Includes the graft.', '1000 a ..... 1.00', '12 GRAFTS', '1001 b ..... 1.00', '14 ARTERIES', '1002 c ..... 1.00'))
        self.assertEqual((got, lost), ([('1000', ['Under “Veins”: Includes the graft.']), ('1001', ['Under “Veins”: Includes the graft.'])], []))
        got, _ = self.notes([], page('X', '14 VEINS', '- Note: 1001 includes the graft.', '1000 a ..... 1.00', '1001 b ..... 1.00')); self.assertEqual(got, [('1001', ['1001 includes the graft.'])])

    def test_only_the_table_knows_what_a_paragraph_is_about(self):
        rows = ['14 VEINS', '1000 a ..... 1.00', '1001 b ..... 1.00', '1002 c ..... 1.00', '. The benefit covers the visit.', '14 ARTERIES', '1003 d ..... 1.00']
        got, lost = self.notes([], page('X', *rows)); self.assertEqual((got, lost), ([], ['MB: mb_notes.py: page 1 of the PDF: which tariffs is this about? "The benefit covers the visit."']))
        for says, codes in (('own', ['1002']), ('above', ['1000', '1001', '1002']), ('section', ['1000', '1001', '1002', '1003']), ('1000 1003', ['1000', '1003']), ('1000 … 1002', ['1000', '1001', '1002']), ('-', [])):
            got, lost = self.notes(['# X', 'The benefit covers = ' + says], page('X', *rows)); self.assertEqual(([c for c, _ in got], lost), (codes, []), says)
        got, _ = self.notes(['# *', 'The benefit covers = 1000 1003'], page('X', *rows)); self.assertEqual(got, [('1000', ['Under “Veins”: The benefit covers the visit.']), ('1003', ['The benefit covers the visit.'])])

    def test_a_line_of_the_table_that_finds_nothing_is_reported(self):
        _, lost = self.notes(['# X', 'The benefit covers = above', 'Once a day = 1009'], page('X', '1000 a ..... 1.00', '- Note: Once a day.'))
        self.assertEqual(lost, ['MB: mb_notes.py: tariff 1009 was not found for "Once a day = 1009" of X', 'MB: mb_notes.py: nothing found in X for "The benefit covers = above"'])

    def test_a_reference_is_no_note(self):
        self.assertEqual(self.notes([], page('X', '1000 a ..... 1.00', '. Skull, depressed—See Nervous System', '. Removal of sutures ....... F/S', '1001 b ..... 1.00')), ([], []))

    def test_rules_of_anesthesia_come_from_the_table_but_not_its_notes(self):
        pages = [page('Anesthesia', '1000 a ..... 1.00', '. Units are added for age.', '. Units are added for time.', '1001 b ..... 1.00', '- Note: Not with 1000.')]
        self.assertEqual(self.notes([], *pages), ([('1001', ['Not with 1000.'])], []))
        self.assertEqual(self.notes(['# *', 'Units are added for age = own'], *pages)[0][0], ('1000', ['Units are added for age. Units are added for time.']))

    def test_a_tariff_in_two_places_says_both_but_a_visit_only_its_own(self):
        pages = page('X', '14 VEINS', '- Note: Includes the graft.', '1000 a ..... 1.00', '- Note: Once a day.'), page('Y', '1000 a ..... 1.00', '- Note: Twice a day.')
        self.assertEqual(self.notes([], *pages)[0], [('1000', ['Once a day.', 'Under “Veins”: Includes the graft.', 'On page X-2: Twice a day.']), ('1000', ['Twice a day.', 'On page X-1: Once a day.', 'On page X-1, under “Veins”: Includes the graft.'])])
        self.assertEqual(self.notes([], *pages, visits=['1000'])[0], [('1000', ['Once a day.', 'Under “Veins”: Includes the graft.']), ('1000', ['Twice a day.'])])

    def test_a_long_list_is_shortened_for_the_tariffs_in_it(self):
        many = [str(c) for c in range(1000, 1035)]; got, _ = self.notes([], page('X', *[c + ' a ..... 1.00' for c in many], '- Note: 15% is added to ' + ', '.join(many) + ' in a hospital.'))
        self.assertEqual(got[0], ('1000', ['15% is added to [35 tariffs, this one among them] in a hospital.'])); self.assertEqual(len(got), 35)
        self.assertTrue(got[-1][1][0].startswith('15% is added to 1000, 1001'))          # below its own tariff as it is printed

    def test_a_text_as_the_app_says_it(self):
        for printed, said in (('Note: 1) Once a day', 'Once a day.'), ('Notes: 1) Once. 2) Twice.', '1) Once. 2) Twice.'), ('i) in an office; ii) at home', 'i) in an office; ii) at home.'), ('a) Only here', 'Only here.'), ('Age ........ 3 units', 'Age.'),
                              ('per minute ........ $2.00 , each', 'per minute … $2.00, each.'), ('See “Rules.”', 'See “Rules.”')): self.assertEqual(notes.shown(printed), said)


class TheSecondLook(unittest.TestCase):
    MANUAL = [['Veins', '1000 a ..... 1.00', 'Note: Includes the graft and', 'every visit of the first six weeks in the hospital.', 'April 1, 2026 H-1'], ['Veins', 'Notes:', '1) Tariff 1001 may be claimed once a day by one physician only.', 'H-2 April 1, 2026']]
    def test_every_note_is_printed_and_every_printed_one_is_there(self):
        both = ['Includes the graft and every visit of the first six weeks in the hospital.', 'On page H-2, under “Veins”: Tariff 1001 may be claimed once a day by one physician only.']
        self.assertEqual(second.look(both, self.MANUAL), [])
        self.assertEqual(second.look(both[1:], self.MANUAL), [(0, 'Note: Includes the graft and')]); self.assertEqual(second.look(both[:1], self.MANUAL), [(1, 'Notes:')])
        self.assertEqual([len(second.look(said, self.MANUAL)) for said in ([both[0].replace('hospital', 'office'), both[1]], [both[0], both[1].replace('1001', '1007')])], [1, 2])          # one misread word; one wrong number at the beginning

    def test_a_footnote_between_two_parts_is_no_fault(self):
        manual = [['Veins', 'Note: Includes the graft and every visit', '* claimable by surgeons too', 'of the first six weeks in the hospital.']]
        self.assertEqual(second.look(['Includes the graft and every visit of the first six weeks in the hospital.'], manual), [])


if __name__ == '__main__': unittest.main()
