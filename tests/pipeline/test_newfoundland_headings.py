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
            '137': 'Office', '131': 'Office › Psychotherapy', '98800': '',
            # a bold heading ends where the page goes on with something else, although no other heading is printed there
            '91902': 'Shoulder/Arm/Chest › Excision – Joint', '91904': 'Shoulder/Arm/Chest › Excision', '91908': 'Shoulder/Arm/Chest › Excision – Joint', '94482': 'Larynx › Repair (including laryngoscopy)', '81030': 'Surgical Obstetrics', '73838': 'Computed Tomography',
            '95836': 'Oesophagus › Dilation of oesophagus without oesophagoscopy (IOP)', '97454': 'Penis › Repair', '96452': 'Liver › Excision › Liver transplant', '90340': 'Repair › Scar Revision – any method of closure › 2.6 to 5 cm.',
            # and one that has further bold headings below it stands above them
            '54310': 'Cardiovascular › Cardiac Catheterization › Angiography', '54366': 'Cardiovascular › Cardiac Catheterization › Endomyocardial Biopsy', '54368': 'Cardiovascular › Vasomotor Syncope Testing', '90452': 'Skin Grafts (includes taking the skin for grafting) › Full Thickness Grafts',
            '97090': 'Bladder › Endoscopy-Cystoscopy › Therapeutic Procedures', '97446': 'Penis › Repair › Hypospadias or Epispadias › One Stage Repair', '04': 'Surgical Premiums › Morbidly Obese Patients'}.items():
            self.assertIn(place, {PLACE(r) for r in BY[code]}, code)
        self.assertTrue(PLACE(BY['51750'][0]).startswith('Comprehensive Care')); self.assertTrue(PLACE(BY['90'][0]).startswith('Hospital Out-Patient and Emergency – see applicable Preamble section › Premiums on Emergency or OPD services – for physicians not doing dedicated'))

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_a_description_ends_where_the_next_group_begins(self):
        for code, words in {'96730': 'Strangulated', '96736': 'Umbilical', '94232': 'general anaesthetic', '97122': 'hospital', '57840': 'ERG', '54196': 'After hours', '91474': 'Group'}.items():
            for r in BY[code]: self.assertNotIn(words.lower(), r['d'].lower(), code)

    def test_no_heading_is_a_piece_of_a_remark(self):
        for h in NL['subs']:
            for part in h.split(' › ') if h else []: self.assertNotRegex(part, r'^[()]|[;,]$|^Notes?\b|  |…', h); self.assertEqual(part.count('('), part.count(')'), h)

class ThePage(unittest.TestCase):
    """nl_names.read() with pages made by hand: (x, words, code, amounts, bold, gap above)"""
    def places(self, *rows, sec=('SURGICAL PROCEDURES', 'OPERATIONS ON THE BRAIN'), say=print):
        def line(x, text, code='', v=(), bold=False, gap=10.3):
            w = []
            for t in text.split(): w.append((x, x + 5 * len(t), t)); x += 5 * len(t) + 3
            return {'gap': gap, 'code': code, 'w': w, 'bold': bold, 'v': list(v)}
        entries, _ = names.read(None, L=[{'p': 1, 'said': [], 'sec': list(sec), 'rows': [line(*r) for r in rows]}], say=say); return {e['c']: names.place(e) for e in entries}

    def test_a_line_without_a_code_is_for_the_lines_indented_below_it(self):
        got = self.places((113, 'Repair', '', (), True), (113, 'Herniotomy', '', (), False, 20), (131, '- Inguinal - infants', '96730', ['350.32']), (131, '- Strangulated or incarcerated', ''),
                          (149, '- without resection of bowel', '96732', ['559.64']), (149, '- with resection of bowel', '96734', ['681.52']), (131, '- Inguinal and femoral', '96736', ['435.78']))
        self.assertEqual(got, {'96730': 'Repair › Herniotomy', '96732': 'Repair › Herniotomy › Strangulated or incarcerated', '96734': 'Repair › Herniotomy › Strangulated or incarcerated', '96736': 'Repair › Herniotomy'})

    def test_a_bold_heading_ends_the_one_before(self):
        got = self.places((113, 'NOSE', '', (), True), (113, 'Excision', '', (), True), (113, 'Nasal polyp', '', (), False, 20), (131, '- single', '94230', ['20.00']), (113, 'Repair', '', (), True, 20), (113, 'Septoplasty', '94300', ['30.00']),
                          (113, 'THROAT', '', (), True, 20), (113, 'Tonsillectomy', '94400', ['40.00']))
        self.assertEqual(got, {'94230': 'Nose › Excision › Nasal polyp', '94300': 'Nose › Repair', '94400': 'Throat'})

    def test_a_heading_that_ends_without_another_is_read_again_when_the_page_changes(self):
        """STOPS: the program knows the place where a heading ends by its code; under another heading it asks instead of dropping the wrong one."""
        said = []
        for title, place in (('Suture', 'Oesophagus'), ('Repair', 'Oesophagus › Repair')):
            got = self.places((113, 'OESOPHAGUS', '', (), True), (113, title, '', (), True), (113, 'Rupture', '95820', ['900.00']), (113, 'Dilation of oesophagus', '95830', ['64.20'], False, 20), (113, 'Bouginage', '95832', ['54.20'], False, 20), say=said.append)
            self.assertEqual(got, {'95820': 'Oesophagus › ' + title, '95830': place, '95832': place})
        self.assertEqual(len(said), 1); self.assertIn("95830 stands below 'Repair' now, not below 'Suture': read page 1 again", said[0])

    def test_a_heading_above_further_headings(self):
        got = self.places((113, 'BLADDER', '', (), True), (113, 'Endoscopy-Cystoscopy', '', (), True), (113, 'Diagnostic Procedures', '', (), True, 20), (113, 'Cystoscopy', '97070', ['80.00']), (113, 'Therapeutic Procedures', '', (), True, 20), (113, 'Electro-excision', '97110', ['90.00']),
                          (113, 'Excision', '', (), True, 20), (113, 'Cystectomy', '97150', ['500.00']))
        self.assertEqual(got, {'97070': 'Bladder › Endoscopy-Cystoscopy › Diagnostic Procedures', '97110': 'Bladder › Endoscopy-Cystoscopy › Therapeutic Procedures', '97150': 'Bladder › Excision'})

if __name__ == '__main__': unittest.main()
