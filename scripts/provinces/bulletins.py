#!/usr/bin/env python3
"""Bulletins and explanation codes for the regions besides Alberta: site/data/bull/<ID>.json and site/data/expl/<ID>.json.

    python3 scripts/provinces/bulletins.py                   # read the official lists, download, rebuild
    python3 scripts/provinces/bulletins.py --offline         # rebuild from what is already in raw/bulletins/
    python3 scripts/provinces/bulletins.py --download-only   # fetch + raw/bulletins/manifest.json only (scripts/data-pipeline.py)
    python3 scripts/provinces/bulletins.py MB SK             # only these regions

Who publishes what (checked 25 Dec 2026):
  MB  Manitoba Health: Billing Bulletins (health/claims/billing.html), Physician's Manual update notices (health/manual/index.html names the
      newest; older ones stay at the same address pattern) and the Explanation of Benefit codes (health/claims/docs/eob.pdf).
  SK  Medical Services Branch: Physicians' Newsletters, Billing Bulletins and Operations Bulletins (publications.saskatchewan.ca, complete
      lists from its product API). The explanatory codes are a chapter of the Payment Schedule PDF that build_prov.py already uses.
  NL  MCP newsletters (gov.nl.ca/hcs/mcp/providers, section Newsletters). MCP prints its explanation legend only on each physician's
      remittance statement (Physician Information Manual 10.8), so there is no explanation list to show for NL.
  NT, YT  publish a fee schedule only: no bulletins and no explanation codes were found on their physician pages.

Nothing is written by hand: titles, dates, codes and change lines are read from the official documents. A document that cannot be opened
keeps the entry it had before, or is listed with its title and link and no codes. Contact e-mail addresses are never copied."""
import concurrent.futures, datetime, hashlib, html, json, os, re, subprocess, sys, urllib.parse
from functools import reduce

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
RAW = os.path.join(ROOT, 'raw', 'bulletins')
DATA = os.path.join(ROOT, 'site', 'data')
sys.path.insert(0, HERE)
from oneline import on   # noqa: E402
from update_provinces import ca_bundles   # noqa: E402  (same certificate repair as the fee schedules)

MONTHS = 'January February March April May June July August September October November December'.split()
MON = '(?:' + '|'.join(MONTHS) + r'|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Aug\.?|Sept?\.?|Oct\.?|Nov\.?|Dec\.?)'
DATE_RE = re.compile(rf'\b({MON})\s+(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s+(20\d\d|19\d\d)\b')

SRC = {
    'MB': {'billing': 'https://www.manitoba.ca/health/claims/billing.html', 'manual': 'https://www.manitoba.ca/health/manual/index.html',
           'eob': 'https://www.manitoba.ca/health/claims/docs/eob.pdf', 'claims': 'https://www.manitoba.ca/health/claims/index.html',
           # update notices still online at their address although the manual page names only the newest one (each opened 25 Dec 2026)
           'notices': ['july-2026', 'april-2026', 'january-2026', 'july-2025', 'april-2025', 'july-2024', 'april-2024', 'jan-2024'],
           'notice_url': 'https://www.manitoba.ca/health/documents/physmanual-updates-{}.pdf'},
    'SK': {'api': 'https://publications.saskatchewan.ca/api/v1/products/{}', 'file': 'https://publications.saskatchewan.ca/api/v1/products/{}/formats/{}/download',
           'products': [('news', 129079, 'Physicians’ Newsletter'), ('bill', 129076, 'Billing Bulletin'), ('ops', 129077, 'Operations Bulletin')],
           'list': 'https://publications.saskatchewan.ca/#/products/{}',
           'landing': 'https://www.saskatchewan.ca/government/health-care-administration-and-provider-resources/resources-for-health-care-businesses-and-career-development/establishing-and-operating-a-practice/physicians',
           'since': '2021-01-01'},
    'NL': {'landing': 'https://www.gov.nl.ca/hcs/mcp/providers/', 'since': 2020},   # older newsletters are listed with title and link only
}
LIVE = ['MB', 'SK', 'NL']

def log(*a): print(*a, file=sys.stderr, flush=True)

# ------------------------------------------------------------------ download
_ca = {}
DEAD = ('404', '410', 'not a PDF')      # nobody can open the document; any other answer (500, 403, silence) says nothing about it
def curl(url, dest=None, tries=3, timeout=120, first=0):
    """(status, body or path). Government servers fail in bursts, so a failed try is repeated; a server that leaves out its intermediate
    certificate gets it completed once (ca_bundles), never skipped. first=1024 asks for that many bytes only."""
    host = urllib.parse.urlsplit(url).hostname
    status, out = '', b''
    for n in range(tries):
        cmd = ['curl', '-sSL', '--connect-timeout', '20', '-m', str(timeout), '-w', '\n%{http_code}'] + (['-r', f'0-{first - 1}'] if first else []) + (['--cacert', _ca[host]] if _ca.get(host) else []) + [url]
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 60 and host not in _ca:
            for _ca[host] in ca_bundles(url):
                r = subprocess.run(cmd[:-1] + ['--cacert', _ca[host], url], capture_output=True)
                if r.returncode != 60: break
        out, _, status = r.stdout.rpartition(b'\n'); status = status.decode() or '000'; status = '200' if first and status == '206' else status
        if status == '200': break
        if status in ('403', '404', '410'): break
        if n + 1 < tries: subprocess.run(['sleep', str(3 * (n + 1))])
    if dest is None: return status, out
    if status == '200' and out[:5] == b'%PDF-':
        with open(dest + '.new', 'wb') as f: f.write(out)
        os.replace(dest + '.new', dest); return status, dest
    return (status if status != '200' else 'not a PDF'), None

def sha(path):
    with open(path, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()

# ------------------------------------------------------------------ small text helpers
def clean(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).replace('\u00ad', '').strip()

def iso(text):
    """First full date in text as YYYY-MM-DD, or ''."""
    m = DATE_RE.search(text or '')
    if not m: return ''
    k = next(i for i, x in enumerate(MONTHS) if x[:3].lower() == m.group(1)[:3].lower()) + 1
    try: return datetime.date(int(m.group(3)), k, int(m.group(2))).isoformat()
    except ValueError: return ''

def no_contacts(s):
    """Drop e-mail addresses (they belong to named public servants and change); the official document is one tap away."""
    s = re.sub(r'\s*(?:[Ee]-?mail:?\s*)?[\w.+-]+@[\w-]+(?:\.[\w-]+)+', ' (e-mail address in the official document)', s)
    return re.sub(r' {2,}', ' ', s).strip()

KEEP = {'MCP', 'NLMA', 'NLHS', 'NLCHI', 'CMPA', 'COVID-19', 'COVID', 'FFS', 'ABS', 'EMR', 'MMR', 'RSV', 'ICD', 'ICD-9', 'MOA', 'ATB', 'MRI', 'CT', 'PET', 'HPV', 'GP', 'ER', 'ED', 'ICU', 'NL',
        'JMPRC', 'PSM', 'RMS', 'SMA', 'CPSS', 'MSB', 'PGA', 'PHSP', 'HSN', 'PCR', 'MAID', 'AFP', 'APP', 'EDOCSNL', 'HCS', 'RCCCB', 'CIHI', 'IUD', 'WCB', 'SGI', 'CPS', 'PVCA', 'PVCCC', 'MCP’S', 'OR', 'PPE', 'QEII', 'LTC', 'TB',
        'HIV', 'AIDS', 'STBBI', 'ADHD', 'BMI', 'ECG', 'EEG', 'EMG', 'CBC', 'NP', 'RN', 'LPN', 'PCH', 'PIN', 'PDF', 'II', 'III', 'IV', 'IWK', 'HSC', 'DOB', 'TPM', 'FMOBP', 'RAT', 'BMD', 'IVF', 'PSA', 'ICS', 'PWDP', 'TRS', 'NLFM', 'BCM', 'MSI', 'E', 'A', 'B', 'C'}
PROPER = {w.upper(): w for w in ('Newfoundland Labrador Saskatchewan Quebec Canada Canadian Easter Christmas Thanksgiving Victoria Regina St. John’s John’s John\'s Ontario Alberta Manitoba Medicare Teleclaim Medical Association '
                                 'CorCare MyGovNL Telus MedAccess Hepatitis Pfizer Moderna Workers’ LifeWise CanLII').split() + MONTHS}
PROPER.pop('MEDICAL'); PROPER.pop('ASSOCIATION')
NAMES = ['College of Physicians and Surgeons', 'Canadian Medical Protective Association', 'Joint Medical Professional Review Committee', 'Workers’ Compensation Board', 'Grand Falls-Windsor', 'Canada Post',
         'Ministry of Health', 'Department of Health', 'Medical Services Branch', 'National Day for Truth and Reconciliation', 'Day for Truth and Reconciliation', 'Newfoundland and Labrador', 'Saskatchewan Formulary', 'Royal College',
         'Long-Term Care', 'Remembrance Day', 'Family Day', 'Medical Care Plan', 'Eastern Health', 'Western Health', 'Queen Elizabeth II', 'National Day for Truth', 'MRI-US', 'MCP’s']
def sentence(s):
    """A heading printed in capitals, in sentence case (abbreviations, months and names keep their capitals). Mixed-case text is left alone."""
    s = s.replace('*', ''); letters = [ch for ch in s if ch.isalpha()]
    if not letters or sum(ch.isupper() for ch in letters) < 0.7 * len(letters): return s
    out = []; parts = re.split(r'(\s+|[/(){}"“”‘]|[–—-](?=\s)|,|:|;)', s)
    for i, w in enumerate(parts):
        core = w.strip(".,:;'’\"“”()"); up = core.upper()
        if not core: out.append(w); continue
        before, after = parts[i - 1] if i else '', parts[i + 1] if i + 1 < len(parts) else ''
        if before == '(' and after == ')' and core.isupper() and core[0].isalpha() and 2 <= len(core) <= 6: out.append(w)          # (TRS): an abbreviation just spelled out
        elif before == '‘' and w.endswith('’') and len(core) <= 2: out.append(w)                              # ‘ZT’: a code
        elif re.fullmatch(r'\d+-[A-Z]+', core): out.append(w.lower())                                       # 42-DAY
        elif up in KEEP: out.append(w.lower() if up in ('A', 'OR') else w)
        elif up in PROPER: out.append(w.replace(core, PROPER[up]))
        elif re.search(r'\d', core): out.append(w)
        else: out.append(w.lower())
    t = ''.join(out).strip()
    for k in range(len(t)):
        if t[k].isalpha(): t = t[:k] + t[k].upper() + t[k + 1:]; break
    t = re.sub(r'(explanatory codes? )([a-z]{2}\b(?:(?:, | or | and | & )[a-z]{2}\b)*)', lambda m: m.group(1) + re.sub(r'\b(?!or\b)[a-z]{2}\b', lambda k: k.group(0).upper(), m.group(2)), t, flags=re.I)
    for n in NAMES: t = re.sub(re.escape(n).replace('’', "[’']"), n, t, flags=re.I)
    t = re.sub(r"\bcategory ([‘'’“\"]?)([abc])([’'”\"]?)(?=\W|$)", lambda m: 'category ' + m.group(1) + m.group(2).upper() + m.group(3), t, flags=re.I)
    return t[:1].upper() + t[1:]

# ------------------------------------------------------------------ PDF text
def layout_pages(pdf, first=None, last=None):
    cmd = ['pdftotext', '-layout'] + (['-f', str(first)] if first else []) + (['-l', str(last)] if last else []) + [pdf, '-']
    return subprocess.run(cmd, capture_output=True, text=True, errors='replace').stdout.split('\f')[:-1]

def word_lines(pdf, first=None, last=None):
    """Pages of printed lines from word boxes: [[(y, [(x0, x1, text), ...]), ...], ...]. Does not depend on -layout's column guesses."""
    cmd = ['pdftotext', '-bbox'] + (['-f', str(first)] if first else []) + (['-l', str(last)] if last else []) + [pdf, '-']
    out = subprocess.run(cmd, capture_output=True, text=True, errors='replace').stdout
    pages = []
    for pg in re.findall(r'<page[^>]*>(.*?)</page>', out, re.S):
        ws = [(float(y), float(x), float(X), html.unescape(t)) for x, y, X, t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="[\d.]+">([^<]*)</word>', pg)]
        ws.sort(); lines = []
        for y, x, X, t in ws:
            if lines and abs(lines[-1][0] - y) <= 2.5: lines[-1][1].append((x, X, t))
            else: lines.append((y, [(x, X, t)]))
        pages.append([(y, touching(sorted(w))) for y, w in lines])
    return pages

def touching(ws):
    """Two boxes without a gap are one word, cut by a change of letters: "Ex" and "ceeds", "11" and a raised "th". The narrowest blank of these documents is 1.3 points wide."""
    out = []
    for x, X, t in ws:
        if out and abs(x - out[-1][1]) < 0.4 and re.search(r'\w$', out[-1][2]) and re.match(r'\w', t): out[-1] = (out[-1][0], X, out[-1][2] + t)
        else: out.append((x, X, t))
    return out

def joined(ws): return ' '.join(t for _, _, t in ws)

LISTY = re.compile(r'^(?:[a-z0-9]{1,2}\)|\(?[ivx]{1,4}\)|•|\*|Notes?:|PLEASE NOTE|OR\b|Re:)')
def join_lines(lines):
    """Join wrapped lines with spaces; list items and notes start a new line."""
    out = ''
    for l in lines:
        l = l.strip()
        if not l: continue
        if not out: out = l
        elif LISTY.match(l): out += '\n' + l
        else: out = on(out, l)
    return out

# ------------------------------------------------------------------ codes named in a document
def known_codes(jid):
    p = os.path.join(DATA, 'prov', jid + '.json')
    if not os.path.exists(p): return set()
    with open(p, encoding='utf-8') as f: return {r['c'] for r in json.load(f)['rows']}

def expand_sk(a, b, known):
    """'85A' to '90A': the codes of that letter between the two numbers that exist in the schedule."""
    n1, n2, L = int(a[:-1]), int(b[:-1]), a[-1]
    if b[-1] != L or n2 < n1 or n2 - n1 > 150: return [a, b]
    return [c for c in known if c[-1] == L and c[:-1].isdigit() and n1 <= int(c[:-1]) <= n2] or [a, b]

SEP = r'(?:\s*(?:,|/|&|\band\b|\bor\b|\bto\b|\bthrough\b|[-–])\s*(?:and\s+|or\s+)?)'
def codes_on(text, jid, known):
    """Fee codes named in a page of text. Numbers count only where the document uses them as a code (never dates, phones or amounts)."""
    found = []
    def add(c):
        if c not in found: found.append(c)
    if jid == 'SK':
        t = re.sub(r'\b[23]D\b(?=\s*(?:imag|ultras|echo|recon))', ' ', text)
        for m in re.finditer(r'(?<![\w.])(\d{1,3}[A-Z])\s*[-–]\s*(\d{1,3}[A-Z])(?![\w])', t):
            for c in sorted(expand_sk(m.group(1), m.group(2), known), key=lambda c: (c[-1], int(c[:-1]))): add(c)
        for m in re.finditer(r'(?<![\w.–-])(\d{1,3})\s?[-–]\s?(\d{1,3}[A-Z])(?![\w])', t):          # 204-206A
            if {m.group(1) + m.group(2)[-1], m.group(2)} <= known:
                for c in sorted(expand_sk(m.group(1) + m.group(2)[-1], m.group(2), known), key=lambda c: int(c[:-1])): add(c)
        for m in re.finditer(r'(?<![\w.–-])(\d{1,3}[A-Z])(?![\w])', t):
            if m.group(1) in known: add(m.group(1))
        return found
    num = {'MB': r'~?\d{4}', 'NL': r'\d{2,6}'}[jid]
    word = {'MB': r'[Tt]ariffs?(?:\s+codes?)?', 'NL': r'(?:[Ff]ee|FEE|[Vv]isit|[Bb]illing|[Ss]ervice)\s+(?:[Cc]odes?|CODES?)|[Cc]odes?|CODES?'}[jid]
    for m in re.finditer(rf'(?:{word})\s*(?:\(s\))?:?\s+((?:{num})(?:{SEP}(?:{num}))*)(?![\d,]*\.\d)', text):
        parts = re.split(rf'({num})', m.group(1)); nums = parts[1::2]; seps = parts[2::2]
        fee = jid != 'NL' or re.match(r'(?:fee|visit|billing|service)\s', m.group(0), re.I)      # 'type of work code 35' is not a fee code
        for i, c in enumerate(nums):
            c = c.lstrip('~')
            if len(c) > 2 or fee: add(c)
            if i + 1 < len(nums) and re.search(r'\bto\b|\bthrough\b|[-–]', seps[i]) and c.isdigit():
                a, b = int(c), int(nums[i + 1].lstrip('~'))
                if a < b and b - a <= 60:
                    for k in known:
                        if k.isdigit() and len(k) == len(c) and a < int(k) < b: add(k)
    for m in re.finditer(rf'^\s{{0,14}}({num})\s{{2,}}(?=[A-Za-z“"(])', text, re.M):   # a line of the schedule: code, then its wording
        c = m.group(1).lstrip('~')
        if c in known or (jid == 'NL' and len(c) >= 5) or (jid == 'MB' and not re.match(r'20[12]\d$', c)): add(c)
    for m in re.finditer(rf'(?<![\d$.,/-])({num})\s*\((?=[“"A-Z])', text):   # 54656 (“Each additional injection”)
        if m.group(1) in known: add(m.group(1).lstrip('~'))
    if jid == 'NL':      # five and six digits are a code wherever they stand: (604100 / 604150 / 604200), "Usual salary $825/day 611010"
        for m in re.finditer(r'(?<![\w$.,/#-])(\d{5,6})(?![\w,/-]|\.\d)', text):
            if m.group(1) in known: add(m.group(1))
    if jid == 'MB':      # "tariffs listed in Appendix B: 5311, 5319, 4877." and "5) 8340 shall be limited to ..."
        for m in re.finditer(r'[Tt]ariffs? [^\d:.]{0,40}:\s*((?:\d{4}(?:, | and |, and )?)+)|^\s*\(?\d{1,2}[).]\s+(\d{4})(?= (?:shall|may|is|are|can|cannot|must)\b)', text, re.M):
            for c in re.findall(r'\d{4}', m.group(1) or m.group(2)):
                if c in known: add(c)
    return [c for c in found if not re.fullmatch(r'(19|20)\d\d', c) or c in known and jid == 'MB']

def code_pages(pages, jid, known):
    out = {}
    for i, t in enumerate(pages):
        for c in codes_on(t, jid, known): out.setdefault(c, i + 1)
    return dict(sorted(out.items(), key=lambda kv: (kv[0][-1] if jid == 'SK' else '', int(re.sub(r'\D', '', kv[0]) or 0))))

# ------------------------------------------------------------------ Manitoba
ACT = [(r'\b(?:deleted|removed)\b', 'removed'), (r'\breplaced\b', 'changed'), (r'\bnew\b.*\badded|\b(?:tariffs?|codes?)\b.*\badded\b|\badded\b', 'new'), (r'amended|updated|raised|changed|revised|increased', 'changed')]
MB_PAGES = r'(?:(?:[A-Z]{1,6}|Rules)\s?-\s?\d+[A-Za-z]?(?:\s*(?:,|&|/|and|to|-)\s*)*)+'
def mb_changes(pages):
    """The sentences of an update notice ('The following new tariff has been added effective September 1, 2026:') with the tariffs printed under each."""
    out = []; page = ''
    for pno, t in enumerate(pages):
        lines = t.split('\n'); i = 0
        while i < len(lines):
            l = lines[i].strip()
            pm = re.match(rf'^Pages?\s+({MB_PAGES})$', l)
            if pm:
                page = pm.group(1); i += 1
                while i < len(lines) and re.match(rf'^\s*(?:[&,]\s*)?{MB_PAGES}$', lines[i]): page += ' ' + lines[i].strip(); i += 1
                page = re.sub(r'\s+', ' ', page).strip(' ,&'); continue
            ind = len(lines[i]) - len(lines[i].lstrip())
            if l and ind < 12 and re.match(r'(?:\d\.\s+)?[A-Z]', l) and not re.match(r'^\d{4}\b', l):
                j = i; s = l
                while not re.search(r'[.:]$', s) and j + 1 < len(lines) and lines[j + 1].strip() and not re.match(r'\s*~?\d{4}\s{2,}', lines[j + 1]) and j - i < 4: j += 1; s += ' ' + lines[j].strip()
                s = re.sub(r'\s+', ' ', s)
                kind = next((k for rx, k in ACT if re.search(rx, s, re.I)), '')
                if kind == 'new' and (re.search(r'\bnotes?\b|\blanguage\b|\bamendment\b', s, re.I) or re.search(r'^Tariff ~?\d{4} was added (?:to|under)\b', s)): kind = 'changed'
                if kind and (re.search(r'effective|has been|have been|was added|were added|deleted', s)) and len(s) < 330:
                    out.append({'t': kind, 'x': re.sub(r'^\d\.\s+', '', s).rstrip(':'), 'g': ('Page ' + page) if page else '', 'e': iso(s[s.find('effective'):]) if 'effective' in s else '', 'p': pno + 1, 'c': []})
                    i = j + 1; continue
            m = re.match(r'^\s*~?(\d{4})\s{2,}[A-Za-z]', lines[i])
            if m and out and m.group(1) not in out[-1]['c']: out[-1]['c'].append(m.group(1))
            i += 1
    more = []
    for c in out:
        named = re.findall(r'(?<!\d)~?(\d{4})(?!\d)', re.sub(DATE_RE, ' ', c['x']))
        named = [n for n in named if not re.match(r'20[12]\d$', n)]
        if named: c['c'] = named      # the sentence itself says which tariffs it is about
        both = re.search(r'amended\s*(?:&|and)\s*new tariffs?\s+(.*?)\s+ha(?:s|ve) been added', c['x'])
        if both and c['t'] == 'new':
            fresh = [n for n in named if n in both.group(1)]; c['t'] = 'changed'; c['c'] = [n for n in named if n not in fresh]; more.append((c, {**c, 't': 'new', 'c': fresh}))
        if not c['c']: del c['c']
        if not c['e']: del c['e']
        if not c['g']: del c['g']
    for c, extra in more: out.insert(out.index(c) + 1, extra)
    return out

def discover_mb(get):
    items = []
    st, b = get(SRC['MB']['billing'])
    if st != '200': raise RuntimeError(f'Manitoba billing bulletins page: HTTP {st}')
    t = b.decode('utf-8', 'replace')
    for m in re.finditer(r'<li>\s*<a[^>]+href="([^"]+\.pdf)"[^>]*>\s*(Billing Bulletin\s*#?\s*(\d+)[^<]*)</a>(.*?)</li>', t, re.S | re.I):
        items.append({'id': 'bb' + m.group(3), 'k': 'bill', 'n': 'Billing Bulletin #' + m.group(3), 'when': clean(m.group(4)).strip(' -–'), 'u': urllib.parse.urljoin(SRC['MB']['billing'], m.group(1))})
    if not items: raise RuntimeError('Manitoba billing bulletins page: no bulletin found (page layout changed)')
    st, b = get(SRC['MB']['manual'])
    if st != '200': raise RuntimeError(f'Manitoba manual page: HTTP {st}')
    t = b.decode('utf-8', 'replace')
    slugs = re.findall(r'href="[^"]*physmanual-updates-([a-z]+-\d{4})\.pdf"', t)
    if not slugs: raise RuntimeError('Manitoba manual page: no update notice found (page layout changed)')
    for s in list(dict.fromkeys(slugs)) + SRC['MB']['notices']:
        if any(i['id'] == 'upd-' + s for i in items): continue
        mon, yr = s.split('-'); mon = next(x for x in MONTHS if x[:3].lower() == mon[:3])
        items.append({'id': 'upd-' + s, 'k': 'upd', 'n': 'Physician’s Manual updates', 'when': f'{mon} 1, {yr}', 'u': SRC['MB']['notice_url'].format(s)})
    return items

def read_mb(it, pages, known):
    text = '\n'.join(pages)
    if it['k'] == 'bill':
        m = re.search(r'^\s*Re:\s*(.+?)\s*$', text, re.M); it['t'] = m.group(1) if m else it['n']
        dm = re.search(r'Date Issued:\s*(.+)', text); it['d'] = iso(dm.group(1)) if dm else iso(it['when'])
        am = re.search(r'\(Amended:?\s*(' + MON + r'\.? \d{1,2}, \d{4})\)', text) or re.search(r'\(Amended:?\s*([^)]+)\)', it['when'])
        if am: it['am'] = iso(am.group(1))
        it['c'] = code_pages(pages, 'MB', known)
    else:
        it['t'] = it['n']; it['d'] = iso(it['when'])
        it['ch'] = mb_changes(pages)
        it['c'] = code_pages(pages, 'MB', known)

def read_eob(pdf):
    """Explanation of Benefit codes: four fixed columns (code, wording, what to do, action type) on every page."""
    items, legend, asof = [], [], ''
    for pno, lines in enumerate(word_lines(pdf)):
        head = next((i for i, (y, ws) in enumerate(lines) if ws[0][2] == 'EOB' and 'DESCRIPTION' in joined(ws) and 'ACTION' in joined(ws)), None)
        if head is None: raise RuntimeError(f'EOB list page {pno + 1}: column header not found')
        cols = {t: x for x, _, t in lines[head][1]}
        xs = [x for x, _, t in lines[head][1] if t in ('EOB', 'ACTION')]     # EOB | EOB DESCRIPTION | ACTION DESCRIPTION | ACTION (TYPE)
        if len(xs) != 4: raise RuntimeError(f'EOB list page {pno + 1}: expected 4 columns, found {len(xs)}')
        if not legend: legend = [joined([w for w in ws]) for _, ws in lines[1:head]]
        body = lines[head + 1:]
        if body and joined(body[0][1]) == 'TYPE': body = body[1:]
        if body:
            foot = joined(body[-1][1]); d = iso(foot)
            if d: asof = max(asof, d); body = body[:-1]
        for y, ws in body:
            cell = ['', '', '', '']
            for x, X, t in ws:
                k = max(i for i in range(4) if x >= xs[i] - 3)
                cell[k] = (cell[k] + ' ' + t).strip()
            if cell[0]:
                if not re.fullmatch(r'[A-Z0-9]{2}', cell[0]): raise RuntimeError(f'EOB list page {pno + 1}: unexpected code {cell[0]!r}')
                items.append({'c': cell[0], 'x': [], 'a': [], 'k': cell[3], 'p': pno + 1})
            elif not items: continue
            elif cell[3]: items[-1]['k'] = (items[-1]['k'] + cell[3]).replace(' ', '')
            if cell[1]: items[-1]['x'].append(cell[1])
            if cell[2]: items[-1]['a'].append(cell[2])
    for e in items:
        e['x'] = no_contacts(join_lines(e['x'])); e['a'] = no_contacts(join_lines(e['a'])); e['k'] = e['k'].replace(' ', '')
        if e['k'] not in ('R', 'I', 'Q', 'R/Q', 'I/R', 'I/Q', ''): e['k_bad'] = True     # '' is official too: a code deleted at a date, or 'follow the letter'
    return items, legend, asof

# ------------------------------------------------------------------ Saskatchewan
def discover_sk(get):
    items = []
    for k, pid, name in SRC['SK']['products']:
        st, b = get(SRC['SK']['api'].format(pid))
        if st != '200': raise RuntimeError(f'Saskatchewan publications {pid} ({name}): HTTP {st}')
        fm = json.loads(b).get('productFormats') or []
        if not fm: raise RuntimeError(f'Saskatchewan publications {pid} ({name}): empty list')
        for f in fm:
            if f.get('inactiveTimestamp') or (f.get('language') or 'English') != 'English': continue
            m = re.match(r'^0*(\d+)\s*[-–]\s*(.+)$', f.get('description') or ''); d = f.get('formatPublicationDate') or iso(f.get('description') or '')
            if not d: raise RuntimeError(f'Saskatchewan publications {pid} ({name}): no date for {f.get("description")!r}')     # never skip one silently
            items.append({'id': f'{k}{m.group(1) if m else f["productFormatId"]}', 'k': k, 'n': f'{name} No. {m.group(1)}' if m else name, 'when': d, 'd': d, 't': f'{name} No. {m.group(1)}' if m else name,
                          'u': SRC['SK']['file'].format(pid, f['productFormatId']), 'link_only': d < SRC['SK']['since']})
    return items

SK_ACT = {'New': 'new', 'Revision': 'changed', 'Correction': 'changed', 'Update': 'changed', 'Clarification': 'changed', 'Deletion': 'removed'}
def mid_sentence(above, line):
    """True when line can only be the rest of the wording above it."""
    return bool(re.match(r'[a-z(]', line) or re.search(r'(?:[-–,]|\b(?:additional|first|each|of|the|to|for|and|or|in|with|under|by|a|an))$', above))

def split_rows(seq, is_act):
    """Give every line between two action lines to one of them. Rows are separated by a wider gap than the lines inside a row, so the cut is
    the widest gap. When gaps tie, a line that starts mid-sentence stays with the line above it; otherwise lines go to the closest action
    (cells are centred, so a wrapped cell can start above its action). seq = [(y, words)], in order."""
    acts = [i for i, q in enumerate(seq) if is_act(q)]
    if not acts: return []
    own = {i: [i] for i in acts}
    own[acts[0]] += range(0, acts[0])
    for a, b in zip(acts, acts[1:]):
        gaps = [seq[i + 1][0] - seq[i][0] for i in range(a, b)]
        cuts = [a + i for i, g in enumerate(gaps) if g >= max(gaps) - 0.6]       # cut after line index
        cost = lambda c: (c + 1 < b and mid_sentence(joined(seq[c][1]), joined(seq[c + 1][1])), sum(abs(seq[i][0] - seq[a if i <= c else b][0]) for i in range(a + 1, b)))
        c = min(cuts, key=cost)
        own[a] += range(a + 1, c + 1); own[b] += range(c + 1, b)
    last = acts[-1]
    for i in range(last + 1, len(seq)):
        if seq[i][0] - seq[i - 1][0] > 24: break                                  # the table has ended
        own[last].append(i)
    return [(seq[a], [seq[i] for i in sorted(own[a])]) for a in acts]

def sk_changes(pdf):
    """The 'Changes to the Payment Schedule' tables of a Physicians' Newsletter: action, code or subject, page, wording."""
    out, group, begun = [], '', False
    is_act = lambda q: q[1][0][2] in SK_ACT and q[1][0][0] < 130
    for pno, lines in enumerate(word_lines(pdf)):
        parts = [[group, []]]
        for y, ws in lines:
            t = joined(ws)
            if re.search(r'CHANGES TO THE PAYMENT SCHEDULE EFFECTIVE', t, re.I): begun = True; continue
            if not begun or re.search(rf'^(?:\d+ \| ?Page|Page \| ?\d+)$|^{MON} \d{{1,2}}, \d{{4}}\b|NEWSLETTER {MON} \d{{1,2}}, \d{{4}}$', t, re.I): continue
            if re.fullmatch(r'GENERAL|EXPLANATORY CODES|SECTION [A-Z]\s*[-–].*', t): group = t if t.startswith('SECTION') else t.capitalize(); parts.append([group, []]); continue
            parts[-1][1].append((y, ws))
        for grp, seq in parts:
            for (ay, aws), mine in split_rows(seq, is_act):
                cols = []                                                         # [x start, [(y, text), ...]]
                for y, ws in sorted(mine, key=lambda q: (q[0] != ay, q[0])):      # the action line first: it fixes the columns
                    segs = []; prev = None
                    for x, X, w in ws:
                        if prev is not None and (x - prev <= 9 or segs[-1][1] == ['•']): segs[-1][1].append(w)
                        else: segs.append([x, [w]])
                        prev = X
                    for x, w in segs:
                        c = min((c for c in cols if -30 <= x - c[0] <= 45), key=lambda c: abs(c[0] - x), default=None)     # 45: an indented bullet
                        if c is None: c = [x, []]; cols.append(c)
                        c[1].append((y, ' '.join(w)))
                cells = [reduce(on, [t for _, t in sorted(c[1])]) for c in sorted(cols, key=lambda c: c[0])][1:]
                e = {'t': SK_ACT[aws[0][2]], 'a': aws[0][2], 'g': grp, 'p': pno + 1}; rest = []
                for c in cells:
                    c = re.sub(r'(?<=\d)-\s+(?=month|minute|hour)', '-', c); tight = re.sub(r'(?<=[/,–-])\s+', '', c)
                    if re.fullmatch(r'Pages? [\dx-]+', c): e['pg'] = re.sub(r'^Pages? ', 'p. ', c)
                    elif 'c' not in e and re.fullmatch(r'\d{1,3}[A-Z](?:[,/–-]\s?\d{1,3}[A-Z])*', tight): e['c'] = tight.replace(',', ', ')
                    elif 'c' not in e and grp == 'Explanatory codes' and re.fullmatch(r'[A-Z][A-Z0-9](?:[–-][A-Z][A-Z0-9])?', tight): e['c'] = tight
                    else: rest.append(c)
                if len(rest) > 1 and len(rest[0]) < 26: rest = [rest[0] + ':'] + rest[1:]     # Preamble / Criteria / Item 8: what changed in it
                e['x'] = no_contacts(' '.join(rest)); sk_page_first(e); out.append(e)
    return out

def sk_page_first(e):
    """Newsletters before No. 60 print the page in front of the text ("Page 126 & 127: Comprehensive ..."), and in two rows of No. 56
    several lines run into each other ("Page 137 Page 137: 42E 45E-47E Rate change ..."): there only the codes and the page are certain."""
    m = re.match(r'(?P<pp>(?:Pages?\s+\d+(?:(?:\s*[,&]\s*|-)\d+)*:?\s+)+)(?P<codes>(?:\d{1,3}[A-Z](?:-\d{1,3}[A-Z])?\s+)*)(?P<x>.+)$', e['x'], re.S)
    if not m: return
    pages = re.findall(r'Pages?\s+([\d ,&-]*\d)', m.group('pp')); e['pg'] = 'p. ' + pages[0]; e['x'] = m.group('x')
    if m.group('codes').strip() and 'c' not in e: e['c'] = ', '.join(m.group('codes').split())
    if len(pages) > 1: e['x'] = 'Changes to these codes; the newsletter has the details'

SK_SKIP = re.compile(r'^(?:DID YOU KNOW|CONTACT US|HOW TO GET STARTED|BILLING RESOURCES|BILLING INFORMATION$|(?:PAPER )?COPIES OF THE|THE PAYMENT SCHEDULE, BILLING BULLETIN|\*?IMPORTANT INFORMATION|CHANGES TO THE PAYMENT SCHEDULE EFFECTIVE|NEWSLETTER MAIL|RA\b|PERSONALLY$|.*\b[A-Z]\d[A-Z] ?\d[A-Z]\d\b|HOLIDAY|ACTION REQUIRED|CONTACT INFORMATION|CONTACT THE BUSINESS SUPPORT DESK AT|IMPORTANT HEALTH WEBSITE|SECTION [A-Z]\b.*|GENERAL|EXPLANATORY CODES|LINK TO COURT DECISIONS|WHAT IS (?:NOT )?REVIEWABLE.*)', re.I)
def sk_topics(pages):
    """The capital-letter headings inside a bulletin, so a reader can see what it covers."""
    out = []; run = []
    def flush():
        if run:
            t = re.sub(r'\s+', ' ', ' '.join(run)).strip(' :*'); run.clear()
            if len(t) > 9 and not SK_SKIP.match(t) and t not in out and any(len(w) > 3 for w in re.findall(r'[A-Z]+', t)): out.append(t)
    for pg in pages:
        for l in pg.split('\n'):
            s = l.strip(); letters = [c for c in s if c.isalpha()]
            if s and len(letters) >= 6 and ''.join(letters).upper() == ''.join(letters) and not re.search(r'\s{4,}', s) and not re.match(r'^[•\d]', s) and '@' not in s: run.append(s)
            else: flush()
        flush()
    return [sentence(t) for t in out]

def read_sk(it, pages, known, pdf=None):
    m = re.search(r'(Physicians’ Newsletter|Billing Bulletin|Operations Bulletin)\s+No\.?\s*(\d+)', '\n'.join(pages[:1]), re.I)
    it['t'] = it['n']
    if m and not it['n'].endswith('No. ' + m.group(2)): it['mismatch'] = f'the document calls itself {m.group(0)}'
    if it['k'] == 'news': it['ch'] = sk_changes(pdf)
    it['s'] = sk_topics(pages)
    it['c'] = code_pages(pages, 'SK', known)

def read_sk_expl(pdf):
    """'The Ministry of Health Explanatory Codes For Physicians' chapter of the Payment Schedule."""
    txt = layout_pages(pdf, 30, 80)
    pp = [30 + i for i, t in enumerate(txt) if re.search(r'^\s*(?:The Ministry of Health )?Explanatory Codes For Physicians\s*$', t, re.M)]   # the heading of each page
    if not pp: raise RuntimeError('Saskatchewan explanatory codes: chapter not found in the Payment Schedule')
    items, group, asof = [], '', ''
    for off, lines in enumerate(word_lines(pdf, pp[0], pp[-1])):
        pno = pp[0] + off
        for y, ws in lines:
            t = joined(ws); x0 = ws[0][0]
            if re.search(r'Explanatory Codes For Physicians|^Payment Schedule for Insured Services', t): continue
            fm = re.match(rf'^({MON} \d{{1,2}}, \d{{4}})\s+Page \d+$', t)
            if fm: asof = iso(fm.group(1)); continue
            if x0 < 80 and re.fullmatch(r'[A-Z][A-Z0-9]', ws[0][2]) and (len(ws) == 1 or ws[1][0] - ws[0][1] > 12):
                items.append({'c': ws[0][2], 'g': group, 'p': pno, 'L': [], 'R': []}); ws = ws[1:]
                if not ws: continue
            elif x0 >= 170 and t == t.upper() and not re.search(r'\d', t) and '•' not in t: group = t; items.append(None); continue
            if not items or items[-1] is None: continue     # chapter introduction, or the routine-audit preamble before its first code
            cut = next((i for i, (x, _, w) in enumerate(ws) if w == '•' and x > 300), None)
            if cut is None and items[-1]['R']: cut = next((i for i in range(1, len(ws)) if ws[i][0] > 300 and ws[i][0] - ws[i - 1][1] > 40), None)     # a wrapped line of the right column
            left, right = (ws[:cut], ws[cut:]) if cut is not None else ([], ws) if x0 > 300 and items[-1]['R'] else (ws, [])
            if left: items[-1]['L'].append(joined(left))
            if right: items[-1]['R'].append(joined(right))
    out = []
    for e in items:
        if e is None: continue
        out.append({'c': e['c'], 'x': no_contacts(join_lines(e['L'] + e['R'])), 'g': sentence(e['g']), 'p': e['p']})
    return out, asof, (pp[0], pp[-1])

# ------------------------------------------------------------------ Newfoundland and Labrador
def discover_nl(get):
    st, b = get(SRC['NL']['landing'])
    if st != '200': raise RuntimeError(f'Newfoundland and Labrador provider page: HTTP {st}')
    t = b.decode('utf-8', 'replace'); a = re.search(r'<a name="4"', t)
    if not a: raise RuntimeError('Newfoundland and Labrador provider page: Newsletters section not found (page layout changed)')
    sec = t[a.start():]
    items = []; year = 0
    for m in re.finditer(r'<h3[^>]*>(?P<h>.*?)</h3>|<tr[^>]*>(?P<r>.*?)</tr>', sec, re.S):
        if m.group('h') is not None:
            y = re.search(r'\b(19|20)\d\d\b', clean(m.group('h'))); year = int(y.group(0)) if y and 'ewsletter' in m.group('h') else 0; continue
        cells = re.findall(r'<td[^>]*>(.*?)</td>', m.group('r'), re.S)
        if not year or len(cells) < 2: continue
        num, link = clean(cells[0]), re.search(r'href="([^"]+)"', cells[1])
        if not link or not re.search(r'\d', num): continue
        items.append({'id': 'nl' + re.sub(r'[^0-9A-Za-z]+', '-', num).strip('-').lower(), 'k': 'news', 'n': num, 't': re.sub(r'\s+PDF$', '', '; '.join(x for x in re.split(r'\s*\(\d+ KB\)\s*', clean(cells[1])) if x)), 'to': clean(cells[2]) if len(cells) > 2 else '', 'y': year,
                      'u': urllib.parse.urljoin(SRC['NL']['landing'], html.unescape(link.group(1))), 'link_only': year < SRC['NL']['since']})
    if len(items) < 50: raise RuntimeError(f'Newfoundland and Labrador provider page: only {len(items)} newsletters found (page layout changed)')
    seen = {}
    for i in items:     # the same number can appear twice (a corrected issue): keep both, with different ids
        seen[i['id']] = seen.get(i['id'], 0) + 1
        if seen[i['id']] > 1: i['id'] += f'-{seen[i["id"]]}'
    return items

NL_FOOT = re.compile(r'^\s*P\.O\. Box 5000|^\s*Government of Newfoundland and Labrador\s*$|^\s*Department of Health and Community Services\s*$|^\s*mcp newsletter\s*$', re.I)
def nl_changes(pages, known):
    """Bullets that announce fee codes as new, expired or removed, with the specialty heading above them ('Two new fee codes:' takes its sub-bullets)."""
    bullets, head = [], ''
    for pno, t in enumerate(pages):
        for l in t.split('\n'):
            if not l.strip() or NL_FOOT.match(l): continue
            ind = len(l) - len(l.lstrip()); m = re.match(r'^\s*([•\uf0b7\uf0a7▪]|o(?=\s))\s*(.*)$', l)
            if m: bullets.append({'i': ind, 'p': pno + 1, 'g': head, 'x': m.group(2).strip()})
            elif re.fullmatch(r'[A-Z][A-Za-z/ ]{4,40}:?', l.strip()) and ind < 9 and not re.search(r'\b(?:the|and|of|to|for)$', l.strip()): head = l.strip().rstrip(':')
            elif bullets and bullets[-1] and ind > bullets[-1]['i']: bullets[-1]['x'] = (bullets[-1]['x'] + ' ' + l.strip()).strip()
            else: bullets.append(None)       # ordinary text ends a list
    out = []; i = 0
    def add(kind, b, x):
        cs = codes_on('fee codes ' + x if re.match(r'\d', x) else x, 'NL', known) or [c for c in re.findall(r'\((\d{3,6})\)', x) if c in known]
        e = {'t': kind, 'g': b['g'], 'p': b['p'], 'x': no_contacts(re.sub(r'\s*(?:Please s|S)ee (?:the )?Payment Schedule for details\.?', '', x).strip())}
        if cs: e['c'] = cs
        out.append(e)
    while i < len(bullets):
        b = bullets[i]; i += 1
        if not b: continue
        m = re.match(r'(?:(?:one|two|three|four|five|\w+) )?(new|expired|deleted) fee codes?\b(.*)$', b['x'], re.I | re.S)
        if m:
            kind = 'new' if m.group(1).lower() == 'new' else 'removed'
            if m.group(2).strip().startswith(':') and not re.search(r'\d{3}', m.group(2)):
                while i < len(bullets) and bullets[i] and bullets[i]['i'] > b['i']: add(kind, b, bullets[i]['x'][:1].upper() + bullets[i]['x'][1:]); i += 1
            else:
                first = re.split(r'(?<=[.])\s+(?=[A-Z])', b['x'])[0]; add(kind, b, first)
        elif re.search(r'fee codes? .{0,80}\bha(?:s|ve) been (?:removed|deleted|expired)', b['x']): add('removed', b, ' '.join(re.split(r'(?<=[.])\s+(?=[A-Z])', b['x'])[:2]))
    return out

def read_nl(it, pages, known):
    head = pages[0][:2500] if pages else ''; head = re.split(r'^\s*(?:TO|RE)\s*:', head, maxsplit=1, flags=re.M)[0][:1500]      # the issue date is printed above 'TO:'
    d = iso(head)
    if d and it.get('y') and abs(int(d[:4]) - it['y']) > (1 if d[5:7] in ('12', '01') else 0): it['mismatch'] = f"dated {d} but listed under {it['y']}"; d = ''
    if not d:
        m = re.search(rf'\b({MON})\s+(20\d\d)\b', head)
        if m: it['dm'] = f'{next(x for x in MONTHS if x[:3].lower() == m.group(1)[:3].lower())} {m.group(2)}'; k = [x[:3].lower() for x in MONTHS].index(m.group(1)[:3].lower()) + 1; it['sort'] = f'{m.group(2)}-{k:02d}'
    if d: it['d'] = d
    it['ch'] = nl_changes(pages, known)
    it['c'] = code_pages(pages, 'NL', known)

# ------------------------------------------------------------------ build
META = {
    'MB': {'publisher': 'Manitoba Health', 'intro': 'Billing Bulletins and the update notices issued with each revision of the Physician’s Manual.',
           'series': [{'k': 'upd', 'name': 'Physician’s Manual updates', 'link': SRC['MB']['manual']}, {'k': 'bill', 'name': 'Billing Bulletins', 'link': SRC['MB']['billing']}],
           'more': [{'name': 'Claims notices (time-limited tariffs, forms)', 'link': SRC['MB']['claims']}]},
    'SK': {'publisher': 'Saskatchewan Ministry of Health, Medical Services Branch', 'intro': 'Issued with each April and October edition of the Payment Schedule.',
           'series': [{'k': 'news', 'name': 'Physicians’ Newsletters', 'link': SRC['SK']['list'].format(129079)}, {'k': 'bill', 'name': 'Billing Bulletins', 'link': SRC['SK']['list'].format(129076)}, {'k': 'ops', 'name': 'Operations Bulletins', 'link': SRC['SK']['list'].format(129077)}]},
    'NL': {'publisher': 'Government of Newfoundland and Labrador, Medical Care Plan (MCP)', 'intro': 'MCP newsletters to physicians and other providers.',
           'series': [{'k': 'news', 'name': 'MCP newsletters', 'link': SRC['NL']['landing']}],
           'note': 'MCP prints the meaning of its reason codes only on each remittance statement, so there is no published list to show.'},
}
# Regions whose authority publishes neither bulletins nor explanation codes: the tab says so and links to the official pages.
# 'looked' is the day somebody last searched the official site for them (the monthly check does it again, docs/monthly-check.md).
NONE = {
    'NT': {'publisher': 'Northwest Territories Health and Social Services', 'looked': '2026-12-25',
           'intro': 'The NWT publishes its fees in the Insured Services Tariff. No billing bulletins or explanation codes were found on its website, so fee changes appear only when a new tariff comes out.',
           'series': [{'k': 'none', 'name': 'NWT Insured Services Tariff', 'link': 'https://gnwt.ca/resources/insured-services-tariff'}]},
    'YT': {'publisher': 'Yukon Health and Social Services (YHCIP)', 'looked': '2026-12-25',
           'intro': 'Yukon publishes its fees in the Payment Schedule for Yukon. The fees in the app were read from it in October 2026. '      # the month of 'checked' in site/data/prov/YT.json
                    'No billing bulletins or explanation codes were found on its website, so fee changes appear only when the schedule is updated.',
           'series': [{'k': 'none', 'name': 'Yukon payment schedule', 'link': 'https://yukon.ca/payment-schedule'}]},
}
DISCOVER = {'MB': discover_mb, 'SK': discover_sk, 'NL': discover_nl}

def open_one(it, folder, get=curl):
    """Download a listed document. Of an older one, which the app only links to, the beginning is enough: is it still there?"""
    if it.get('link_only'):
        st, b = get(it['u'], first=1024); st = 'not a PDF' if st == '200' and b[:5] != b'%PDF-' else st
    else:
        dest = os.path.join(folder, it['id'] + '.pdf'); st, p = get(it['u'], dest)
        if p: it['file'], it['sha'], st = it['id'] + '.pdf', sha(dest), '200'
    if st == '200': it.pop('err', None)
    else: it['err'] = st

def fetch_region(jid, raw=RAW, get=curl, workers=4):
    """Download one region's lists and documents. Returns its part of the manifest; raises when an official list cannot be read."""
    folder = os.path.join(raw, jid); os.makedirs(folder, exist_ok=True)
    items = DISCOVER[jid](get)
    extra = [{'id': 'eob', 'u': SRC['MB']['eob']}] if jid == 'MB' else []
    with concurrent.futures.ThreadPoolExecutor(workers) as ex: list(ex.map(lambda it: open_one(it, folder, get), items + extra))
    return {'items': items, 'extra': extra, 'checked': datetime.date.today().isoformat()}

READ = {'MB': read_mb, 'SK': read_sk, 'NL': read_nl}
OUT_KEYS = ('id', 'k', 'n', 't', 'd', 'dm', 'am', 'to', 'u', 'c', 'ch', 's', 'x')
def build_region(jid, man, raw=RAW, data=DATA, prev=None):
    """(bulletins, notes): the bulletins file of one region. An item whose document could not be opened keeps what prev had for the same address."""
    known = known_codes(jid); old = {i['u']: i for i in (prev or {}).get('items', [])}; items, notes = [], []
    for it in man['items']:
        it = dict(it)
        if jid == 'NL': it['t'], it['to'], it['n'] = sentence(it['t']), sentence(it['to']), 'Newsletter ' + it['n']
        if it.get('file'):
            pdf = os.path.join(raw, jid, it['file']); pages = layout_pages(pdf)
            if jid == 'SK': read_sk(it, pages, known, pdf)
            else: READ[jid](it, pages, known)
            if len(re.sub(r'\s', '', ''.join(pages))) < 80: it['x'] = 'scan'     # an image-only PDF: nothing to read
        elif it.get('link_only') and it.get('err') not in DEAD:
            if it.get('err') and old.get(it['u'], {}).get('x') == 'closed': it['x'] = 'closed'      # no clear answer today: as it was
        elif it['u'] in old and old[it['u']].get('x') != 'closed' and not it.get('link_only'): notes.append(f"{jid} {it['n']}: could not be opened ({it.get('err')}); kept the entry already in the app"); items.append(dict(old[it['u']])); continue
        elif jid == 'MB' and it['k'] == 'upd' and it.get('err') in ('404', 'not a PDF'): continue     # an old notice Manitoba has taken down
        else: it['x'] = 'closed'; notes.append(f"{jid} {it['n']} {it.get('t', '')}: the official link does not open ({it.get('err')}); listed with its title only")
        if it.get('mismatch'): notes.append(f"{jid} {it['n']}: {it['mismatch']}")
        if not it.get('d') and not it.get('dm') and it.get('y'): it['dm'] = str(it['y'])
        it['_s'] = it.get('d') or it.get('sort') or str(it.get('y', '')); items.append(it)
    order = {k: i for i, k in enumerate(['upd', 'news', 'bill', 'ops'])}
    def key(i):
        s = i.get('_s') or i.get('d') or (str(iso_month(i.get('dm', ''))))
        num = [int(x) for x in re.findall(r'\d+', i['n'])] if jid == 'NL' else []
        return (([(num[0] + (1900 if num[0] > 90 else 2000)) if num and num[0] < 100 else (num[0] if num else 0)] + num[1:]) if jid == 'NL' else [s], -order.get(i['k'], 9))
    items.sort(key=key, reverse=True)
    out = []
    for i in items:
        e = {k: i[k] for k in OUT_KEYS if i.get(k)}
        if e.get('t') == e.get('n'): del e['t']
        out.append(e)
    meta = dict(META[jid]); meta = {'id': jid, **meta, 'checked': man.get('checked', '')}
    return {'meta': meta, 'items': out}, notes

def vanished(old, new, opens):
    """An official list sometimes leaves out a document for a day. (kept, gone): the bulletins of old that new does not have; an entry is only
    gone when its own address no longer opens either. opens(url) -> True, False or None (cannot be tried now)."""
    ids, urls = {i['id'] for i in new['items']}, {i['u'] for i in new['items']}
    lost = [i for i in old['items'] if i['id'] not in ids and i['u'] not in urls]; gone = [i for i in lost if opens(i['u']) is False]
    return [i for i in lost if i not in gone], gone

def put_back(new, kept, old):
    """Give bulletins that vanished() keeps the place they had: before the first bulletin that followed them."""
    order = [i['id'] for i in old['items']]
    for k in reversed(kept):
        after = order[order.index(k['id']) + 1:]; at = next((n for n, i in enumerate(new['items']) if i['id'] in after), len(new['items']))
        new['items'].insert(at, k)

def iso_month(s):
    m = re.match(rf'({MON})\s+(\d{{4}})$', s or '')
    return f'{m.group(2)}-{[x[:3].lower() for x in MONTHS].index(m.group(1)[:3].lower()) + 1:02d}' if m else (s or '')

def build_expl(jid, man, raw=RAW, prov_raw=None):
    """The explanation codes file of one region, or None when the region publishes none."""
    if jid == 'MB':
        ex = next((x for x in man['extra'] if x['id'] == 'eob' and x.get('file')), None)
        if not ex: raise RuntimeError('Manitoba explanation codes: ' + str(next((x.get('err') for x in man['extra']), 'not downloaded')))
        items, legend, asof = read_eob(os.path.join(raw, 'MB', ex['file']))
        return {'meta': {'id': 'MB', 'title': 'Explanation of Benefit Codes (EOBs)', 'publisher': 'Manitoba Health', 'asOf': asof, 'url': SRC['MB']['eob'], 'landing': SRC['MB']['claims'], 'checked': man.get('checked', ''),
                         'actions': {'R': 'Resubmit: make the changes and send the claim again', 'I': 'Information only, or update your records', 'Q': 'Send a formal query', 'R/Q': 'Resubmit if the claim was wrong; send a formal query with supporting information if it was right'},
                         'note': 'All claims, including resubmitted ones, must reach Manitoba Health within 6 months of the service.'}, 'items': items}
    if jid == 'SK':
        import build_prov, editions
        now = editions.load()['SK']; pdf = os.path.join(prov_raw or os.path.join(ROOT, 'raw', 'provinces'), now['file'])
        items, asof, pp = read_sk_expl(pdf)
        return {'meta': {'id': 'SK', 'title': 'Ministry of Health Explanatory Codes for Physicians', 'publisher': 'Saskatchewan Ministry of Health, Medical Services Branch', 'asOf': asof, 'url': now['url'],
                         'landing': SRC['SK']['landing'], 'checked': build_prov.checked(pdf), 'pages': list(pp), 'note': 'The code printed in the payment list, reject file or returned claim. Listed in the Payment Schedule.'}, 'items': items}
    return None

def check_expl(e):
    """Problems that mean the list was misread."""
    p = []; seen = set(); m = e['meta']['id']
    for i in e['items']:
        if i['c'] in seen: p.append(f"{m} explanation {i['c']} appears twice")
        seen.add(i['c'])
        if len(i['x']) < 8: p.append(f"{m} explanation {i['c']} has no wording")
        if i.pop('k_bad', None) or (m == 'MB' and not i['k'] and not re.search(r'[Dd]eleted effective|letter', i['a'])): p.append(f"{m} explanation {i['c']}: action type {i['k']!r} not in the legend")
    if len(e['items']) < {'MB': 400, 'SK': 150}[m]: p.append(f"{m} explanations: only {len(e['items'])} codes read")
    if not e['meta']['asOf']: p.append(f'{m} explanations: date not found')
    return p

def dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f: json.dump(obj, f, separators=(',', ':'), ensure_ascii=False)

def load(path):
    try:
        with open(path, encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return None

def main(argv):
    only = [a for a in argv if a in LIVE] or LIVE
    mp = os.path.join(RAW, 'manifest.json'); man = load(mp) or {}; failed = []
    if '--offline' not in argv:
        os.makedirs(RAW, exist_ok=True)
        for jid in only:
            try: man[jid] = fetch_region(jid); bad = [i for i in man[jid]['items'] + man[jid]['extra'] if i.get('err')]; log(f"{jid}: {len(man[jid]['items'])} documents listed, {len(bad)} could not be opened")
            except Exception as e: failed.append(f'{jid}: {e}'); man[jid] = {'error': str(e)}; log(f'{jid}: {e}')
        with open(mp, 'w', encoding='utf-8') as f: json.dump(man, f, indent=1, ensure_ascii=False)
    if '--download-only' in argv: return 1 if failed else 0
    if only == LIVE:
        for jid, m in NONE.items(): dump({'meta': {'id': jid, **{k: v for k, v in m.items() if k != 'looked'}, 'checked': m['looked']}, 'items': []}, os.path.join(DATA, 'bull', jid + '.json'))
    for jid in only:
        if not man.get(jid) or man[jid].get('error'): continue
        bp, ep = os.path.join(DATA, 'bull', jid + '.json'), os.path.join(DATA, 'expl', jid + '.json')
        b, notes = build_region(jid, man[jid], prev=load(bp)); dump(b, bp)
        print(f"{jid}: {len(b['items'])} bulletins, {sum(1 for i in b['items'] if i.get('c'))} name fee codes"); [print('  ' + n) for n in notes]
        if jid in ('MB', 'SK'):
            e = build_expl(jid, man[jid]); p = check_expl(e)
            if p: failed += p; print('\n'.join(p)); continue
            dump(e, ep); print(f"{jid}: {len(e['items'])} explanation codes, as of {e['meta']['asOf']}")
    return 1 if failed else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
