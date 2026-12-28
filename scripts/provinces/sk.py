#!/usr/bin/env python3
"""Saskatchewan Payment Schedule for Insured Services Provided by a Physician -> rows.

The schedule is one long set of tables. `pdftohtml -xml` returns their cells in the order in which they were written (code, description, amounts), each
with its place on the page and whether it is bold, so every description is read whole, also when its cell has several lines or is split in columns
("Surcharge -- | first patient seen | 5:00 p.m. to Midnight (Fri - Sun)"). Amounts belong to the column heading printed above them (Specialist /
General Practitioner, Referred / Not referred, Technical / Interpretation / Total, Class, Anes)."""
import html, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sk_heads  # noqa: E402
import sk_notes  # noqa: E402
from oneline import on  # noqa: E402
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PDF = os.path.join(ROOT, 'raw', 'provinces', 'sk_payment_schedule_2026-10-01.pdf')
FIRST = 60                                     # pages before the list of insured services (preamble, assessment rules, explanatory codes)
CODE = re.compile(r'^\d{1,4}[A-Z]$')
MARKS = '#*†@^+'                               # a condition printed under the table ("@ Payment approved for a physician with ...")
MONEY = re.compile(r'^\$?(\d[\d,]*\.\d{1,2})([' + re.escape(MARKS) + r']*)$')
REPORT = re.compile(r'^(?:By report|(See \d+[A-Z])) ?([' + re.escape(MARKS) + r']*)$', re.I)
SHARE = re.compile(r'^(\d+%|\d/\d) of\b')      # "30% of Decompression", "1/3 of First Surgeons Claim"
ADD = re.compile(r'\badd (\d+%)')              # "b) add 50% of the amount payable for the procedure done"
SEGMENT = re.compile(r'<text top="(-?\d+)" left="(-?\d+)" width="(-?\d+)" height="\d+" font="\d+">(.*?)</text>', re.S)
ITEM = re.compile(r'^(?:\d{1,2}[.)]|[a-z]\)|[ivx]+[.)]|\([a-z0-9]\)|•|[#*†@^]+)$')     # the cell in front of a listed note
NOTE = re.compile(r'^(?:\d{1,2}[.)] |[a-z]\) |[#*†@^]+ |Notes?\b|NOTES?\b)')
RIGHT = 330                                    # descriptions begin left of this, headings of the amount columns right of it
HEADS = {'Specialist', 'General', 'Practitioner', 'Class', 'Anes', 'Referred', 'Not', 'referred', 'Unreferred/', 'By', 'entitlement', 'Entitlement', 'Technical', 'Technical*',
         'Interpretation', 'Component', 'Component*', '&', 'in', 'Surgery', 'Orthopedic', 'Anesthesia', 'Diagnostic', 'Radiology', 'Pathology'}


def cells(pdf):
    """Every page as a list of (x, y, width, bold, text), in the order written. pdftohtml joins neighbouring cells with two spaces: they are split again."""
    x = subprocess.run(['pdftohtml', '-xml', '-i', '-zoom', '1', '-stdout', pdf], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    out = []
    for page in x.split('<page ')[1:]:
        found = []
        for top, left, width, s in SEGMENT.findall(page):
            y, bold, t = int(top), '<b>' in s, html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\uf0a7', '•')          # the mark of a list, from a type with signs of its own
            if not 45 <= y <= 745: continue                       # running title, date and page number
            if not t.strip(): found.append((int(left), y, int(width), bold, '')); continue
            for m in re.finditer(r'\S+(?: \S+)*', t):
                w = int(width) / len(t)
                found.append((int(left) + w * m.start(), y, w * (m.end() - m.start()), bold, m.group()))
        out.append(found)
    return out


def table(page):
    """The rows of a page. Each begins in the column of the codes, with a code or with an empty cell."""
    rows = []
    for x, y, w, b, t in page:
        code = t if x < 76 and CODE.match(t) else ''
        if code or not rows or (x < 76 and not t and rows[-1]['cells']) or t and beneath(rows[-1], x, y, b, t, page): rows.append({'c': code, 'y': y, 'cells': []})     # an empty line below a code is not a row
        if t == 'r' and rows[-1]['cells'] and rows[-1]['cells'][-1][4] == 'Practitione': rows[-1]['cells'][-1] = rows[-1]['cells'][-1][:4] + ('Practitioner',)
        elif t and not code: rows[-1]['cells'].append((x, y, w, b, t))
    return [r for r in rows if r['c'] or r['cells']]


def beneath(row, x, y, b, t, page):
    """Does this cell begin a row of its own although no empty cell stands in front of it? What is written after the amounts of a code, on a lower line (the remarks
    below 198A), and a bold line that stands alone below plain text ("Head" below the headings of the amount columns)."""
    above = row['cells'][-1] if row['cells'] else None
    if not above or x > 130 or y < above[1] + 8: return False
    if row['c'] and any(c[0] > RIGHT and (MONEY.match(c[4]) or REPORT.match(c[4]) or SHARE.match(c[4])) for c in row['cells']): return True
    return b and not above[3] and not t.endswith(':') and not NOTE.match(t) and not ITEM.match(t) and not any(q[4] and abs(q[1] - y) < 4 and q[0] != x for q in page)


def columns(row):
    """The headings of the amount columns -> [(centre, field)], [] when the row has none, None when the row is not a heading."""
    right = [c for c in row['cells'] if c[0] > RIGHT]
    if row['c'] or not right or any(w not in HEADS for c in right for w in c[4].split()): return None
    out, before = [], ''
    for x, y, w, b, t in right:
        mid = x + w / 2
        if t in ('Class', 'Anes'): out.append((mid, 'cls' if t == 'Class' else 'an'))
        elif t == 'Specialist': out.append((mid, 'sp'))
        elif t == 'Practitioner': out.append((mid, 'gp'))
        elif t in ('Not Referred', 'Not referred') or before == 'Not': out.append((mid, 'nr'))
        elif t == 'Referred': out.append((mid, 'ref'))
        elif t in ('By entitlement', 'By Entitlement'): out.append((mid, 'nr'))
        elif t.startswith('Component'): out.append((mid, 'tot' if before.startswith('Technical* & ') else 'tec' if before.startswith('Technical') else 'int')); t = ''
        before = (before + ' ' + t).strip() if before.startswith('Technical* &') and t else t
    return out


def join(parts):
    """The lines of a cell as one text; a word divided at a line end is put together again ("non-" + "viable")."""
    out = ''
    for t in parts:
        if not out or re.match(r'[,;:.)]', t) or out.endswith('('): out += t
        else: out = on(out, t)
    out = re.sub(r'\b(\d+) (st|nd|rd|th)\b', r'\1\2', re.sub(r'\s+', ' ', out)).strip()             # "1 | st | level": raised letters are a cell of their own
    return re.sub(r'(repeat surgical) l$', r'\1 rule', out)                                       # the cell cuts the word off after its first line


def spaced(t):
    """ "S E C T I ON | A – General Services" -> "Section A – General Services" """
    m = re.match(r'^S ?E ?C ?T ?I ?O ?N ?([A-Z]) ?[–-] ?(.+)$', t)
    return f'Section {m.group(1)} – {m.group(2).strip(" *")}' if m else ''


def amounts(row, cols):
    """Reads the amount cells of a row. Returns the values, the cells before them (the description) and the words of a share ("30% of fusion")."""
    v, words, share, seen = {}, [], [], False
    fees, rest = [c for c in cols if c[1] not in ('cls', 'an')], any(c[1] in ('cls', 'an') for c in cols)
    for x, y, w, b, t in row['cells']:
        mid, m, said = x + w / 2, MONEY.match(t), REPORT.match(t)
        if x > RIGHT and (m or said):
            seen = True; value, mark = (float(m.group(1).replace(',', '')), m.group(2)) if m else (said.group(1) or 'BR', said.group(2))
            if mark: v.setdefault('mk', mark)
            near = min(fees, key=lambda c: abs(c[0] - mid)) if fees else None
            key = near[1] if near and abs(near[0] - mid) < 32 else 'f'
            if key in v and said and not mark: v['both'] = t; continue       # 68E: "$294.50 BY REPORT"
            if key in v: raise SystemExit(f'SK: two amounts in one column, {row["c"]}: {v} {t}')
            v[key] = value
        elif x > RIGHT and (SHARE.match(t) or share):
            seen = True; share.append(t.rstrip(MARKS + ' '))
            if t[-1] in MARKS: v['mk'] = t[-1]
        elif x > RIGHT and seen and set(t) <= set(MARKS): v.setdefault('mk', t)
        elif x > 380 and re.match(r'^(?:D|0|10|42|L|M|H|LB)$', t) and (seen or rest):
            seen = True; v['an' if t in ('L', 'M', 'H', 'LB') else 'cls'] = t
        elif not seen: words.append((x, y, b, t))
    return v, words, join(share)


# Names that say nothing without the heading they are printed under ("Clavicle", "One surgeon", "Day 1 -- per diem"). Every line that begins with a
# dash gets the line above it by itself; these do not begin with one.
UNDER = {c + letter for letter, codes in {
    'A': '790 791 796 797', 'D': '278 279 281 282', 'H': '100 101 335 336 337 338 339 400 401 402 403 404 410 411 412 413 414 420 421 422 423 424',
    'K': '278 279 503 504 505 506 507 508 514 714 515 516 517 523 723 524 525 526 527 528 573 574 575 576 577 590 593',
    'L': '568 668 768 460 461 169 462 463 464 188 469 470 471 472 473 701 702 703',
    'N': '290 291', 'M': '40 44 48 49 50 56 57 58 59 60 64 68 350 351 352 360 361 362 363 364 365 366 367 690 693 698 700 701 702', 'R': '300 301 311'}.items() for c in codes.split()}
# Lines with a dash that are printed below another code but belong to the heading above both ("1st level", then "-- each additional level").
HEADING = {'591K', '592K', '594K', '33M', '691M', '692M', '694M', '695M'}
# The same lines are printed under two headings ("Posterior Decompression – Cervical and Thoracic", "... – Lumbar"): the name takes in both levels.
BOTH = {'534K', '535K', '536K', '537K', '538K', '546K', '547K', '548K', '549K'}
# Printed after such lines but still under their heading; any other code after them is not ("Donor nephrectomy: One surgeon, Two surgeons", then "Renal perfusion").
STILL = {'226A', '189L', '474L', '109N', '283D'}
REMARK = re.compile(r'^(?:Billed|Billable|Physician-in-Charge|For |Payable|Payment|Only |Not |May |Fee codes|Includes?\b|Also |See |\((?:Note|Considered))')
# Remarks about the codes that follow them, not about the code above.
AHEAD = re.compile(r'^(?:For billing of technical component|The following codes are|Only one of the codes below|For the purpose of fusion|Surcharges –|Counselling -- individual or family Per )')
SENTENCE = re.compile(r'\b(?:is|are|may|must|will|can|cannot|should|payable|billable|billed|billing|insured|uninsured|paid)\b', re.I)


def behind(words, text):
    """Where in a line the text behind its heading begins: "Hospital Care | Hospital care is billable by the physician ...". None: nowhere."""
    plain = next((i for i, w in enumerate(words) if not w[2]), len(words))
    return next((i for i, w in enumerate(words) if i and (ITEM.match(w[3]) or i == plain and re.match('[A-Z]', w[3]) and (len(text) > 170 or text.endswith('.')))), None)


def heading(words, text):
    """A line in bold that names a group of services (not a remark: "Billed in units of 15 minutes each", "... are uninsured.")."""
    if not words[0][2] or words[0][0] > 130 or NOTE.match(text) or ITEM.match(words[0][3]) or REMARK.match(text): return ''
    note = behind(words, text)
    if note: text = join(t for *_, t in words[:note])
    if len(text) > 170 or text.endswith('.') or text.endswith(':') and not re.match(r'(?:Procedures|.*includes):$', text): return ''
    return name(text)


def name(text):
    return re.sub(r'\s*(?:[–-]+ includes|\(\d+[A-Z][ -]+\d+[A-Z]\))$', '', text.rstrip('.:').strip()).strip()


def sentence(text):
    """The first sentence of a text."""
    return re.split(r'(?<=[A-Za-z)][A-Za-z)])(?<!e\.g)(?<!i\.e)\. (?=[A-Z])', text)[0]


def parent(text):
    """A line that is not a code as the first part of the names below it, '' for a remark in the form of a sentence."""
    first = sentence(text)
    if REMARK.match(text) or ' is defined as ' in text or SENTENCE.search(first) and (first != text or text.endswith(('.', ':'))): return ''
    return name(first)


def menu(words):
    """The items of a list in several columns, one column after the other: "- Albumin - Ammonia - Amylase". """
    left = [x for x, *_ in words]
    return ' '.join(('- ' if left.count(x) > 2 else '') + t for x, *_, t in words)


def crossed(words):
    """A table with a cross under each head that applies, head by head: "Long: Clavicle, Humerus, ... Short: Metacarpals, ..."."""
    names = {y: t for x, y, _, t in words if x < 130}; heads = [(x, t) for x, y, _, t in words if x > 130 and y not in names]; under = {t: [] for _, t in heads}
    for x, y, _, t in words:
        if t == 'X': under[min(heads, key=lambda h: abs(h[0] - x))[1]].append(names[y])
    return ' '.join(f'{head}: {", ".join(those)}.' for head, those in under.items())


def conditions(page):
    """The conditions printed on a page: {mark: [text]}."""
    out, marks, goes_on = {}, [], False
    for row in table(page):
        first = row['cells'][0] if row['cells'] else (0, 0, 0, False, '')
        goes_on = goes_on and not row['c'] and not first[3] and first[4][:1] not in MARKS
        if goes_on: marks[-1][2].extend(c[4] for c in row['cells']); continue          # "... with approved training/qualifications in:", then the list
        marks, last = [m for m in marks if not m[2]], None                             # "*" can stand in a row of its own, its text beside the next mark
        for x, y, w, b, t in row['cells']:
            m = re.match(r'^([#*†@^]{1,2})\s*(.*)$', t)
            if x < RIGHT and m and not MONEY.match(t):
                marks.append((y, m.group(1), [m.group(2)] if m.group(2) else [])); last, bold = x, b; out.setdefault(m.group(1), []).append(marks[-1][2]); continue
            if last is None: continue
            if x > RIGHT and (MONEY.match(t) or REPORT.match(t)) or ITEM.match(t) and x < last or b and not bold and x <= last + 25 and not NOTE.match(t): break
            own = [k for k in marks if k[0] <= y + 3] or marks[:1]
            own[-1][2].append(t)
        goes_on = bool(marks) and join(marks[-1][2]).endswith(':')
    said = {mark: list(dict.fromkeys(join(words) for words in texts if words)) for mark, texts in out.items()}
    return {mark: texts for mark, texts in said.items() if texts}


def read(pages, log=None):
    """The rows of the schedule. log: what sk_heads.py didn't find."""
    rows, section, cols, before, base, conds = [], '', [], [], '', {n: conditions(p) for n, p in enumerate(pages, 1)}
    order = []                                                # sections, headings, codes and the lines without a code as they are printed, for sk_heads.py and sk_notes.py
    lab, approved, licence = '', [], ''                       # the laboratory services come in List 1, 2 and 3, some of them twice with two amounts: who is paid for which
    for n, page in enumerate(pages[FIRST:], FIRST + 1):
        before, cols, found = cols or before, [], table(page)
        head = group = stem = sub = above = ''; at, own, local, fresh, told = 0, None, False, False, False           # own: the code that the remarks below it are about; told: they are in its name
        for i, row in enumerate(found):
            first = join(c[4] for c in row['cells'] if c[0] <= RIGHT)
            if section and spaced(first).startswith(section + ' '): order.append(('H', spaced(first)[len(section) + 1:], True)); continue       # a heading in the line of the section's title
            if spaced(first) and spaced(first) != section: section, before, base, lab, licence = spaced(first), [], '', '', ''; order.append(('S', section))
            heads = columns(row)
            if heads is not None: cols = heads or cols; continue
            if spaced(first): continue
            told = told and not row['c']
            use = cols or (before if sum(bool(MONEY.match(c[4]) or REPORT.match(c[4])) for c in row['cells']) > 1 or any(c[4] in ('10', '42') for c in row['cells'][-2:]) else [])
            v, words, share = amounts(row, use)
            if not row['c']:                                      # a remark with a condition right below it: "i) record of service provided", "* Payment for patients 0-5 years of age ..."
                mark = next((i for i, w in enumerate(words) if i and w[1] > words[i - 1][1] and re.match(r'[#*†@^]{1,2}(?: |$)', w[3])), None)
                words = words[:mark]
            text = join(t for *_, t in words)
            if not row['c']:
                if text and own and not own['n'] and any(k in v for k in ('sp', 'gp', 'ref', 'nr')): own['n'].append(text); order.append(('N', text, n, 'own')); continue        # "a) history review;  $51.30  $51.30"
                if not text or share or any(k not in ('cls', 'an') for k in v): continue
                if re.match(r'List \d(?:, \d)*$', row['cells'][-1][4]): approved.append(join(c[4] for c in row['cells'][:-1]) + ' – ' + row['cells'][-1][4]); continue
                if re.match(r'LIST \d$', text): lab, licence, text = text.capitalize(), '', ''; continue
                if lab and re.match(r'(?:1\. )?The following services are insured when provided ', text): licence = re.sub(r'^1\. ', '', re.split(r' a\) | 2\. ', text)[0]).rstrip(':')
                if sum(t == 'X' for *_, t in words) > 2: order.append(('N', crossed(words), n, '')); continue          # "Classification of Bones for Payment Purposes"
                bold, how = heading(words, text), ''                              # how: what becomes of the line. 'own': a remark of the code above it, 'name': a part of names, '': sk_notes.py knows
                order.append(('H', bold or text, bool(bold)))
                follows = next((join(c[4] for c in q['cells']) for q in found[i + 1:] if q['c']), '')
                if own and not own['n'] and own['d'].endswith('menu add:'): own['d'] += ' ' + menu(words); how = 'name'         # 131V: the tests that count, in three columns
                elif text.startswith(('-', '–')) and follows.startswith(('-', '–')) and not text.endswith('.'): sub, at, how = text, words[0][0], 'name'
                elif text.startswith(('-', '–')):                     # "-- to include digital pressures and/or plethysmography, ...": more of the name above, or a remark
                    if own and not own['n'] and not text.endswith('.'): own['d'] += ' ' + text; how = 'name'
                    elif own: own['n'].append(text); how = 'own'
                elif re.match(r'[a-z](?!\))', text) and i and found[i - 1]['c'] and rows and rows[-1]['c'] == found[i - 1]['c']:      # the last line of the name above
                    rows[-1]['d'] += ' ' + text; how = 'name'
                elif bold:
                    how = 'name'
                    if fresh and text.startswith('Total care'): head = group = f'{head} ({text})'; continue      # "Treatment of ununited fractures by bone stimulator"
                    if fresh or not local: above = head
                    below = next((q for q in found[i + 1:] if q['c']), None)                                # "Donor nephrectomy", then "One surgeon": a heading of those lines only
                    local = below is not None and (below['c'] in UNDER or follows.startswith(('-', '–')))
                    head = group = bold; stem = sub = ''; own = None; fresh = True
                elif parent(text) and (not (NOTE.match(text) or ITEM.match(words[0][3])) or re.match(r'^\([A-Z]\)$', words[0][3])):
                    group = stem = (base + ' -- ' if text.startswith('With ') and base else '') + parent(text); sub = ''; own = None; local = False; how = 'name'
                    first = len(sentence(text)) + 1
                    if first < len(text): order.append(('N', text[:first], n, how)); text, how = text[first + 1:], ''          # "Lung diffusing capacity ..., each. For billing of technical component see ..."
                elif AHEAD.match(text) or text[0] in MARKS: own = None
                elif own: own['n'].append(text); how = 'own'
                elif told: how = 'name'
                rest = join(t for *_, t in words[behind(words, text) or len(words):]) if bold else ''
                if rest or not bold: order.append(('N', rest or text, n, '' if rest else how))
                continue
            if set(v) <= {'mk'} and not share:                    # the amount is beside a line below ("a) history review;   $51.30   $51.30") or in the words
                for later in found[i + 1:]:
                    if later['c']: break
                    v, _, share = amounts(later, use)
                    if v or share: break
                if not v and not share and not ADD.search(text):  # "a) add 100% of benefit rate for open reduction ..." in the lines below
                    below = join(c[4] for q in found[i + 1:next((k for k in range(i + 1, len(found)) if found[k]['c']), len(found))] for c in q['cells'])
                    if ADD.search(below): text += ' ' + below; told = True
            if local and row['c'] not in UNDER and not re.match(r'[-–]', text): head, local = head if row['c'] in STILL else above, False
            fresh = False
            r = {'c': row['c'], 'd': text, 's': section, 'h': '', 'p': n, 'n': [], **v}
            if share: r['d'], r['f'] = text + ' ' + (share if ADD.search(share) or text.endswith('add') else '– ' + share), SHARE.match(share).group(1)
            elif not v and ADD.search(text): r['f'] = ADD.search(text).group()
            if re.match(r'^[-–]', text):
                over = head if row['c'] in HEADING else head + ' -- ' + stem if row['c'] in BOTH else stem or head
                if sub and (words[0][0] > at + 2 or found[i - 1]['c'] == ''): over = (over + ' ' + sub).strip()
                else: sub = ''
                if over: r['o'], r['u'], r['d'] = text, over, over + ' ' + re.sub(r'^[-–]+ ?', '-- ', r['d'])
            else:
                over = group if row['c'] in UNDER else base if text.startswith('With ') else ''
                if over: r['o'], r['u'], r['d'] = text, over, over + ' -- ' + r['d']
                stem, sub = (over + ' -- ' if over else '') + re.split(r' -- | a\) ', text)[0], ''
                if re.search(r' -- base\b', text): base = stem
            if r.get('mk'):
                near = [n] + ([n + 1, n - 1] if '@' not in r['mk'] and 0 < n < len(pages) else [])
                for one in ([r['mk']] if r['mk'] == '**' else list(r['mk'])):
                    said = next((conds[k][one] for k in near if conds.get(k, {}).get(one)), [])
                    if said: r.setdefault('cond', []).append(one + ' ' + said[0] if len(said) == 1 or n not in conds or one not in conds[n] else one + ' ' + pick(said, row['c'], r))
            for mark in re.findall(r'(?<=\w)([*^]{1,2})(?= |$)', r['d']):               # "Dental Procedures^", "Cesarean section**": every condition of a mark in the name
                if mark not in r.get('mk', ''): r.setdefault('cond', []).extend(f'{mark} {t}' for t in conds[n].get(mark, []))
            if 'both' in r: r['n'].append(f'“{r.pop("both")}” is printed below the amount.')
            if lab:
                r['lab'] = lab
                r.setdefault('cond', []).extend(([lab + ': ' + licence] if licence else []) + ['Payment approved for: ' + '; '.join(approved) + '.'])
            rows.append(r); own = None if told else r; order.append(('C', r))
    under = {}; lost = sk_heads.place(order, under)
    for r in rows:
        for k in {'d', 'o', 'u'} & set(r): r[k] = sk_notes.whole(r[k])
        if 'lab' in r: r['h'] = (r.pop('lab') + ' – ' + r['h']).strip(' –')
        for mark in re.findall(r'(?<=[a-z)]) ?(\*{1,2}|\^)(?=[ .;]|$)', ' '.join(r['n'])):          # "... by physicians who perform spinal instrumentation and fusion procedures**"
            r.setdefault('cond', []).extend(x for x in (f'{mark} {t}' for t in conds[r['p']].get(mark, [])) if x not in r['cond'])
    lost += sk_notes.add(told_apart(rows) and order, under)
    if log is not None: log += lost
    return rows


AFTER = {'479S', '871L'}                       # "Removal and replacement" is printed after "Prosthetic Intraocular lens – removal"


def told_apart(rows):
    """Two codes printed on one page with the same name: the list below each says what it is ("a) Extensive posterior release"), else the line above it."""
    names = {}
    for r in rows: names.setdefault((r['p'], r['d']), set()).add(r['c'])
    for i, r in enumerate(rows):
        if len(names[r['p'], r['d']]) < 2 and r['c'] not in AFTER: continue
        if r['n'] and re.match(r'a\) ', r['n'][0]): r['d'] += ' ' + r['n'].pop(0)
        else: r['o'], r['u'], r['d'] = r['d'], rows[i - 1]['d'], f'{r["d"]} (printed after {rows[i - 1]["c"]}, {rows[i - 1]["d"]})'
    return rows


def pick(said, code, r):
    """Two conditions with the same mark on one page: the one that names the code, or the later one for a dash line below it."""
    return next((t for t in said if code in t), said[-1] if r.get('o') else said[0])


def extract(pdf=PDF):
    txt = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    log = []; rows = read(cells(pdf), log)
    for l in log: print(l)
    return txt, [r for r in rows if any(k in r for k in ('f', 'sp', 'gp', 'ref', 'nr', 'tec', 'int', 'tot'))]


if __name__ == '__main__':
    import collections, sys
    txt, rows = extract(sys.argv[1] if len(sys.argv) > 1 else PDF)
    print(len(rows), 'lines,', len({r['c'] for r in rows}), 'codes')
    for section, n in collections.Counter(r['s'] for r in rows).items(): print(f'{n:5} {section}')
