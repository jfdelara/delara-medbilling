"""Newfoundland and Labrador codes that MCP announced in newsletters (not printed in the payment schedule PDF): they are in NL.json
under the right specialty, marked with their newsletter, and they never change or hide an amount of the schedule itself."""
import copy, importlib.util, json, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
spec = importlib.util.spec_from_file_location('nl_newsletters', os.path.join(ROOT, 'scripts', 'provinces', 'nl_newsletters.py'))
nn = importlib.util.module_from_spec(spec); spec.loader.exec_module(nn)
NEWS = nn.read()
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'NL.json'), encoding='utf-8') as f: NL = json.load(f)
VIS = 'Consultations and Visits – '
ROWS = [{**r, 's': NL['secs'][r['s']], 'h': NL['subs'][r['h']]} for r in NL['rows']]
FROM_NEWS = [r for r in ROWS if 'src' in r]
AT = {(r['c'], r['s']): r for r in FROM_NEWS}

class TheList(unittest.TestCase):
    def test_every_entry_names_its_newsletter_and_note(self):
        for b in NEWS['codes']:
            self.assertIn(b['from'], NEWS['newsletters']); self.assertIn(b['note'], NEWS['notes']); self.assertIn(b['from'], NEWS['notes'][b['note']])
            for c, d, f in b['rows']: self.assertRegex(c, r'^\d{3,6}$'); self.assertTrue(d); self.assertGreater(f, 0)
        for i in NEWS['newsletters'].values(): self.assertTrue(i['url'].startswith('https://www.gov.nl.ca/hcs/files/') and i['url'].endswith('.pdf'))

    def test_a_code_has_one_amount_in_a_section(self):
        keys = [(r[0], s) for b in NEWS['codes'] for s in b['sections'] for r in b['rows']]
        self.assertEqual(len(keys), len(set(keys)))

    def test_every_percentage_of_newsletter_26_06(self):
        self.assertEqual(dict(NEWS['percentages']['list']), {'Family Medicine': 17.45, 'Internal Medicine': 17.94, 'Neurology': 18.99, 'Psychiatry': 19.71, 'Paediatrics': 12.33,
            'Dermatology': 13.65, 'General Surgery': 23.48, 'Urology': 9.26, 'Orthopaedic Surgery': 9.26, 'Plastic Surgery': 14.59, 'Neurosurgery': 9.26, 'Ophthalmology': 9.26,
            'Otolaryngology (ENT)': 20.74, 'Obstetrics/Gynecology': 30.63, 'Radiology': 24.92, 'Anesthesiology': 17.48, 'Critical Care': 17.94})

class TheApp(unittest.TestCase):
    def test_every_listed_code_is_in_the_app(self):
        want = {(r[0], s): (r[2], b['from'], b['note']) for b in NEWS['codes'] for s in b['sections'] for r in b['rows']}
        got = {k: (r['f'], NL['meta']['srcs'][r['src']]['t'].split()[-1], r['mk']) for k, r in AT.items()}
        self.assertEqual(got, want)

    def test_virtual_care_has_the_rate_of_each_specialty(self):
        for c, s, f in [('50000', 'Family Medicine', 47.59), ('253', 'Internal Medicine', 166.22), ('254', 'Internal Medicine', 72.45), ('253', 'Developmental Neurology', 145.41),
                        ('253', 'Obstetrics and Gynecology and Gynecological Oncology', 106.03), ('265', 'Obstetrics and Gynecology and Gynecological Oncology', 170.37),
                        ('253', 'Psychiatry', 291.85), ('264', 'Psychiatry', 73.25), ('255', 'Anaesthesiology', 101.84), ('253', 'Paediatrics (Except Developmental Paediatrics)', 195.84),
                        ('253', 'Developmental Paediatrics', 195.84), ('254', 'Neurosurgery', 55.99), ('253', 'Radiology', 127.17)]:
            self.assertEqual(AT[c, VIS + s]['f'], f, (c, s)); self.assertIn('virtual', AT[c, VIS + s]['d'].lower())
        have = {s for c, s in AT if c == '253'}   # everyone but family and emergency physicians, for whom no newsletter gives a rate
        self.assertEqual({s['code'] for s in NL['meta']['skills']} - have, {VIS + 'Family Medicine', VIS + 'Emergency Medicine Specialist'})

    def test_only_newsletter_codes_have_no_page_and_they_link_to_the_newsletter(self):
        for r in ROWS: self.assertEqual(r['p'] == 0, 'src' in r, r['c'])
        for r in FROM_NEWS: self.assertIn(r['mk'], NL['meta']['markNotes']); self.assertIn('not printed in the', NL['meta']['markNotes'][r['mk']].lower())

    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_the_schedule_rates_stay_as_printed(self):
        r = next(x for x in ROWS if x['c'] == '127' and x['s'] == VIS + 'Family Medicine'); self.assertEqual(r['f'], 55.73)

    def test_the_percentage_is_told_apart(self):
        cav = NL['meta']['caveat']; self.assertIn('Claim the rate shown', cav['text']); self.assertIn('17.45%', cav['text']); self.assertIn('26-06', cav['url'])
        self.assertTrue(cav['url'].startswith('https://www.gov.nl.ca/'))
        told = [x['t'] for x in NL['rules'] if x['t'].endswith('% on top')]; self.assertEqual(len(told), len(NEWS['percentages']['list']))

class TheNewsletters(unittest.TestCase):
    """data-printed.json keeps what the newsletters themselves print, by a reading that does not use nl_newsletters.json."""
    GOT = nn.kept()
    def test_every_code_amount_specialty_and_source_is_printed_in_its_newsletter(self):
        self.assertEqual(nn.disagree([r for r in NL['rows'] if 'src' in r], NL['meta'], NL['secs'], self.GOT), [])
    def test_nothing_the_newsletters_print_is_left_out(self):
        self.assertEqual(nn.missing(self.GOT), []); self.assertEqual({n: len(l) for n, l in self.GOT.items()}, {'18-06': 3, '20-09': 42, '21-07': 1, '26-06': 25, '26-07': 1, '26-08': 2, '26-09': 33, '%': 17})
    def test_a_wrong_amount_specialty_or_a_left_out_code_is_noticed(self):
        urology = next(r for r in NL['rows'] if r['c'] == '253' and NL['secs'][r['s']] == VIS + 'Urology')
        self.assertTrue(nn.disagree([{**urology, 'f': 95.50}], NL['meta'], NL['secs'], self.GOT))     # Plastic Surgery's rate
        news = copy.deepcopy(NEWS); news['codes'] = [b for b in news['codes'] if b['from'] != '26-08']
        self.assertEqual([x.split()[0] for x in nn.missing(self.GOT, news)], ['54661', '54662'])

class ANewSchedule(unittest.TestCase):
    def go(self, rows=None, effective=NEWS['schedule'], news=None):
        rows = [{'c': '1', 'd': 'x', 's': s} for b in NEWS['codes'] for s in b['sections']] if rows is None else rows
        return nn.add(rows, [], {'effective': effective}, news)

    def test_stops_until_the_list_is_compared_with_the_new_schedule(self):
        self.go()
        with self.assertRaisesRegex(SystemExit, 'compare every newsletter code'): self.go(effective='2027-04-01')

    def test_stops_when_the_schedule_prints_the_code(self):
        rows = [{'c': '1', 'd': 'x', 's': s} for b in NEWS['codes'] for s in b['sections']] + [{'c': '253', 'd': 'Virtual consultation', 's': VIS + 'Urology'}]
        with self.assertRaisesRegex(SystemExit, 'now prints 253'): self.go(rows)

    def test_stops_when_a_section_is_unknown(self):
        news = copy.deepcopy(NEWS); news['codes'][0]['sections'] = ['Somewhere else']
        with self.assertRaisesRegex(SystemExit, 'no section'): self.go(news=news)

if __name__ == '__main__': unittest.main()
