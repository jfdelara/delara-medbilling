"""Bulletins and explanation codes for the regions besides Alberta, the edition changes, and the second reading. No network.
Run: python3 -m unittest discover -s tests/pipeline -v"""
import datetime, importlib.util, json, os, re, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', *path)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
bl = load('bulletins', 'provinces', 'bulletins.py')
sl = load('second_look', 'provinces', 'second_look.py')
ec = load('edition_changes', 'edition_changes.py')
DATA = os.path.join(ROOT, 'site', 'data')
def text(*p):
    with open(os.path.join(DATA, *p), encoding='utf-8') as f: return f.read()
def data(*p): return json.loads(text(*p))

HOSTS = {'MB': ('www.manitoba.ca',), 'SK': ('publications.saskatchewan.ca', 'www.saskatchewan.ca'), 'NL': ('www.gov.nl.ca',), 'NT': ('gnwt.ca', 'www.hss.gov.nt.ca'), 'YT': ('yukon.ca', 'apps.gov.yk.ca')}
HELD = {'BC', 'ON', 'QC', 'PE', 'NB', 'NS'}

class PublishedBulletins(unittest.TestCase):
    """The committed site/data/bull and site/data/expl files."""
    def test_only_regions_that_may_be_published(self):
        for d in ('bull', 'expl'):
            ids = {f[:-5] for f in os.listdir(os.path.join(DATA, d))}
            self.assertFalse(ids & HELD, f'{d}: held regions must not be published'); self.assertLessEqual(ids, set(HOSTS))
    def test_every_item_is_complete_and_official(self):
        for j, hosts in HOSTS.items():
            D = data('bull', j + '.json'); seen = set()
            self.assertTrue(D['meta']['publisher']); self.assertRegex(D['meta']['checked'], r'^20\d\d-\d\d-\d\d$')
            for i in D['items']:
                w = f'{j} {i["id"]}'
                self.assertNotIn(i['id'], seen, w); seen.add(i['id'])
                self.assertTrue(i['n'], w); self.assertRegex(i['u'], r'^https://', w); self.assertIn(i['u'].split('/')[2], hosts, w)
                self.assertTrue(re.fullmatch(r'20\d\d-\d\d-\d\d|19\d\d-\d\d-\d\d', i.get('d', '')) or i.get('dm'), w + ': no date')
                for c, p in i.get('c', {}).items(): self.assertRegex(c, r'^\d{1,6}[A-Z]?$', w); self.assertGreater(p, 0, w)
                for c in i.get('ch', []): self.assertIn(c['t'], ('new', 'removed', 'changed'), w); self.assertTrue(c['x'].strip(), w)
            order = [i['id'][2:7] for i in D['items'] if re.match(r'nl2\d-\d\d', i['id'])] if j == 'NL' else [i['d'] for i in D['items'] if i.get('d')]   # MCP: by newsletter number
            self.assertEqual(order, sorted(order, reverse=True), f'{j}: newest first')
    def test_yukon_says_when_its_fees_were_read(self):
        """A program can compare only the date on Yukon's page. "Last checked" under its fees is therefore the day on which the schedule itself was read, and its card names the same month."""
        y, m, _ = data('prov', 'YT.json')['meta']['checked'].split('-'); month = f'{datetime.date(int(y), int(m), 1):%B %Y}'
        self.assertIn(f'The fees in the app were read from it in {month}.', bl.NONE['YT']['intro'])
        for j, m in bl.NONE.items(): self.assertEqual((data('bull', j + '.json')['meta']['intro'], data('bull', j + '.json')['meta']['checked']), (m['intro'], m['looked']))
    def test_no_series_of_bulletins_is_lost(self):
        """On 25 December 2026 there were 12, 63 and 217. A region may take one down (bulletins.vanished() makes sure of it); a list that loses many was misread."""
        ids = {j: [i['id'] for i in data('bull', j + '.json')['items']] for j in ('MB', 'SK', 'NL')}
        self.assertEqual({re.match('[a-z]+', i).group() for i in ids['SK']}, {'news', 'bill', 'ops'}); self.assertGreater(len(ids['NL']), 195); self.assertGreater(len(ids['MB']), 9); self.assertGreater(len(ids['SK']), 56)
    def test_explanations(self):
        for j, n in (('MB', 437), ('SK', 241)):
            E = data('expl', j + '.json'); codes = [e['c'] for e in E['items']]
            self.assertEqual(len(codes), len(set(codes)), j); self.assertGreaterEqual(len(codes), n * 0.9, j)
            self.assertTrue(all(e['x'].strip() and e['p'] > 0 for e in E['items']), j); self.assertRegex(E['meta']['asOf'], r'^20\d\d-\d\d-\d\d$')
    def test_no_e_mail_addresses(self):
        for d in ('bull', 'expl'):
            for f in os.listdir(os.path.join(DATA, d)):
                self.assertEqual(re.findall(r'[\w.+-]+@[\w-]+\.[\w.]+', text(d, f)), [], f)

class ReadingHelpers(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(bl.iso('Effective October 1st, 2026'), '2026-10-01'); self.assertEqual(bl.iso('Sept. 30, 2025'), '2025-09-30'); self.assertEqual(bl.iso('in 2026'), '')
    def test_contacts_are_left_out(self):
        self.assertEqual(bl.no_contacts('Write to E-mail: someone@gov.example.ca today'), 'Write to (e-mail address in the official document) today')
    def test_headings_in_capitals_are_put_in_sentence_case(self):
        self.assertEqual(bl.sentence('NEW FEE CODES FOR MCP BILLING IN NEWFOUNDLAND AND LABRADOR'), 'New fee codes for MCP billing in Newfoundland and Labrador')
        self.assertEqual(bl.sentence('Already mixed Case'), 'Already mixed Case')
    def test_page_printed_in_front_of_the_text(self):
        e = {'x': 'Page 126 & 127: Comprehensive geriatric consultation', 'c': '12D'}; bl.sk_page_first(e)
        self.assertEqual((e['pg'], e['x'], e['c']), ('p. 126 & 127', 'Comprehensive geriatric consultation', '12D'))
        e = {'x': 'Page 137 Page 137: 42E 45E-47E Rate change Interview with Drugs'}; bl.sk_page_first(e)     # two lines run together: only codes and page are certain
        self.assertEqual((e['pg'], e['c']), ('p. 137', '42E, 45E-47E')); self.assertNotIn('Interview', e['x'])
        e = {'x': 'Paragraph on page 12 changed'}; bl.sk_page_first(e); self.assertEqual(e, {'x': 'Paragraph on page 12 changed'})

class OlderDocuments(unittest.TestCase):
    """The app links to them without reading them, so every check asks for their beginning."""
    def test_only_a_dead_address_counts(self):
        for status, body, err in (('200', b'%PDF-1.4 ...', None), ('404', b'', '404'), ('200', b'<html>Not found', 'not a PDF'), ('200', b'\xef\xbb\xbf%PDF-1.4', 'not a PDF'), ('500', b'', '500')):
            asked = []; it = {'id': 'news43', 'u': 'https://x/43', 'link_only': True, 'err': 'from before'}
            bl.open_one(it, '/nowhere', lambda url, dest=None, first=0: asked.append((url, dest, first)) or (status, body)); self.assertEqual((it.get('err'), asked), (err, [('https://x/43', None, 1024)])); self.assertNotIn('file', it)
    def test_the_first_bytes_are_asked_for_and_a_part_is_an_answer(self):
        def run(cmd, **kw): self.cmd = cmd; return mock.Mock(returncode=0, stdout=b'%PDF-1.4\n206')
        with mock.patch.object(bl.subprocess, 'run', run):
            self.assertEqual(bl.curl('https://x/43', first=1024), ('200', b'%PDF-1.4')); self.assertEqual(self.cmd[self.cmd.index('-r') + 1], '0-1023')
            self.assertEqual(bl.curl('https://x/43', tries=1)[0], '206'); self.assertNotIn('-r', self.cmd)      # nobody asked for a part: half a document is none

class EditionChanges(unittest.TestCase):
    def test_diff(self):
        old = ec.region({'subs': ['Visits'], 'rows': [{'c': '1A', 'd': 'Long enough to stand alone, this one', 'h': 0, 'f': 10.0}, {'c': '2A', 'd': 'First Physician', 'h': 0, 'f': 5.0}, {'c': '3A', 'd': 'x' * 40, 'h': 0, 'f': 7.0, 'an': 'L'}]})
        new = ec.region({'subs': ['Visits'], 'rows': [{'c': '1A', 'd': 'Long enough to stand alone, this one', 'h': 0, 'f': 11.0}, {'c': '3A', 'd': 'other words ' * 4, 'h': 0, 'f': 7.0}, {'c': '4A', 'd': 'Second Physician', 'h': 0, 'f': 'BR'}]})
        d = ec.diff(old, new)
        self.assertEqual(d['added'], [['4A', 'Visits: Second Physician']]); self.assertEqual(d['removed'], [['2A', 'Visits: First Physician']])
        self.assertEqual(d['changed'], ['1A'])    # new wording or units are not a new amount
    def test_expand(self):
        self.assertEqual(ec.expand('85A-90A'), ['85A', '86A', '87A', '88A', '89A', '90A']); self.assertEqual(ec.expand('144P, 145P'), ['144P', '145P'])
        self.assertEqual(ec.expand('8-10'), ['8', '9', '10']); self.assertEqual(ec.expand(['8162', '8163']), ['8162', '8163']); self.assertEqual(ec.expand(None), [])
    def test_add_replaces_the_same_edition_and_uses_the_bulletins_words(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'changes.json'); d = {'added': [['85A', 'First Physician']], 'removed': [], 'changed': ['1A', '2A']}
            ec.add('SK', '2026-04-01', '2026-10-01', 'T', 'https://x/1', 'N1', d, path=p); ec.add('SK', '2025-10-01', '2026-04-01', 'T', 'https://x/0', 'N0', d, path=p)
            bull = {'items': [{'d': '2026-10-01', 'ch': [{'t': 'new', 'c': '85A-90A', 'x': 'Orders under the Act'}]}, {'d': '2026-04-01', 'ch': [{'t': 'new', 'c': '85A', 'x': 'older'}]}]}
            ec.add('SK', '2026-04-01', '2026-10-01', 'T', 'https://x/2', 'N2', d, path=p, words=ec.words(bull, '2026-04-01', '2026-10-01'))
            
            with open(p, encoding='utf-8') as f: j = json.load(f)
            self.assertEqual([(e['to'], e['n']) for e in j['SK']], [('2026-10-01', 'N2'), ('2026-04-01', 'N0')])
            self.assertEqual(j['SK'][0]['added'], [['85A', 'Orders under the Act']]); self.assertEqual(j['SK'][0]['amounts'], 2)
    def test_committed_changes_agree_with_the_lists(self):
        j = data('changes.json'); lists = {'AB': set(ec.alberta(data('codes.json')))}
        for k in [k for k in j if k != 'note']:
            self.assertNotIn(k, HELD); now = lists.get(k) or {r['c'] for r in data('prov', k + '.json')['rows']}
            e = j[k][0]
            self.assertEqual([c for c, _ in e['added'] if c not in now], [], f'{k}: a code shown as new is not in the list')
            self.assertEqual([c for c, _ in e['removed'] if c in now], [], f'{k}: a code shown as removed is still in the list')
            self.assertLess(e['from'], e['to']); self.assertRegex(e['u'], r'^https://')

def pages(*text): return mock.patch.object(sl, 'raw_pages', lambda pdf, jid='': list(text))
class SecondLook(unittest.TestCase):
    """The second reading must stop a wrong removal, a wrong amount and a code that is not in the document."""
    def look(self, jid, page, rows, **delta):
        with pages(page): return sl.check(jid, 'x.pdf', None, {'rows': rows}, {'added': [], 'removed': [], 'changed': [], **delta})
    def test_a_code_that_is_still_printed_is_not_removed(self):
        page = '98H first unit $98.20 $98.20 0\n99H\n-- each additional $49.10 $49.10 0\n'       # 99H alone on its line: the main reader missed it (Oct 2026)
        self.assertIn('99H would be removed, but the new document still lists it', self.look('SK', page, [], removed=[['99H', 'each additional']])[0])
        self.assertEqual(self.look('SK', page, [], removed=[['162A', 'Vaccination']]), [])
        self.assertIn('still mentions it', self.look('SK', 'See service code 162A for details\n', [], removed=[['162A', 'Vaccination']])[0])
    def test_amounts_must_be_printed_beside_the_code(self):
        page = '39A Rape victim $476.10 $476.10\n40A Other service $20.00 $18.00\n'
        self.assertEqual(self.look('SK', page, [{'c': '40A', 'p': 1, 'sp': 20.0, 'gp': 18.0}], changed=['40A']), [])
        self.assertIn('sp=476.1 not printed', self.look('SK', page, [{'c': '40A', 'p': 1, 'sp': 476.1, 'gp': 18.0}], changed=['40A'])[0])
        self.assertIn('not found on PDF page 1', self.look('SK', page, [{'c': '41A', 'p': 1, 'sp': 1.0}], added=[['41A', 'New']])[-1])
    def test_dotted_leaders_wrapped_lines_and_cents(self):
        self.assertEqual(self.look('MB', '8403 Subsequent Visit......61.43\n8404 Other ....9.00\n', [{'c': '8403', 'p': 1, 'f': 61.43}], changed=['8403']), [])
        self.assertTrue(self.look('MB', '8403 Subsequent Visit......161.43\n', [{'c': '8403', 'p': 1, 'f': 61.43}], changed=['8403']))        # 161.43 is not 61.43
        wrapped = '92520 - each additional level – to 92510, 92512,\n92514 add .............. 291.90 5\n92530 Next ..... 10.00\n'
        self.assertEqual(self.look('NL', wrapped, [{'c': '92520', 'p': 1, 'f': 291.9}], changed=['92520']), [])
        self.assertTrue(self.look('NL', wrapped, [{'c': '92520', 'p': 1, 'f': 10.0}], changed=['92520']))                                      # the neighbour's amount does not count
        self.assertEqual(self.look('NL', '54006 Direct nasal tests ........ .98\n', [{'c': '54006', 'p': 1, 'f': 0.98}], changed=['54006']), [])
    def test_manitoba_units_words_and_tariffs_named_in_a_sentence(self):
        look = lambda page, code, f: self.look('MB', page, [{'c': code, 'p': 1, 'f': f}], changed=[code])
        blocks = '~5312* Facial nerve...... 30\n5318* Phrenic...... 60\n'
        self.assertEqual(look(blocks, '5318', '60 units') + look(blocks, '5312', '30 units'), [])
        self.assertTrue(look(blocks, '5318', '30 units'))                                                                                     # the amount of the line above does not count
        hourly = 'Tariff 8210\u2014Block A\u2014one anesthetist at $60.04 per\nhour. Tariff 8211\u2014Block B at $75.10 per hour.\n'
        self.assertEqual(look(hourly, '8210', 60.04) + look(hourly, '8211', 75.1), []); self.assertTrue(look(hourly, '8210', 75.1))
        rule = 'The unit value of a consultation (tariff 8550 or 8516) is seventy-two (72) units. Tariff 8515 is 30 units.\n'
        self.assertEqual(look(rule, '8550', '72 units'), []); self.assertTrue(look(rule, '8550', '30 units'))
        exam = '8481 Store and Forward Service\nClaim rate equal to appropriate regional\nhistory and examination rate.\n8482 Other ... 9.00\n'
        self.assertEqual(look(exam, '8481', 'Regional exam rate'), []); self.assertTrue(look(exam, '8481', 'Consultation rate'))
        self.assertEqual(look('6015 Special test...... 98.\n', '6015', '98. (as printed)'), [])
        self.assertEqual(sl.listed('MB', [blocks, hourly]), {'5312', '5318', '8210', '8211'})
    def test_a_newsletter_code_is_compared_with_its_newsletter_not_with_the_schedule(self):
        nl = data('prov', 'NL.json'); letters = sl.newsletters().kept(); flu = next(r for r in nl['rows'] if r['c'] == '54650'); schedule = '54000 Injection ...... 10.00\n'
        def go(row, added='54650', srcs=nl['meta']['srcs']):
            with mock.patch.object(sl, 'raw_pages', lambda *a: [schedule]):
                return sl.check('NL', 'x.pdf', None, {'rows': [row], 'secs': nl['secs'], 'meta': {'srcs': srcs}}, {'added': [[added, 'x']], 'removed': []}, letters=letters)
        self.assertEqual(go(flu), [])
        self.assertIn('does not print this amount', go({**flu, 'f': 17.61})[0])                                                     # another amount
        self.assertIn('not in nl_newsletters.json', go({**flu, 'src': 1})[0])                                                         # another newsletter
        self.assertIn('links to', go(flu, srcs=[{**nl['meta']['srcs'][0], 'url': 'https://example.org/x.pdf'}])[0])                     # another source
        self.assertTrue(go({'c': '54651', 'p': 0, 'src': 0, 'f': 17.16, 's': flu['s']}, added='54651'))                                  # a code that no newsletter prints
    def test_corrections_are_not_news(self):
        new, missed = sl.corrections({'added': [['1A', 'x'], ['2A', 'y']]}, {'2A', '3A'}); self.assertEqual(([c for c, _ in new], [c for c, _ in missed]), (['1A'], ['2A']))
    def test_printed_codes_are_kept_for_every_region_that_has_a_document(self):
        for j in ('MB', 'SK', 'NL', 'NT'):
            b = sl.before(j); rows = {r['c'] for r in data('prov', j + '.json')['rows'] if 'src' not in r}   # 'src': from a newsletter, not from the schedule
            self.assertEqual(rows - b, set(), f'{j}: a code in the app is not printed in the document')
    def test_nwt_codes_split_over_two_lines(self):
        out = type('R', (), {'stdout': '(+) OB-\n021A\nUltrasound guidance\n83.08\n'.encode()})
        with mock.patch.object(sl.subprocess, 'run', lambda *a, **k: out): p = sl.raw_pages('x.pdf', 'NT')
        self.assertIn('OB-021A', sl.at_start('NT', p))

if __name__ == '__main__': unittest.main()
