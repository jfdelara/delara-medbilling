"""The next edition must be able to go in without anybody touching a test first. This makes a copy of the repository look like that day in every region: other fingerprints,
dates, amounts and pages, some codes gone and one new, a new bulletin, and one explanation code gone and one new. Then it runs all the other tests on the copy.

A test that fails there quotes today's documents without saying so, and would hold up the update that brings the next ones. Put @quoted.from_document(...) above it
(tests/pipeline/quoted.py), or let it ask for something that is true of every edition.  python3 -m unittest tests.pipeline.test_another_edition"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts')); from edition_changes import MONEY   # noqa: E402

CODE = {'AB': lambda i: f'03.99Z{chr(65 + i)}', 'MB': lambda i: str(99711 - i), 'SK': lambda i: f'{997 - i}A', 'NL': lambda i: str(997112 - i), 'NT': lambda i: f'ZZ-{997 - i}', 'YT': lambda i: str(9971 - i)}
words = lambda code: f'A service that was not in the schedule before, number {code}'
REASON = [f'ZZ{n}' for n in range(9, 0, -1)]
unused = lambda names, taken: next(x for x in names if x not in taken)

def read(path):
    with open(path, encoding='utf-8') as f: return json.load(f)
def write(path, x):
    with open(path, 'w', encoding='utf-8') as f: json.dump(x, f, ensure_ascii=False)

def next_edition(root):
    at = lambda *p: os.path.join(root, *p); data = lambda *p: at('site', 'data', *p); raised = lambda v: round(v * 1.013, 2) if type(v) in (int, float) else v
    lock, printed, changes, index = (read(p) for p in (at('data-sources.lock.json'), at('data-printed.json'), data('changes.json'), data('prov', 'index.json')))
    lock['sources'] = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in lock['sources'].items()}; write(at('data-sources.lock.json'), lock)
    editions, meta = read(at('scripts', 'provinces', 'editions.json')), read(data('meta.json')); had = {'AB': meta['sombEffective'], **{k: e['effective'] for k, e in editions.items()}}
    year = int(max(had.values())[:4]) + 1; day, label = f'{year}-04-01', f'Effective 1 April {year}'          # newer than anything in the app, whenever this runs
    for e in editions.values(): e.update({'effective': day, **{k: v for k, v in (('effectiveLabel', label), ('edition', label), ('pageUpdated', day)) if k in e}})
    write(at('scripts', 'provinces', 'editions.json'), editions)

    def codes_change(jid, codes, stay=()):
        """Every 700th code goes and one comes: in the list, among the printed codes, and under "What changed"."""
        gone = set(list(dict.fromkeys(codes))[99::700]); new = unused(map(CODE[jid], range(20)), {*codes, *stay})
        if jid in printed: printed[jid] = ' '.join(sorted({*printed[jid].split(), new} - gone))
        changes[jid] = [{'from': had[jid], 'to': day, 'title': 'The next edition', 'n': 'The next edition', 'u': 'https://example.org/next.pdf', 'amounts': len(codes),
                         'added': [[new, words(new)]], 'removed': [[c, 'A service that is gone'] for c in sorted(gone)]}] + changes.get(jid, [])
        return gone, new

    # Alberta
    codes = read(data('codes.json')); gone, new = codes_change('AB', [c['code'] for c in codes]); codes = [c for c in codes if c['code'] not in gone]
    for c in codes:
        c.update({k: raised(c[k]) for k in ('base', 'ane') if c.get(k)}); c.update({k: c[k] + 1 for k in ('plPage', 'pricePage') if type(c.get(k)) is int})
        for m in c.get('mods', []):
            if re.fullmatch(r'\d+\.\d{2}', m[4] or ''): m[4] = f'{raised(float(m[4])):.2f}'
    bulletins = [dict(b, codes=[c for c in b['codes'] if c not in gone]) for b in read(data('bulletins.json'))]; num = max(b['num'] for b in bulletins) + 1
    write(data('bulletins.json'), [dict(bulletins[0], num=num, title='Schedule of Medical Benefits amendments', created=day, date=f'April 1, {year}', codes=[new])] + bulletins)
    last = max(i for i, c in enumerate(codes) if c['code'].startswith('03.')); codes.insert(last + 1, dict(codes[last], code=new, display=new, desc=words(new), bulletins=[{'num': num, 'page': 1, 'superseded': False}])); write(data('codes.json'), codes)
    meta['sombEffective'] = day; meta['counts'].update(codes=len(codes), withDescription=len(codes)); write(data('meta.json'), meta)
    said = read(data('explanatory.json')); write(data('explanatory.json'), said[:-1] + [dict(said[-1], code=unused(REASON, {e['code'] for e in said}), title='NOT PAID', text='A reason that was not in the list before.')])

    # the other regions; the codes without a page come from Newfoundland's newsletters, and a new schedule leaves them as they are
    for jid in ('MB', 'SK', 'NL', 'NT', 'YT'):
        region = read(data('prov', jid + '.json')); rows = [r for r in region['rows'] if r['p']]; gone, new = codes_change(jid, [r['c'] for r in rows], [r['c'] for r in region['rows'] if not r['p']])
        for r in rows: r.update({k: raised(r[k]) for k in MONEY if k in r}, p=r['p'] + 1)
        for r in region['rules']: r['p'] += r['p'] > 0
        region['rows'] = [r for r in region['rows'] if r['c'] not in gone or not r['p']] + [dict(rows[50], c=new, d=words(new))]
        counts = {'rows': len(region['rows']), 'codes': len({r['c'] for r in region['rows']})}; entry = next(x for x in index['list'] if x['id'] == jid)
        for x in (region['meta'], entry): x['counts'].update(counts); x.update(effective=day, effectiveLabel=label)
        region['meta']['edition'] = label; write(data('prov', jid + '.json'), region)
        for kind in ('bull', 'expl'):
            path = data(kind, jid + '.json'); papers = read(path) if os.path.exists(path) else {}; items = papers.get('items')
            if not items: continue
            one = {'id': items[0]['id'] + '9', 'n': 'The next bulletin', 'd': day} if kind == 'bull' else {'c': unused(REASON, {e['c'] for e in items}), 'x': 'A reason that was not in the list before.'}
            papers['items'] = [{**items[0], **one}] + (items if kind == 'bull' else items[:-1]); write(path, papers)
    write(at('data-printed.json'), printed); write(data('changes.json'), changes); write(data('prov', 'index.json'), index)
    subprocess.run([sys.executable, 'scripts/phone_lists.py'], cwd=root, check=True, capture_output=True)
    with open(at('site', 'sw.js'), encoding='utf-8') as f: program = f.read()                                 # the copy for offline use is named after its day, too
    with open(at('site', 'sw.js'), 'w', encoding='utf-8') as f: f.write(re.sub(r"(?<='mb-v)(\d+)-\d{8}-[^']*", lambda m: f"{int(m[1]) + 1}-{day.replace('-', '')}-data", program))

@unittest.skipIf('ANOTHER_EDITION' in os.environ, 'this is the copy')
class AnotherEdition(unittest.TestCase):
    def test_every_other_test_holds_on_the_day_of_a_new_edition(self):
        with tempfile.TemporaryDirectory(prefix='another-edition-') as d:
            copy = os.path.join(d, 'copy'); shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('.git', 'raw', 'node_modules', '__pycache__', 'dist-*')); next_edition(copy)
            r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests/pipeline'], cwd=copy, env={**os.environ, 'ANOTHER_EDITION': '1'}, capture_output=True, text=True)
        failed = re.findall(r'^(?:FAIL|ERROR): (.+)$', r.stderr, re.M)
        self.assertEqual((r.returncode, failed), (0, []), 'These tests would hold up the next edition. They quote today\'s documents: see the note at the top of tests/pipeline/test_another_edition.py.\n' + r.stderr[-6000:])

if __name__ == '__main__': unittest.main()
