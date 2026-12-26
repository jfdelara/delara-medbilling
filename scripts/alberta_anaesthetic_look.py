#!/usr/bin/env python3
"""A second, independent reading of Alberta's three schedules of anaesthetic rates (dentistry, podiatry, podiatric surgery), compared with the app.

update-data.py and alberta_anaesthetic.py read the text that pdftotext makes of the six PDFs. This script shares no code with them: it reads the same files with
another program (PyMuPDF), by the place of every word on the page. It prints one line for each difference, beginning with the code, and nothing when both
readings agree. It compares, in both directions:
  - the codes: printed but not in the app, in the app but not printed;
  - the anaesthetist's amount in the price list and in the procedure list, "By Assess", the category, and every modifier with its action, amount and calls;
  - the wording, the notes and the headings of every code, and every printed line of the procedure lists.

  pip install pymupdf
  python3 scripts/alberta_anaesthetic_look.py [--raw raw] [--data site/data]     exit code 1 when something doesn't agree
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from alberta_second_look import price_list, rows_of, squeeze

LISTS = ('anaes_dental', 'anaes_podiatry', 'anaes_podiatric')
CODE = re.compile(r'\d{2}\.\d{1,2}[A-Z]{0,3}$')
MONEY = re.compile(r'[\d,]+\.\d{2}$')
number = lambda t: float(t.replace(',', ''))

def lines_of(doc):
    """(page number, [(x, word), ...], [amount words]) for every line below the running head; the lines that a page repeats from the page before are left out."""
    for page in doc:
        # "By AssessRG111": in April 2026 the head of an empty page stood on the last line of a list
        rows = [(y, [(x, re.sub(r'(?<=\w)RG111$', '', t)) for x, _, t in r]) for y, r in rows_of(page)]; text = lambda r: ' '.join(t for _, t in r)
        top = next((i for i, (y, r) in enumerate(rows) if y < 90 and 'Procedure List' in text(r)), None)
        head = '' if top is None else ' '.join(text(r) for _, r in rows[:top + 1])
        if not re.search(r'Page \d+', head): continue
        rows = [r for y, r in rows[top + 1:]]
        if text(rows[0]) == 'TABLE OF CONTENTS': continue
        ruler = next(i for i, r in enumerate(rows) if text(r) == 'BASE ANE'); again = [i for i in range(ruler) if text(rows[i]).endswith("(cont'd)")]
        last = again[-1] + 1 if again else 0
        # the second line of a repeated heading: it starts in small letters, in the column of the heading's words
        while again and last < ruler and re.match('[a-z]|That$', rows[last][0][1]): last += 1
        for i, r in enumerate(rows):
            if i < last or i == ruler or text(r).startswith('Alberta Health Care Insurance Plan'): continue
            yield page.number + 1, [(x, t) for x, t in r if not set(t) <= {'.'} and not (x > 495 and (MONEY.match(t) or t in ('By', 'Assess', 'BY', 'ASSESS')))], [t for x, t in r if x > 495 and (MONEY.match(t) or t.lower() in ('by', 'assess'))]

def procedure_list(doc):
    """code -> {text, note, amount, assess, at: the headings above it, page}, and every printed line."""
    codes = {}; at = {}; cur = head = None; printed = []; where = 'text'
    for page, words, amounts in lines_of(doc):
        if not words and not amounts: continue
        x = words[0][0] if words else 999; text = ' '.join(t for _, t in words).rstrip(' .'); left = ''.join(t for a, t in words if a < 100)
        n = words[0][1] if words and x < 60 and re.match(r'\d{2}(?:\.\d{1,2})?$', words[0][1]) else ''   # 98 a chapter, 98.1 a heading, 98.12 a heading below it
        printed.append((page, text, n))
        if 60 < x < 70 and CODE.match(left):
            cur = codes[left] = {'text': ' '.join(t for a, t in words if a >= 100), 'note': '', 'amount': None, 'assess': False, 'at': dict(at), 'page': page}; where = 'text'; head = None
        elif n:
            at = {k: v for k, v in at.items() if k == 'section' or k != 'small' and len(k) < len(n)}
            head = at[n] = {'name': text[len(n):].strip(), 'note': ''}; cur = None; where = 'name'
        elif x > 90 and re.match(r'[IVX]+\.$', words[0][1]) and text.isupper(): at = {'section': {'name': text, 'note': ''}}; head = at['section']; cur = None; where = 'name'
        elif text.startswith('NOTE'):
            target = cur or head; where = 'note'; target['note'] = (target['note'] + ' ' + re.sub(r'^NOTE:?', '', text)).strip()
        elif where == 'note' and x > 90: target['note'] += ' ' + text
        elif where == 'name' and x < 125 and (text[:1].islower() or text.startswith('That ') or text.isupper() and head['name'].isupper()): head['name'] += ' ' + text
        elif cur and x >= 100: cur['text'] += ' ' + text
        else: at['small'] = head = {'name': text, 'note': ''}; cur = None; where = 'name'
        if amounts and cur:
            if amounts[0].lower() == 'by': cur['assess'] = True
            else: cur['amount'] = number(amounts[0])
    return codes, printed

def differences(which, price, procedures, printed, app, notes):
    """The differences of one list. app: its codes in site/data/codes.json; notes: the notes under headings (meta.json)."""
    out = []; same = lambda a, b: squeeze(a) == squeeze(b)
    for c in price:
        if c not in procedures: out.append(f'{c}: in the price list, not in the procedure list ({which})')
        if c not in app: out.append(f'{c}: printed in the price list, not in the app ({which})')
    out += [f'{c}: printed in the procedure list, not in the app ({which})' for c in procedures if c not in app and c not in price]
    out += [f'{c}: in the app, not printed ({which})' for c in app if c not in price or c not in procedures]
    for c, x in app.items():
        if c not in price or c not in procedures: continue
        p, q = price[c], procedures[c]; say = lambda what, a, b: out.append(f'{c}: {what}: printed {a!r}, in the app {b!r}')
        ane = next((number(r[4]) for r in p['rows'] if r[0] == 'ROLE' and r[1] == 'ANE'), None)
        if ane != x.get('ane'): say('amount in the price list', ane, x.get('ane'))
        if q['amount'] != x.get('ane'): say('amount in the procedure list', q['amount'], x.get('ane'))
        if p['base'] or 'base' in x: say('base rate', p['base'], x.get('base'))
        if q['assess'] != bool(x.get('byAssess')): say('By Assess', q['assess'], bool(x.get('byAssess')))
        if p['cat'] != x.get('cat', ''): say('category', p['cat'], x.get('cat', ''))
        mine = [m[:5] + [m[5] or []] for m in x.get('mods', [])]
        if p['rows'] != mine: say('modifiers', [r for r in p['rows'] if r not in mine][:2] or 'another order', [r for r in mine if r not in p['rows']][:2])
        own, _, place = x['desc'].split(': ', 1)[1].partition(' \u2014 ')
        if not same(own, re.sub(r'(?i)for each layer or unit, refer to price list', '', q['text'])): say('wording', q['text'], own)
        remark = ' '.join(re.findall(r'(?i)for each layer or unit, refer to price list', q['text']))   # printed without "NOTE:"
        if not same(remark + q['note'], x.get('notes', '')): say('note', q['note'][-120:], x.get('notes', '')[-120:])
        heads = {k: h for k, h in q['at'].items() if k in ('section', 'small') or c.startswith(k)}
        if place and not any(same(place, h['name']) for h in heads.values()): say('heading in the wording', [h['name'] for h in heads.values()][-2:], place)
        shown = [x.get(k, '') for k in ('section', 'chapter', 'sub', 'group')]; want = {k + h['name'] if k not in ('section', 'small') else h['name'] for k, h in heads.items()}
        if {squeeze(w) for w in want} != {squeeze(t) for s in shown for t in s.split(' \u203a ') if t}: say('headings', sorted(want), shown)
        under = [h['note'] for h in heads.values() if h['note']]
        if [squeeze(n) for n in under] != [squeeze(notes[k][1]) for k in x.get('hn', [])]: say('notes under the headings', under, x.get('hn', []))
        extra = set(re.findall(r'[a-z0-9]+', x.get('short', '').lower())) - set(re.findall(r'[a-z0-9]+', x['desc'].lower()))
        if extra or not x.get('short'): say('short name', x['desc'], x.get('short'))
    text = squeeze(' '.join([c + ' ' + t for c, x in app.items() for t in x['desc'].split(': ', 1)[1].split(' \u2014 ')] + [x.get('notes', '') for x in app.values()] + [' '.join(n) for n in notes.values()]
                            + [x.get(k, '') for x in app.values() for k in ('section', 'chapter', 'sub', 'group')]))
    # a heading that no code below it belongs to is a misprint of the list ("93.03" stands over 98.03PA) and is not shown
    lost = [(page, t) for page, t in ((page, re.sub(r'^NOTE:?', '', t)) for page, t, n in printed if not n or any(c.startswith(n) for c in procedures)) if len(squeeze(t)) > 3 and squeeze(t) not in text]
    out += [f'page {page} of the procedure list ({which}): a printed line is not in the app: {t}' for page, t in lost]
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--raw', default='raw'); ap.add_argument('--data', default=os.path.join('site', 'data')); a = ap.parse_args(argv)
    try: import pymupdf
    except ImportError: import fitz as pymupdf
    load = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
    files = {r['key']: os.path.join(a.raw, r['file']) for r in load(a.raw, 'manifest.json')['somb']['resources']}
    codes = load(a.data, 'codes.json'); notes = load(a.data, 'meta.json').get('headingNotes', {}); out = []
    if len({c['code'] for c in codes}) != len(codes): out.append('a code is in the app twice')
    for which in LISTS:
        app = {c['code']: c for c in codes if c.get('list') == which}
        if not (which + '_price' in files and which + '_procedure' in files):
            print(f'AB: the files of {which} are not in this edition: its {len(app)} codes were not read a second time', file=sys.stderr); continue
        with pymupdf.open(files[which + '_price']) as doc: price, odd = price_list(doc)
        with pymupdf.open(files[which + '_procedure']) as doc: procedures, printed = procedure_list(doc)
        if not price or not procedures: out.append(f'{which}: no codes were read')
        out += [f'page {p} of the price list ({which}): a line fits no column: {t}' for p, t in odd]
        out += differences(which, price, procedures, printed, app, {k: v for k, v in notes.items() if k.startswith(which + ' ')})
    for line in out: print(line)
    return 1 if out else 0

if __name__ == '__main__': sys.exit(main())
