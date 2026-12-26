"""The "Billing rules" tab outside Alberta: the headings of a schedule, each with a link to its page (scripts/provinces/build_prov.py). Checked on the committed
data and on small printed samples. No network and no PDF. Run: python3 -m unittest discover -s tests/pipeline -v"""
import importlib.util, json, os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location('build_prov', os.path.join(ROOT, 'scripts', 'provinces', 'build_prov.py')); build = importlib.util.module_from_spec(spec); spec.loader.exec_module(build)
DATA = {j: json.load(open(os.path.join(ROOT, 'site', 'data', 'prov', j + '.json'), encoding='utf-8')) for j in ('MB', 'NL', 'NT', 'SK', 'YT')}
RULES = {j: d['rules'] for j, d in DATA.items()}
page = lambda j, title: next(r['p'] for r in RULES[j] if r['t'] == title)

class BillingRuleLinks(unittest.TestCase):
    def test_every_entry_is_a_whole_title(self):
        for j, rules in RULES.items():
            for r in rules:
                self.assertRegex(r['t'], r'^[A-Z0-9“"]', (j, r)); self.assertNotIn('....', r['t'], j)               # a line of the numeric tariff index is not a title
                self.assertNotRegex(r['t'], r'[,:;]$|\b(?:the|of|and|for|to|in|by|with)$', j)                       # not cut in the middle
            linked = [r['l'][0] if j == 'NL' else r['p'] for r in rules if r['l']]; self.assertEqual(linked, sorted(linked), j)      # in the order of the document (Newfoundland's own contents list names A-45 before A-42)
            self.assertTrue(all(r['p'] > 1 for r in rules if r['l']), j)
    @quoted.from_document(*quoted.MANITOBA)
    def test_manitoba(self):
        number = lambda start: [int(re.match(r'\d+', r['t'])[0]) for r in RULES['MB'] if r['g'] == 'r' and r['l'].startswith(start)]
        self.assertEqual(sorted(set(number('Rules-'))), list(range(1, 64))); self.assertEqual(number('C-'), list(range(1, 33)))      # no rule of application and no anesthesia rule left out
        self.assertEqual([r['t'][:10] for r in RULES['MB'] if r['t'].startswith('Appendix')], [f'Appendix {x}' for x in 'ABCDEF'])
        self.assertEqual((page('MB', 'Introduction'), page('MB', 'Legislation And Regulations'), page('MB', 'Contact Information')), (57, 57, 59))      # the first two have no page number of their own
        self.assertIn('9—Treatment/Procedures Performed By A Consultant (Amended October 1, 2008)', [r['t'] for r in RULES['MB']])
    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_newfoundland_goes_on_to_the_last_section(self):
        printed = [r['l'] for r in RULES['NL'] if r['l']]; self.assertEqual(len(printed), 307); self.assertEqual(sorted({x[0] for x in printed}), list('ABCDEFGHIJKLMNOPQRSTUVWX'))
        by = {(r['t'], r['l']): r for r in RULES['NL']}
        for title, label, p, g in [('Consultations', 'A-14', 23, 'h'), ('Anaesthesiology/Therapeutic', 'E-2', 140, 's'), ('Neurological Disturbances', 'J-7', 202, 's'), ('Operations on the Breast', 'L-11', 220, 'h'),
                                   ('Meckel’s Diverticulum and the Mesentery', 'Q-9', 284, 's'), ('Acoustic Nerve', 'W-9', 324, 's'), ('VII – Surgical Assistants Time Units – Dedicated Time Method', 'X-10', 334, 's'),
                                   ('Specific Rules for Billing for Emergency Department Coverage by Family Physicians – Category ‘B’ Facilities', 'A-63', 72, 'h'),      # printed on two lines
                                   ('Visit Listings by Specialty, beginning with Family Medicine', 'C-1', 88, 'h')]: self.assertEqual((by[title, label]['p'], by[title, label]['g']), (p, g), title)
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_saskatchewan_opens_the_page_where_the_text_begins(self):
        for title, p in {'Documentation Requirements': 12, 'Assessment Rules – Introduction': 14, 'Assessment of Accounts': 32, 'Assessment Rules – Virtual Care Services': 17}.items(): self.assertEqual(page('SK', title), p, title)
        begins = {r['t']: r['p'] for r in RULES['SK'] if r['g'] == 'h'}; codes = {}
        for r in DATA['SK']['rows']: s = DATA['SK']['secs'][r['s']]; codes[s] = min(r['p'], codes.get(s, 999))
        self.assertEqual({s: (begins[s], p) for s, p in codes.items() if begins[s] != p}, {'Section H – Anesthesia': (160, 161)})      # a page of rules in front of the codes
        self.assertEqual({s: p for s, p in begins.items() if s not in codes}, {'Section Y – Therapeutic Radiology, Nuclear Medicine': 326})      # only rules, no codes
    @quoted.from_document(*quoted.NORTHWEST)
    def test_northwest_territories_paragraphs_are_not_titles(self):
        self.assertEqual({r['t'][0] for r in RULES['NT'] if r['g'] == 's'}, set('CEFG')); self.assertEqual(len(RULES['NT']), 70)

class FindingAPage(unittest.TestCase):
    PAGES = ['Contents\n Visits   2\n', 'DOCUMENTATION REQUIREMENTS\n visits and consultations are recorded\n', 'ASSESSMENT RULES\n        Introduction\n', 'ASSESSMENT RULES\n   Visit Services\n    1.  Visits are paid\n']
    def test_the_title_stands_on_a_line_of_its_own(self):
        self.assertEqual(build.page_of('Visits', self.PAGES, 1), 3); self.assertEqual(build.page_of('Documentation Requirements', self.PAGES, 1), 1)
        self.assertEqual(build.page_of('Introduction', self.PAGES, 1, under='Assessment Rules'), 2); self.assertIsNone(build.page_of('Introduction', self.PAGES, 1, under='Information Sources'))
        self.assertIsNone(build.page_of('Visits', self.PAGES, 1, 3))

if __name__ == '__main__': unittest.main()
