"""Saskatchewan: the heading a code stands below. The reader forgot a heading at the end of its page and knew no heading that holds others: 611 of 3,199 lines stood
below no heading (584M, "Ankle -- closed reduction", did not say that it is about dislocations), 230 below one that had ended before them (207A to 210A below "Specimen
collection and referral") and 600 below the last and smallest one only. sk_heads.py finds them in the order of the page. Codes, names and amounts are not touched."""
import collections, copy, importlib.util, json, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
spec = importlib.util.spec_from_file_location('sk_heads', os.path.join(ROOT, 'scripts', 'provinces', 'sk_heads.py')); heads = importlib.util.module_from_spec(spec); spec.loader.exec_module(heads)
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'SK.json'), encoding='utf-8') as f: SK = json.load(f)
BY = collections.defaultdict(list)
for r in SK['rows']: BY[r['c']].append(r)
SAID = lambda r, k: [SK['meta']['notes'][i] for i in r.get(k, [])]

class TheApp(unittest.TestCase):
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_headings_as_read_on_the_pages(self):
        for code, place in {
            '584M': 'Joints › Dislocations', '209M': 'FRACTURES › Upper Extremity › Distal end of humerus, proximal end of radius or ulna, condyle -- one or more bones', '214M': 'FRACTURES › Upper Extremity',
            '45L': 'Head and Neck › Tongue', '50L': 'Head and Neck', '191L': 'Arteries › Bypass Graft (Occlusive Disease or Aneurysm)', '602D': 'Pulmonary › Simple Spirometry › Repeat after bronchodilators',
            '102H': 'Nerve Blocks', '500H': 'Anesthetics', '44W': 'Obstetrics', '336X': 'Miscellaneous -- with contrast media', '335V': 'List 3 – Microbiology – Routine', '371N': 'Procedures',
            '627A': 'Special Care Home Management (SCHM)', '926A': 'Physician Accompanying a Patient on Transfer by Ambulance from one Locale to Another', '80H': '', '10X': ''}.items():
            self.assertEqual({SK['subs'][r['h']] for r in BY[code]}, {place}, code)

    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_remarks_below_the_amounts_and_conditions_of_a_mark_in_the_name(self):
        for code, words in {'198A': 'a) To initiate billing, two physicians must have diagnosed', '73B': 'a) pertinent family history;', '85B': 'a) history review;', '200B': '1. Physicians that have completed the Saskatchewan Spine Pathways course'}.items():
            self.assertTrue(SAID(BY[code][0], 'nt')[0].startswith(words), code)
        self.assertEqual([' '.join(t.split()[:6]) for t in SAID(BY['506H'][0], 'mt')], ['^ All dental anesthesia for patients', '^ Anesthesia is only billable for'])
        for code, words in {'46P': '** Tubal resection', '34P': '* Laparoscopy not paid with', '103Q': '* a unit is either a segment'}.items(): self.assertTrue(SAID(BY[code][0], 'mt')[0].startswith(words), code)

    def test_no_heading_is_a_piece_of_a_remark(self):
        for h in SK['subs']:
            for part in h.split(' › ') if h else []: self.assertNotRegex(part, r'^[()]|[;,*^]$|^Notes?\b|  |…|\(\d+[A-Z][ ,–-]', h); self.assertEqual(part.count('('), part.count(')'), h)

class TheOrderOfThePage(unittest.TestCase):
    """sk_heads.place() with lines made by hand and a table of its own."""
    def setUp(self): self.table = heads.TABLE; self.addCleanup(setattr, heads, 'TABLE', self.table)
    def places(self, table, *lines):
        heads.TABLE = [heads.entry(t) for t in table]; rows, order = [], []
        for l in lines:
            if l[0].isdigit(): rows.append({'c': l}); order.append(('C', rows[-1]))
            elif l.startswith('Section '): order.append(('S', l))
            else: order.append(('H', l.rstrip('_'), not l.endswith('_')))                           # "_": not printed in bold
        lost = heads.place(order); return {r['c']: r['h'] for r in rows}, lost

    def test_a_heading_goes_on_until_the_next_one(self):
        got, _ = self.places([], 'Section L – General Surgery', '10L', 'Thorax', '20L', '21L', 'Abdomen', '30L', 'Section M – Orthopedic Surgery', '40M'); self.assertEqual(got, {'10L': '', '20L': 'Thorax', '21L': 'Thorax', '30L': 'Abdomen', '40M': ''})

    def test_a_heading_that_holds_others(self):
        got, _ = self.places(['M 4 joints', 'M 4 fractures'], 'Section M – Orthopedic Surgery', 'Fractures', 'Leg', '10M', 'Arm', '11M', 'Joints', '12M', 'Dislocations', '13M')
        self.assertEqual(got, {'10M': 'Fractures › Leg', '11M': 'Fractures › Arm', '12M': 'Joints', '13M': 'Joints › Dislocations'})

    def test_a_heading_for_a_few_codes_only(self):
        got, _ = self.places(['L 6 tongue = 45-49'], 'Section L – General Surgery', 'Head and Neck', '40L', 'Tongue', '45L', '49L', '50L', 'Thorax', '60L')
        self.assertEqual(got, {'40L': 'Head and Neck', '45L': 'Head and Neck › Tongue', '49L': 'Head and Neck › Tongue', '50L': 'Head and Neck', '60L': 'Thorax'})

    def test_a_heading_printed_before_the_end_of_a_short_one_stays(self):
        got, _ = self.places(['A 4 emergency = 10-12'], 'Section A – General Services', 'Emergency', 'Life Threatening', '10A', 'Referral', '20A'); self.assertEqual(got, {'10A': 'Emergency › Life Threatening', '20A': 'Referral'})

    def test_words_that_are_no_heading_and_a_heading_that_is_not_bold(self):
        got, _ = self.places(['H - low complexity', 'H 5p anesthetics = 500-507'], 'Section H – Anesthesia', 'Anesthetics -- any type; excluding local infiltration._', 'Special call surcharges - see Section A_', '500H', 'Low Complexity', '501H')
        self.assertEqual(got, {'500H': 'Anesthetics', '501H': 'Anesthetics'})

    def test_procedures_is_named_only_for_codes_without_another_heading(self):
        got, _ = self.places([], 'Section N – Plastic Surgery', 'Procedures', '10N', 'Hand', '20N'); self.assertEqual(got, {'10N': 'Procedures', '20N': 'Hand'})

    def test_a_line_of_the_table_that_finds_no_heading_is_reported(self):
        _, lost = self.places(['L 6 tongue = 45-49', 'L 4 thorax'], 'Section L – General Surgery', 'Thorax', '60L'); self.assertEqual(lost, ['SK: sk_heads.py: no heading "tongue" in section L'])

class ANewEdition(unittest.TestCase):
    def test_new_and_missing_headings_are_listed_with_their_pages_and_codes(self):
        old = {'subs': ['', 'Thorax'], 'rows': [{'c': '10L', 'p': 200, 'h': 0}, {'c': '20L', 'p': 201, 'h': 1}]}; new = copy.deepcopy(old); new['subs'][1] = 'Chest'
        self.assertEqual(heads.news(old, new), ['new, page 201: Chest: 20L', 'gone, page 201: Thorax: 20L']); self.assertEqual(heads.news(old, old), [])

if __name__ == '__main__': unittest.main()
