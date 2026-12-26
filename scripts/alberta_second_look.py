#!/usr/bin/env python3
"""A second, independent reading of Alberta's official documents, compared with the data the app shows.

update-data.py reads the PDFs with pdftotext and builds site/data. This script shares no code with it: it reads the same PDFs with
another program (PyMuPDF), by the position of every word on the page, and then asks two questions:
  1. Is everything the app shows printed in the official documents? (amounts, categories, modifiers, wording, notes, rules, explanations)
  2. Is everything the documents print in the app? (every code, and every printed line of text)
It reads the medical lists. Codes of another list have that list's name in `list` and a second reading of their own, scripts/alberta_<name>_look.py.

  pip install pymupdf
  python3 scripts/alberta_second_look.py [--raw raw] [--data site/data]     exit code 1 when something doesn't agree
  --out file.json   also write the result for scripts/data-pipeline.py: the differences as sentences that begin with the code, the printed
                    lines that the app does not show, and every code that the price list and the procedure list print
"""
import argparse, collections, json, os, re, sys

CODE = re.compile(r'(\d{2}\.\d{1,2}[A-Z]{0,3}|[EFXY]\d{1,3}[A-Z]{0,2})$')
MONEY = re.compile(r'[\d,]+\.\d{2}$')
squeeze = lambda s: re.sub(r'[^a-z0-9%+]', '', (s or '').replace('\u2019', "'").lower())   # words only: spacing, dashes and dot leaders don't count

def rows_of(page):
    """[(y, [(x0, x1, word), ...]), ...]: the words of a page, line by line, without the large "Superseded" written across an old edition and
    without the label "Classification: Public", a block of its own in the corner at the foot."""
    out = []; words = [w for w in page.get_text('words') if w[3] - w[1] <= 20]
    label = {w[5] for w in words if w[0] < 25 and w[1] > page.rect.height - 34 and w[4].startswith('Cla')}
    for y, x0, x1, t in sorted((w[1], w[0], w[2], w[4]) for w in words if w[5] not in label):
        if out and abs(out[-1][0] - y) <= 3: out[-1][1].append((x0, x1, t))
        else: out.append((y, [(x0, x1, t)]))
    return [(y, sorted(r)) for y, r in out]

def price_list(doc):
    """code -> {base, cat, rows: [[type, code, explicit, action, amount, calls], ...]} and the lines that fit no column."""
    codes = collections.OrderedDict(); cur = last = None; odd = []
    for pn, page in enumerate(doc, 1):
        rows = rows_of(page); cur = last = None
        top = next((i for i, (y, r) in enumerate(rows) if y < 90 and 'Price List' in ' '.join(t for _, _, t in r)), None)   # some pages begin two lines lower than others
        if top is None: continue
        for y, r in rows[top + 1:]:
            txt = ' '.join(t for _, _, t in r)
            if set(txt) <= set('- '): cur = last = None; continue
            if txt.startswith('HSC BASE') or 'MODIFIER ---' in txt: continue
            col = lambda a, b: ' '.join(t for x0, _, t in r if a <= x0 < b)
            left = ''.join(t for x0, _, t in r if x0 < 98 and not t.startswith('('))
            money = [t for x0, _, t in r if 98 <= x0 < 155 and MONEY.match(t)]
            if CODE.match(left) and (money or "(cont'd)" in txt):
                if not money: cur = codes.get(left)
                else:
                    if left in codes: odd.append((pn, 'printed twice: ' + txt))
                    cur = codes[left] = {'base': float(money[0].replace(',', '')), 'cat': '', 'rows': [], 'page': pn}
                last = None
            elif left and cur: odd.append((pn, txt)); continue
            if cur is None: continue   # a heading or a remark between the codes: they are read from the procedure list
            cat = col(418, 460)
            if cat: cur['cat'] = cat if not cur['cat'] else cur['cat'] + ' ' + cat
            kind, code, action, amount = col(152, 178), col(178, 221), col(240, 374), col(374, 418)
            if kind:
                last = [kind, code, 1 if 'Y' in col(221, 240) else 0, action, amount, []]; cur['rows'].append(last)
            elif last and re.match(r'\d|MAX$', code): last[5].append([code, action, amount])
            elif code or action or amount: odd.append((pn, 'fits no column: ' + txt))
    return codes, odd

def procedure_amounts(doc):
    """code -> (benefit, visit mark, anaesthetic benefit), from the BASE and ANE columns of the procedure list."""
    out = collections.OrderedDict(); cur = None
    for page in doc:
        rows = rows_of(page)
        if 'Procedure List' not in ' '.join(t for y, r in rows if y < 90 for _, _, t in r): continue
        for y, r in rows:
            j = ''.join(t for x0, _, t in r if x0 < 100)   # the codes stand at 62, their wording at 101; "86.9 C" and "X 54A" are printed in two pieces
            if 55 < r[0][0] < 70 and CODE.match(j): cur = j
            tail = [(x0, t) for x0, _, t in r if x0 > 380 and (MONEY.match(t) or t in ('V', 'BY', 'ASSESS'))]
            while tail and tail[0][1] == 'V': tail.pop(0)   # "cranial nerve V"
            if not cur or cur in out or not tail or not (MONEY.match(tail[0][1]) or tail[0][1] == 'BY'): continue
            if any(re.match(r'[A-Za-z]{2}', t) and t not in ('BY', 'ASSESS') for x0, _, t in r if x0 > tail[0][0]): continue   # an amount inside a sentence
            nums = [float(t.replace(',', '')) for _, t in tail if MONEY.match(t)]
            by = tail[0][1] == 'BY'
            out[cur] = (None if by else nums[0], any(t == 'V' for _, t in tail), (nums[0] if by and nums else nums[1] if not by and len(nums) > 1 else None)); cur = None
    return out

FURNITURE = re.compile(r"Classification: Public$|^RG1\d\d\b|^ALBERTA HEALTH CARE INSURANCE PLAN\b|^Schedule of Medical Benefits$|^Generated \d{4}/|^EXPLANATORY CODES As of|\(cont'd\)$|^BASE ANE$|^Page \S+$")
def printed_lines(doc, first=0):
    """Every printed line without page furniture. A page of the procedure list repeats the open headings (and their notes) above its
    "BASE ANE" line; the last repeated line ends with "(cont'd)"."""
    for pn, page in enumerate(doc, 1):
        if pn <= first: continue
        lines = [' '.join(t for _, _, t in r) for y, r in rows_of(page)]
        k = lines.index('BASE ANE') if 'BASE ANE' in lines else 0
        again = [i for i in range(k) if lines[i].endswith("(cont'd)")]
        for txt in lines[again[-1] + 1 if again else 0:]:
            if not FURNITURE.search(txt): yield pn, txt

def missing_lines(doc, shown, first=0):
    """Printed lines whose words are nowhere in the app's text. The title page, the table of contents and the headings it lists are left out:
    the app groups by heading, but does not show one that has nothing under it."""
    lines = list(printed_lines(doc, first)); out = []; bare = lambda t: squeeze(re.sub(r'(\s?\.){2,}.*$', '', t))
    contents = {bare(t) for _, t in lines if re.search(r'(\s?\.){4,}\s*\d+$', t)} | {'tableofcontents'}
    for pn, txt in lines:
        words = squeeze(re.sub(r'(\s?\.){2,}.*$|(\s\.)?\s([\d,]+\.\d{2}|BY ASSESS)(\sV)?(\s[\d,]+\.\d{2})?$', '', txt))   # without the dot leader and the amounts
        if len(words) > 3 and words not in shown and bare(txt) not in contents: out.append((pn, txt))
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument('--raw', default=os.path.join(root, 'raw')); ap.add_argument('--data', default=os.path.join(root, 'site', 'data')); ap.add_argument('--out')
    a = ap.parse_args(argv)
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    man = json.load(open(os.path.join(a.raw, 'manifest.json')))
    doc = {r['key']: pymupdf.open(os.path.join(a.raw, r['file'])) for r in man['somb']['resources']}
    data = lambda n: json.load(open(os.path.join(a.data, n), encoding='utf-8'))
    codes = {c['code']: c for c in data('codes.json') if not c.get('list')}; meta = data('meta.json'); bad = []
    # 1. price list: codes, amounts, categories, modifiers, calls
    price, odd = price_list(doc['price'])
    bad += [('price list, line that could not be read', o) for o in odd]
    bad += [('only in the price list', c) for c in price if c not in codes] + [('not in the price list', c) for c, x in codes.items() if c not in price and not x.get('notInPriceList')]
    rows = calls = rates = 0
    for c, p in price.items():
        x = codes.get(c)
        if not x: continue
        if (p['base'] or None) != (x.get('base') or None): bad.append(('amount', c, p['base'], x.get('base')))
        if p['cat'] != x.get('cat', ''): bad.append(('category', c, p['cat'], x.get('cat')))
        mine = [r for r in p['rows'] if r[0] != 'SKLL']; theirs = [m[:5] + [m[5] or []] for m in x.get('mods', [])]
        if mine != theirs: bad.append(('modifiers', c, [r for r in mine if r not in theirs][:3], [r for r in theirs if r not in mine][:3]))
        skill = {r[1]: r[4] for r in p['rows'] if r[0] == 'SKLL'}
        if skill != x.get('skill', {}): bad.append(('specialty rates', c, sorted(set(skill.items()) ^ set(x.get('skill', {}).items()))[:4]))
        rows += len(mine); calls += sum(len(r[5]) for r in mine); rates += len(skill)
    # 2. procedure list: both amount columns and the visit mark
    amounts = procedure_amounts(doc['procedure'])
    bad += [('procedure list, code without amount', c) for c, x in codes.items() if c not in amounts] + [('only in the procedure list', c) for c in amounts if c not in codes]
    for c, (base, visit, ane) in amounts.items():
        x = codes.get(c)
        if x and ((base or None) != (x.get('base') or None) or visit != bool(x.get('visit')) or ane != x.get('ane')): bad.append(('procedure list amounts', c, (base, visit, ane), (x.get('base'), bool(x.get('visit')), x.get('ane'))))
    # 3. wording: what the app shows is printed, and what is printed is in the app
    whole = {k: squeeze(' '.join(t for _, t in printed_lines(d))) for k, d in doc.items()}
    for c, x in codes.items():
        for part in x.get('desc', '').split(' \u2014 '):
            for piece in ([part] if squeeze(part) in whole['procedure'] else part.split(' - ') if c[0].isalpha() else part.split(', ')):
                if squeeze(piece) not in whole['procedure']: bad.append(('wording not printed', c, piece))
        if squeeze(x.get('notes')) not in whole['procedure']: bad.append(('note not printed as shown', c, x['notes'][:120]))
    said = [c + ' ' + p for c, x in codes.items() for p in x['desc'].split(' \u2014 ')] + [x.get('notes', '') for x in codes.values()] + [' '.join(v) for v in meta.get('headingNotes', {}).values()]
    said += [x.get(k, '') for x in codes.values() for k in ('section', 'chapter', 'sub', 'group')]
    first = next(i for i, page in enumerate(doc['procedure']) if re.search(r'I\.\s+CERTAIN DIAGNOSTIC', page.get_text()) and 'TABLE OF CONTENTS' not in page.get_text())
    lost = {'procedure list': missing_lines(doc['procedure'], squeeze(' '.join(said)), first)}
    for key, name, file, text in (('rules', 'governing rules', 'rules.json', lambda r: r['id'] + ' ' + r['text']), ('explanatory', 'explanatory codes', 'explanatory.json', lambda e: ' '.join(str(e.get(k) or '') for k in ('group', 'code', 'title', 'text')))):
        items = data(file)
        for it in items:
            if squeeze(it['text']) not in whole[key]: bad.append((name + ', text not printed as shown', it.get('id') or it.get('code'), it['text'][:120]))
        lost[name] = missing_lines(doc[key], squeeze(' '.join(text(it) for it in items)), 1)
    print(f"codes {len(price)} ({sum(c[0].isalpha() for c in price)} with a letter first), modifier rows {rows}, call rows {calls}, specialty rates {rates}, procedure list amounts {len(amounts)}")
    for name, lines in lost.items():
        print(f'{name}: {len(lines)} printed lines not found in the app'); [print('   p.', *l) for l in lines[:60]]
    print(len(bad), 'differences'); [print('  ', *b) for b in bad[:80]]
    if a.out:
        said = lambda b: f"{b[1]}: {b[0]}" + (f" ({'; '.join(str(x)[:160] for x in b[2:])})" if len(b) > 2 else '')
        with open(a.out, 'w', encoding='utf-8') as f: json.dump({'differences': [said(b) for b in bad], 'lost': {k: [f'p. {pn}: {t}' for pn, t in v] for k, v in lost.items()}, 'printed': sorted(set(price) | set(amounts))}, f, indent=1, ensure_ascii=False)
    return 1 if bad else 0

if __name__ == '__main__': sys.exit(main())
