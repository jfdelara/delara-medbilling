#!/usr/bin/env python3
"""Medibrisa Fee Desk - the check of every official source, for every region in the app.

    python3 scripts/data-pipeline.py run                    # read the sources, rebuild what changed, check it twice, write the notice
    python3 scripts/data-pipeline.py run --only AB SK       # only these regions
    python3 scripts/data-pipeline.py run --yukon 2026-07-07 # with the "Last updated" day of yukon.ca/payment-schedule, read by a person or by Claude
    python3 scripts/data-pipeline.py run --offline          # no network: use what the last run left in raw/
    python3 scripts/data-pipeline.py run --force            # rebuild even when no source changed
    python3 scripts/data-pipeline.py verify                 # only the sanity checks on site/data

It runs every week on GitHub (.github/workflows/friday-data-update.yml) and on the 15th of every month (docs/monthly-check.md).

Every region stands on its own. Its fee list and its bulletins end in one of these states:
  unchanged  the official document is the one the app was built from
  changed    rebuilt, and everything agreed with the second, independent reading
  held       something changed, but a check found a difference: the app keeps what it has until somebody has looked
  unread     the source could not be read today: the app keeps what it has, and the next run tries again
  waiting    a new edition is already published but takes effect later: the app keeps the edition in force until that day
A region that is held or unread never stops the others, and nothing it wrote is left behind.

How a change is noticed: data-sources.lock.json holds the SHA-256 of every official file the data was built from, because Manitoba,
Newfoundland and the Northwest Territories put a corrected document at the same address. Bulletins are rebuilt and compared every time,
and one that was issued again at its address is named in the notice, so that somebody reads what is different.
Nothing is written by hand, and no code is removed, added or given another amount on the word of one reader (scripts/alberta_second_look.py,
scripts/provinces/second_look.py). Yukon's website refuses automatic checks and Nunavut has no fee schedule in the app: both are named in
every notice.

Writes result.json, notice.md (for the owner) and changes.csv (every line that changed), and site/, data-sources.lock.json,
data-printed.json and scripts/provinces/editions.json when something changed. Exit code 0: every source was read and nothing was held;
3: something needs attention (result.json: "attention"); what changed is kept in both cases."""
import argparse, concurrent.futures, contextlib, csv, datetime, filecmp, glob, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'raw')
SITE = os.path.join(ROOT, 'site')
DATA = os.path.join(SITE, 'data')
LOCK = os.path.join(ROOT, 'data-sources.lock.json')
SW = os.path.join(SITE, 'sw.js')
PY = sys.executable
for _p in (os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'scripts', 'provinces')):
    if _p not in sys.path: sys.path.insert(0, _p)
import bulletins as bl, edition_changes as ec, editions, phone_lists, second_look as sl, update_notice as un, update_provinces as up   # noqa: E402
LIVE_PROV = up.LIVE                                  # fee lists that can be downloaded without a person: MB, SK, NL, NT
HELD_IDS = {'BC', 'ON', 'QC', 'PE', 'NB', 'NS'}      # must never appear in the published province picker
MIN_KEEP = 0.9                                       # a rebuilt list may not shrink below 90% of the committed one
KEPT = [DATA, editions.FILE, sl.PRINTED]             # what a step may write; all of it is put back when the step is held

class Unread(Exception): """The official source could not be read today."""
class Held(Exception): """A check found something: one message, or a list of them."""

def log(*a): print(*a, file=sys.stderr, flush=True)

def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''): h.update(chunk)
    return h.hexdigest()

def is_pdf(path):
    try:
        with open(path, 'rb') as f: return f.read(5) == b'%PDF-'
    except OSError: return False

def read_json(path, other=None):
    if not os.path.exists(path): return other
    with open(path, encoding='utf-8') as f: return json.load(f)

def write_json(obj, path, **how):
    with open(path, 'w', encoding='utf-8') as f: json.dump(obj, f, ensure_ascii=False, **how); f.write('\n' if how.get('indent') else '')

def run(cmd, **kw):
    log('$', ' '.join(os.path.relpath(c, ROOT) if os.path.isabs(c) and c.startswith(ROOT) else c for c in cmd))
    return subprocess.run(cmd, cwd=ROOT, text=True, **kw)

def last_words(r):
    said = [l.strip() for l in ((r.stderr or '') + '\n' + (r.stdout or '')).split('\n') if l.strip()]
    err = [l for l in (r.stderr or '').split('\n') if l.strip()]
    return (err or said or ['no message'])[-1].strip()[:300]

def step(*args):
    """One of the scripts that build the data. When it stops, its step is held."""
    r = run([PY] + [os.path.join(ROOT, a) if a.endswith('.py') else a for a in args], capture_output=True); log((r.stdout or '')[-1500:], (r.stderr or '')[-1500:])
    if r.returncode: raise Held(f'{os.path.basename(args[0])} stopped: {last_words(r)}')
    return r

def diff_lock(old, new):
    """Return (changed, added, removed) lists of source names between two {name: sha} dicts (None values ignored)."""
    new = {k: v for k, v in new.items() if v}
    changed = sorted(k for k in new if k in old and old[k] != new[k])
    added = sorted(k for k in new if k not in old)
    removed = sorted(k for k in old if k not in new)
    return changed, added, removed

# ------------------------------------------------------------------ SW cache bump
SW_RE = re.compile(r"^(const V = ')mb-v(\d+)-(\d{8})-([^']*)(';)", re.M)
def bump_sw(date, path=SW):
    s = open(path, encoding='utf-8').read(); m = SW_RE.search(s)
    if not m: raise SystemExit(f"data-pipeline: `const V = 'mb-vN-YYYYMMDD-...'` not found in {path}")
    old = f'mb-v{m.group(2)}-{m.group(3)}-{m.group(4)}'
    new = f'mb-v{int(m.group(2)) + 1}-{date}-data'
    open(path, 'w', encoding='utf-8').write(s[:m.start()] + m.group(1) + new + m.group(5) + s[m.end():])
    return old, new

# ------------------------------------------------------------------ verification
def count_of(obj):
    if isinstance(obj, list): return len(obj)
    if isinstance(obj, dict): return len(next((obj[k] for k in ('codes', 'rows', 'list', 'items') if k in obj), obj))
    return 0

def verify_documents(files):
    """The bulletins (bull/), explanation codes (expl/) and "What changed" (changes.json) of the regions: {relative path: content} -> problems."""
    out = []
    for rel, d in files.items():
        kind, name = os.path.split(rel); jid = name[:-5]
        if kind not in ('bull', 'expl'): continue
        meta, items = d.get('meta', {}), d.get('items', [])
        if jid in HELD_IDS or os.path.join('prov', name) not in files: out.append(f'{rel}: {jid} is not a published region')
        if meta.get('id') != jid or not meta.get('publisher') or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(meta.get('checked', ''))): out.append(f'{rel}: region, publisher or date of the last check missing')
        links = [x['link'] for x in meta.get('series', [])] + [i['u'] for i in items if i.get('u')] + [meta[k] for k in ('url', 'landing') if meta.get(k)]
        if any(not u.startswith('https://') for u in links): out.append(f'{rel}: a link is not https')
        if kind == 'bull':
            if not items and 'No billing bulletins' not in meta.get('intro', ''): out.append(f'{rel}: no bulletins, and the text does not say why')
            out += [f"{rel}: bulletin {i.get('n')!r} has no name, date or series" for i in items if not (i.get('n') and i.get('k') and (i.get('d') or i.get('dm')))]
        else:
            codes = [i.get('c') for i in items]
            if not items or len(codes) != len(set(codes)) or not all(i.get('c') and i.get('x') for i in items): out.append(f'{rel}: a code is repeated, or has no text')
    for jid, runs in files.get('changes.json', {}).items():
        if not isinstance(runs, list) or not runs: continue
        now = {r['code'] for r in files.get('codes.json', [])} if jid == 'AB' else {r['c'] for r in files.get(os.path.join('prov', jid + '.json'), {}).get('rows', [])}
        gone = [c for c, *_ in runs[0].get('added', []) if c not in now]; back = [c for c, *_ in runs[0].get('removed', []) if c in now]
        if gone: out.append(f"changes.json: {jid} lists {', '.join(gone[:5])} as added, but the fee list does not have it")
        if back: out.append(f"changes.json: {jid} lists {', '.join(back[:5])} as removed, but the fee list still has it")
    return out

def verify(data=DATA, baseline=None, site=SITE):
    """Sanity checks on a built data folder. baseline = folder with the previously committed data (shrink guard). Returns a list of problems."""
    problems = []
    files = {}
    for dp, _, fs in os.walk(data):
        for n in fs:
            p = os.path.join(dp, n); rel = os.path.relpath(p, data)
            if not n.endswith('.json'): continue
            try: files[rel] = json.load(open(p, encoding='utf-8'))
            except Exception as e: problems.append(f'{rel}: not valid JSON ({e})')
    for need in ('meta.json', 'codes.json', 'icd9.json', 'bulletins.json', 'modifiers.json', 'rules.json', 'explanatory.json', 'modifier-search.json', os.path.join('prov', 'index.json')):
        if need not in files: problems.append(f'{need}: missing')
    meta = files.get('meta.json', {})
    if meta.get('app') != 'Medibrisa Fee Desk' or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(meta.get('sombEffective', ''))): problems.append('meta.json: app/sombEffective not as expected')
    if not meta.get('counts', {}).get('codes'): problems.append('meta.json: counts.codes is 0')
    idx = files.get(os.path.join('prov', 'index.json'), {})
    for e in idx.get('list', []):
        if e.get('id') in HELD_IDS: problems.append(f"prov/index.json lists held jurisdiction {e['id']}")
        if e.get('status') == 'live' and e.get('file') and e['file'] != 'AB.json' and os.path.join('prov', e['file']) not in files:
            problems.append(f"prov/index.json: {e['id']} is live but prov/{e['file']} is missing")
    for rel in files:
        if rel.startswith('prov' + os.sep):
            jid = os.path.basename(rel)[:-5]
            if jid in HELD_IDS: problems.append(f'{rel}: held jurisdiction must not be published')
    problems += verify_documents(files)
    if baseline and os.path.isdir(baseline):
        for rel in ('codes.json', 'icd9.json', 'bulletins.json', 'rules.json', 'modifiers.json', 'explanatory.json', 'modifier-search.json') + tuple(
                os.path.join(d, f) for d in ('prov', 'bull', 'expl') if os.path.isdir(os.path.join(baseline, d))
                for f in os.listdir(os.path.join(baseline, d)) if f.endswith('.json') and f != 'index.json'):
            bp = os.path.join(baseline, rel)
            if not os.path.exists(bp) or rel not in files: continue
            try: old = count_of(json.load(open(bp, encoding='utf-8')))
            except Exception: continue
            new = count_of(files[rel])
            if old and new < old * MIN_KEEP: problems.append(f'{rel}: shrank from {old} to {new} entries (floor {int(old * MIN_KEEP)})')
    for dp, _, fs in os.walk(site):
        for n in fs:
            if n.endswith(('.html', '.js', '.json')):
                with open(os.path.join(dp, n), encoding='utf-8', errors='replace') as fh: t = fh.read()
                for tok in ('[LAWYER]', '[GO-LIVE DATE]'):
                    if tok in t: problems.append(f'{os.path.relpath(os.path.join(dp, n), site)}: placeholder {tok}')
    return problems

# ------------------------------------------------------------------ reading the sources (needs the network)
FOUND = os.path.join(RAW, 'found.json')              # what every source offered at the last reading: the building below works from it
NUNAVUT, NUNAVUT_NEW = 'https://www.nunavutlegislation.ca/en/file-download/download/public/4785', 'https://www.nunavutlegislation.ca/en/regulations-of-nunavut/'
def nunavut(today):
    """Nunavut prints its fees in a Schedule to the Medical Care Regulations, so a change comes as a new regulation, in the list of this year or the last."""
    new = []
    for year in (int(today[:4]) - 1, int(today[:4])):
        status, page = bl.curl(NUNAVUT_NEW + str(year)); text = html.unescape(re.sub(r'<[^>]+>', '\n', page.decode('utf-8', 'replace')))
        if status != '200' or 'Regulations of Nunavut' not in text: raise LookupError(f'{NUNAVUT_NEW}{year} answered {status}')
        new += [' '.join(t.split()) for t in re.findall(r'\bR-\d{3}-\d{4}\s+[-–]\s[^\n]+', text) if re.search(r'medical care', t, re.I)]
    return {'opens': bl.curl(NUNAVUT, tries=2)[0] not in ('404', '410'), 'new': new}    # the website often refuses automatic checks: for the document only a dead link counts

NWT_LIST, NWT_FROM = 'https://gnwt.ca/resources?key={}&sort_bef_combine=date_DESC&items_per_page=50', '2025-04-01'
NWT_READ = {                                         # documents from that day on which somebody has read: none is about fee codes
    'insured-services-tariff',                       # the fee list itself, read by editions.py
    'ministerial-directive-locum-tenens-contract',   # what the health authorities pay locum physicians by the day and the hour
    'physician-application-package', 'ministerial-directive-responsibility-health-and-social-services-facilities', 'health-and-social-services-system-response-dehcho-critical-incident-investigation',
    'schedule-fees-payable-insurers-licences-and-services', 'schedule-fees-payable-persons-licences-and-services', 'power-attorney-fee-schedule', 'land-titles-fee-schedulepdf', 'acte-de-vente',
    'implementing-un-declaration-rights-indigenous-peoples-northwest-territories-about-bill-85-united-nations-declaration-rights-indigenous-peoples-implementation-act'}
def nwt_publications():
    """The Northwest Territories have no list of bulletins for physicians. Should one come out, it is in their government's list of publications: what five searches find there,
    from NWT_FROM on, somebody has to read once and then name in NWT_READ. The website answers 429 to searches in quick succession, so they go slowly, with two longer waits in all."""
    new, waits = {}, [60, 120]
    for n, words in enumerate(('insured+services', 'tariff', 'fee+schedule', 'billing', 'physician')):
        if n: time.sleep(15)
        while (answer := bl.curl(NWT_LIST.format(words), tries=1, timeout=60))[0] != '200' and waits: log(f'gnwt.ca answered {answer[0]}, asked again in {waits[0]} seconds'); time.sleep(waits.pop(0))
        status, page = answer; rows = page.decode('utf-8', 'replace').split('<h2 class="teaser-title')[1:]; seen = set()
        for row in rows:
            if not (m := re.search(r'href="/resources/([^"]+)">(.*?)</a>', row, re.S)): continue
            seen.add(m[1]); d = re.search(r'<time\s[^>]*datetime="(\d{4}-\d\d-\d\d)', row)
            if m[1] not in NWT_READ and (not d or d[1] >= NWT_FROM): new[m[1]] = f"{bl.clean(m[2])} ({d[1][:7] if d else 'without a date'}), https://gnwt.ca/resources/{m[1]}"
        if status != '200' or not seen or words == 'tariff' and 'insured-services-tariff' not in seen: raise LookupError(f'the search for "{words.replace("+", " ")}" answered {status}, {len(seen)} documents')
    return {'new': list(new.values())}

def read_sources(only, today):
    """Ask every official source at the same time and write raw/found.json. A source that cannot be read is an entry with an error, never a stop."""
    lock, have = read_json(LOCK, {}).get('sources', {}), editions.load(); os.makedirs(up.RAW, exist_ok=True)
    def opens(url):                                  # True: a document is there; False: the address is dead; None: the server gave no clear answer
        status, _ = bl.curl(url, os.path.join(tempfile.gettempdir(), f'fd-{abs(hash(url))}.pdf'), tries=2)
        return True if status == '200' else False if status in bl.DEAD else None
    def alberta():
        r = run([PY, 'scripts/update-data.py', '--download-only', '--today=' + today], capture_output=True); log(r.stderr or '')
        if r.returncode: return {'error': last_words(r)}
        man = read_json(os.path.join(RAW, 'manifest.json')); listed = {b['num'] for b in man['bulletins']['items']}
        old = [b for b in read_json(os.path.join(DATA, 'bulletins.json'), []) if b['num'] not in listed]; gone = [b['num'] for b in old if opens(b['url']) is False]
        kept = [{k: b[k] for k in ('num', 'title', 'supersededLabel', 'url', 'file', 'created')} for b in old if b['num'] not in gone]
        if kept:                                     # left out of the official list today, but still there: it stays
            man['bulletins']['items'] += kept; man['missing'] += ['bulletins/' + b['file'] for b in kept]; write_json(man, os.path.join(RAW, 'manifest.json'), indent=1)
        return {'missing': man['missing'], 'coming': man.get('coming'), 'kept': [f"MED {b['num']}" for b in kept]}
    def fee_list(jid):
        try: facts, coming, notes = up.read_region(jid, have[jid], today=today, have_sha=lock.get('provinces/' + have[jid]['file'], ''))
        except LookupError as e: return {'error': str(e)}
        return {'facts': facts, 'coming': coming, 'notes': notes, **({'listed': guarded(nwt_publications)} if jid == 'NT' else {})}
    def papers(jid):
        try: man = bl.fetch_region(jid)
        except Exception as e: return {'error': f'{e}'[:300]}
        old = read_json(os.path.join(DATA, 'bull', jid + '.json'), {'items': []}); tried = {}; open_ = {i['id'] for i in old['items'] if i.get('x') != 'closed'}
        again = [i for i in man['items'] if i.get('err') and i['id'] in open_]          # it opened before: one more try, after a pause
        if again: time.sleep(20)
        for i in again: bl.open_one(i, os.path.join(bl.RAW, jid))
        kept, gone = bl.vanished(old, {'items': man['items']}, lambda u: tried.setdefault(u, opens(u)))
        if jid == 'NL':                                  # the manual that prints the on-call codes is not in the list of newsletters
            status, page = bl.curl(bl.SRC['NL']['landing']); man['newer'] = sl.newsletters().newer(page.decode('utf-8', 'replace')) if status == '200' else []
        return {**man, 'kept': [i['id'] for i in kept], 'gone': [i['id'] for i in gone]}
    jobs = {'AB': alberta, **{j: (lambda j=j: fee_list(j)) for j in LIVE_PROV}, **{'papers ' + j: (lambda j=j: papers(j)) for j in bl.LIVE}, 'NU': lambda: nunavut(today)}
    jobs = {k: f for k, f in jobs.items() if k.split()[-1] in only}; found = read_json(FOUND, {}); found['day'] = today
    def ask(names):
        with concurrent.futures.ThreadPoolExecutor(8) as ex: found.update(dict(zip(names, ex.map(lambda k: guarded(jobs[k]), names))))
    ask(list(jobs)); silent = [k for k in jobs if found[k].get('error')]
    if silent:                                       # www.gov.nl.ca, for one, sometimes answers nobody for some minutes
        log(f"Not read yet: {', '.join(silent)}. One more try in {PAUSE} seconds."); time.sleep(PAUSE); ask(silent)
    os.makedirs(RAW, exist_ok=True); write_json(found, FOUND, indent=1); return found
PAUSE = 90

def guarded(f):
    try: return f()
    except (Exception, SystemExit) as e: return {'error': f'{type(e).__name__}: {e}'[:300]}

# ------------------------------------------------------------------ building one step at a time, with a way back
@contextlib.contextmanager
def undo_if_held():
    """Yields a copy of the data as it was. When the step is held or fails, everything it wrote is put back."""
    keep = tempfile.mkdtemp(prefix='fd-before-')
    for i, p in enumerate(KEPT): (shutil.copytree if os.path.isdir(p) else shutil.copy2)(p, os.path.join(keep, str(i)))
    try: yield os.path.join(keep, '0')
    except BaseException:
        for i, p in enumerate(KEPT):
            if os.path.isdir(p): shutil.rmtree(p); shutil.copytree(os.path.join(keep, str(i)), p)
            else: shutil.copy2(os.path.join(keep, str(i)), p)
        raise
    finally: shutil.rmtree(keep, ignore_errors=True)

def as_before(before):
    """The document was issued again and says the same: a new date of reading alone is nothing to publish."""
    shutil.copytree(before, DATA, dirs_exist_ok=True)

DAYS = ('checked', 'built', 'builtAt', 'downloadedAt', 'lastModified')       # when something was read, built or uploaded, not what it says
def content(x):
    """What a data file says: without those days, and without what the bulletins add to a fee list (their flags on a code, the counts)."""
    if isinstance(x, dict): return {k: content(v) for k, v in x.items() if k not in (*DAYS, 'bulletins', 'counts')}
    return [content(v) for v in x] if isinstance(x, list) else x

def state(r, told, before, files):
    """'changed' or 'unchanged'. told: the notice lists something. A document that is issued again can also move page numbers, headings or links
    without touching a code: the app must follow it, or its links open the wrong page."""
    if told: return 'changed'
    if all(content(read_json(os.path.join(before, f))) == content(read_json(os.path.join(DATA, f))) for f in files): return 'unchanged'
    r['notes'].append('No code, amount or wording is different, only page numbers, headings or links.'); return 'changed'

def must_agree(problems):
    if problems: raise Held(problems)

def new_problems(before):
    """What verify() finds now and did not find in the data as it was: a step answers only for the problems it brings itself."""
    old = set(verify(before)); return [p for p in verify(DATA, before) if p not in old]

def plausible(r, f):
    """Amounts printed beside the right code can still come from the wrong column. That shows as many fees that double or halve at once."""
    odd = un.jumps(f); total = len({x[0] for x in f['amounts']})
    say = ', '.join(f'{c} {a} → {b}' for c, _, _, a, b in odd[:6])
    if len(odd) > 5 and len(odd) > total * 0.1: raise Held(f'{len(odd)} fees more than doubled or fell to less than half: a column may have been misread ({say})')
    if odd: r['look'].append(f'More than doubled or less than half, and confirmed by the second reading: {say}.')

def differences(jid, edition, problems): return sl.unreviewed(jid, edition, problems)

def first(l, k=5, width=160):
    """The first lines of a list that may be long, for the notice. All of them are in result.json."""
    return '; '.join(un.short(x, width) for x in l[:k]) + (f'; and {len(l) - k} more in result.json' if len(l) > k else '') + '.'

def questions(r, reader):
    """What a reader could not decide by itself. It prints a line that begins with the letters of its region ("NL: a remark to read (page 12, ...)"),
    and the notice repeats it, so that somebody opens the document before the update goes out."""
    l = [x[len(r['id']) + 1:].strip() for x in (reader.stdout or '').split('\n') if x.startswith(r['id'] + ':')]
    if l: r['questions'] = l; r['look'].append('To read in the document before this goes out: ' + first(l, width=240))

# ------------------------------------------------------------------ what the bulletins themselves print
def bulletin_texts(jid, wanted):
    """[(name, text)] of the bulletins that wanted(name, day) picks. The app only links a bulletin to codes that it has; the text also names the others."""
    if jid == 'AB': l = [(f"MED {b['num']}", b.get('created', ''), os.path.join(RAW, 'bulletins', b['file'])) for b in read_json(os.path.join(DATA, 'bulletins.json'), [])]
    else: l = [(i['n'], i.get('d') or bl.iso_month(i.get('dm', '')), os.path.join(bl.RAW, jid, i['id'] + '.pdf')) for i in read_json(os.path.join(DATA, 'bull', jid + '.json'), {'items': []})['items']]
    return [(n, '\n'.join(sl.raw_pages(p, jid))) for n, d, p in l if wanted(n, d) and is_pdf(p)]

CODE_AB = re.compile(r'(?<![\w.$])(\d{2}\.\d{1,2}[A-Z]{1,3}|[EFXY] ?\d{1,3}[A-Z]{0,2})(?![\w.]\w|\w)')       # with its letters: 14.97 alone is mostly an amount
def not_in_the_list(r, new, codes):
    """{bulletin: codes} that these bulletins of Alberta name and the fee list does not have. A code that the newest edition took away is left out: its bulletin says so."""
    last = read_json(os.path.join(DATA, 'changes.json'), {}).get('AB', [])[:1]
    known = {*codes, *(x[0] for x in (r.get('fees') or {}).get('removed', [])), *(c for e in last for c, _ in e['removed'])}
    return {n: [c for c in dict.fromkeys(x.replace(' ', '') for x in CODE_AB.findall(t)) if c not in known] for n, t in bulletin_texts('AB', lambda n, _: n in new)}

def unannounced(jid, since, removed):
    """The removed codes that no bulletin after that day names: dropped without a word, or by mistake. Regions without bulletins have none to ask."""
    if not removed or jid not in ('AB', *bl.LIVE): return []
    said = {c for c, how in ec.words(read_json(os.path.join(DATA, 'bull', jid + '.json')), since, '9999-12-31') if how == 'removed'}
    text = '\n'.join(t for _, t in bulletin_texts(jid, lambda _, day: day > since))
    printed = lambda c: re.search(r'(?<![\w.$])' + re.sub(r'(?<=[A-Z])(?=\d)|(?<=\d)(?=[A-Z])', ' ?', re.escape(c)) + r'(?!\w|[.,]\d)', text)     # "811 D" too
    return [c for c, _ in removed if c not in said and (re.fullmatch(r'(?:19|20)\d\d', c) or not printed(c))]                                      # 2026 is mostly a year

def issued_again(r, names):
    """The publisher put another document at the address of these bulletins. What the app shows of them is read again at every run; the rest somebody has to read."""
    if names: r['again'] = names; r['look'].append(f"Issued again at the same address: {', '.join(names)}. Read what is different.")

# ------------------------------------------------------------------ Alberta
def alberta_second_look():
    """(differences, printed lines that the app does not show, every code printed)"""
    out = os.path.join(tempfile.mkdtemp(prefix='fd-look-'), 'look.json')
    r = run([PY, 'scripts/alberta_second_look.py', '--out', out], capture_output=True); log((r.stdout or '')[-1500:])
    look = read_json(out)
    if look is None: raise Held(f'the second reading did not run: {last_words(r)}')
    return look['differences'], [f'{k}, {l}' for k, v in look['lost'].items() for l in v], look['printed']

def other_looks(edition):
    """The second readings of Alberta's other lists, the diagnoses for one. Each scripts/alberta_<name>_look.py prints one line for each difference,
    which begins with the code, and ends with exit code 1; it prints nothing when both readings agree."""
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'scripts', 'alberta_*_look.py'))):
        name = os.path.basename(p)[len('alberta_'):-len('_look.py')]
        if name == 'second': continue                # the price list, the procedure list, the rules and the explanations: alberta_second_look()
        r = run([PY, p], capture_output=True); l = [x.strip() for x in (r.stdout or '').split('\n') if x.strip()]
        if r.returncode and not l: raise Held(f'the second reading of another list did not run ({os.path.basename(p)}): {last_words(r)}')
        if r.returncode: out += [('diagnosis' if name == 'icd9' else name) + ' ' + x for x in differences('AB', edition, l)]
    return out

def alberta_sources(r, found, lock):
    """What open.alberta.ca offered at this reading against what the app was built from."""
    was = {k: v for k, v in lock.items() if not k.startswith('provinces/')}; frm = read_json(os.path.join(DATA, 'meta.json'))['sombEffective']
    r['before'] = r['edition'] = somb(frm)
    if found.get('error'): r['papers'] = 'unread'; raise Unread(found['error'])
    man = read_json(os.path.join(RAW, 'manifest.json')); missing = set(found.get('missing', [])); r['coming'] = found.get('coming')
    lists = [x['file'] for x in man['somb']['resources']] + [man['icd9']['file']]; papers = {'bulletins/' + b['file']: f"MED {b['num']}" for b in man['bulletins']['items']}
    now = {x: sha(os.path.join(RAW, x)) if is_pdf(os.path.join(RAW, x)) and x not in missing else was.get(x) for x in [*lists, *papers]}
    if shut := [n for x, n in papers.items() if x in missing and x in was]: r['notes'].append(f"Not opened today, the app keeps what it has: {', '.join(shut)}.")
    r['unopened'] = [f"MED {b['num']}: {b['title']}" for b in man['bulletins']['items'] if 'bulletins/' + b['file'] in missing and 'bulletins/' + b['file'] not in was]
    changed, added, removed = diff_lock(was, now); r['sources'] = {'changed': changed, 'added': added, 'removed': removed}; issued_again(r, [papers[x] for x in changed if x in papers])
    return {'was': was, 'now': now, 'frm': frm, 'offers': man['somb']['effective'], 'lists': lists, 'papers': papers, 'missing': missing, 'moved': {*changed, *added}, 'removed': removed}

def somb(d): return f'Schedule of Medical Benefits of {un.day(d)}'

def alberta(r, src, lock, force):
    """The five lists of an edition and the diagnostic codes: rebuilt together, with the bulletins, when one of them changed."""
    lists, frm = set(src['lists']), src['frm']
    if src['missing'] & lists: raise Unread('These lists could not be downloaded: ' + ', '.join(sorted(src['missing'] & lists)) + '.')
    if src['offers'] < frm: raise Unread(f"open.alberta.ca offers the {somb(src['offers'])}, older than the one in the app.")
    if not (force or src['moved'] & lists): r['list'] = 'unchanged'; return
    with undo_if_held() as before:
        questions(r, step('scripts/update-data.py', '--offline')); step('scripts/build-modifier-search.py')
        bad, lost, printed = alberta_second_look(); to = read_json(os.path.join(DATA, 'meta.json'))['sombEffective']; must_agree(differences('AB', to, bad) + other_looks(to))
        f = un.fees('AB', before, DATA); must_agree(new_problems(before)); plausible(r, f)
        if lost: r['look'].append(f'{len(lost)} printed lines are not shown in the app: ' + '; '.join(lost[:5]))
        r['fees'], r['edition'], r['papers'] = f, somb(to), 'unchanged'; told('AB', r, before)
        r['delta'] = (frm, to, bool(src['moved'] & lists), ec.diff(*(ec.alberta(read_json(os.path.join(d, 'codes.json'))) for d in (before, DATA))), sl.before('AB'))
        sl.remember('AB', printed)
        files = ['meta.json', 'codes.json', 'rules.json', 'modifiers.json', 'modifier-search.json', 'icd9.json'] + ['explanatory.json'] * (not any(r['explanations'].values()))
        r['list'] = state(r, frm != to or any(f[k] for k in ('added', 'removed', 'amounts', 'wording')) or any(f[k][x] for k in ('rules', 'modifiers', 'diagnoses') for x in f[k]), before, files)
        if not force and r['list'] == r['papers'] == 'unchanged': as_before(before)
    for k in src['was']: lock.pop(k)
    lock.update({k: v for k, v in src['now'].items() if v})

def alberta_papers(r, src, lock):
    """The bulletins on their own: the lists did not change, could not be read, or are held."""
    r['papers'] = 'unchanged'
    if not any(k.startswith('bulletins/') for k in (*src['moved'], *src['removed'])): return
    with undo_if_held() as before:
        step('scripts/update-data.py', '--offline', '--bulletins-only'); must_agree(new_problems(before)); told('AB', r, before)
    for k in [k for k in src['was'] if k.startswith('bulletins/')]: lock.pop(k)
    lock.update({k: src['now'][k] for k in src['papers'] if src['now'][k]})

def hold(r, key, e):
    """Write down why a part is held: every finding in result.json, the first ones in the notice."""
    l = e.args[0]; l = [l] if isinstance(l, str) else list(l); r[key] = 'held'; r.setdefault('held', {})[key] = l
    if key in WROTE:                                 # what the part had already noted down is not in the app
        for k in WROTE[key]: r.pop(k, None)
        if key == 'list': r['edition'] = r.get('before'); r['papers'] = None
    r['why'].append(f"Held back, the {PART[key]} in the app stay as they were: " + first(l))
WROTE = {'list': ('fees', 'delta', 'bulletins', 'explanations'), 'papers': ('bulletins', 'explanations', 'again')}
PART = {'list': 'fees', 'papers': 'bulletins and explanations', 'what changed': 'lines under "What changed"'}

def told(jid, r, before):
    """The bulletins and explanations of a region that changed, and what somebody should read in them."""
    r['bulletins'], r['explanations'] = un.bulletins(jid, before, DATA), un.explanations(jid, before, DATA)
    if any(r['bulletins'].values()) or any(r['explanations'].values()) or r.get('again'): r['papers'] = 'changed'
    codes = {c['code'] for c in read_json(os.path.join(DATA, 'codes.json'))} if jid == 'AB' else bl.known_codes(jid); new = [b for k in ('added', 'amended', 'opened') for b in r['bulletins'][k]]
    new += [{'n': n, 'c': []} for n in r.get('again', []) if n not in {b['n'] for b in new}]; more = not_in_the_list(r, {b['n'] for b in new}, codes) if jid == 'AB' else {}
    for b in new:
        lack = more.get(b['n'], []) + [c for c in b['c'] if c not in codes] + [c for x in b.get('ch', []) if x['t'] == 'new' and x.get('g') != 'Explanatory codes' for c in ec.expand(x.get('c')) if c not in codes]
        still = [c for x in b.get('ch', []) if x['t'] == 'removed' and x.get('g') != 'Explanatory codes' for c in ec.expand(x.get('c')) if c in codes]
        if lack: r['look'].append(f"{b['n']} names codes that the fee list does not have: {', '.join(list(dict.fromkeys(lack))[:12])}. Read it before the next step.")
        if still: r['look'].append(f"{b['n']} says that these codes are gone, but the fee list still has them: {', '.join(list(dict.fromkeys(still))[:12])}.")

# ------------------------------------------------------------------ the other regions: the fee list
def second_reading(jid, pdf, before):
    """Every row of the new list against another reading of the same document, not only the rows that changed."""
    old, new = (read_json(os.path.join(d, 'prov', jid + '.json')) for d in (before, DATA)); delta = ec.diff(ec.region(old), ec.region(new))
    whole = {**delta, 'changed': [r['c'] for r in new['rows']]}
    return sl.check(jid, pdf, old, new, whole, letters=newsletter_letters() if any('src' in r for r in new['rows']) else None), delta

_letters = {}
def newsletter_letters():
    """What the Newfoundland newsletters that name fee codes print, from the copies this run downloaded (else from gov.nl.ca)."""
    if not _letters:
        nn = sl.newsletters(); folder = tempfile.mkdtemp(prefix='fd-nl-'); man = (read_json(FOUND, {}).get('papers NL') or {}).get('items', [])
        for i in man:
            src = os.path.join(bl.RAW, 'NL', i.get('file') or '-')
            if i.get('file') and is_pdf(src): shutil.copy(src, os.path.join(folder, i['u'].split('/')[-1]))
        _letters.update(nn.letters(folder))
    return _letters

def newsletter_codes():
    """What does not agree between the app and the newsletters and manual that its codes come from. It asks for a look and never stops the bulletins."""
    nn = sl.newsletters(); nl = read_json(os.path.join(DATA, 'prov', 'NL.json'))
    try: got = newsletter_letters(); return nn.disagree([x for x in nl['rows'] if 'src' in x], nl['meta'], nl['secs'], got) + nn.missing(got)
    except (Exception, SystemExit) as e: return [f'they could not be compared with their documents ({e})'[:300]]

def fee_list(jid, r, found, lock, force):
    have = editions.load(); r['before'] = r['edition'] = have[jid]['edition']
    if found.get('error'): raise Unread(found['error'][0].upper() + found['error'][1:])
    r['notes'] += [x[0].upper() + x[1:] + '.' for x in found.get('notes') or []]; facts, coming = found['facts'], found['coming']
    if coming: r['coming'] = coming.get('effective') or coming.get('issued')
    if not facts: r['list'] = 'waiting'; return
    if facts['effective'] < have[jid]['effective']: raise Unread(f"The official page offers an older edition ({facts['edition']}) than the one in the app.")
    pdf = os.path.join(up.RAW, facts['file']); name, old_name = 'provinces/' + facts['file'], 'provinces/' + have[jid]['file']; now = sha(pdf); reissued = lock.get(old_name) != now
    if editions.same(facts, have[jid]) and not reissued and not force: r['list'] = 'unchanged'; return
    with undo_if_held() as before:
        editions.save({**have, jid: {**have[jid], **facts}}); questions(r, step('scripts/provinces/build_prov.py', jid))
        bad, delta = second_reading(jid, pdf, before); must_agree(differences(jid, facts['effective'], bad))
        f = un.fees(jid, before, DATA); must_agree(new_problems(before)); plausible(r, f)
        r['fees'], r['edition'] = f, facts['edition']; r['delta'] = (have[jid]['effective'], facts['effective'], reissued, delta, sl.before(jid))
        sl.remember(jid, sl.listed(jid, sl.raw_pages(pdf, jid)))
        r['list'] = state(r, any(f[k] for k in ('added', 'removed', 'amounts', 'wording')) or not editions.same(facts, have[jid]), before, [os.path.join('prov', jid + '.json')])
        if not force and r['list'] == 'unchanged': as_before(before)
    lock.pop(old_name, None); lock[name] = now

# ------------------------------------------------------------------ the other regions: bulletins and explanation codes
def named(i): return i['n'] + (f" of {un.day(i['d'])}" if i['k'] == 'upd' else '')          # Manitoba calls every one of its sheets "Physician's Manual updates"
def papers(jid, r, found, lock):
    if found.get('error'): raise Unread('The bulletins could not be read: ' + found['error'])
    name = lambda i: f"provinces/bulletins/{jid}/{i['id']}.pdf"; now = {name(i): i['sha'] for i in found['items'] if i.get('sha')}
    bp, ep = (os.path.join(DATA, d, jid + '.json') for d in ('bull', 'expl')); old_b, old_e = read_json(bp, {'items': []}), read_json(ep)
    with undo_if_held() as before:
        new_b, notes = bl.build_region(jid, found, prev=old_b); shut = {i['n'] for i in old_b['items'] if i.get('x') == 'closed'}
        kept = [i for i in old_b['items'] if i['id'] in found.get('kept', [])]; bl.put_back(new_b, kept, old_b)
        if kept: r['notes'].append(f"Not in the official list today, but still there: {', '.join(map(named, kept))}.")
        have = {i['id'] for i in old_b['items']}; r['unopened'] = [un.short(f"{i['n']} {i.get('t', '')}") for i in new_b['items'] if i.get('x') == 'closed' and i['id'] not in have]
        said = {i['id'] for i in new_b['items'] if i.get('x') == 'closed'}; waiting = [i['n'] for i in found['items'] if i.get('err') and i['id'] in have and i['id'] not in said and not any(s.endswith(i['n']) for s in shut)]
        if waiting: r['notes'].append(f"Not opened today, the app keeps what it has: {', '.join(waiting)}.")
        issued_again(r, [named(i) for i in new_b['items'] if name(i) in now and lock.get(name(i), now[name(i)]) != now[name(i)]])
        if jid == 'NL': r['look'] += ['Newsletter codes: ' + p for p in newsletter_codes() + found.get('newer', [])]
        new_e = old_e
        if jid == 'SK' and r['list'] not in ('unchanged', 'changed'): r['notes'].append('The explanation codes are a chapter of the Payment Schedule: they wait for it.')
        elif old_e is not None:
            pdf = os.path.join(bl.RAW, 'MB', 'eob.pdf') if jid == 'MB' else os.path.join(up.RAW, editions.load()['SK']['file'])
            new_e = bl.build_expl(jid, found); must_agree(bl.check_expl(new_e)); must_agree(differences(jid, new_e['meta']['asOf'], sl.explanations(jid, pdf, old_e, new_e))); bl.dump(new_e, ep)
        bl.dump(new_b, bp); must_agree(new_problems(before)); told(jid, r, before)
        same = lambda a, b: a is None or {**a, 'meta': {**a['meta'], 'checked': ''}} == {**b, 'meta': {**b['meta'], 'checked': ''}}
        if same(old_b, new_b) and same(old_e, new_e): r['papers'] = 'changed' if r.get('again') else 'unchanged'; as_before(before)
        else: r['papers'] = 'changed'
    was = {k: lock.pop(k) for k in list(lock) if k.startswith(f'provinces/bulletins/{jid}/')}; lock.update({k: v for k, v in {**was, **now}.items() if k in {name(i) for i in new_b['items']}})

# ------------------------------------------------------------------ "What changed" in the app
TITLE = {'AB': 'Schedule of Medical Benefits', 'MB': 'Physician’s Manual', 'SK': 'Payment Schedule for Insured Services Provided by a Physician', 'NL': 'MCP Medical Payment Schedule', 'NT': 'Insured Services Tariff'}
def announced_by(jid, frm, to, fresh=None):
    """(name, address) of the bulletin that announces an edition, else of the edition itself. fresh: only one of these bulletins can be it."""
    if jid == 'AB':
        for b in sorted(read_json(os.path.join(DATA, 'bulletins.json')), key=lambda b: -b['num']):
            if frm < b.get('created', '') and re.search(r'Schedule of Medical Benefits|SOMB', b['title']) and (fresh is None or f"MED {b['num']}" in fresh): return f"AHCIP bulletin MED {b['num']}", b['url']
        return f'Schedule of Medical Benefits, {un.day(to)}', read_json(os.path.join(DATA, 'meta.json'))['sombDataset']
    for b in (read_json(os.path.join(DATA, 'bull', jid + '.json')) or {'items': []})['items']:
        if b.get('ch') and frm < b.get('d', '') <= to and b['k'] in ('news', 'upd') and (fresh is None or b['n'] in fresh): return b['n'] + (f" of {un.day(b['d'])}" if b['k'] == 'upd' else ''), b['u']
    m = read_json(os.path.join(DATA, 'prov', jid + '.json'))['meta']; return f"{m['title']}, {m['effectiveLabel'][0].lower() + m['effectiveLabel'][1:]}", m['pdf']

def what_changed(jid, r, today):
    """Write the edition change that the app shows on top of the Bulletins tab. Codes that the official list already printed before, and that
    our reader had missed, are a correction of ours: they are in the notice, not there."""
    frm, to, official, delta, printed = r.pop('delta'); new, missed = sl.corrections(delta, printed); r['missed'] = [c for c, _ in missed]; delta = {**delta, 'added': new}
    if not official or (frm == to and not (new or delta['removed'] or delta['changed'])): return
    if quiet := unannounced(jid, frm, delta['removed']): r['unannounced'] = quiet; r['look'].append(f'No longer in the official list, but not named in any bulletin since {un.day(frm)}, so it may be a misprint: ' + first(quiet, k=12))
    fresh = None if frm != to else [b['n'] for k in ('added', 'amended') for b in (r.get('bulletins') or {}).get(k, [])]
    if frm == to: to = today                         # a corrected document with the same date: "15 January 2027 compared with 16 November 2026"
    with undo_if_held() as before:
        name, url = announced_by(jid, frm, to, fresh); bull = read_json(os.path.join(DATA, 'bull', jid + '.json'))
        ec.add(jid, frm, to, TITLE[jid], url, name, delta, words=ec.words(bull, frm, to)); must_agree(new_problems(before))

# ------------------------------------------------------------------ the run
def differs(a, b):
    c = filecmp.dircmp(a, b)
    return bool(c.left_only or c.right_only or filecmp.cmpfiles(a, b, c.common_files, shallow=False)[1] or any(differs(os.path.join(a, d), os.path.join(b, d)) for d in c.common_dirs))

def stamp(regions, today):
    """The app shows the day of the last check. When something is published anyway, every region that was read today gets today's date.
    Not Yukon: only the date on its page can be compared, so the app goes on showing the day on which its fees themselves were read."""
    for r in regions:
        if r['id'] == 'YT': continue
        jid = r['id']; ok = lambda k: r.get(k) in ('unchanged', 'changed')
        for d, k in (('prov', 'list'), ('bull', 'papers'), ('expl', 'papers')):
            p = os.path.join(DATA, d, jid + '.json'); j = read_json(p) if ok(k) else None
            if j and j['meta'].get('checked') != today: j['meta']['checked'] = today; write_json(j, p, separators=(',', ':'))
        if jid == 'AB' and ok('list'):
            p = os.path.join(DATA, 'meta.json'); j = read_json(p); j['downloadedAt'] = read_json(os.path.join(RAW, 'manifest.json')).get('downloadedAt', j['downloadedAt']); write_json(j, p, separators=(',', ':'))

def region_run(jid, found, lock, a, today):
    r = {'id': jid, 'name': un.REGIONS[jid], 'list': None, 'papers': None, 'why': [], 'look': [], 'notes': [], 'unopened': []}
    def part(key, f):
        """Run one part of a region; whatever goes wrong stays in that part."""
        try: f()
        except Unread as e: r[key] = 'unread'; r['why'].append(str(e))
        except Held as e: hold(r, key, e)
        except (Exception, SystemExit) as e: hold(r, key, Held(f'the check stopped by itself ({type(e).__name__}: {e})')); log(repr(e))
    if jid == 'AB':
        src = {}; part('list', lambda: src.update(alberta_sources(r, found.get('AB') or {'error': 'Alberta was not read'}, lock)))
        if src: part('list', lambda: alberta(r, src, lock, a.force))
        if src and not r['papers']: part('papers', lambda: alberta_papers(r, src, lock))
    elif jid == 'YT':
        y = editions.load()['YT']; r['before'] = r['edition'] = f"Payment Schedule of {un.day(y['effective'])}"
        if not a.yukon: r['list'] = 'by hand'; r['notes'].append(f"yukon.ca refuses automatic checks. Its page last said: updated on {un.day(y['pageUpdated'])}.")
        elif a.yukon == y['pageUpdated']:
            r['list'] = 'unchanged'; read = read_json(os.path.join(DATA, 'prov', 'YT.json'))['meta']['checked']
            r['notes'].append(f"Only the date on its page could be compared, not the fees, because yukon.ca refuses automatic checks: last updated on {un.day(a.yukon)}, as before. The fees in the app were read on {un.day(read)}.")
        else: r['list'] = 'held'; r['why'].append(f"yukon.ca/payment-schedule was updated on {un.day(a.yukon)} (before: {un.day(y['pageUpdated'])}): compare its schedule with the app's.")
    elif jid == 'NU':
        r['list'] = 'none'; nu = found.get('NU') or {'error': 'not read'}
        if nu.get('error'): r['notes'].append(f"Its list of new regulations could not be read ({nu['error']}).")
        if not nu.get('opens', True): r['look'].append('The link to the Medical Care Regulations in the app does not open.')
        r['look'] += [f'New regulation on medical care: {t}. The fees are a Schedule to the Medical Care Regulations: read it.' for t in sl.unreviewed('NU', 'regulations', nu.get('new', []))]
    else:
        part('list', lambda: fee_list(jid, r, found.get(jid) or {'error': 'the region was not read'}, lock, a.force))
        if jid in bl.LIVE: part('papers', lambda: papers(jid, r, found.get('papers ' + jid) or {'error': 'not read'}, lock))
        if jid == 'NT' and (l := (found.get('NT') or {}).get('listed')):
            if l.get('error'): r['notes'].append(f"The government's list of publications could not be read ({l['error']}).")
            r['look'] += [f'New in the government’s list of publications: {t}. Read whether it is about physicians’ fees.' for t in l.get('new', [])]
    if 'delta' in r: part('what changed', lambda: what_changed(jid, r, today))
    r.pop('delta', None)
    if r['unopened']: r['why'].append('A new bulletin is listed with its title only, because its document did not open: ' + '; '.join(r['unopened']) + '.')
    return r

def put_back(files):
    for p, b in files:
        with open(p, 'wb') as f: f.write(b)

def cmd_run(a):
    today = a.date or datetime.date.today().isoformat(); only = [j for j in un.REGIONS if not a.only or j in a.only]
    found = read_json(FOUND, {}) if a.offline else read_sources(only, today); known = read_json(LOCK, {}).get('sources', {}); lock = dict(known)
    start = tempfile.mkdtemp(prefix='fd-start-'); shutil.copytree(DATA, os.path.join(start, 'data')); first = [(p, open(p, 'rb').read()) for p in KEPT if os.path.isfile(p)]
    faults = verify(); regions = [region_run(j, found, lock, a, today) for j in only]
    result = {'day': today, 'status': 'unchanged', 'regions': regions}
    if differs(os.path.join(start, 'data'), DATA):
        stamp(regions, today); phone_lists.write(DATA); problems = new_problems(os.path.join(start, 'data'))
        if problems:
            shutil.rmtree(DATA); shutil.copytree(os.path.join(start, 'data'), DATA); put_back(first)
            raise SystemExit('data-pipeline: the finished data fails its checks, nothing is kept:\n' + '\n'.join(problems))
        result['status'] = 'changed'; result['sw_before'], result['sw_after'] = bump_sw(today.replace('-', ''))
    else: put_back(first)                            # a re-issued document without any difference: nothing to publish, nothing to commit
    if result['status'] == 'changed' or lock != known and any(r.get('again') for r in regions):      # a bulletin that was issued again is reported once: its new fingerprint is an update too
        result['status'] = 'changed'; write_json({'note': 'SHA-256 of each official source file the committed data was built from. Written by scripts/data-pipeline.py.', 'sources': dict(sorted(lock.items()))}, LOCK, indent=1)
    result['read'] = not any('unread' in (r['list'], r['papers']) or r['unopened'] for r in regions)
    result['coming'] = sorted({r['coming'] for r in regions if r.get('coming')})
    result['attention'] = [f"{r['name']}: {x}" for r in regions for x in r['why'] + r['look']] + [f'Not from this run: {x}' for x in faults]
    emit(result); shutil.rmtree(start, ignore_errors=True); return 3 if result['attention'] else 0

def emit(result):
    text = un.notice(result); write_json(result, os.path.join(ROOT, 'result.json'), indent=1)
    with open(os.path.join(ROOT, 'notice.md'), 'w', encoding='utf-8') as f: f.write(text)
    with open(os.path.join(ROOT, 'changes.csv'), 'w', encoding='utf-8-sig', newline='') as f: csv.writer(f).writerows(un.lines(result['regions']))
    print(text)
    for env, said in (('GITHUB_OUTPUT', f"status={result['status']}\nread={str(result['read']).lower()}\nattention={str(bool(result['attention'])).lower()}\n"), ('GITHUB_STEP_SUMMARY', text)):
        if os.environ.get(env):
            with open(os.environ[env], 'a', encoding='utf-8') as f: f.write(said)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); sp = ap.add_subparsers(dest='cmd', required=True)
    r = sp.add_parser('run'); r.add_argument('--offline', action='store_true'); r.add_argument('--force', action='store_true'); r.add_argument('--date', help='YYYY-MM-DD, default today')
    r.add_argument('--only', nargs='+', choices=list(un.REGIONS)); r.add_argument('--yukon', metavar='YYYY-MM-DD', help='the day after "Last updated" on yukon.ca/payment-schedule')
    sp.add_parser('verify')
    a = ap.parse_args(argv)
    if a.cmd == 'verify':
        p = verify(); print('\n'.join(p) if p else 'verify: OK'); return 1 if p else 0
    return cmd_run(a)

if __name__ == '__main__':
    sys.exit(main())
