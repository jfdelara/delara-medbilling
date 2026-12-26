"""Newfoundland and Labrador: the heading a code stands below. The reader kept the last line without a code as the heading of everything after it, so 731 codes stood below
the heading of a neighbouring group (94234, under general anaesthetic, below "Excision under local anaesthetic"), and 15 descriptions ended with the words printed
for the codes below them. nl_names.py finds the place of every line by its position on the page. The amounts are not touched."""
import collections, importlib.util, json, os, re, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
spec = importlib.util.spec_from_file_location('nl_names', os.path.join(ROOT, 'scripts', 'provinces', 'nl_names.py')); names = importlib.util.module_from_spec(spec); spec.loader.exec_module(names)
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'NL.json'), encoding='utf-8') as f: NL = json.load(f)
BY = collections.defaultdict(list)
for r in NL['rows']: BY[r['c']].append(r)
PLACE = lambda r: NL['subs'][r['h']] if r.get('h') is not None else ''

class TheApp(unittest.TestCase):
    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_headings_as_read_on_the_pages(self):
        for code, place in {
            '94232': 'Nose › Excision › Nasal polyp (IOP) › Excision under local anaesthetic', '94234': 'Nose › Excision › Nasal polyp (IOP) › Excision under general anaesthetic', '54198': 'Medical Assessments',
            '96730': 'Abdomen, Peritoneum and Omentum › Repair › Herniotomy', '96732': 'Abdomen, Peritoneum and Omentum › Repair › Herniotomy › Strangulated or incarcerated', '58000': 'Pulmonary Function Studies',
            '137': 'Office', '131': 'Office › Psychotherapy', '98800': ''}.items():
            self.assertIn(place, {PLACE(r) for r in BY[code]}, code)
        self.assertTrue(PLACE(BY['51750'][0]).startswith('Comprehensive Care')); self.assertTrue(PLACE(BY['90'][0]).startswith('Premiums on Emergency or OPD services – for physicians not doing dedicated'))

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_a_description_ends_where_the_next_group_begins(self):
        for code, words in {'96730': 'infants and children', '96736': 'same side', '96748': '1 stage repair', '94232': '(unilateral)', '97690': '3 or more', '97122': '- home', '57840': '(procedure and interpretation)',
                            '54196': 'per patient', '74300': 'to complete the procedure.', '91474': '(IOP)'}.items(): self.assertTrue(BY[code][0]['d'].endswith(words), (code, BY[code][0]['d']))

    def test_no_heading_is_a_piece_of_a_remark(self):
        for h in NL['subs']:
            for part in h.split(' › ') if h else []: self.assertNotRegex(part, r'^[()]|[;,]$|^Notes?\b|  |…', h); self.assertEqual(part.count('('), part.count(')'), h)

class ThePage(unittest.TestCase):
    """nl_names.read() with pages made by hand: (x, words, code, amounts, bold, gap above)"""
    def places(self, *rows, sec=('SURGICAL PROCEDURES', 'OPERATIONS ON THE BRAIN')):
        def line(x, text, code='', v=(), bold=False, gap=10.3):
            w = []
            for t in text.split(): w.append((x, x + 5 * len(t), t)); x += 5 * len(t) + 3
            return {'gap': gap, 'code': code, 'w': w, 'bold': bold, 'v': list(v)}
        entries, _ = names.read(None, L=[{'p': 1, 'said': [], 'sec': list(sec), 'rows': [line(*r) for r in rows]}]); return {e['c']: names.place(e) for e in entries}

    def test_a_line_without_a_code_is_for_the_lines_indented_below_it(self):
        got = self.places((113, 'Repair', '', (), True), (113, 'Herniotomy', '', (), False, 20), (131, '- Inguinal - infants', '96730', ['350.32']), (131, '- Strangulated or incarcerated', ''),
                          (149, '- without resection of bowel', '96732', ['559.64']), (149, '- with resection of bowel', '96734', ['681.52']), (131, '- Inguinal and femoral', '96736', ['435.78']))
        self.assertEqual(got, {'96730': 'Repair › Herniotomy', '96732': 'Repair › Herniotomy › Strangulated or incarcerated', '96734': 'Repair › Herniotomy › Strangulated or incarcerated', '96736': 'Repair › Herniotomy'})

    def test_a_bold_heading_ends_the_one_before(self):
        got = self.places((113, 'NOSE', '', (), True), (113, 'Excision', '', (), True), (113, 'Nasal polyp', '', (), False, 20), (131, '- single', '94230', ['20.00']), (113, 'Repair', '', (), True, 20), (113, 'Septoplasty', '94300', ['30.00']),
                          (113, 'THROAT', '', (), True, 20), (113, 'Tonsillectomy', '94400', ['40.00']))
        self.assertEqual(got, {'94230': 'Nose › Excision › Nasal polyp', '94300': 'Nose › Repair', '94400': 'Throat'})

    def test_only_the_words_at_the_end_are_taken_away(self):
        self.assertEqual(names.without('- same side - Umbilical', '- Umbilical'), '- same side'); self.assertEqual(names.without('- Umbilical, same side', '- Umbilical'), '- Umbilical, same side')
        self.assertEqual(names.without('- Umbilical', '- Umbilical'), '- Umbilical')

if __name__ == '__main__': unittest.main()
