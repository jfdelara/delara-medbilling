#!/usr/bin/env python3
"""The second, independent reading. No removed code, changed amount or new code is published on the word of one reader.

The readers that build the app's lists (update-data.py, sk.py, mb.py, nl.py, nt.py, yt.py) work from the position of words on the page. This one
uses a different reading of the same official document (`pdftotext -raw`, the order in which the text was written into the PDF), shares no code
with them, and asks simple questions:

  removed   the code must not be printed anywhere in the new document
  new       the code must be printed in the new document, and must not have been printed in the old one (that would be a code our reader had missed)
  amounts   every amount in the app for a new or changed code must be printed beside that code, on the page the app names

What the previous edition printed is kept in data-printed.json, because the old PDFs are not stored. Alberta's price list also has a complete
second reading of every base rate, specialty rate and modifier (alberta_price.py)."""
import json, os, re, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PRINTED = os.path.join(ROOT, 'data-printed.json')
CODE = {'AB': r'\d{2}\.\d{1,2} ?[A-Z]{0,3}', 'MB': r'\d{4}', 'SK': r'\d{1,3}[A-Z]', 'NL': r'\d{2,6}', 'NT': r'[A-Z]{2,3}-?\d{3}[A-Z]{0,2}', 'YT': r'\d{4,6}'}
MARKS = r'(?:\(\+\)|[*T+])?[ \t]*'           # printed before some codes: (+) in the Northwest Territories, T or * in Yukon
AMOUNTS = ('f', 'fp', 'sp', 'gp', 'ref', 'nr', 'tec', 'pro', 'int', 'tot', 'as')
WORDS = {'BR': ('By Report', 'By report', 'BY REPORT'), 'FS': ('F/S',), 'IC': ('I.C.', 'IC'), 'NC': ('NC', 'N/C')}

def raw_pages(pdf, jid=''):
    t = subprocess.run(['pdftotext', '-raw', pdf, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    if jid == 'NT': t = re.sub(r'\b([A-Z]{2,3})[ \t]*-\s*(\d{3}[A-Z]{0,2})\b', r'\1-\2', t)   # "OB-" at a line end, "021A" on the next line
    return t.split('\f')

def tidy(code): return re.sub(r'\s', '', code)

def at_start(jid, pages):
    """Codes that begin a line: how every schedule prints the codes it lists."""
    rx = re.compile(r'^[ \t]*' + MARKS + r'(' + CODE[jid] + r')\*?(?![\w,/-]|\.\d)', re.M)
    return {tidy(m) for p in pages for m in rx.findall(p)}

def anywhere(jid, pages):
    rx = re.compile(r'(?<![\w.,$/-])(' + CODE[jid] + r')\*?(?![\w]|[.,]\d)')
    return {tidy(m) for p in pages for m in rx.findall(p)}

def money(v):
    """The ways an amount in the app can be printed."""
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

def printed_amounts(row, text):
    """The amounts of one row of the app that are NOT printed in text."""
    miss = []
    for k in AMOUNTS:
        if k not in row or row[k] is None: continue
        # the dots of a leader ("Visit......61.43") may touch the amount; a digit, or a digit and its point or comma, may not
        if not any(re.search(r'(?<!\d)(?<!\d[.,])' + re.escape(w) + r'(?!\d)', text) for w in money(row[k])): miss.append(f'{k}={row[k]}')
    return miss

def check(jid, pdf, old, new, delta, printed_before=None):
    """Problems (a list of sentences) with a region's change: old/new = prov/<ID>.json contents, delta = edition_changes.diff() plus 'changed' codes.
    An empty list means that the second reading agrees with every addition, removal and changed amount."""
    pages = raw_pages(pdf, jid); starts, anyw = at_start(jid, pages), anywhere(jid, pages); bad = []
    for c, d in delta['removed']:
        if c in starts: bad.append(f'{c} would be removed, but the new document still lists it ({d[:60]})')
        elif c in anyw: bad.append(f'{c} would be removed, but the new document still mentions it; look at it ({d[:60]})')
    for c, d in delta['added']:
        if c not in starts and c not in anyw: bad.append(f'{c} would be added, but the second reading does not find it ({d[:60]})')
    todo = {c for c, _ in delta['added']} | set(delta.get('changed', []))
    for r in new['rows']:
        if r['c'] not in todo: continue
        texts = beside(jid, r['c'], pages[r['p'] - 1]) if 0 < r['p'] <= len(pages) else []
        if not texts: bad.append(f'{r["c"]}: not found on PDF page {r["p"]}'); continue
        miss = min((printed_amounts(r, t) for t in texts), key=len)
        if miss: bad.append(f'{r["c"]} on PDF page {r["p"]}: {", ".join(miss)} not printed beside the code')
    return bad

def corrections(delta, printed_before):
    """Split delta['added'] into codes that are new in the official document and codes it already printed before (our reader had missed them)."""
    before = set(printed_before or ())
    return [x for x in delta['added'] if x[0] not in before], [x for x in delta['added'] if x[0] in before]

def read_json(path, other):
    if not os.path.exists(path): return other
    with open(path, encoding='utf-8') as f: return json.load(f)

def remember(jid, pages, path=PRINTED):
    j = read_json(path, {'note': 'Codes that begin a line in each official schedule, by the second reading (scripts/provinces/second_look.py). Used to tell a new code from one our reader had missed.'})
    j[jid] = ' '.join(sorted(at_start(jid, pages)))
    with open(path, 'w', encoding='utf-8') as f: json.dump(j, f, indent=0); f.write('\n')

def before(jid, path=PRINTED):
    j = read_json(path, {})
    return set(j.get(jid, '').split()) if jid in j else None
