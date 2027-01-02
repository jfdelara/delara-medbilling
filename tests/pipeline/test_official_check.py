"""The check of the official sources (scripts/data-pipeline.py) played through from beginning to end, without network: a copy of the app, a tariff
made up from the real list of the Northwest Territories (or Saskatchewan's), and a reader that reads what each test tells it to. The second reading, the checks, the
notice and everything that is written are the real ones. Run: python3 -m unittest discover -s tests/pipeline -v"""
import copy, csv, hashlib, importlib.util, json, os, re, shutil, stat, subprocess, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', *path)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
cl = load('check_log', 'check_log.py'); ed = load('editions_t', 'provinces', 'editions.py'); bl = load('bulletins_t', 'provinces', 'bulletins.py'); un = load('update_notice_t', 'update_notice.py'); pl = load('phone_lists_o', 'phone_lists.py'); sl = load('second_look_t', 'provinces', 'second_look.py'); ec = load('edition_changes_t', 'edition_changes.py')

# ------------------------------------------------------------------ a whole run
READER = '''"""Stands in for the real build script: the app's list becomes what raw/read-<ID>.json says our reader has read."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); facts = json.load(open(os.path.join(ROOT, 'scripts', 'provinces', 'editions.json')))
for jid in sys.argv[1:]:
    d = json.load(open(os.path.join(ROOT, 'raw', f'read-{jid}.json'))); print('\\n'.join(d.pop('says', []))); d['meta'].update({k: facts[jid][k] for k in ('edition', 'effective', 'effectiveLabel')}); d['meta']['checked'] = '2027-01-15'
    json.dump(d, open(os.path.join(ROOT, 'site', 'data', 'prov', jid + '.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
def checked(pdf): return '2027-01-15'
'''
POPPLER = '#!/bin/sh\n# stands in for pdftotext: prints the text kept beside the "PDF"\nfor a in "$@"; do case "$a" in *.pdf) cat "$a.txt";; esac; done\n'

class WholeRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = tempfile.mkdtemp(prefix='fd-check-'); cls.first = os.path.join(cls.top, 'first'); os.makedirs(cls.first)
        for d in ('scripts', 'site'): shutil.copytree(os.path.join(ROOT, d), os.path.join(cls.first, d), ignore=shutil.ignore_patterns('__pycache__', 'icons', '*.png'))
        for f in ('data-sources.lock.json', 'data-printed.json'): shutil.copy(os.path.join(ROOT, f), cls.first)
        os.makedirs(os.path.join(cls.first, 'raw', 'provinces')); os.makedirs(os.path.join(cls.first, 'bin'))
        for p, t in (('bin/pdftotext', POPPLER), ('scripts/provinces/build_prov.py', READER), ('scripts/reviewed.json', '{}')):
            with open(os.path.join(cls.first, p), 'w', encoding='utf-8') as f: f.write(t)
        os.chmod(os.path.join(cls.first, 'bin', 'pdftotext'), stat.S_IRWXU)
        # this world begins with these two editions in the app, whatever the real app has by now
        at = lambda *p: os.path.join(cls.first, *p); facts = ed.load(at('scripts', 'provinces', 'editions.json')); changes = at('site', 'data', 'changes.json')
        with open(changes, encoding='utf-8') as f: told = json.load(f)
        for jid, day in (('NT', '2025-04-01'), ('SK', '2026-10-01')):
            facts[jid].update(cls.edition(day)); told.pop(jid, None); path = at('site', 'data', 'prov', jid + '.json')
            with open(path, encoding='utf-8') as f: region = json.load(f)
            region['meta'].update(cls.edition(day))
            with open(path, 'w', encoding='utf-8') as f: json.dump(region, f, ensure_ascii=False, separators=(',', ':'))
        ed.save(facts, at('scripts', 'provinces', 'editions.json'))
        with open(changes, 'w', encoding='utf-8') as f: json.dump(told, f, ensure_ascii=False)
    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.top, ignore_errors=True)
    def setUp(self):
        self.dir = os.path.join(self.top, self._testMethodName); shutil.copytree(self.first, self.dir); self.addCleanup(shutil.rmtree, self.dir, True)
        self.found = {'NU': {'opens': True}}; self.says = []; self.world('NT')
    # -- the made-up world
    def world(self, jid):
        """The app has the list of this region, and its official document says the same."""
        self.jid, self.now, self.facts = jid, self.json(f'site/data/prov/{jid}.json'), self.json('scripts/provinces/editions.json')[jid]; self.pdf = self.facts['file']
        self.publish(self.now['rows']); lock = self.json('data-sources.lock.json'); lock['sources']['provinces/' + self.pdf] = self.sha(self.pdf); self.write('data-sources.lock.json', lock)
        printed = self.json('data-printed.json'); printed[jid] = ' '.join(sorted({r['c'] for r in self.now['rows']})); self.write('data-printed.json', printed)
    def path(self, *p): return os.path.join(self.dir, *p)
    def json(self, p):
        with open(self.path(p), encoding='utf-8') as f: return json.load(f)
    def write(self, p, obj):
        with open(self.path(p), 'w', encoding='utf-8') as f: json.dump(obj, f, ensure_ascii=False)
    def sha(self, f, *folder):
        with open(self.path('raw', *(folder or ('provinces',)), f), 'rb') as fh: return hashlib.sha256(fh.read()).hexdigest()
    def publish(self, printed, read=None, stamp='', **facts):
        """The government publishes a tariff that prints these rows; our reader reads the rows of read (default: the same)."""
        pages = {}
        for r in printed: pages.setdefault(r['p'], []).append(f"{r['c']} the service " + ' '.join(f'{v:.2f}' if isinstance(v, (int, float)) else ' '.join(sl.money(v)) for v in (r[k] for k in sl.AMOUNTS if k in r)))
        text = '\f'.join('\n'.join(pages.get(n, [f'page {n}'])) for n in range(1, max(pages) + 1)) + stamp
        self.document('provinces/' + self.pdf, text); self.write(f'raw/read-{self.jid}.json', {**self.now, 'rows': printed if read is None else read, 'says': self.says})
        self.found[self.jid] = {'facts': {**self.facts, **facts}, 'coming': None, 'notes': []}
    def document(self, name, text):
        os.makedirs(os.path.dirname(self.path('raw', name)), exist_ok=True)
        for p, t in ((name, '%PDF-1.7 ' + text), (name + '.txt', text)):
            with open(self.path('raw', p), 'w', encoding='utf-8') as f: f.write(t)
    @staticmethod
    def edition(d='2027-01-01'): return {'effective': d, 'effectiveLabel': 'Effective ' + ed.long(d), 'edition': 'Effective ' + ed.spoken(d)}
    def check(self, *args, only=('NT',), day='2027-01-15'):
        self.write('raw/found.json', self.found); before = self.state()
        r = subprocess.run([sys.executable, 'scripts/data-pipeline.py', 'run', '--offline', '--date', day, '--only', *only, *args], cwd=self.dir, capture_output=True, text=True, env={**os.environ, 'PATH': self.path('bin') + os.pathsep + os.environ['PATH'], 'GITHUB_OUTPUT': self.path('output')})
        self.assertIn(r.returncode, (0, 3), r.stderr[-3000:]); self.result = self.json('result.json'); self.region = {x['id']: x for x in self.result['regions']}
        with open(self.path('notice.md'), encoding='utf-8') as f: self.notice = f.read()
        self.touched = sorted(k for k, v in self.state().items() if v != before.get(k)); return r.returncode
    def state(self):
        out = {}
        for top in ('site', 'scripts', 'data-sources.lock.json', 'data-printed.json'):
            for dp, _, fs in os.walk(self.path(top)) if os.path.isdir(self.path(top)) else [(self.dir, [], [top])]:
                for f in fs:
                    if '__pycache__' in dp: continue
                    p = os.path.join(dp, f)
                    with open(p, 'rb') as fh: out[os.path.relpath(p, self.dir)] = fh.read()
        return out
    def changed_rows(self):
        """A new edition: one code more, one less, one with another fee. Returns (rows, the code added, the one removed, the one changed)."""
        rows = copy.deepcopy(self.now['rows']); once = [r for r in rows if isinstance(r['f'], float) and sum(x['c'] == r['c'] for x in rows) == 1]
        gone, up = once[10], once[20]; rows.remove(gone); up['f'] = round(up['f'] * 1.1, 2); rows.append({**once[30], 'c': 'ZZ-901', 'd': 'A service that is new this year', 'f': 12.5}); return rows, 'ZZ-901', gone['c'], up['c']
    WROTE = ['data-printed.json', 'data-sources.lock.json', 'scripts/provinces/editions.json', 'site/data/changes.json', 'site/data/lists.json', 'site/data/prov/NT.json', 'site/sw.js']

    # -- the days
    def test_nothing_new(self):
        self.assertEqual(self.check(), 0); self.assertEqual((self.result['status'], self.result['read'], self.result['attention'], self.touched), ('unchanged', True, [], []))
        self.assertIn('**Northwest Territories**: nothing new. In the app: Effective April 1, 2025.', self.notice)
        with open(self.path('output')) as f: self.assertEqual(f.read(), 'status=unchanged\nread=true\nattention=false\n')
    def test_a_new_edition_goes_in_and_every_change_is_reported(self):
        rows, new, gone, up = self.changed_rows(); self.publish(rows, **self.edition()); self.assertEqual(self.check(), 0)
        self.assertEqual((self.result['status'], self.region['NT']['list'], self.touched), ('changed', 'changed', self.WROTE))
        self.assertEqual({r['c'] for r in self.json('site/data/prov/NT.json')['rows']}, {r['c'] for r in rows}); self.assertEqual(self.json('site/data/prov/NT.json')['meta']['effective'], '2027-01-01')
        self.assertEqual(self.json('data-sources.lock.json')['sources']['provinces/' + self.pdf], self.sha(self.pdf)); self.assertIn(new, self.json('data-printed.json')['NT'])
        self.assertEqual(self.json('site/data/lists.json')['files'], pl.fingerprints(self.path('site', 'data')))     # so the phone apps fetch it
        e = self.json('site/data/changes.json')['NT'][0]; self.assertEqual((e['from'], e['to'], [c for c, _ in e['added']], [c for c, _ in e['removed']], e['amounts']), ('2025-04-01', '2027-01-01', [new], [gone], 1))
        for words in ('New edition: Effective January 1, 2027 (before: Effective April 1, 2025).', f'Added 1 code: {new} A service that is new this year ($12.50).', f'Removed 1 code: {gone} ', f'Changed fees on 1 code: {up} $'): self.assertIn(words, self.notice)
        with open(self.path('changes.csv'), encoding='utf-8-sig', newline='') as f: lines = [(l['Change'], l['Code']) for l in csv.DictReader(f)]
        self.assertEqual(lines, [('New code', new), ('Removed code', gone), ('Changed amount', up)])
    def test_a_misread_document_is_held_and_nothing_of_it_stays(self):
        rows, _, gone, up = self.changed_rows(); wrong = copy.deepcopy(rows); next(r for r in wrong if r['c'] == up)['f'] = 1.23
        self.publish(rows, read=wrong, **self.edition()); self.assertEqual(self.check(), 3)
        self.assertEqual((self.result['status'], self.region['NT']['list'], self.result['read'], self.touched), ('unchanged', 'held', True, []))
        self.assertIn(f'{up} on PDF page', self.region['NT']['held']['list'][0]); self.assertIn('f=1.23 not printed beside the code', self.notice); self.assertIn('fee list: something new, held back', self.notice)
        self.assertNotIn('Added', self.notice); self.assertNotIn('New edition', self.notice)
    def test_no_code_is_removed_on_the_word_of_one_reader(self):
        lost = self.now['rows'][40]['c']; self.publish(self.now['rows'], read=[r for r in self.now['rows'] if r['c'] != lost], **self.edition()); self.assertEqual(self.check(), 3)
        self.assertEqual(self.touched, []); self.assertIn(f'{lost} would be removed, but the new document still lists it', self.notice)
    def test_a_finding_that_somebody_looked_at_no_longer_holds_that_edition(self):
        rows, _, _, up = self.changed_rows(); wrong = copy.deepcopy(rows); next(r for r in wrong if r['c'] == up)['f'] = 1.23; self.publish(rows, read=wrong, **self.edition())
        self.write('scripts/reviewed.json', {'NT': {'2026-01-01': {up: 'another edition'}}}); self.assertEqual(self.check(), 3)
        self.write('scripts/reviewed.json', {'NT': {'2027-01-01': {up: 'read on the page: 1.23 is right'}}}); self.check(); self.assertEqual(self.region['NT']['list'], 'changed')
    def test_a_source_that_does_not_answer_keeps_what_the_app_has_and_stops_nobody_else(self):
        rows, new, *_ = self.changed_rows(); self.publish(rows, **self.edition()); self.found.update({'SK': {'error': 'the document could not be downloaded'}, 'papers SK': {'error': 'HTTP 503'}, 'AB': {'error': 'HTTP 500'}})
        self.assertEqual(self.check(only=('AB', 'SK', 'NT', 'NU', 'YT')), 3); self.assertFalse(self.result['read']); self.assertEqual(self.touched, self.WROTE)
        self.assertEqual({k: (v['list'], v['papers']) for k, v in self.region.items()}, {'AB': ('unread', 'unread'), 'SK': ('unread', 'unread'), 'NT': ('changed', None), 'NU': ('none', None), 'YT': ('by hand', None)})
        for words in ('**Alberta**: fee list: could not be read; bulletins and explanations: could not be read.', '- The document could not be downloaded', '**Nunavut**: no fee schedule in the app.', '**Yukon**: not looked at in this run.'): self.assertIn(words, self.notice)
    def test_an_edition_published_early_waits_for_its_day(self):
        self.found['NT'] = {'facts': None, 'coming': {**self.facts, **self.edition('2027-04-01')}, 'notes': []}; self.assertEqual(self.check(), 0)
        self.assertEqual((self.region['NT']['list'], self.result['coming'], self.result['read'], self.touched), ('waiting', ['2027-04-01'], True, []))
        self.assertIn('Published already, takes effect on 1 April 2027: it goes into the app on that day.', self.notice)
    def test_the_same_tariff_issued_again_is_no_change(self):
        self.publish(self.now['rows'], stamp='\n printed again'); self.assertEqual(self.check(), 0); self.assertEqual((self.region['NT']['list'], self.touched), ('unchanged', []))
    def test_a_tariff_issued_again_with_other_page_numbers_keeps_the_links_right(self):
        rows = [{**r, 'p': r['p'] + 1} for r in self.now['rows']]; self.publish(rows); self.assertEqual(self.check(), 0); self.assertEqual(self.region['NT']['list'], 'changed')
        self.assertEqual(self.touched, [f for f in self.WROTE if f not in ('scripts/provinces/editions.json', 'site/data/changes.json')])     # no new edition, and nothing under "What changed"
        self.assertEqual(self.json('site/data/prov/NT.json')['rows'], rows)
        self.assertIn('**Northwest Territories**: updated.\n- No code, amount or wording is different, only page numbers, headings or links.\n', self.notice)
    def test_a_corrected_tariff_with_the_same_date_is_a_change_of_today(self):
        rows, new, gone, _ = self.changed_rows(); self.publish(rows); self.check(); e = self.json('site/data/changes.json')['NT'][0]
        self.assertEqual((e['from'], e['to'], len(e['added']), len(e['removed'])), ('2025-04-01', '2027-01-15', 1, 1))
    def test_a_code_our_reader_had_missed_is_not_announced_as_new(self):
        rows, new, *_ = self.changed_rows(); self.publish(rows, **self.edition()); p = self.json('data-printed.json'); p['NT'] += ' ' + new; self.write('data-printed.json', p); self.check()
        self.assertEqual(self.json('site/data/changes.json')['NT'][0]['added'], []); self.assertIn(f'Of the added codes, 1 was already in the official list before and missing from the app: {new}.', self.notice)
    def test_many_fees_that_double_at_once_are_held(self):
        rows = copy.deepcopy(self.now['rows']); [r.update(f=round(r['f'] * 2.5, 2)) for r in rows[:40] if isinstance(r['f'], float)]; self.publish(rows, **self.edition()); self.assertEqual(self.check(), 3)
        self.assertEqual(self.touched, []); self.assertIn('fees more than doubled or fell to less than half: a column may have been misread', self.notice)
    def test_what_a_reader_could_not_decide_is_in_the_notice(self):
        self.says = ['NT 1475 rows', 'NT: a remark to read (page 12): Payable once a day', *(f'NT: remark {n} is no longer printed' for n in range(1, 7)), 'SK: not of this region']
        rows, *_ = self.changed_rows(); self.publish(rows, **self.edition()); self.assertEqual(self.check(), 3); self.assertEqual((self.region['NT']['list'], self.touched), ('changed', self.WROTE))
        self.assertIn('- To read in the document before this goes out: a remark to read (page 12): Payable once a day; remark 1 is no longer printed; ', self.notice); self.assertIn('; and 2 more in result.json.', self.notice)
        self.assertEqual(self.region['NT']['questions'], [x[4:] for x in self.says[1:-1]])
    def test_a_code_that_is_dropped_without_a_word(self):
        self.world('SK'); once = [r for r in self.now['rows'] if sum(x['c'] == r['c'] for x in self.now['rows']) == 1]; said, quiet = once[10]['c'], once[20]['c']
        self.publish([r for r in self.now['rows'] if r['c'] not in (said, quiet)], **self.edition('2027-04-01')); self.found['papers SK'] = {'error': 'HTTP 503'}
        bull = self.json('site/data/bull/SK.json'); bull['items'].insert(0, {'id': 'news66', 'k': 'news', 'n': 'Physicians’ Newsletter No. 66', 'd': '2027-04-01', 'u': 'https://x/66', 'ch': [{'t': 'removed', 'c': said, 'x': 'An old service'}]}); self.write('site/data/bull/SK.json', bull)
        self.assertEqual(self.check(only=('SK',), day='2027-04-15'), 3); self.assertEqual((self.region['SK']['list'], [c for c, *_ in self.region['SK']['fees']['removed']], self.region['SK']['unannounced']), ('changed', [said, quiet], [quiet]))
        self.assertIn(f'- No longer in the official list, but not named in any bulletin since 1 October 2026, so it may be a misprint: {quiet}.\n', self.notice)
    def test_a_bulletin_that_is_corrected_at_its_address_is_reported_once(self):
        old = self.json('site/data/bull/SK.json')['items']; b = next(i for i in old if i['k'] == 'ops'); doc = f"bulletins/SK/{b['id']}.pdf"; self.found['SK'] = {'error': 'the document could not be downloaded'}
        def run(text):
            self.document(doc, text); self.found['papers SK'] = {'items': [{**{k: b[k] for k in ('id', 'k', 'n', 'd', 'u')}, 'file': b['id'] + '.pdf', 'sha': self.sha(doc.split('/')[-1], 'bulletins', 'SK')}], 'extra': [], 'checked': '2027-01-15', 'kept': [i['id'] for i in old if i is not b], 'gone': []}
            self.check(only=('SK',)); return self.region['SK']['papers'], self.region['SK'].get('again'), self.touched
        said, again, touched = run('Operations Bulletin\nThe office is open from 8 to 4.'); self.assertEqual((said, again), ('changed', [b['n']])); self.assertIn('site/data/bull/SK.json', touched)    # shorter than the real one: its entry is another
        self.assertEqual(run('Operations Bulletin\nThe office is open from 8 to 4.'), ('unchanged', None, []))
        self.assertEqual(run('Operations Bulletin\nThe office is open from 9 to 5.'), ('changed', [b['n']], ['data-sources.lock.json'])); self.assertEqual(self.result['status'], 'changed')
        self.assertIn(f"Issued again at the same address: {b['n']}. Read what is different.\n", self.notice); self.assertEqual(run('Operations Bulletin\nThe office is open from 9 to 5.'), ('unchanged', None, []))
    def test_an_older_bulletin_whose_link_dies_or_comes_back(self):
        old = self.json('site/data/bull/SK.json')['items']; b = next(i for i in old if i['k'] == 'news' and i['d'] < '2021' and i.get('x') != 'closed'); self.found['SK'] = {'error': 'the document could not be downloaded'}
        def run(err):
            self.found['papers SK'] = {'items': [{**{k: b[k] for k in ('id', 'k', 'n', 'd', 'u')}, 'link_only': True, **({'err': err} if err else {})}], 'extra': [], 'checked': '2027-01-15', 'kept': [i['id'] for i in old if i is not b], 'gone': []}
            self.check(only=('SK',)); return self.region['SK']['papers'], next(i.get('x') for i in self.json('site/data/bull/SK.json')['items'] if i['id'] == b['id'])
        link = f"[{b['n']}]({b['u']}) ({un.day(b['d'])}).\n"
        self.assertEqual(run('500'), ('unchanged', None)); self.assertIn(f"Not opened today, the app keeps what it has: {b['n']}.\n", self.notice)      # the server is in trouble: that says nothing about the document
        self.assertEqual(run('404'), ('changed', 'closed')); self.assertIn('- Bulletins that no longer open at their official address, so the app lists their title only: ' + link, self.notice); self.assertNotIn('Not opened today', self.notice)
        self.assertEqual(run('404'), ('unchanged', 'closed')); self.assertEqual(run('500'), ('unchanged', 'closed')); self.assertNotIn(b['n'], self.notice)       # told once
        self.assertEqual(run(None), ('changed', None)); self.assertIn('- Bulletins that open again: ' + link, self.notice)
    def test_a_fault_from_before_never_holds_another_region(self):
        c = self.json('site/data/changes.json'); c['SK'] = [{'from': '2026-04-01', 'to': '2026-10-01', 'added': [['999Z', 'never there']], 'removed': [], 'amounts': 0}]; self.write('site/data/changes.json', c); rows, *_ = self.changed_rows(); self.publish(rows, **self.edition())
        self.assertEqual(self.check(), 3); self.assertEqual(self.region['NT']['list'], 'changed'); self.assertEqual([x for x in self.result['attention'] if '999Z' not in x], []); self.assertIn('Not from this run: changes.json: SK', self.result['attention'][0])
    def test_yukon_and_nunavut_are_in_every_notice(self):
        day = self.json('scripts/provinces/editions.json')['YT']['pageUpdated']; self.found['NU'] = {'opens': False}
        self.check('--yukon', day, only=('NU', 'YT')); self.assertEqual(self.region['YT']['list'], 'unchanged'); self.assertIn('The link to the Medical Care Regulations in the app does not open.', self.notice)
        self.found['NU'] = {'opens': True, 'new': ['R-002-2027 - Medical Care Regulations, amendment']}
        self.assertEqual(self.check('--yukon', day, only=('NU', 'YT')), 3); self.assertIn('New regulation on medical care: R-002-2027 - Medical Care Regulations, amendment.', self.notice)
        self.write('scripts/reviewed.json', {'NU': {'regulations': {'R-002-2027': 'changes the forms, not the Schedule'}}}); self.assertEqual(self.check('--yukon', day, only=('NU', 'YT')), 0)
        self.assertEqual(self.check('--yukon', '2027-01-04', only=('NU', 'YT')), 3); self.assertEqual(self.region['YT']['list'], 'held'); self.assertIn('yukon.ca/payment-schedule was updated on 4 January 2027', self.notice)
    def test_a_new_publication_of_the_nwt_has_to_be_read(self):
        self.found['NT']['listed'] = {'new': ['Billing Bulletin (2027-01), https://gnwt.ca/resources/billing-bulletin-1']}; self.assertEqual(self.check(), 3); self.assertEqual((self.region['NT']['list'], self.result['read'], self.touched), ('unchanged', True, []))
        self.assertIn('- New in the government’s list of publications: Billing Bulletin (2027-01), https://gnwt.ca/resources/billing-bulletin-1. Read whether it is about physicians’ fees.', self.notice)
        self.found['NT']['listed'] = {'error': 'LookupError: no answer'}; self.assertEqual(self.check(), 0); self.assertTrue(self.result['read']); self.assertIn('- The government\'s list of publications could not be read (LookupError: no answer).', self.notice)
        self.found['NT']['listed'] = {'new': []}; self.assertEqual(self.check(), 0); self.assertNotIn('list of publications', self.notice)
    def test_yukons_fees_never_count_as_checked_because_its_page_did_not_change(self):
        rows, *_ = self.changed_rows(); self.publish(rows, **self.edition()); read = self.json('site/data/prov/YT.json')['meta']['checked']
        self.assertEqual(self.check('--yukon', self.json('scripts/provinces/editions.json')['YT']['pageUpdated'], only=('NT', 'YT')), 0); self.assertEqual(self.result['status'], 'changed')
        self.assertEqual([self.json(f'site/data/prov/{j}.json')['meta']['checked'] for j in ('NT', 'YT')], [self.result['day'], read]); self.assertNotEqual(read, self.result['day'])
        self.assertIn('Only the date on its page could be compared, not the fees', self.notice); self.assertIn(f'The fees in the app were read on {int(read[8:])} ', self.notice)

# ------------------------------------------------------------------ which edition is in force
class Editions(unittest.TestCase):
    MB = '<a href="https://www.manitoba.ca/health/documents/physmanual.pdf"><strong>Physician&rsquo;s Manual updated %s</strong></a>'
    SK = lambda self, *days: json.dumps({'productFormats': [{'productFormatId': n, 'formatPublicationDate': d if n else None, 'description': 'Payment Schedule ' + ed.spoken(d), 'language': 'English'} for n, d in enumerate(days)]})
    def get(self, body, status='200'): return lambda url: (status, body.encode())
    def test_the_edition_in_force_and_the_next_one(self):
        page = self.SK('2026-10-01', '2027-04-01', '2026-04-01'); now, later = ed.newest('SK', self.get(page), '2027-03-31')
        self.assertEqual((now['effective'], later['effective'], now['edition']), ('2026-10-01', '2027-04-01', 'October 1, 2026 edition')); self.assertTrue(now['url'].endswith('/formats/0/download'))
        self.assertEqual([x and x['effective'] for x in ed.newest('SK', self.get(page), '2027-04-01')], ['2027-04-01', None])                  # from the first day on
    def test_manitoba_keeps_one_address_so_the_date_decides(self):
        self.assertEqual([x and x['effective'] for x in ed.newest('MB', self.get(self.MB % 'April 1, 2027'), '2027-03-20')], [None, '2027-04-01'])
        self.assertEqual(ed.newest('MB', self.get(self.MB % 'April 1, 2027'), '2027-04-02')[0]['effectiveLabel'], 'Updated 1 April 2027')
    def test_newfoundland_names_the_day_in_the_link(self):
        page = '<a href="https://www.gov.nl.ca/hcs/files/a.pdf">MCP Medical Payment Schedule &#8211; October 1, 2026</a> <a href="https://www.gov.nl.ca/hcs/files/b.pdf">Dental Payment Schedule – April 1, 2027</a>'
        now, later = ed.newest('NL', self.get(page), '2027-05-01'); self.assertEqual((now['effective'], now['url'], later), ('2026-10-01', 'https://www.gov.nl.ca/hcs/files/a.pdf', None))
    def test_nwt_page_gives_the_link_and_the_day_of_issue(self):
        page = ('<a data-component-id="gnwt_design_system:link" href="https://gnwt.ca/sites/default/files/legacy_hss/resources/insured-services-tariff.pdf" class="link card-link"> <span class="text"> Insured Services Tariff </span> <svg></svg> </a> </div>'
                ' <p class="card-file-info"> <span>PDF</span> <span class="px-2"> \u2022 </span> <span>2MB</span> <span>Issued March 31, 2025</span> </p>')
        now, _ = ed.newest('NT', self.get(page), '2026-12-25'); self.assertEqual((now['issued'], now['url'].split('/')[2]), ('2025-03-31', 'gnwt.ca'))
    def test_a_page_that_cannot_be_read_is_never_taken_for_nothing_new(self):
        for jid in ed.READ:
            with self.assertRaises(LookupError): ed.newest(jid, self.get('', '503'))
            with self.assertRaises((LookupError, ValueError)): ed.newest(jid, self.get('<html>Service unavailable</html>'))
        with self.assertRaises(LookupError): ed.newest('SK', self.get(json.dumps({'productFormats': [{'productFormatId': 1, 'description': 'Payment Schedule', 'language': 'English'}]})))    # a schedule without a date
    def test_an_old_document_under_a_new_link_is_refused(self):
        with mock.patch.object(ed, 'printed_dates', return_value=(['2026-04-01'], ed.collections.Counter({'2026-04-01': 300}))):
            with self.assertRaises(LookupError): ed.complete('SK', {'effective': '2026-10-01'}, 'x.pdf')
            self.assertEqual(ed.complete('SK', {'effective': '2026-04-01'}, 'x.pdf'), {'effective': '2026-04-01'}); self.assertEqual(ed.complete('NT', {'issued': '2026-03-30'}, 'x.pdf')['effective'], '2026-04-01')

class AlbertaSources(unittest.TestCase):
    ud = load('update_data_c', 'update-data.py')
    def test_an_edition_published_early_waits(self):
        names = ['somb-2026-04-01', 'somb-2026-11-16', 'somb-2027-02-01', 'somb-archive']
        self.assertEqual(self.ud.in_force(names, '2027-01-15'), ('somb-2026-11-16', 'somb-2027-02-01')); self.assertEqual(self.ud.in_force(names, '2027-02-01'), ('somb-2027-02-01', None))
        with self.assertRaises(LookupError): self.ud.in_force([], '2027-01-15')
    def test_a_failed_download_is_never_taken_for_todays_document(self):
        def curl(answer):
            def run(cmd, **kw):
                with open(cmd[cmd.index('-o') + 1], 'wb') as f: f.write(answer)
            return run
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'x.pdf')
            for answer, want, left in ((b'%PDF-1.7 old', True, b'%PDF-1.7 old'), (b'Internal Server Error', False, b'%PDF-1.7 old'), (b'%PDF-1.7 new', True, b'%PDF-1.7 new')):
                with mock.patch.object(self.ud.subprocess, 'run', curl(answer)), mock.patch.object(self.ud, 'log'): self.assertEqual(self.ud.download('u', p), want)
                with open(p, 'rb') as f: self.assertEqual(f.read(), left)
            self.assertEqual(os.listdir(t), ['x.pdf'])

# ------------------------------------------------------------------ the second reading and the notice
class Downloads(unittest.TestCase):
    def test_a_server_that_is_silent_for_some_minutes_is_asked_once_more(self):
        dp = load('data_pipeline_t', 'data-pipeline.py'); asked = []
        def read(jid, *a, **k):
            asked.append(jid)
            if len(asked) < answers_at: raise LookupError('the official page answered 000')
            return ({'effective': '2025-04-01'}, None, [])
        for answers_at, error in ((2, None), (9, 'the official page answered 000')):
            asked.clear(); folder = tempfile.mkdtemp(prefix='fd-t-'); self.addCleanup(shutil.rmtree, folder, True)
            with mock.patch.multiple(dp, RAW=folder, FOUND=os.path.join(folder, 'found.json'), log=lambda *a: None, nwt_publications=lambda: {'new': []}), mock.patch.object(dp.up, 'read_region', read), mock.patch.object(dp.time, 'sleep') as pause:
                found = dp.read_sources(['NT'], '2027-01-15')
            self.assertEqual((asked, found['NT'].get('error')), (['NT', 'NT'], error)); pause.assert_called_once_with(dp.PAUSE)

    def test_nunavut_changes_its_fees_with_a_regulation(self):
        dp = load('data_pipeline_t', 'data-pipeline.py'); year = lambda *titles: ('200', ('<h1>Regulations of Nunavut (Annual Volumes)</h1>' + ''.join(f'<li><a href="#">{t}</a></li>' for t in titles)).encode())
        lists = {'2026': year('R-020-2026 - Workers’ Compensation General Regulations, amendment'), '2027': year('R-001-2027 - Muskox Total Allowable Harvest Order', 'R-002-2027 -  Medical Care Regulations, amendment')}
        with mock.patch.object(dp.bl, 'curl', lambda url, **k: lists.get(url[-4:], ('200', b'%PDF-1.7'))):
            self.assertEqual(dp.nunavut('2027-01-15'), {'opens': True, 'new': ['R-002-2027 - Medical Care Regulations, amendment']})
            lists['2027'] = ('200', b'<h1>Just a moment...</h1>')
            with self.assertRaises(LookupError): dp.nunavut('2027-01-15')
    def test_the_nwt_list_of_publications_shows_what_nobody_has_read(self):
        dp = load('data_pipeline_t', 'data-pipeline.py'); row = lambda name, title, day='': f'<div class="views-row"><h2 class="teaser-title mt-0 mb-3 h5"><a  href="/resources/{name}">\n  {title}\n </a></h2><p>A text</p>' + (f'<time  datetime="{day}T00:00:00Z">Some month</time>' if day else '') + '</div>'
        tariff, lists = row('insured-services-tariff', 'Insured Services Tariff', '2025-04-01'), {}
        def curl(url, **k): a = lists.get(url.split('key=')[1].split('&')[0], ('200', tariff.encode())); return a.pop(0) if isinstance(a, list) else a
        with mock.patch.object(dp.bl, 'curl', curl), mock.patch.object(dp, 'log'), mock.patch.object(dp.time, 'sleep') as pause:
            self.assertEqual(dp.nwt_publications(), {'new': []})
            lists['billing'] = lists['physician'] = ('200', (row('billing-bulletin-1', 'Billing Bulletin &amp; Notes', '2027-01-04') + row('no-day', 'Without day') + row('old', 'From before', '2025-03-31') + row('acte-de-vente', 'Acte de Vente', '2025-07-01')).encode())
            self.assertEqual(dp.nwt_publications(), {'new': ['Billing Bulletin & Notes (2027-01), https://gnwt.ca/resources/billing-bulletin-1', 'Without day (without a date), https://gnwt.ca/resources/no-day']})
            for words, answer in (('tariff', ('200', row('something-else', 'Another document').encode())), ('physician', ('200', b'<h1>Just a moment...</h1>')), ('billing', ('503', b''))):      # a page that can't be read is never taken for nothing new
                lists.clear(); lists[words] = answer
                with self.assertRaises(LookupError): dp.nwt_publications()
            lists.clear(); lists['billing'] = [('429', b''), ('429', b''), ('200', tariff.encode())]; pause.reset_mock(); self.assertEqual(dp.nwt_publications(), {'new': []})      # too many searches at once: it waits, and goes on
            self.assertEqual([c.args[0] for c in pause.mock_calls], [15, 15, 15, 60, 120, 15])
            lists['billing'] = ('429', b''); pause.reset_mock()
            with self.assertRaisesRegex(LookupError, 'billing.*429'): dp.nwt_publications()
            self.assertEqual(sum(c.args[0] for c in pause.mock_calls), 225)      # and never longer than four minutes

class SecondReading(unittest.TestCase):
    def test_an_explanation_cannot_be_cut_short_or_go_missing(self):
        page = 'Explanation of Benefit Codes\nA1 This claim was refused as the date is\nmissing. Please resubmit. R\nA2 This service was paid. I\nNovember 17, 2026 1\n'; doc = [page, page.replace('A1', 'B1').replace('A2', 'B2'), page.replace('A1', 'C1').replace('A2', 'C2')]
        good = {'meta': {}, 'items': [i for a in 'ABC' for i in ({'c': a + '1', 'x': 'This claim was refused as the date is missing. Please resubmit.'}, {'c': a + '2', 'x': 'This service was paid.'})]}
        look = lambda items: sl.explanations('MB', 'x.pdf', good, {**good, 'items': items})
        with mock.patch.object(sl, 'raw_pages', lambda *a: doc):
            self.assertEqual(look(good['items']), [])
            self.assertEqual([p[:14] for p in look([{'c': 'A1', 'x': 'This claim was refused as the date is'}] + good['items'][1:])], [])               # its last line also stands under B1 and C1 ...
            self.assertIn('explanation A2: this printed line is not in its wording', look([good['items'][0], {'c': 'A2', 'x': 'This service was'}] + good['items'][2:])[0])
            self.assertIn('explanation A2: printed in the document, not in the list', look([good['items'][0]] + good['items'][2:])[0])
            self.assertIn('its wording is not printed', look([{'c': 'A1', 'x': 'This claim was paid.'}] + good['items'][1:])[0])
    def test_an_amount_broken_at_the_end_of_a_narrow_cell(self):
        out = type('R', (), {'stdout': '657R Single stage hypospadias repair $1,200.00 $1,080.0\n0\n42 L\n'.encode()})
        with mock.patch.object(sl.subprocess, 'run', lambda *a, **k: out): self.assertEqual(sl.check('SK', 'x.pdf', None, {'rows': [{'c': '657R', 'p': 1, 'sp': 1200.0, 'gp': 1080.0}]}, {'added': [], 'removed': [], 'changed': ['657R']}), [])

class AlbertaLooks(unittest.TestCase):
    dp = load('data_pipeline_l', 'data-pipeline.py')
    def test_every_other_list_of_alberta_has_its_own_second_reading(self):
        folder = tempfile.mkdtemp(prefix='fd-l-'); self.addCleanup(shutil.rmtree, folder, True); os.makedirs(os.path.join(folder, 'scripts'))
        def looks(**scripts):
            for name, text in scripts.items():
                with open(os.path.join(folder, 'scripts', f'alberta_{name}_look.py'), 'w', encoding='utf-8') as f: f.write(text)
            with mock.patch.multiple(self.dp, ROOT=folder, log=lambda *a: None, differences=lambda jid, edition, l: [x for x in l if (jid, edition) == ('AB', '2027-04-01') and not x.startswith('V01:')]): return self.dp.other_looks('2027-04-01')
        self.assertEqual(looks(second='raise SystemExit("the medical lists are read elsewhere")', icd9='print("9 codes, all agree")'), [])
        self.assertEqual(looks(icd9='print("302.3: name printed otherwise\\nV01: somebody looked at it"); raise SystemExit(1)', anaesthetic='print("97.01A: printed, not in the app"); raise SystemExit(1)'), ['anaesthetic 97.01A: printed, not in the app', 'diagnosis 302.3: name printed otherwise'])
        with self.assertRaisesRegex(self.dp.Held, r'did not run \(alberta_icd9_look\.py\): ModuleNotFoundError'): looks(icd9='import a_module_that_is_not_there')
    def test_codes_that_a_new_bulletin_names_and_the_list_does_not_have(self):
        text = 'HSC 03.03A and 03.05ZB, X 27EG or E 12 at $68.99 V, 14.97 V per call; HSC 03.05JA is removed. BMI 85.08 BMI, 01.34 Cystoscopy, EDT 2027.'
        with mock.patch.multiple(self.dp, bulletin_texts=lambda jid, wanted: [(n, text) for n, d in (('MED 296', '2027-01-05'), ('MED 295', '2026-11-17')) if wanted(n, d)], read_json=lambda *a: {'AB': [{'removed': [['03.05JA', 'Old']]}, {'removed': [['E12', 'Older']]}]}):
            self.assertEqual(self.dp.not_in_the_list({}, {'MED 296'}, {'03.03A'}), {'MED 296': ['03.05ZB', 'X27EG', 'E12']})
    def test_a_removed_code_is_looked_for_in_every_way_it_is_printed(self):
        text = 'Codes 811 D and 85A-90A are gone since October 1, 2026; 8888 is paid at $9999.00, 7777.50 or 6666.'
        with mock.patch.multiple(self.dp, bulletin_texts=lambda jid, wanted: [('No. 65', text)] if wanted('No. 65', '2026-10-01') else [], read_json=lambda *a: None):
            left = lambda jid, since, *codes: self.dp.unannounced(jid, since, [[c, ''] for c in codes]); self.assertEqual(left('SK', '2026-04-01', '811D', '85A', '90A', '11D', '162A'), ['11D', '162A'])
            self.assertEqual(left('MB', '2026-04-01', '8888', '6666', '9999', '7777', '2026'), ['9999', '7777', '2026']); self.assertEqual(left('SK', '2026-10-01', '811D'), ['811D']); self.assertEqual(left('NT', '2026-04-01', 'K-500'), [])

class Notice(unittest.TestCase):
    def test_alberta_rules_modifiers_and_diagnostic_codes_are_compared_too(self):
        with tempfile.TemporaryDirectory() as t:
            for d, icd, rule in (('a', [{'code': 'V01.0', 'desc': 'Cholera'}, {'code': 'V01.1', 'desc': 'Tuberculosis'}], 'Old text'), ('b', [{'code': 'V01.0', 'desc': 'Cholera'}, {'code': 'V01.2', 'desc': 'Smallpox'}], 'New text')):
                os.makedirs(os.path.join(t, d))
                for name, obj in (('codes', []), ('icd9', icd), ('rules', [{'id': '1.1', 'text': rule}]), ('modifiers', [])):
                    with open(os.path.join(t, d, name + '.json'), 'w', encoding='utf-8') as f: json.dump(obj, f)
            f = un.fees('AB', os.path.join(t, 'a'), os.path.join(t, 'b'))
        self.assertEqual(un.region_lines({'fees': f}), ['Billing rules: 1 changed (GR 1.1).', 'Diagnostic codes: 1 new (V01.2), 1 removed (V01.1).'])
        self.assertEqual([l[1:4] for l in un.lines([{'name': 'Alberta', 'fees': f}])[1:]], [['Changed rule', 'GR 1.1', ''], ['New diagnostic code', 'V01.2', 'Smallpox'], ['Removed diagnostic code', 'V01.1', 'Tuberculosis']])
    def test_what_stands_around_a_code_is_compared_too(self):
        code = {'code': '01.01A', 'desc': 'Biopsy', 'hn': ['01.0']}; icd = {'code': '740', 'desc': 'Anencephalus', 'block': 'Deformities (730-739)', 'excl': ''}
        with tempfile.TemporaryDirectory() as t:
            for d, remark, block in (('a', 'NOTE: Once a day.', 'Deformities (730-739)'), ('b', 'NOTE: Once a week.', 'Congenital Anomalies (740-759)')):
                os.makedirs(os.path.join(t, d))
                for name, obj in (('codes', [code]), ('icd9', [{**icd, 'block': block}]), ('rules', []), ('modifiers', []), ('meta', {'headingNotes': {'01.0': ['01.0 Biopsies', remark]}})):
                    with open(os.path.join(t, d, name + '.json'), 'w', encoding='utf-8') as f: json.dump(obj, f)
            f = un.fees('AB', os.path.join(t, 'a'), os.path.join(t, 'b'))
        self.assertEqual(f['wording'], [['01.01A', 'Biopsy', '', 'Remark under the heading', 'NOTE: Once a day.', 'NOTE: Once a week.']]); self.assertEqual(f['diagnoses']['changed'], [['740', 'Anencephalus | Deformities (730-739)', 'Anencephalus | Congenital Anomalies (740-759)']])
        a, b = self.rows(60.04), self.rows(60.04); a['rows'][0].update(fl='per hour', mk='1'); b['rows'][0].update(fl='per 15 minutes', mk='2'); a['meta'], b['meta'] = {'markNotes': {'1': 'Confirm first.'}}, {'markNotes': {'2': 'Confirm first.'}}
        self.assertEqual(un.compare(un.region(a), un.region(b))['wording'], [['1A', 'Visit', '', 'Unit or column', 'per hour', 'per 15 minutes']])
    def rows(self, *fees): return {'secs': ['Visits'], 'rows': [{'c': f'{n}A', 'd': 'Visit', 's': 0, 'f': f} for n, f in enumerate(fees, 1)]}
    def test_says_how_far_fees_moved_and_puts_the_largest_first(self):
        a, b = self.rows(*[100.0] * 12), self.rows(*[100.0 + n for n in range(1, 13)]); f = un.compare(un.region(a), un.region(b)); line = un.region_lines({'fees': f})[0]
        self.assertTrue(line.startswith('Changed fees on 12 codes (+1.0% to +12.0%, typically +7.0%), the largest first: 12A $100.00 → $112.00; '), line); self.assertTrue(line.endswith('and 4 more in the list.'))
    def test_another_page_number_is_not_another_wording(self):
        a, b = self.rows(100.0, 50.0), self.rows(100.0, 50.0)
        for d, (x, y) in ((a, ('A-65', 'C-9')), (b, ('A-66', 'C-8'))):
            d['meta'] = {'notes': [f'On page {x}: A premium of 15% applies.', f'On page {y}: ' + ('Claim with 3A.' if d is a else 'Claim alone.')]}; d['rows'][0]['nt'], d['rows'][1]['nt'] = [0], [1]
        f = un.compare(un.region(a), un.region(b)); self.assertEqual(un.region_lines({'fees': f}), ['Changed wording or notes on 1 code: 2A.', 'On 1 more code only a page number in the notes is another one.'])
        self.assertEqual([(l[1], l[2]) for l in un.lines([{'name': 'X', 'fees': f}])[1:]], [('Changed page number', '1A'), ('Changed wording', '2A')])
    def test_a_code_listed_in_one_more_place_has_no_new_fee(self):
        a = {'secs': ['Visits', 'Paediatrics'], 'rows': [{'c': '8700', 'd': 'Supplement', 's': 0, 'f': 31.21}]}; b = copy.deepcopy(a); b['rows'].append({'c': '8700', 'd': 'Supplement', 's': 1, 'f': 31.21})
        self.assertEqual(un.region_lines({'fees': un.compare(un.region(a), un.region(b))}), ['Now also listed: 8700 under Paediatrics ($31.21).'])
        self.assertEqual(un.region_lines({'fees': un.compare(un.region(b), un.region(a))}), ['No longer listed: 8700 under Paediatrics ($31.21).'])
        self.assertEqual([un.lines([{'name': 'X', 'fees': un.compare(un.region(x), un.region(y))}])[1][1:3] for x, y in ((a, b), (b, a))], [['Now also listed', '8700'], ['No longer listed', '8700']])
    def test_anaesthetic_units_are_not_called_fees(self):
        a, b = self.rows(100.0), self.rows(100.0); a['rows'][0]['au'], b['rows'][0]['au'] = '4', '6'; f = un.compare(un.region(a), un.region(b))
        self.assertEqual(un.region_lines({'fees': f}), ['Another amount (anaesthetic, maximum or modifier), not the fee, changed on 1 code: 1A 4 → 6 (Anaesthetic units).'])
    def test_the_anaesthetists_amount_is_the_fee_of_a_code_that_nobody_else_bills(self):
        a = [{'code': '97.01A', 'desc': 'Extraction', 'ane': 65.12, 'list': 'anaes_dental'}, {'code': '03.05A', 'desc': 'Visit', 'base': 40.0, 'ane': 111.45}, {'code': '03.07B', 'desc': 'Other', 'byAssess': True, 'ane': 10.0}]; b = copy.deepcopy(a)
        b[0]['ane'], b[1]['ane'], b[2]['ane'] = 70.0, 120.0, 20.0; b.append({'code': '97.02A', 'desc': 'Implant', 'ane': 80.5, 'list': 'anaes_dental'}); f = un.compare(un.alberta(a), un.alberta(b))
        self.assertEqual(un.region_lines({'fees': f}), ['Added 1 code: 97.02A Implant ($80.50).', 'Changed fees on 1 code: 97.01A $65.12 → $70.00.', 'Another amount (anaesthetic, maximum or modifier), not the fee, changed on 2 more codes: 03.07B $10.00 → $20.00 (Anaesthetic); 03.05A $111.45 → $120.00 (Anaesthetic).'])
        self.assertEqual(ec.diff(ec.alberta(a), ec.alberta(b)), {'added': [['97.02A', 'Implant']], 'removed': [], 'changed': ['97.01A']})
    def test_whatever_the_app_says_about_a_bulletin_is_compared(self):
        b = {'num': 295, 'title': 'Amendments', 'url': 'https://x/295', 'date': 'November 17, 2026', 'codes': ['03.03A'], 'downloaded': True, 'supersededBy': None, 'superseded': False}; new = {**b, 'num': 296, 'supersedes': [295]}
        with tempfile.TemporaryDirectory() as t:
            for d, l in (('a', [b]), ('b', [new, {**b, 'supersededBy': 296, 'superseded': True}]), ('c', [{**b, 'codes': ['03.03A', '03.03B']}])):
                os.makedirs(os.path.join(t, d))
                with open(os.path.join(t, d, 'bulletins.json'), 'w', encoding='utf-8') as f: json.dump(l, f)
            one, two, same = (un.bulletins('AB', os.path.join(t, 'a'), os.path.join(t, d)) for d in 'bca')
        self.assertEqual(un.region_lines({'bulletins': one}), ['New bulletins: [MED 296: Amendments](https://x/295) (17 November 2026).', 'Bulletins with another title, date, status or change line than before: [MED 295: Amendments](https://x/295) (17 November 2026).'])
        self.assertEqual(un.region_lines({'bulletins': two}), ['1 bulletin now links to other fee codes than before.']); self.assertFalse(any(same.values()))
    def test_conditions_are_compared_by_their_words_not_their_number(self):
        a, b = self.rows(100.0), self.rows(100.0); a['meta'], b['meta'] = {'notes': ['x', 'By approval']}, {'notes': ['By approval']}; a['rows'][0]['mt'], b['rows'][0]['mt'] = [1], [0]
        self.assertEqual(un.compare(un.region(a), un.region(b))['wording'], []); b['meta']['notes'] = ['By entitlement']; self.assertEqual(un.compare(un.region(a), un.region(b))['wording'][0][3:], ['Condition', 'By approval', 'By entitlement'])

class Bulletins(unittest.TestCase):
    def test_a_sheet_of_manitoba_is_named_with_its_date(self):          # all of them have the same name, and its page links only the newest one
        named = load('data_pipeline_b', 'data-pipeline.py').named
        self.assertEqual([named({'k': k, 'n': n, 'd': '2026-10-01'}) for k, n in (('upd', 'Physician’s Manual updates'), ('bill', 'Billing Bulletin #3'))], ['Physician’s Manual updates of 1 October 2026', 'Billing Bulletin #3'])
    def test_a_bulletin_missing_from_the_list_for_a_day_stays_in_its_place(self):
        old = {'items': [{'id': i, 'u': 'https://x/' + i} for i in 'abcd']}; new = {'items': [dict(old['items'][0]), dict(old['items'][3])]}
        kept, gone = bl.vanished(old, new, lambda u: {'https://x/b': None, 'https://x/c': False}[u]); self.assertEqual(([i['id'] for i in kept], [i['id'] for i in gone]), (['b'], ['c']))
        bl.put_back(new, kept, old); self.assertEqual([i['id'] for i in new['items']], ['a', 'b', 'd'])

# ------------------------------------------------------------------ when a check is due
class CheckLog(unittest.TestCase):
    def result(self, day, read=True, coming=()): return {'day': day, 'read': read, 'status': 'unchanged', 'coming': list(coming), 'attention': [], 'regions': [{'name': 'Alberta', 'list': 'unchanged' if read else 'unread', 'papers': 'unchanged'}]}
    def test_every_friday_and_every_fifteenth(self):
        for today, want in (('2027-01-14', '2027-01-08'), ('2027-01-15', '2027-01-15'), ('2027-02-15', '2027-02-15'), ('2027-02-18', '2027-02-15'), ('2027-02-19', '2027-02-19'), ('2027-03-04', '2027-02-26')): self.assertEqual(cl.last_due(today), want, today)
    def test_any_hour_will_do_and_once_is_enough(self):
        log, _ = cl.record({}, self.result('2027-01-15')); self.assertFalse(cl.due(log, '2027-01-15')[0]); self.assertFalse(cl.due(log, '2027-01-21')[0]); self.assertTrue(cl.due(log, '2027-01-22')[0])
        self.assertTrue(cl.due(log, '2027-01-24')[0])                                                                                             # nobody started it on Friday: still due on Sunday
    def test_a_source_that_was_not_read_is_tried_again_and_reported_in_the_end(self):
        log = {}
        for n in range(1, cl.TRIES + 1):
            self.assertTrue(cl.due(log, '2027-01-15')[0]); log, gave_up = cl.record(log, self.result('2027-01-15', read=False)); self.assertEqual(gave_up, n == cl.TRIES)
        self.assertFalse(cl.due(log, '2027-01-16')[0]); self.assertTrue(cl.due(log, '2027-01-22')[0]); self.assertEqual(log['runs'][0]['unread'], ['Alberta'])
    def test_the_day_an_early_edition_takes_effect(self):
        log, _ = cl.record({}, self.result('2027-03-19', coming=['2027-03-24'])); self.assertFalse(cl.due(log, '2027-03-23')[0]); self.assertTrue(cl.due(log, '2027-03-24')[0])
        log, _ = cl.record(log, self.result('2027-03-24')); self.assertEqual(log['coming'], []); self.assertFalse(cl.due(log, '2027-03-25')[0])

if __name__ == '__main__': unittest.main()
