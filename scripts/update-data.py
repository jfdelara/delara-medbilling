#!/usr/bin/env python3
"""
Medibrisa Fee Desk - data refresh.

Re-downloads the current official Alberta Health files and re-parses them into
site/data/*.json.  Run monthly (or after an AHCIP bulletin):

    python3 scripts/update-data.py            # discover latest SOMB, download, parse
    python3 scripts/update-data.py --offline  # re-parse files already in raw/
    python3 scripts/update-data.py --download-only  # fetch the sources + raw/manifest.json, parse nothing (scripts/data-pipeline.py)
    python3 scripts/update-data.py --offline --bulletins-only  # new bulletins only, the fee lists stay as they are
    python3 scripts/update-data.py --provinces          # Alberta, then every live province/territory
    python3 scripts/update-data.py --provinces-only     # provinces/territories only
      (see scripts/provinces/update_provinces.py; manual steps are printed at the end)

Sources (all public, Open Government Licence - Alberta):
  * alberta.ca "Fees information for health professionals" page links the
    current SOMB edition on open.alberta.ca (dataset id somb-YYYY-MM-DD).
  * open.alberta.ca CKAN API (package_show) gives each PDF's download URL.
  * ICD-9 supplement: dataset alberta-health-diagnostic-codes.
  * Medical bulletins: dataset bulletin-alberta-health-care-insurance-plan-medical-services.

Requires: python3, pdftotext (poppler-utils), curl.
Nothing here is invented: every code, description and fee comes from the PDFs.
"""
import json, os, re, subprocess, sys, time, datetime, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # the tests load this file by its path
import alberta_anaesthetic
from provinces.oneline import on

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'raw')
OUT = os.path.join(ROOT, 'site', 'data')
NAME = 'fee-schedule-check/1.0'       # open.alberta.ca refuses Python's own name; curl goes by its own
CKAN = 'https://open.alberta.ca/api/3/action/'
FEES_PAGE = 'https://www.alberta.ca/fees-health-professionals'
OFFLINE = '--offline' in sys.argv
TODAY = next((a[8:] for a in sys.argv if a.startswith('--today=')), None)   # another day than today, to rehearse an edition that is published early

def log(*a): print(*a, file=sys.stderr)

# One "Internal Server Error" on the first question to open.alberta.ca used to end the whole run (25 Dec 2026), although the same
# question was answered a minute later: every question is asked again after these pauses (seconds) before giving up.
HTTP_PAUSES = (5, 20, 60, 120)

def http(url, pauses=None):
    req = urllib.request.Request(url, headers={'User-Agent': NAME})
    for pause in tuple(HTTP_PAUSES if pauses is None else pauses) + (None,):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except OSError as e:   # HTTPError and URLError are OSErrors; so are timeouts and dropped connections
            gone = isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 404, 410)
            if pause is None or gone: raise
            log(f'  {url.split("?")[0]}: {e}; trying again in {pause} s'); time.sleep(pause)

def ckan(action, **params):
    q = '&'.join(f'{k}={urllib.parse.quote(str(v))}' for k, v in params.items())
    return json.loads(http(f'{CKAN}{action}?{q}'))['result']

def is_pdf(path):
    return os.path.exists(path) and open(path, 'rb').read(5) == b'%PDF-'

def download(url, dest):
    """True when the PDF was downloaded just now. A failed try leaves an older copy as it is and says False: the copy is never taken for today's."""
    # curl copes better with the open.alberta.ca CDN than urllib (403s seen)
    tmp = dest + '.new'
    for attempt in range(3):
        if os.path.exists(tmp): os.remove(tmp)
        subprocess.run(['curl', '-sSL', '--connect-timeout', '20', '--retry', '2', '-m', '300', '-o', tmp, url], check=False)
        if is_pdf(tmp):
            os.replace(tmp, dest); return True
    if os.path.exists(tmp): os.remove(tmp)
    log('  !! not a PDF after retries:', url)
    return False

# open.alberta.ca answers "Internal Server Error" in bursts (23 Dec 2026: 21 of 51 bulletins in one pass, every one of them
# fine a few minutes later), so files still missing after the first pass get more rounds after these pauses (seconds).
RETRY_PAUSES = (60, 180)

def pdftext(pdf, key=None):
    txt = pdf[:-4] + '.txt'
    if key in BBOX:
        # SOMB lists: render from word positions, not -layout (whose column guesses moved with the 2026-11-16 edition)
        args = rules_geometry(pdf) if key == 'rules' else BBOX[key]
        open(txt, 'w', encoding='utf-8').write(bbox_text(pdf, *args))
    else:
        subprocess.run(['pdftotext', '-layout', pdf, txt], check=True)
    return open(txt, encoding='utf-8', errors='replace').read()

# (x0, unit) per SOMB list: a word at x points starts at column round((x - x0) / unit), which puts the parsers' anchor
# columns where they expect them (price: HSC at 10, modifier lines 26-32, call ranges 33+; procedure: HSC <= 14;
# rules: rule numbers at 4-10; modifier definitions: type at 17, code at 25, description at 36).
BBOX = {'price': (13.7, 4.8, False, 0, 'HSC BASE RATE'), 'procedure': (23.3, 4.8, False, 14), 'rules': None, 'modifiers': (42.62, 3.0)}
for which in alberta_anaesthetic.LISTS: BBOX.update({which + '_price': BBOX['price'], which + '_procedure': BBOX['procedure']})   # printed like the medical lists

def rules_geometry(pdf):
    """The governing rules list changed font size between editions (6.0 pt glyphs in 2026-04, 5.4 pt in 2026-11), so calibrate:
    second-level rule numbers (e.g. 1.2) go to column 6 and columns scale with the glyph width (4.0 at 6.0 pt)."""
    out = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True, check=True).stdout
    widths = collections.Counter(); xs = collections.Counter()
    for x, X, t in re.findall(r'<word xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)" yMax="[\d.]+">([^<]*)</word>', out):
        if len(t) >= 4: widths[round((float(X) - float(x)) / len(html.unescape(t)), 1)] += 1
        if re.fullmatch(r'\d{1,2}\.\d{1,2}', t): xs[round(float(x), 1)] += 1
    glyph = widths.most_common(1)[0][0]; anchor = xs.most_common(1)[0][0]
    unit = 4.0 * glyph / 6.0
    return (anchor - 6 * unit, unit, True)

import html, collections, functools
# the pieces of the label "Classification: Public" in the corner at the foot of every page: some fonts tear it apart ("Cla", "ssi\ufb01cat", "ion:")
LABEL = re.compile('Cla\\S*|ssi\\S*|\\S*on:|[\ufb00-\ufb06]\\S*|Public')
def bbox_text(pdf, x0, unit, tight=False, gap=0, head=''):
    """Deterministic text rendering of a PDF from pdftotext -bbox word boxes (independent of -layout heuristics).
    A word starts at column round((xMin - x0) / unit). tight=True: only the first word of a line is
    positioned and the rest follow after one space (justified running text); otherwise the true spacing is kept (tables).
    gap: leave an empty line where the space above a line is larger than this many points (the procedure list prints its
    lines 9 pt apart, and 18 pt above a heading that stands in the column of the notes).
    head: the first words of a table. A page that prints them has them at column 10, however wide its margin is."""
    out = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True, check=True).stdout
    pages = []
    for height, pg in re.findall(r'<page[^>]*? height="([\d.]+)"[^>]*>(.*?)</page>', out, re.S):
        rows = {}; words = re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', pg)
        foot = next((float(y) for x, y, X, Y, t in words if float(x) < 25 and float(y) > float(height) - 34 and t.startswith('Cla')), None)
        for x, y, X, Y, t in words:
            if float(Y) - float(y) > 20: continue  # large rotated watermark letters (e.g. SUPERSEDED), not text
            yy = float(y)
            if foot is not None and abs(yy - foot) < 4 and float(x) < 112 and LABEL.fullmatch(html.unescape(t)): continue   # the last line of a table can stand beside the label
            key = next((k for k in rows if abs(k - yy) <= 2.0), yy)  # same printed line (baseline jitter)
            rows.setdefault(key, []).append((float(x), float(X), html.unescape(t)))
        table = next((min(r)[0] for r in rows.values() if head and ' '.join(t for _, _, t in sorted(r)).startswith(head)), None)
        left = x0 if table is None else table - 10 * unit
        lines = []; above = None
        for y in sorted(rows):
            if gap and above is not None and y - above > gap: lines.append('')
            above = y; s = ''; prev = None
            for x, X, t in sorted(rows[y]):
                col = max(0, round((x - left) / unit))
                if s and (col <= len(s) or tight): col = len(s) + 1
                s += ' ' * (col - len(s)) + t; prev = X
            lines.append(s)
        pages.append('\n'.join(lines))
    return '\f'.join(pages)

import urllib.parse

# ---------------------------------------------------------------- discovery
def in_force(names, today):
    """(the newest edition in force today, the next one that is already published but takes effect later or None) of names like somb-2026-11-16."""
    names = sorted({n for n in names if re.fullmatch(r'somb-20\d{2}-\d{2}-\d{2}', n)}); later = [n for n in names if n[5:] > today]; due = [n for n in names if n[5:] <= today]
    if not due: raise LookupError('open.alberta.ca lists no edition of the Schedule of Medical Benefits that is in force')
    return due[-1], later[0] if later else None

def discover(today=None):
    """Return manifest with SOMB edition + resources, ICD-9, bulletins."""
    man = {}; today = today or datetime.date.today().isoformat()
    # 1. which SOMB edition does alberta.ca currently point to?
    linked = None
    try:
        html = http(FEES_PAGE).decode('utf-8', 'replace')
        m = re.search(r'open\.alberta\.ca/publications/(somb-\d{4}-\d{2}-\d{2})"[^>]*>\s*See all SOMB lists effective ([^<]+)', html)
        if m:
            linked = m.group(1); man['albertaCaPage'] = FEES_PAGE
            man['albertaCaLabel'] = 'See all SOMB lists effective ' + m.group(2).strip()
        else: log('alberta.ca fees page: no link to the SOMB lists found')
    except Exception as e:
        log('alberta.ca fees page fetch failed:', e)
    # 2. together with the somb-* datasets on open.alberta.ca. An edition is often published weeks before it takes effect: until that day the
    # app keeps the one in force, and the later one is only reported (man['coming'])
    res = ckan('package_search', q='name:somb-*', rows=50, sort='metadata_created desc')
    edition, coming = in_force([p['name'] for p in res['results']] + ([linked] if linked else []), today)
    if coming: man['coming'] = coming[5:]
    if linked and linked != edition: log(f'NOTE: alberta.ca links to {linked}; in force on {today}: {edition}'); man.pop('albertaCaLabel', None)
    pkg = ckan('package_show', id=edition)
    man['somb'] = {'dataset': edition, 'datasetUrl': f'https://open.alberta.ca/publications/{edition}',
                   'title': pkg['title'], 'effective': edition[5:], 'resources': []}
    want = {'explanatory': 'Explanatory code', 'modifiers': 'Fee modifier', 'price': 'Medical price list',
            'procedure': 'Medical procedure list', 'rules': 'Medical governing rules'}
    for key, prefix in want.items():
        r = next((r for r in pkg['resources'] if r['name'].startswith(prefix)), None)
        if not r: raise LookupError(f'{edition} on open.alberta.ca has no "{prefix}" list')
        man['somb']['resources'].append({'key': key, 'name': r['name'], 'url': r['url'],
                                         'lastModified': r.get('last_modified') or r.get('created'),
                                         'file': r['url'].split('/')[-1]})
    man['somb']['resources'] += alberta_anaesthetic.resources(pkg['resources'])
    icd = ckan('package_show', id='alberta-health-diagnostic-codes')
    cur = [r for r in icd['resources'] if 'SUPERSEDED' not in r['name'].upper()]
    cur.sort(key=lambda r: r.get('created', ''), reverse=True)
    r = cur[0]
    man['icd9'] = {'dataset': 'https://open.alberta.ca/publications/alberta-health-diagnostic-codes',
                   'name': r['name'], 'url': r['url'], 'file': 'diagnostic-code-icd-9.pdf'}
    b = ckan('package_show', id='bulletin-alberta-health-care-insurance-plan-medical-services')
    man['bulletins'] = {'dataset': 'https://open.alberta.ca/publications/bulletin-alberta-health-care-insurance-plan-medical-services',
                        'items': []}
    for r in b['resources']:
        m = re.match(r'\s*(\[SUPERSEDED\]\s*-?\s*)?MED\s*(\d+)\s*-\s*(.*)', r['name'], re.I)
        if not m or not r['url'].lower().endswith('.pdf'):
            continue
        man['bulletins']['items'].append({'num': int(m.group(2)), 'title': m.group(3).strip(),
            'supersededLabel': bool(m.group(1)), 'url': r['url'], 'file': r['url'].split('/')[-1],
            'created': (r.get('created') or '')[:10]})
    return man

def fetch_all(man, pauses=RETRY_PAUSES):
    """Download every file of the manifest, also the ones that are here already: Alberta corrects a list or a bulletin at the same address.
    Returns the files that could not be read today."""
    os.makedirs(os.path.join(RAW, 'bulletins'), exist_ok=True)
    wanted = [(r['url'], r['file']) for r in man['somb']['resources']] + [(man['icd9']['url'], man['icd9']['file'])]
    wanted += [(b['url'], 'bulletins/' + b['file']) for b in man['bulletins']['items']]
    for pause in (0,) + tuple(pauses):
        if pause:
            log(f'{len(wanted)} file(s) not downloaded yet: trying them again in {pause}s'); time.sleep(pause)
        wanted = [(url, f) for url, f in wanted if not download(url, os.path.join(RAW, f))]
        if not wanted: break
    return [f for _, f in wanted]

# ---------------------------------------------------------------- helpers
CODE_RE = r'\d{2}\.\d{1,2}(?: ?[A-Z]{1,3})?'
# Laboratory and pathology (E, F), diagnostic radiology (X) and therapeutic radiology (Y): "E  1", "E 29", "X  6A", "X301", "E551M".
# Until 25 Dec 2026 only the numbered codes were read, and these ~600 codes were missing from the app.
LETTER_RE = r'[EFXY](?: {1,2}\d{1,2}|\d{3})[A-Z]{0,2}'
ANY_CODE_RE = CODE_RE + '|' + LETTER_RE
def norm(code): return code.replace(' ', '').upper()
def code_key(code): return (code[0].isalpha(), [(0, int(t), '') if t.isdigit() else (1, 0, t) for t in re.findall(r'\d+|[A-Z]+', code)])  # numbered codes first
def money(s): return float(s.replace(',', ''))

def pages_of(text):
    """yield (physical_page_number, printed_label, page_text)"""
    for i, p in enumerate(text.split('\f')):
        m = re.search(r'Page\s+([0-9ivxlIVXL-]+)\s*$', p[:1200], re.M) or re.search(r'Page\s+([0-9A-Za-z.-]+)', p[:1200])
        yield i + 1, (m.group(1) if m else ''), p

# ---------------------------------------------------------------- price list
CATSET = {'V', 'M', 'M+', 'T', 'C', 'R', '1', '3', '4', '6', '14', '15', '7', '8', '13', 'G'}   # the last four: only in the schedules of anaesthetic rates

def parse_price(text):
    codes = {}
    cur = None; lastmod = None
    # the codes stand at column 10, headings at 4 and 17. April 2026 printed some codes, with all their lines, one space further to the right than others on the same page
    head = re.compile(r'^ {8,12}(' + ANY_CODE_RE + r')\s+(?:([\d,]+\.\d{2})|\(cont\'d\))\s*(.*)$')
    for phys, label, page in pages_of(text):
        cur = lastmod = None   # a code that goes on over the page is printed again, with "(cont'd)"
        for line in page.split('\n'):
            m = head.match(line)
            if m:
                c = norm(m.group(1)); rest = m.group(3).strip(); cat = ''
                if m.group(2):
                    toks = rest.split()
                    if toks and toks[-1] in CATSET and re.search(r'\s{2,}' + re.escape(toks[-1]) + r'$', rest) or rest in CATSET:
                        cat = toks[-1]; rest = rest[:len(rest) - len(cat)].rstrip()
                    cur = codes.setdefault(c, {'code': c, 'display': m.group(1), 'base': money(m.group(2)),
                                               'cat': cat, 'mods': [], 'pricePage': phys, 'pricePageLabel': label})
                else:
                    cur = codes.get(c)
                lastmod = None
                if cur is not None and rest:
                    lastmod = add_mod(cur, rest)
                continue
            if cur is None: continue
            st = line.strip()
            if st.startswith('-----'):
                cur = None; continue
            if not st: continue
            indent = len(line) - len(line.lstrip())
            if lastmod is not None and indent >= 33 and re.match(r'\d|MAX\s', st):   # "MAX 1729.80": the most that all these calls pay together
                mm = re.match(r'^(\S+)\s+(.*?)\s{2,}(\S+)\s*$', st)
                if mm:
                    lastmod.setdefault('calls', []).append({'range': mm.group(1), 'action': mm.group(2).strip(),
                                                            'amount': mm.group(3)})
            elif 26 <= indent <= 32 and re.match(r'[A-Z0-9]', st):
                lastmod = add_mod(cur, st)
    return codes

def add_mod(cur, txt):
    toks = txt.split()
    if not toks: return None
    if re.fullmatch(r'[IVX]+\.?', toks[0]): return None
    dm = re.fullmatch(r'([A-Z0-9]{2,4})\1', toks[0])
    if dm: toks = [dm.group(1), dm.group(1)] + toks[1:]
    mtype = toks[0]; mcode = toks[1] if len(toks) > 1 else ''
    k = 2; explicit = False
    if mcode == 'E/M' and len(toks) > 2 and toks[2] in ('H1', 'H2'): mcode += ' ' + toks[2]; k = 3  # printed with a space, see parse_modifiers
    if len(toks) > k and toks[k] == 'Y': explicit = True; k += 1
    restt = toks[k:]
    amount = ''
    if restt and re.fullmatch(r'[\d.,]+%?', restt[-1]): amount = restt.pop()
    mod = {'type': mtype, 'code': mcode, 'explicit': explicit, 'action': ' '.join(restt), 'amount': amount}
    cur['mods'].append(mod)
    return mod

# ---------------------------------------------------------------- procedure list
ROMAN = re.compile(r'^\s+((?:X{0,3})(?:IX|IV|V?I{0,3}))\.?\s{1,8}([A-Z][A-Z ,/&()\'-]{6,}?)\s*(?:\(cont\'d\))?\s*$')
FEE_TAIL = re.compile(r'(?:\.\s?){2,}\s*([\d,]+\.\d{2}|BY ASSESS)(\s+V)?(?:\s+([\d,]+\.\d{2}))?\s*$|\s{3,}([\d,]+\.\d{2}|BY ASSESS)(\s+V)?(?:\s+([\d,]+\.\d{2}))?\s*$')
HEADER_LINE = re.compile(r'^(\s*Classification: Public|\s*RG1\d\d\b|\s+Schedule of Medical Benefits\s*$|Generated \d{4}/|\s+ALBERTA HEALTH CARE INSURANCE PLAN)')

def started_pre(phys, line):
    return phys > 5

BASE_ANE = re.compile(r'^\s+BASE\s+ANE\s*$')
LETTER_LINE = re.compile(r'^ {6,10}(' + LETTER_RE + r')\s+(\S.*)$')
LETTER_SECTION = re.compile(r'^\s{30,}(LABORATORY AND PATHOLOGY|DIAGNOSTIC RADIOLOGY|THERAPEUTIC RADIOLOGY)\s*$')
# a line under a heading that is a remark, not a heading: "NOTE: ...", "DEFINITION: ...", "Refer to GRs 11.2.1 ...", "No additional benefits for ..."
REMARK = re.compile(r'(?:NOTE|DEFINITION)\b|.*\b(?:[Rr]efer to|[Pp]lease [Ss]ee|claim a visit|No additional|second$)')
MINOR = {'and', 'or', 'of', 'the', 'with', 'without', 'in', 'to', 'by', 'for', 'from', 'on', 'a', 'an', 'except', 'other'}

# Small headings without a number, and the codes whose wording says nothing without them ("With removal of tumor" stands under "Thoracic
# or lumbar laminectomy" and under "Cervical laminectomy"). The list doesn't print where such a heading ends, so the codes are named here.
HEADED = {
    'Thoracic or lumbar laminectomy': '16.3A 16.3B',
    'Cervical laminectomy': '16.3C 16.3D',
    'Exploration of peripheral nerve (post traumatic neuropraxia)': '17.05A 17.05B',
    'Microsurgical anastomosis of intracranial portion of cranial nerve': '17.2C 17.4A',
    'Peripheral nerve reconstruction utilizing microsurgical technique': '17.4B 17.4C',
    'Allergy testing': '24.89A',
    'Parotidectomy': '38.22A 38.22B 38.22C 38.23A 38.23B',
    'Osseointegrated cranio-facial reconstruction': '88.99A 88.99B 88.99C 88.99D 88.99E 88.99F',
    'Allograft harvesting from cadaver for bone bank': '89.6A',
    'Injection for': '92.70 92.71 92.72 92.74 92.75 92.76',
    'Warts or Keratoses': '98.12J 98.12K',
    'Condylomata acuminata': '98.12S',
    'Excision of contracted and/or unstable scar and application of skin graft': '98.13C 98.13D 98.13E',
    'Primary reconstruction of cleft lip and palate': '98.6H 98.6J',
    'Secondary reconstruction of cleft lip and palate': '98.6L 98.6M 98.6N 98.6P 98.6R',
    'Transplantation of autogenous tissues other than skin': '98.79A 98.79B',
    'Tangential excision of skin cancer, microscopically controlled': '98.99B 98.99C',
    "Moh's microscopically controlled excision": '98.99D 98.99E 98.99F',
    'Pre-breast biopsy needle localization under mammographic control': 'X27A X27B',
    'Skyline or tunnel view of knee': 'X43A X43B',
    'Stress views of a limb. Additional benefit': 'X54A X54B',
    'Flexion and extension or lateral bending views of the spine. Additional benefit': 'X58A X58B X58D'}
# The other small headings of the list of November 2026: the codes below them say enough by themselves.
ENOUGH = {'Home Visits', 'Emergency Services', 'craniotomy/craniectomy with', 'Electrophysiology Studies', 'Multiple dysplastic or localized carcinomatous lesions of the skin',
          'Non-functional areas split thickness skin grafts', 'Functional area split thickness skin grafts', 'Mucosal Grafts', 'Allograft/ Prosthetic', 'Automated stereotactic-guided large core biopsy (LNCB)'}

def headings_to_read(procs, known):
    """What only a person can decide: whether the codes below a small heading need it in their wording. Asked for a heading that is in neither
    list above, with all its codes, and for a code that the app did not have before (known: the codes it had)."""
    below = {}
    for c, p in procs.items():
        h = p['under']
        if h and c not in HEADED.get(h, '').split() and (c not in known or h not in HEADED and h not in ENOUGH): below.setdefault(h, []).append(c)
    return [f"procedure list, page {procs[l[0]]['pageLabel']}, small heading \u201c{h}\u201d above {', '.join(l)}: a code that says too little without it goes into HEADED (scripts/update-data.py), a heading that no code needs into ENOUGH" for h, l in below.items()]

def wording(code, p):
    """The printed wording with the official heading it depends on. A small heading is read first, as printed ("Parotidectomy \u2014 Subtotal
    with preservation of facial nerve"); a lettered code is followed by its place ("Elbow \u2014 Diagnostic Radiology - Upper extremity")."""
    text = p.get('desc', '')
    if not text: return ''
    if p.get('small'):
        head = p['small']
        if head.endswith(' for'): head = p['sub'].split(' ', 1)[1] + ', ' + head[0].lower() + head[1:]   # "Contrast arthrogram", "Injection for"
        return head + ' \u2014 ' + re.sub(r'^-\s*', '', text)
    if code[0].isdigit(): return text
    has = lambda name: re.sub(r'(ic|y|s)?$', '', name.lower()) in text.lower()
    sub = re.sub(r'\s*\([^)]*\)', '', p['sub']); chapter = p['chapter']
    if code[0] in 'EF':   # laboratory: "Acetone \u2014 Chemistry - Routine blood"
        where = [sub if sub and not sub.startswith('Miscellaneous') else p['section']]
    elif chapter == 'Nuclear Medicine': where = [chapter]   # its headings repeat the wording: "Thyroid scan" under "Thyroid studies"
    elif chapter == 'Diagnostic Ultrasound': where = [] if has('ultrasound') else [chapter]
    elif code[0] == 'Y': where = [sub]
    elif chapter and has(chapter): where = []
    else: where = [chapter or p['section'], '' if sub == 'Special techniques' else sub]
    where = [w for w in where if w and not has(w)]
    return re.sub(r'(?<!etc)\.$', '', text) + ' \u2014 ' + ' - '.join(where) if where else text

def procedure_lines(text):
    """The procedure list without page furniture: (page, label, line) from the first section on. Every page prints, between its
    header and the "BASE ANE" line, the headings that are still open: they end with "(cont'd)", and only what comes after the last
    of them is new. An empty line is kept (it stands above a heading, never above a note)."""
    out = []; started = False
    for phys, label, page in pages_of(text):
        if phys <= 5: continue
        lines = [l for l in page.split('\n') if not HEADER_LINE.match(l) and not re.match(r'^\s+Page \d+\s*$', l)]
        k = next((i for i, l in enumerate(lines) if BASE_ANE.match(l)), None)
        top, body = ([], lines) if k is None else (lines[:k], lines[k + 1:])
        cont = [i for i, l in enumerate(top) if l.rstrip().endswith("(cont'd)")]
        if cont: top = top[cont[-1] + 1:]
        for l in top + body:
            if not started and not re.match(r'^\s+I\.\s+CERTAIN', l): continue
            started = True
            out.append((phys, label, l))
    return out

def parse_procedures(text, price_codes):
    """Codes with their wording, fees, notes and headings. levels: the open headings, outermost first, each [name, remarks]."""
    procs = {}; L = procedure_lines(text); n = len(L)
    names = ('section', 'chapter', 'sub', 'group', 'small')
    levels = {k: None for k in names}; last = [None]; cur = None; lettered = False
    def head(level, name):
        nonlocal cur
        if lettered and levels[level] and levels[level][0] == name and level in ('section', 'chapter', 'sub'): cur = None; return   # printed again on the next page
        for k in names[names.index(level):]: levels[k] = None
        levels[level] = [name, []]; last[0] = level; cur = None
    def new_code(tok, c, desc, fm, phys, label):
        g = fm.groups(); base = g[0] or g[3]; v = g[1] or g[4]; ane = g[2] or g[5]
        d = FEE_TAIL.sub('', functools.reduce(on, desc)).strip()
        d = re.sub(r'\s{2,}', ' ', re.sub(r'(\s?\.){2,}\s*$|\s\.\s*$', '', d).strip())
        if d.endswith(' etc'): d += '.'   # its period went with the dots
        p = procs.get(c)
        if p is None:
            p = procs[c] = {'code': c, 'display': tok, 'desc': d, 'base': None if base == 'BY ASSESS' else money(base), 'byAssess': base == 'BY ASSESS',
                            'visit': bool(v), 'ane': money(ane) if ane else None, 'notes': [], 'page': phys, 'pageLabel': label}
            for k in names[:4]: p[k] = levels[k][0] if levels[k] else ''
            p['above'] = [levels[k] for k in names[:4] if levels[k]]; p['smallHeading'] = levels['small']   # their remarks may still grow: read at the end
        return p
    i = 0
    while i < n:
        phys, label, line = L[i]; s = line.strip(); indent = len(line) - len(line.lstrip())
        if not s: i += 1; continue
        rm = ROMAN.match(line)
        if rm and rm.group(1) and indent > 15:
            head('section', rm.group(1) + '. ' + rm.group(2).strip().title()); i += 1; continue
        m = LETTER_SECTION.match(line)
        if m:
            lettered = True; head('section', m.group(1).title()); i += 1; continue
        if lettered:
            m = LETTER_LINE.match(line)
            chapter = not m and indent == 0 and s == s.upper()
        else:
            m = re.match(r'^(\s*)(' + CODE_RE + r'|\d{2})\s+(\S.*)$', line)
            chapter = bool(m and re.fullmatch(r'\d{2}', m.group(2)) and indent <= 2 and re.match(r'[A-Z]{3}', m.group(3)))
            if m and not chapter and (re.fullmatch(r'\d{2}', m.group(2)) or indent > 14): m = None
        if chapter:
            head('chapter', s.title() if lettered else m.group(2) + ' ' + m.group(3).strip().title()); i += 1; continue
        if m:
            tok, rest = m.group(m.lastindex - 1), m.group(m.lastindex); c = norm(tok)
            # gather description lines until a fee appears
            desc = [rest]; j = i; fm = FEE_TAIL.search(rest); nonblank = 0
            while not fm and j + 1 < n and j - i < 80 and nonblank < 12:
                nxt = L[j + 1][2]
                if not nxt.strip(): j += 1; continue
                nonblank += 1
                if (LETTER_LINE.match(nxt) if lettered else re.match(r'^\s*(' + CODE_RE + r')\s+[A-Z(]', nxt) and len(nxt) - len(nxt.lstrip()) <= 14) \
                        or 'NOTE' in nxt or HEADER_LINE.match(nxt): break
                j += 1; desc.append(nxt.strip()); fm = FEE_TAIL.search(nxt)
            if fm and (lettered or (c in price_codes or FEE_TAIL.search(rest)) and re.match(r'[A-Z(0-9"]', rest)):
                cur = new_code(c if lettered else tok, c, desc, fm, phys, label); i = j + 1; continue
            hdr = tok + ' ' + re.sub(r'(\s?\.){2,}.*$', '', rest).strip()
            again = levels['sub'] and levels['sub'][0].split()[0] == c and indent > 3   # "61.4 Division of anal sphincter", then "61.4 Sphincterotomy" one step in
            head('sub' if re.fullmatch(r'\d{2}\.\d', c) and not again else 'group', hdr); i += 1; continue
        gap = i > 0 and not L[i - 1][2].strip()   # an empty line above
        nxt = next((x[2] for x in L[i + 1:i + 3] if x[2].strip()), '')
        followed = bool(LETTER_LINE.match(nxt) if lettered else re.match(r'^ {4,14}(' + CODE_RE + r')\s+\S', nxt))
        if cur is not None and indent >= 16 and not (gap and followed and not REMARK.match(s)):
            cur['notes'].append(s); i += 1; continue
        # from here on the line belongs to a heading: its second line, a remark under it, or a heading of its own
        at = levels[last[0]] if last[0] else None
        if at is None: i += 1; continue
        if REMARK.match(s):
            cur = None; note = [s]; j = i + 1
            while j < n:   # the remark goes on while the lines stand further to the right
                t = L[j][2]; ti = len(t) - len(t.lstrip())
                if not t.strip(): j += 1; continue
                if ti < indent or ti == indent and not re.match(r'[a-z(]', t.strip()) or LETTER_LINE.match(t) or re.match(r'^ {2,14}' + CODE_RE + r'\s', t): break
                note.append(t.strip()); j += 1
            at[1].append(' '.join(note)); i = j; continue
        if cur is None and not at[1] and last[0] in ('chapter', 'sub', 'group') and not lettered and not s.endswith(':') \
                and (re.match(r'[a-z(]', s) or at[0].split()[-1].lower() in MINOR):
            at[0] += ' ' + (s.title() if last[0] == 'chapter' else s); i += 1; continue   # a heading printed on two lines
        if lettered and indent <= 3: head('sub', s); i += 1; continue
        if cur is None and last[0] == 'small' and not at[1]:   # "Stress views of a limb" + "Additional benefit"
            at[0] = at[0].rstrip('.') + '. ' + s; i += 1; continue
        cur = None; levels['small'] = [s.rstrip(':').strip(), []]; last[0] = 'small'; i += 1
    smalls = []; begun = []
    for c, p in procs.items():
        p['notes'] = tidy_notes(p['notes'])
        if c[0].isdigit():   # some codes are printed after the last heading that carries their number: 17.33 under 17.32, 65.7A under 64
            if p['chapter'][:2] != c[:2]: p['chapter'] = ''
            for k in ('sub', 'group'):
                if p[k] and not c.startswith(p[k].split()[0]): p[k] = ''
        elif p['chapter'] == p['section']: p['chapter'] = ''
        p['above'] = [h for h in p['above'] if h[1] and h[0] in (p['section'], p['chapter'], p['sub'], p['group'])]
        s = p.pop('smallHeading')
        if s and s[1] and not any(s is x for x in smalls): smalls.append(s)
        p['under'] = s[0] if s else ''; p['small'] = p['under'] if c in HEADED.get(p['under'], '').split() else ''
        if s and not p['small'] and not any(s is x for x in begun): p['group'] = ' \u203a '.join(x for x in (p['group'], s[0]) if x)   # it surely counts for the first code below it
        if s: begun.append(s)
    for s in smalls:   # a remark under a small heading: for the codes of that heading and for those it names ("98.49A to 98.49G")
        named = set(); txt = ' '.join(s[1])
        for a, z in re.findall(r'(' + ANY_CODE_RE + r')(?: (?:to|through) (' + ANY_CODE_RE + r'))?', txt):
            a, z = norm(a), norm(z or a); named |= {c for c in procs if c[0].isdigit() == a[0].isdigit() and code_key(a) <= code_key(c) <= code_key(z)}
        for c in sorted(named | set(HEADED.get(s[0], '').split()), key=code_key):
            if c in procs: procs[c]['above'].append(s)
    for p in procs.values(): p['above'] = [[name, tidy_notes(remarks)] for name, remarks in p['above']]
    return procs

def tidy_notes(lines):
    txt = functools.reduce(on, lines, '')
    txt = re.sub(r'\s{2,}', ' ', txt).strip()
    return txt

# ---------------------------------------------------------------- governing rules
def parse_rules(text):
    rules = []; cur = None
    for phys, label, page in pages_of(text):
        for line in page.split('\n'):
            if HEADER_LINE.match(line) or re.match(r'^\s+Part A - General Rules', line) or re.match(r'^\s+Page \d+\s*$', line) \
                    or re.match(r'^\s+Generated', line):
                continue
            m = re.match(r'^ {4,10}(\d{1,2}(?:\.\d{1,2}){0,3})\s+(\S.*)$', line)
            if m and (cur is None or plausible_next(cur['id'], m.group(1))):
                cur = {'id': m.group(1), 'text': m.group(2).strip(), 'page': phys}
                rules.append(cur); continue
            if cur and line.strip():
                cur['text'] += '\n' + line.strip()
    # titles for headings (all caps first line)
    for r in rules:
        first = r['text'].split('\n')[0]
        r['title'] = first if first.upper() == first and len(first) < 90 else ''
    return rules

def plausible_next(prev, new):
    a = [int(x) for x in prev.split('.')]; b = [int(x) for x in new.split('.')]
    if b[0] == a[0]: return b > a
    return b[0] in (a[0] + 1, a[0] + 2) and len(b) <= 2

# ---------------------------------------------------------------- fee modifiers
def parse_modifiers(text):
    types = []; cur = None; sub = None
    for phys, label, page in pages_of(text):
        for line in page.split('\n'):
            if HEADER_LINE.match(line) or 'MODIFIER DEFINITIONS' in re.sub(r'\s+', ' ', line) or re.match(r'^\s+RG122', line): continue
            m = re.match(r'^ {17}([A-Z0-9/+]{2,6})\s+(\S.*)$', line)
            if m and not line.startswith(' ' * 18):
                cur = {'type': m.group(1), 'text': m.group(2).strip(), 'codes': [], 'page': phys}
                types.append(cur); sub = None; continue
            # "E/M H1" and "E/M H2" are the only codes printed with a space (skill E/M + hospital-day level), so the code column is allowed
            # that one second word; without it their two entries were lost and their text ran on into the code above (DERMH2).
            m = re.match(r'^ {25}([A-Z0-9/+.]{2,8}(?: +H[12](?= ))?)\s+(\S.*)$', line)
            if m and cur is not None and not line.startswith(' ' * 26) and m.start(2) >= 35 \
                    and not m.group(1).endswith('.') and not m.group(1).isdigit() \
                    and m.group(1).rstrip('.') not in ('MINUTE', 'MINUTES', 'UNIT', 'UNITS'):  # description in its own column; wrapped text is not a code
                sub = {'code': re.sub(r' +', ' ', m.group(1)), 'text': m.group(2).strip()}
                if phys != cur['page']: sub['page'] = phys  # a type that runs over the page: the code is on this later page
                cur['codes'].append(sub); continue
            if line.strip() and cur is not None:
                if sub is not None: sub['text'] += ' ' + line.strip()
                else: cur['text'] += ' ' + line.strip()
    for t in types:
        t['text'] = re.sub(r'\s{2,}', ' ', t['text'])
        for c in t['codes']: c['text'] = re.sub(r'\s{2,}', ' ', c['text'])
    return types

# ---------------------------------------------------------------- explanatory codes
def parse_explanatory(text):
    out = []; cur = None; heading = ''
    for phys, label, page in pages_of(text):
        if phys < 3: continue
        for line in page.split('\n'):
            if HEADER_LINE.match(line) or 'EXPLANATORY CODES' in line or re.match(r"^\s+[A-Z][A-Z0-9 .,/&()'’-]*\(cont['’]d\)\s*$", line): continue   # the group's name, repeated on the next page
            m = re.match(r'^ {25}([0-9]{2}[A-Z0-9]{0,3})\s{2,}(\S.*)$|^ {25}([A-Z]{4,5}) {1,3}([A-Z]{3}.*)$', line)   # or a word: "RVRSL REVERSAL"
            if m:
                cur = {'code': m.group(1) or m.group(3), 'title': (m.group(2) or m.group(4)).strip(), 'text': '', 'group': heading, 'page': phys}
                out.append(cur); continue
            h = re.match(r'^ {30,75}([A-Z][A-Z0-9 .,/&()\'-]{4,})\s*$', line)   # centred; the wording of a code starts at column 32
            if h and not cur or (h and line.strip().isupper() and len(line) - len(line.lstrip()) >= 36):
                heading = re.sub(r'\bGr\b|\(\w+\)', lambda x: x.group(0).upper(), h.group(1).strip().title()); cur = None; continue
            if re.match(r'^ {8,22}\S', line): cur = None; continue   # a sub-heading ("Base Claim Segment"), left of the codes
            if cur and line.strip():
                cur['text'] = on(cur['text'], line.strip())
    for e in out: e['text'] = re.sub(r'\s{2,}', ' ', e['text'])
    return out

# ---------------------------------------------------------------- ICD-9
def icd_chapter(code):
    if code.startswith('V'): return 'V'
    n = int(code[:3])
    for lo, hi, ch in [(1,139,'1'),(140,239,'2'),(240,279,'3'),(280,289,'4'),(290,319,'5'),(320,389,'6'),
                       (390,459,'7'),(460,519,'8'),(520,579,'9'),(580,629,'10'),(630,679,'11'),(680,709,'12'),
                       (710,739,'13'),(740,759,'14'),(760,779,'15'),(780,799,'16'),(800,999,'17')]:
        if lo <= n <= hi: return ch
    return '?'

ICD_SPAN = re.compile(r'\(\s*(V?)(\d{2,3})\s*(?:-\s*V?(\d{2,3})\s*)?\)$')   # the codes under a heading: (V01-V07), (V10-19), (910 -919), (327)

def parse_icd9(text):
    """Alberta's diagnosis codes, each with its heading. Headings are printed in capitals, some over two lines, the codes they cover last. 280-289, 555-558 and
    740-779 have no heading of their own and get the title of their chapter. Two codes are printed without a name, V01 and 302.3: they are kept without one."""
    codes = []; cur = None; started = False; chapter = group = ''; span = None; words = []; titling = False
    def goes_on(a, b): return a[:-1] + b if re.search(r'[a-z]-$', a) and re.match(r'(?!(?:and|or|to)\b)[a-z]', b) else on(a, b)   # this list cuts words between two syllables: "adoles-" and "cence"
    for phys, label, page in pages_of(text):
        if not started:
            if re.search(r'SUPPLEMENTARY CODES INFLUENCING HEALTH STATUS|INFECTIOUS AND PARASITIC DISEASES \(001', page) and 'TABLE OF CONTENTS' not in page and 'INDEX' not in page[:1500]:
                started = True
            else:
                continue
        for line in page.split('\n'):
            st = re.sub(r'^_{3,}\s*', '', line.strip()); indent = len(line) - len(line.lstrip())      # a line of underscores is a rule, or a blank in a note
            if not st: continue
            if re.match(r'© Government of Alberta|ALBERTA HEALTH|CLAIMS ASSESSMENT|Alberta Health Diagnostic Codes|Total Alberta Health Diagnostic Codes|As of:', st):
                if st.startswith(('As of', 'Total')): cur = None
                continue
            caps = st.replace("(cont'd)", '').strip()
            if not re.search('[a-z]', caps) and (re.search('[A-Z]{4}', caps) or words and ICD_SPAN.match(caps)):
                title = re.match(r'(?:[IVX]+\.\s+)(\S.*)$|(SUPPLEMENTARY CODES .*)$', caps)
                if title: chapter = title.group(1) or title.group(2); titling = True; words = []; cur = None; continue
                if titling and indent > 20: chapter += ' ' + caps; continue
                if 10 <= indent <= 20:
                    words.append(caps); full = re.sub(r'\(\s*(V?\d+)\s*-\s*(V?\d+)\s*\)$', r'(\1-\2)', ' '.join(words)); m = ICD_SPAN.search(full)
                    if m: group, span, words = full, (m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))), []
                    titling = False; cur = None; continue
            titling = False; words = []
            m = re.match(r'^ {8,12}(V\d{2}(?:\.\d{1,2})?|\d{3}(?:\.\d{1,2})?)(?:\s+(\S.*))?$', line)
            if m:
                code = m.group(1); n = int(code.lstrip('V').split('.')[0]); under = span and span[0] == ('V' if code[0] == 'V' else '') and span[1] <= n <= span[2]
                cur = {'code': code, 'desc': (m.group(2) or '').strip(), 'ch': icd_chapter(code), 'block': (group if under else chapter).title().replace('(Hiv)', '(HIV)'),
                       'page': phys, 'excl': ''}
                codes.append(cur); continue
            if cur:
                if st.startswith(('Excludes', 'Includes')) or cur.get('_inx'):
                    cur['_inx'] = True
                    cur['excl'] = goes_on(cur['excl'], st)
                elif indent >= 15:
                    cur['desc'] = goes_on(cur['desc'], st)
    seen = {}
    for c in codes:
        c.pop('_inx', None)
        c['desc'] = re.sub(r'\s{2,}', ' ', c['desc'])
        c['excl'] = re.sub(r'\s{2,}', ' ', c['excl'])
        seen.setdefault(c['code'], c)
    return list(seen.values())

# ---------------------------------------------------------------- bulletins
def bulletins_in_app():
    """What the app already has on each bulletin, with the page on which each code is named: {url: entry}."""
    try:
        with open(os.path.join(OUT, 'bulletins.json')) as f: have = {b['num']: {**b, 'codePages': {}} for b in json.load(f) if b.get('downloaded')}
        with open(os.path.join(OUT, 'codes.json')) as f: named = [(c['code'], x) for c in json.load(f) for x in c.get('bulletins', [])]
    except (OSError, ValueError): return {}
    for code, x in named:
        if x['num'] in have: have[x['num']]['codePages'][code] = x['page']
    return {b['url']: b for b in have.values()}

NAMED = re.compile(r'(?<![\d$.])(' + CODE_RE + r')(?![\dA-Za-z]|\.\d)((?:(?:,\s*(?:and\s+|or\s+)?|\s+and\s+|\s+or\s+|/)[A-Z]{1,2}(?![\dA-Za-z]|\.\d))*)|(?<![\w.])([EFXY] ?\d{1,3}[A-Z]{0,2})(?!\w)')
def codes_named(page, all_codes):
    """The fee codes that a page of a bulletin names: also the last word of a sentence ("HSC 81.99AA."), never cut short ("08.44DV." is not
    08.44D, "08.38 PSYC" is 08.38), and every letter of a list ("99.09A, B, C")."""
    for m in NAMED.finditer(page):
        first = norm(m.group(1) or m.group(3)); stem = re.sub(r'[A-Z]+$', '', first)
        for c in [first] + ([stem + x for x in re.findall(r'\b[A-Z]{1,2}\b', m.group(2))] if m.group(2) and stem != first else []):
            if c in all_codes: yield c

def rule_numbers(text):
    """The governing rules that a bulletin names ("General Rule 19.1", "GRs 13.1 and 15.3"): these numbers are no fee codes there."""
    lists = re.findall(r'\b(?:GRs?|[Rr]ules?)((?:(?:,| and| or| to)? ?\d+(?:\.\d+)*(?!\w))+)', re.sub(r'\s+', ' ', text))
    return {n for one in lists for n in re.findall(r'\d+(?:\.\d+)*', one)}

def parse_bulletins(man, all_codes):
    items = []
    bdir = os.path.join(RAW, 'bulletins')
    superseded_by = {}; have = bulletins_in_app()
    for b in sorted(man['bulletins']['items'], key=lambda x: -x['num']):
        pdf = os.path.join(bdir, b['file'])
        if not is_pdf(pdf) or 'bulletins/' + b['file'] in man.get('missing', []):   # not opened today: what the app already has on it stays
            log('  bulletin not opened today', b['file']); old = have.get(b['url'])
            if old: pages = {c: p for c, p in old['codePages'].items() if c in all_codes}; items.append({**old, **b, 'codePages': pages, 'codes': sorted(pages)})
            else: items.append(dict(b, codes=[], downloaded=False))
            for n in (old or {}).get('supersedes', []): superseded_by.setdefault(n, b['num'])
            continue
        text = pdftext(pdf)
        dm = re.search(r'Date:\s*([A-Z][a-z]+\.? \d{1,2},? \d{4})', text)
        hits = {}
        for phys, label, page in pages_of(text):
            for c in codes_named(page, all_codes - rule_numbers(text)): hits.setdefault(c, phys)
        sup = []
        for m in re.finditer(r'supersedes?\s+MED\s*([\d ,and]+)', re.sub(r'\s+', ' ', text), re.I):
            sup += [int(x) for x in re.findall(r'\d+', m.group(1))]
        for s in sup: superseded_by.setdefault(s, b['num'])
        items.append(dict(b, date=dm.group(1) if dm else b['created'], codes=sorted(hits),
                          codePages=hits, supersedes=sup, downloaded=True,
                          summary=re.sub(r'\s+', ' ', text).replace('\uf0b7', '•')[:600]))
    for it in items:
        it['supersededBy'] = superseded_by.get(it['num'])
        it['superseded'] = bool(it['supersededBy'] or it['supersededLabel'])
    return items

def flag(codes, bulls):
    """Write on every code the bulletins that name it, newest first."""
    bymap = {}
    for b in bulls:
        for c in b.get('codes', []):
            bymap.setdefault(c, []).append({'num': b['num'], 'page': b['codePages'][c], 'superseded': b['superseded']})
    for c in codes:
        c['bulletins'] = sorted(bymap.get(c['code'], []), key=lambda x: -x['num'])

def dump(name, obj):
    with open(os.path.join(OUT, name), 'w') as f: json.dump(obj, f, separators=(',', ':'), ensure_ascii=False)

def dump_bulletins(bulls): dump('bulletins.json', [{k: v for k, v in b.items() if k not in ('codePages',)} for b in bulls])

def bulletins_only(man):
    """New bulletins with the fee lists as they are: for a day on which a new fee list is held back, because its check found something."""
    with open(os.path.join(OUT, 'codes.json')) as f: codes = json.load(f)
    with open(os.path.join(OUT, 'meta.json')) as f: meta = json.load(f)
    bulls = parse_bulletins(man, {c['code'] for c in codes}); flag(codes, bulls)
    for c in codes:
        if not c['bulletins']: del c['bulletins']
    meta['counts'].update(bulletins=len(bulls), codesFlaggedByBulletin=sum(1 for c in codes if c.get('bulletins')))
    dump('meta.json', meta); dump('codes.json', codes); dump_bulletins(bulls); print('bulletins', len(bulls))

# ---------------------------------------------------------------- main
def main():
    os.makedirs(RAW, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    manpath = os.path.join(RAW, 'manifest.json')
    if OFFLINE and os.path.exists(manpath):
        man = json.load(open(manpath))
    else:
        man = discover(TODAY); man['missing'] = fetch_all(man)
        man['downloadedAt'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
        json.dump(man, open(manpath, 'w'), indent=1)
    if '--download-only' in sys.argv:  # data-pipeline.py: fetch the sources and write raw/manifest.json, parse nothing
        log('download-only: sources in raw/, manifest written'); return
    if '--bulletins-only' in sys.argv: return bulletins_only(man)
    res = {r['key']: r for r in man['somb']['resources']}
    T = {k: pdftext(os.path.join(RAW, r['file']), k) for k, r in res.items()}
    price = parse_price(T['price'])
    procs = parse_procedures(T['procedure'], price)
    log('price codes', len(price), 'procedure entries', len(procs))
    with open(os.path.join(OUT, 'codes.json'), encoding='utf-8') as f: known = {c['code'] for c in json.load(f)}
    for q in headings_to_read(procs, known): print('AB:', q)      # scripts/data-pipeline.py puts these lines in the notice
    # merge
    codes = []; heading_notes = {}   # a note printed under a heading counts for every code below it: kept once in meta.json, by the heading's number or name
    def notes_above(pr):
        keys = []
        for name, note in pr.get('above', []):
            key = name.split()[0] if name[0].isdigit() else name
            heading_notes[key] = [name, note]; keys.append(key)
        return keys
    def rules_named(pr): return sorted(set(re.findall(r'\bG\.?R\.?s?\s+(\d{1,2}(?:\.\d{1,2}){0,3})', ' '.join([pr.get('notes', '')] + [n for _, n in pr.get('above', [])]))))
    for c, p in price.items():
        pr = procs.get(c, {})
        skills = {m['code']: m['amount'] for m in p['mods'] if m['type'] == 'SKLL' and m['action'].startswith('Replace')}  # 08.19AA prints PSYC as "Replace", not "Replace Base"
        codes.append({'code': c, 'display': pr.get('display', p['display']), 'desc': wording(c, pr),
            'base': p['base'], 'procBase': pr.get('base'), 'ane': pr.get('ane'), 'visit': pr.get('visit', False),
            'cat': p['cat'], 'section': pr.get('section', ''), 'chapter': pr.get('chapter', ''),
            'sub': pr.get('sub', ''), 'group': pr.get('group', ''), 'notes': pr.get('notes', ''),
            'hn': notes_above(pr), 'gr': rules_named(pr),
            'skill': skills, 'mods': [m for m in p['mods'] if m['type'] != 'SKLL'],
            'plPage': pr.get('page'), 'plLabel': pr.get('pageLabel'), 'byAssess': pr.get('byAssess', False),
            'pricePage': p['pricePage'], 'priceLabel': p['pricePageLabel']})
    for c, pr in procs.items():
        if c in price: continue
        codes.append({'code': c, 'display': pr['display'], 'desc': wording(c, pr), 'base': pr['base'], 'procBase': pr['base'],
            'ane': pr['ane'], 'visit': pr['visit'], 'cat': '', 'section': pr['section'], 'chapter': pr['chapter'],
            'sub': pr['sub'], 'group': pr['group'], 'notes': pr['notes'],
            'hn': notes_above(pr), 'gr': rules_named(pr), 'skill': {}, 'mods': [],
            'plPage': pr['page'], 'plLabel': pr['pageLabel'], 'pricePage': None, 'priceLabel': None,
            'notInPriceList': True, 'byAssess': pr.get('byAssess', False)})
    committed = os.path.join(OUT, 'codes.json')
    more, notes, remarks = alberta_anaesthetic.entries(T, parse_price, pages_of, {c['code'] for c in codes}, json.load(open(committed)) if os.path.exists(committed) else [])
    codes += more; heading_notes.update(notes)
    for r in remarks: print('AB: ' + r)
    codes.sort(key=lambda x: code_key(x['code']))
    rules = parse_rules(T['rules'])
    mods = parse_modifiers(T['modifiers'])
    expl = parse_explanatory(T['explanatory'])
    icd = parse_icd9(pdftext(os.path.join(RAW, man['icd9']['file'])))
    bulls = parse_bulletins(man, {c['code'] for c in codes}); flag(codes, bulls)
    icd_date = re.search(r'As of:\s*(\d{4}/\d{2}/\d{2})', open(os.path.join(RAW, man['icd9']['file'][:-4] + '.txt')).read())
    skills_def = next((t for t in mods if t['type'] == 'SKLL'), {'codes': []})
    meta = {
        'app': 'Medibrisa Fee Desk',
        'sombEffective': man['somb']['effective'],
        'sombDataset': man['somb']['datasetUrl'],
        'albertaCa': man.get('albertaCaPage', FEES_PAGE), 'albertaCaLabel': man.get('albertaCaLabel', ''),
        'sources': man['somb']['resources'],
        'icd9': dict(man['icd9'], asOf=icd_date.group(1) if icd_date else ''),
        'bulletinsDataset': man['bulletins']['dataset'],
        'downloadedAt': man.get('downloadedAt'),
        'builtAt': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'counts': {'codes': len(codes), 'withDescription': sum(1 for c in codes if c['desc']), 'rules': len(rules),
                   'modifierTypes': len(mods), 'modifierCodes': sum(len(t['codes']) for t in mods),
                   'explanatory': len(expl), 'icd9': len(icd), 'bulletins': len(bulls),
                   'codesFlaggedByBulletin': sum(1 for c in codes if c['bulletins'])},
        'headingNotes': heading_notes,
        'skills': [{'code': s['code'], 'name': re.sub(r'\s*-\s*\(Implicit\)\s*', '', s['text']).strip().title()} for s in skills_def['codes']],
    }
    # compact modifier rows -> [type, code, explicit(0/1), action, amount, calls|null]
    for c in codes:
        c['mods'] = [m if isinstance(m, list) else [m['type'], m['code'], 1 if m['explicit'] else 0, m['action'], m['amount'],
                      [[x['range'], x['action'], x['amount']] for x in m['calls']] if m.get('calls') else None] for m in c.get('mods', [])]
        c.pop('procBase', None)
        for k in [k for k, v in list(c.items()) if v in ('', None, [], {}, False)]:
            del c[k]
    dump('meta.json', meta); dump('codes.json', codes); dump('rules.json', rules); dump('modifiers.json', mods)
    dump('explanatory.json', expl); dump('icd9.json', icd)
    dump_bulletins(bulls)
    print(json.dumps(meta['counts'], indent=1))

def provinces():
    args = [sys.executable, os.path.join(ROOT, 'scripts', 'provinces', 'update_provinces.py')] + (['--offline'] if OFFLINE else [])
    subprocess.run(args, check=True)

if __name__ == '__main__':
    if '--provinces-only' not in sys.argv:
        main()
    if '--provinces' in sys.argv or '--provinces-only' in sys.argv:
        provinces()
