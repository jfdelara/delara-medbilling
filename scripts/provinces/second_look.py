#!/usr/bin/env python3
"""The second, independent reading. No removed code, changed amount or new code is published on the word of one reader.

The readers that build the app's lists (update-data.py, sk.py, mb.py, nl.py, nt.py, yt.py) work from the position of words on the page. This one
uses a different reading of the same official document (`pdftotext -raw`, the order in which the text was written into the PDF), shares no code
with them, and asks simple questions:

  removed   the code must not be printed anywhere in the new document
  new       the code must be printed in the new document, and must not have been printed in the old one (that would be a code our reader had missed)
  amounts   every amount in the app for a new or changed code must be printed beside that code, on the page the app names

What the previous edition printed is kept in data-printed.json, because the old PDFs are not stored. Alberta's price list also has a complete
second reading of every base rate, specialty rate and modifier (scripts/alberta_second_look.py)."""
import collections, importlib.util, json, os, re, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PRINTED = os.path.join(ROOT, 'data-printed.json')
CODE = {'AB': r'\d{2}\.\d{1,2} ?[A-Z]{0,3}', 'MB': r'\d{4,5}', 'SK': r'\d{1,3}[A-Z]', 'NL': r'\d{2,6}', 'NT': r'(?:[A-Z]{2,3}-?|K-)\d{3}[A-Z]{0,2}', 'YT': r'\d{4,6}',
        'NU': r'[A-Z]-\d{1,3}[A-Z]{0,2}|C(?=:)'}           # C: surgical anaesthesia has amounts but no codes, see raw_pages()
MARKS = r'(?:\(\+\)|[*T+~])?[ \t]*'          # printed before some codes: (+) in the Northwest Territories, T or * in Yukon, ~ in Manitoba
NAMED = {'MB': r'\b[Tt]ariffs?\s+(\d{4,5})\b',  # Manitoba lists some tariffs in a sentence only: "Tariff 8210\u2014Block A\u2014one anesthetist at $60.04 per hour"
         'NT': r'\busing\s+the\s+code\s+([A-Z]{1,2}-\d{3})\b'}   # and the Northwest Territories two: "using the code K-500", "using the code BP-001"
AMOUNTS = ('f', 'fp', 'sp', 'gp', 'ref', 'nr', 'tec', 'pro', 'int', 'tot', 'as')
WORDS = {'BR': ('By Report', 'By report', 'BY REPORT'), 'FS': ('F/S',), 'IC': ('I.C.', 'IC'), 'NC': ('NC', 'N/C'), 'VF': ('VF',)}

def raw_pages(pdf, jid=''):
    t = subprocess.run(['pdftotext', '-raw', pdf, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    t = re.sub(r'(\$\d[\d,]*\.\d)\n(\d)(?=\n)', r'\1\2', t)     # "$1,080.0" at the end of a narrow cell, its last "0" on the next line
    if jid == 'NT': t = re.sub(r'\b([A-Z]{2,3})[ \t]*-\s*(\d{3}[A-Z]{0,2})\b', r'\1-\2', t)   # "OB-" at a line end, "021A" on the next line
    if jid == 'NU':     # printed with a letter l for a 1 (K-l), a zero for an O (0-3B) or no dash (X3); the amounts of surgical anaesthesia have no code, the app calls them C
        t = re.sub(r'^((?:\+|\*{1,2})?[ \t]*)([A-Z0])-?([\dl]{1,3}[A-Z]{0,2})(?=\s)', lambda m: m[1].replace('**', '*') + m[2].replace('0', 'O') + '-' + m[3].replace('l', '1'), t, flags=re.M)
        t = re.sub(r'^(?=(?:For the first (?:30 minutes|hour)|After one hour, for|Where total surgical benefit) )', 'C: ', t, flags=re.M)
    return t.split('\f')

def tidy(code): return re.sub(r'\s', '', code)

def at_start(jid, pages):
    """Codes that begin a line: how every schedule prints the codes it lists."""
    rx = re.compile(r'^[ \t]*' + MARKS + r'(' + CODE[jid] + r')\*?(?![\w,/-]|\.\d)', re.M)
    return {tidy(m) for p in pages for m in rx.findall(p)}

def listed(jid, pages):
    """at_start() and, where a schedule does that, the codes it lists in a sentence."""
    return at_start(jid, pages) | ({m for p in pages for m in re.findall(NAMED[jid], p)} if jid in NAMED else set())

def anywhere(jid, pages):
    rx = re.compile(r'(?<![\w.,$/-])(' + CODE[jid] + r')\*?(?![\w]|[.,]\d)')
    return {tidy(m) for p in pages for m in rx.findall(p)}

def money(v):
    """The ways an amount in the app can be printed."""
    if isinstance(v, str):
        m = re.match(r'([\d.]+) units\b|(.*) \(as printed\)$|.* maximum of \$([\d,.]+)$', v)      # Manitoba: "30 units", "21.375 units per 15 minutes", "98. (as printed)"; Nunavut: "By assessment, to a maximum of $1,172.97"
        if m: return {m.group(1) or m.group(2) or m.group(3)}
    if isinstance(v, (int, float)): return {f'{v:.2f}', f'{v:,.2f}', f'{v:.3f}', f'{v:,.3f}'} | ({f'{v:.0f}'} if v == int(v) else set()) | ({f'{v:.2f}'[1:]} if 0 < v < 1 else set())
    return set(WORDS.get(v, (str(v), str(v).replace('IC', 'I.C.'))))

def beside(jid, code, page):
    """The text printed with a code: from its line to the next line that begins with another code. A list of one text per place it is printed."""
    lines = page.split('\n'); rx = re.compile(r'^[ \t]*' + MARKS + r'(' + CODE[jid] + r')\*?(?![\w,/-]|\.\d)'); out = []
    for i, l in enumerate(lines):
        m = rx.match(l)
        if not m or tidy(m.group(1)) != code: continue
        # up to the next code; a line that begins with a code while no amount has been printed yet is the wrapped wording of this one ("... add to 72T,")
        j = i + 1; wrapped = 0
        while j < len(lines):
            n = rx.match(lines[j])
            if n and tidy(n.group(1)) != code:
                if wrapped or re.search(r'\.\d\d(?!\d)|\d ?%|[Rr]eport|I\.C', ' '.join(lines[i:j])): break
                wrapped = 1
            j += 1
        out.append(' ' + ' '.join(lines[i:j]) + ' ')
    return out

def around(jid, code, page):
    """The words around a code that is only named in a sentence, up to the codes named before and after it. Codes named together ("tariff 8550 or 8516") share them."""
    flat = ' '.join(page.split('\n')); rx = re.compile(r'(?<![\w.,$/-])' + CODE[jid] + r'(?:(?:, (?:and |or )?| and | or )' + CODE[jid] + r')*(?![\w]|[.,]\d)')
    marks = [(m.start(), m.end(), re.findall(CODE[jid], m.group())) for m in rx.finditer(flat)]; out = []
    for i, (a, b, codes) in enumerate(marks):
        if code not in codes: continue
        before = max([e for _, e, o in marks[:i] if code not in o], default=0); after = min([s for s, _, o in marks[i + 1:] if code not in o], default=len(flat))
        out.append(' ' + flat[max(before, a - 250):after] + ' ')
    return out

def is_printed(v, text):
    """Is this amount of the app printed in text? The dots of a leader ("Visit......61.43") may touch it; a digit, or a digit and its point or comma, may not.
    An amount in words ("Regional exam rate" for "rate equal to appropriate regional history and examination rate"): each of its words must begin a printed one."""
    if isinstance(v, str) and v not in WORDS and not re.search(r'\d|^I\.?C', v): return all(re.search(r'\b' + re.escape(w), text, re.I) for w in re.findall(r'\w+', v))
    return any(re.search(r'(?<!\d)(?<!\d[.,])' + re.escape(w) + r'(?!\d)', text, re.I) for w in money(v))

def printed_amounts(row, text):
    """The amounts of one row of the app that are NOT printed in text."""
    return [f'{k}={row[k]}' for k in AMOUNTS if row.get(k) is not None and not is_printed(row[k], text)]

def check(jid, pdf, old, new, delta, printed_before=None, letters=None):
    """Problems (a list of sentences) with a region's change: old/new = prov/<ID>.json contents, delta = edition_changes.diff() plus 'changed' codes.
    An empty list means that the second reading agrees with every addition, removal and changed amount."""
    pages = raw_pages(pdf, jid); starts, anyw = at_start(jid, pages), anywhere(jid, pages); bad = []
    for c, d in delta['removed']:
        if c in starts: bad.append(f'{c} would be removed, but the new document still lists it ({d[:60]})')
        elif c in anyw: bad.append(f'{c} would be removed, but the new document still mentions it; look at it ({d[:60]})')
    news = {r['c'] for r in new['rows'] if 'src' in r}        # announced in a newsletter, not printed in the schedule: compared with that newsletter at the end
    for c, d in delta['added']:
        if c not in starts and c not in anyw and c not in news: bad.append(f'{c} would be added, but the second reading does not find it ({d[:60]})')
    todo = {c for c, _ in delta['added']} | set(delta.get('changed', []))
    for r in new['rows']:
        if r['c'] not in todo or 'src' in r: continue
        page = pages[r['p'] - 1] if 0 < r['p'] <= len(pages) else ''
        texts = beside(jid, r['c'], page) or (around(jid, r['c'], page) if jid in NAMED else [])   # a sentence counts only for a code that has no line of its own there
        if not texts: bad.append(f'{r["c"]}: not found on PDF page {r["p"]}'); continue
        miss = min((printed_amounts(r, t) for t in texts), key=len)
        if miss: bad.append(f'{r["c"]} on PDF page {r["p"]}: {", ".join(miss)} not printed beside the code')
    told = [r for r in new['rows'] if 'src' in r and r['c'] in todo]
    if told: nn = newsletters(); bad += nn.disagree(told, new['meta'], new['secs'], letters or nn.letters())   # code, amount, specialty and source, in the newsletter itself
    return bad

squeeze = lambda s: re.sub(r'[^a-z0-9%$]', '', (s or '').lower().replace('\u2019', "'"))   # words only: spacing, dashes and line ends don't count
SHAPES = {'A9': r'[A-Z]\d', '9A': r'\d[A-Z]', '99': r'\d\d', 'AA': r'[A-Z]{2}'}
def explanations(jid, pdf, old, new):
    """Problems with a region's explanation codes (expl/<ID>.json): every code of the app begins a printed line, followed by exactly the wording
    that the app shows; every code printed that way is in the app; and no printed line is missing from the wording. So a code can only disappear
    when the document no longer prints it, and an explanation can't be cut short."""
    pages = raw_pages(pdf); pp = new['meta'].get('pages'); pages = pages[pp[0] - 1:pp[1]] if pp else pages; text = '\n'.join(pages); flat = squeeze(text); bad = []
    at = set(re.findall(r'^[ \t]*([A-Z0-9]{2})(?=\s)', text, re.M)); have = {i['c'] for i in new['items']}
    kinds = [rx for k, rx in SHAPES.items() if any(re.fullmatch(rx, c) for c in have | {i['c'] for i in old['items']})]
    for i in new['items']:
        parts = [p for t in (i['x'], i.get('a', '')) for p in t.split(NO_MAIL)]
        if i['c'] not in at or squeeze(i['c'] + parts[0]) not in flat: bad.append(f"explanation {i['c']}: its wording is not printed behind the code as shown")
        elif any(squeeze(p) not in flat for p in parts): bad.append(f"explanation {i['c']}: part of its wording is not printed as shown")
    bad += [f'explanation {c}: printed in the document, not in the list' for c in sorted(at - have) if any(re.fullmatch(rx, c) for rx in kinds)]
    return bad + [f'explanation {c}: this printed line is not in its wording: {l[:90]}' for c, l in unshown(pages, new['items'], kinds)]

NO_MAIL = '(e-mail address in the official document)'      # bulletins.no_contacts()
def unshown(pages, items, kinds):
    """(code, printed line) for every line behind a code that its wording in the app does not have. Not looked at: lines that stand on most
    pages (title, date, legend), headings, and what is printed between a heading and the next code."""
    shown = '|'.join(squeeze(i['c'] + i['x'] + i.get('a', '')) for i in items); heads = {squeeze(i.get('g', '')) for i in items if i.get('g')}; plain = lambda l: re.sub(r'\d+', '', squeeze(l))
    often = collections.Counter(k for p in pages for k in {plain(l) for l in p.split('\n')}); out = []; code = ''
    for l in (l.strip() for p in pages for l in p.split('\n')):
        body = squeeze(re.sub(r'\s(?:R|I|Q|R/Q)$', '', l)); m = re.match(r'([A-Z0-9]{2})(?=\s|$)', l)          # Manitoba prints the kind of action behind the text
        if m and any(re.fullmatch(rx, m.group(1)) for rx in kinds): code = m.group(1)
        elif squeeze(l) in heads: code = ''
        if code and body and body not in shown and often[plain(l)] <= len(pages) / 2 and '@' not in l: out.append((code, l))
    return out

REVIEWED = os.path.join(ROOT, 'scripts', 'reviewed.json')
def unreviewed(jid, edition, problems, path=REVIEWED):
    """The problems without those on a code that scripts/reviewed.json lists for this region and edition: somebody looked at that code in the
    official document and wrote down why the app is right. A finding is never passed over in any other way."""
    seen = read_json(path, {}).get(jid, {}).get(edition, {})
    return [p for p in problems if not any(re.match(rf'(?:explanation )?{re.escape(c)}(?![\w.])', p) for c in seen)]

def newsletters():
    spec = importlib.util.spec_from_file_location('nl_newsletters', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nl_newsletters.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def corrections(delta, printed_before):
    """Split delta['added'] into codes that are new in the official document and codes it already printed before (our reader had missed them)."""
    before = set(printed_before or ())
    return [x for x in delta['added'] if x[0] not in before], [x for x in delta['added'] if x[0] in before]

def read_json(path, other):
    if not os.path.exists(path): return other
    with open(path, encoding='utf-8') as f: return json.load(f)

NOTE = 'Codes that each official schedule lists, by the second reading (scripts/provinces/second_look.py). Used to tell a new code from one our reader had missed.'

def remember(jid, codes, path=PRINTED):
    """Keep the codes that a document lists (listed(), or Alberta's from alberta_second_look.py) for the comparison with the next edition."""
    j = {**read_json(path, {}), 'note': NOTE, jid: ' '.join(sorted(codes))}
    with open(path, 'w', encoding='utf-8') as f: json.dump({'note': j.pop('note'), **j}, f, indent=0, ensure_ascii=False); f.write('\n')

def before(jid, path=PRINTED):
    j = read_json(path, {})
    return set(j.get(jid, '').split()) if jid in j else None
