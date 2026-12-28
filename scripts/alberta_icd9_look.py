#!/usr/bin/env python3
"""A second, independent reading of Alberta's diagnosis codes, compared with site/data/icd9.json.

update-data.py reads the text that pdftotext makes of the PDF. This script shares no code with it: it reads the same PDF with another program (PyMuPDF), by the
place of every line on the page. It prints one line for each difference and nothing when both readings agree. It compares the codes and their order, the names, the
"Excludes" and "Includes" notes, the heading that each code stands under, and the number of codes with the total that the document prints on its last page.

  pip install pymupdf
  python3 scripts/alberta_icd9_look.py [--raw raw] [--data site/data]     exit code 1 when something doesn't agree
"""
import argparse, json, os, re, sys

CODE = re.compile(r'V?\d{2,3}(\.\d{1,2})?$')
SPAN = re.compile(r'\((V?)(\d{2,3})(?:-V?(\d{2,3}))?\)$')
TOTAL = re.compile(r'Total Alberta Health Diagnostic Codes:\s*([\d,]+)')
squeeze = lambda s: re.sub(r'[^a-z0-9%+.()-]', '', (s or '').lower())   # words, numbers and brackets: spacing and capitals don't count

def rows_of(page):
    """[(y, x, text), ...]: the lines of a page below its running head, top to bottom, x being the place of the first word."""
    out = []
    for y, x, t in sorted((w[1], w[0], w[4]) for w in page.get_text('words')):
        if out and abs(out[-1][0] - y) <= 3: out[-1][1].append((x, t))
        else: out.append((y, [(x, t)]))
    return [(y, min(r)[0], ' '.join(t for _, t in sorted(r))) for y, r in out if y > 60 and min(r)[0] > 40]

def covers(span, code):
    return bool(span) and span[0] == ('V' if code[0] == 'V' else '') and span[1] <= int(code.lstrip('V').split('.')[0]) <= span[2]

def read(doc):
    """code -> {name, note, heading}, in the order of the document, and the total it prints."""
    codes = {}; total = None; chapter = group = ''; span = None; cur = None; part = ''; note = started = False
    for page in doc:
        rows = rows_of(page)
        if not started: started = any(CODE.match(t.split()[0]) and 70 < x < 90 for _, x, t in rows) and rows[0][2].startswith('SUPPLEMENTARY CODES')
        if not started: continue
        for y, x, t in rows:
            m = TOTAL.search(t)
            if m: total = int(m.group(1).replace(',', '')); cur = None; continue
            capitals = '' if re.search('[a-z]', t.replace("(cont'd)", '')) else t.replace("(cont'd)", '').strip(); word = t.split()[0]
            titled = capitals and y < 92 and (x > 130 or re.match(r'[IVX]+\.\s', capitals)); lettered = re.search('[A-Z]{4}', capitals)
            if titled and lettered:      # the title of a chapter, centred at the top of a page; "OPEN WOUNDS (870-897)" only stands above two headings
                cur = None
                if not SPAN.search(capitals): chapter = re.sub(r'^[IVX]+\.\s+', '', capitals) if y < 80 else chapter + ' ' + capitals
            elif 110 < x < 124 and capitals and (lettered or part):      # a heading, on one or two lines
                part = (part + ' ' + capitals).strip(); whole = re.sub(r'\(\s*(\S+?)\s*-\s*(\S+?)\s*\)$', r'(\1-\2)', part); m = SPAN.search(whole); cur = None
                if m: group, span, part = whole, (m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))), ''
            elif 70 < x < 90 and CODE.match(word):
                cur = None if word in codes else word; note = False
                if cur: codes[word] = {'name': t[len(word):].strip(), 'note': '', 'heading': group if covers(span, word) else chapter}
            elif cur:
                note = note or t.startswith(('Excludes', 'Includes')); k = 'note' if note else 'name'
                have = codes[cur][k]; cut = have[-1:] == '-' and have[-2:-1].islower() and t[0].islower() and t.split()[0] not in ('and', 'or', 'to')      # a word over two lines: "adoles-" and "cence"
                codes[cur][k] = have[:-1] + t if cut else (have + ' ' + t).strip()
    return codes, total

def differences(codes, total, shown):
    out = []; app = {x['code']: x for x in shown}
    if not codes: return ['no diagnosis codes were read']
    if total != len(codes): out.append(f'the document counts {total} codes, this reading finds {len(codes)}')
    if len(shown) != len(app): out.append(f'the app lists {len(shown) - len(app)} codes twice')
    out += [f'{c}: printed ("{codes[c]["name"][:60]}"), not in the app' for c in codes if c not in app] + [f'{c}: in the app, not printed' for c in app if c not in codes]
    if [c for c in codes if c in app] != [c for c in app if c in codes]: out.append('the order of the codes differs')
    for c, o in codes.items():
        for what, key in (('name', 'desc'), ('note', 'excl'), ('heading', 'block')):
            if c in app and squeeze(o[what]) != squeeze(app[c].get(key)): out.append(f'{c}: {what} printed "{o[what][-110:]}", in the app "{(app[c].get(key) or "")[-110:]}"')
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--raw', default='raw'); ap.add_argument('--data', default=os.path.join('site', 'data')); a = ap.parse_args(argv)
    try: import pymupdf
    except ImportError: import fitz as pymupdf
    with open(os.path.join(a.raw, 'manifest.json'), encoding='utf-8') as f: pdf = os.path.join(a.raw, json.load(f)['icd9']['file'])
    with open(os.path.join(a.data, 'icd9.json'), encoding='utf-8') as f: shown = json.load(f)
    with pymupdf.open(pdf) as doc: out = differences(*read(doc), shown)
    for line in out: print(line)
    return 1 if out else 0

if __name__ == '__main__': sys.exit(main())
