"""Nunavut fee schedule: the Schedule to the Medical Care Regulations (R.R.N.W.T. 1990, c.M-4), read from word positions (pdftotext -bbox).

The Schedule is printed twice, in English and in French, page by page and with the same codes and amounts ("61.44", "61,44"). extract() reads both; the
app shows the English rows, and compare() lists every difference between the two languages, so that each amount is confirmed by a second printing.
On a page, headings start at the left margin (72), codes just right of it (82; a "+" or "*" stands in the margin), wording from 118 and amounts at the right."""
import os, re, subprocess, sys, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oneline import on  # noqa: E402
W = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
WORDING, AMOUNTS = 95, 478                            # left edges, in points: codes and headings stand left of WORDING, amounts right of AMOUNTS
FIRST, TABLE = 23, (33, 34)                           # the page on which the Schedule starts, and the table about surgical assistants (words only)
CODE = re.compile(r'(\+|\*{1,2})?([A-Z0]-?[\dl]+[A-Z]{0,2})')
MONEY = re.compile(r'\d{1,3}(?:(?:,\d{3})*\.\d\d|(?: \d{3})*,\d\d)')
WORDS = {'by assessment': 'By assessment', 'par évaluation': 'By assessment', 'fee for service': 'Fee for service', 'paiement à l’acte': 'Fee for service',
         'appropriate office visit': 'Appropriate office visit', 'see Section A': 'See Section A', 'voir la Section A': 'See Section A'}
MAXIMUM = re.compile(r'(?:by assessment|par évaluation),? (?:to a maximum of|jusqu’à (?:concurrence de|un maximum de)) (.+)')
OWN_NAME = {'P-31', 'P-31A', 'P-31B'}                 # printed with a dash below "Hordeolum, hematoma, lid abscess", but plainly not part of it (repairs of a drooping lid)
CHILD = re.compile(r'Each additional\b.*|Repeats?|Multiple|With bone grafts?|Subsequent daily benefit')     # names that only make sense with the wording above them, though printed without a dash
FAMILY = {'K-296': 'Dermoids, lipomas and other minor soft tissue tumors'}                             # what its three amounts have in common
GROUP = 'Diagnostic Ultrasound'                       # the headings after it (Heart, Abdomen and Retroperitoneum, ...) are parts of it
ANAESTHESIA = ('Surgical Anaesthesia', 'Anaesthesia Procedural Benefit', 'Anesthésie chirurgicale', 'Indemnité pour les interventions anesthésiques')     # amounts without codes, see rows()
COMPLICATED = 'Complicated Anaesthesia'               # a heading with a note and no amounts: the note is about surgical anaesthesia
SCOPE = {'A-25': ['A-24', 'A-25'], 'B-464A': ['B-464', 'B-464A', 'U-7E'], 'D-114': ['D-114', 'D-115'], 'G-60C': ['G-60A', 'G-60B', 'G-60C'], 'M-92E': ['M-92', 'M-92E']}     # notes about more codes than the one they are printed below

def number(t):
    """'1,964.78' and '1 964,78' are 1964.78."""
    return float(t.replace(' ', '').replace(',', '.')) if re.search(r',\d\d$', t) else float(t.replace(',', ''))

def value(t):
    """What stands in the amount column: a number, the schedule's words for it ("By assessment"), or None."""
    m = MAXIMUM.fullmatch(t)
    if m: return f'By assessment, to a maximum of ${number(m.group(1)):,.2f}'
    if MONEY.fullmatch(t): return number(t)
    return WORDS.get(t) or ('Appropriate office visit' if t.startswith('visite') and 'appropriée' in t else None)

def lines(pdf):
    """The document as a list of pages, a page as a list of lines [(x, word), ...] from the top down; the dots that lead to an amount are left out."""
    out = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True, check=True).stdout; pages = []
    for p in out.split('<page ')[1:]:
        ls = []
        for y, x, x2, t in sorted((float(m[2]), float(m[1]), float(m[3]), html.unescape(m[5])) for m in W.finditer(p)):
            low = re.fullmatch(r'\d', t) and next((w for l in ls[-2:] for w in l[1] if abs(w[1] - x) < 1.5 and 3 < y - l[0] < 8), None)     # "alveolar CO" and a low "2" are "CO2"
            if low: low[1] = x2; low[2] += t; continue
            if ls and abs(ls[-1][0] - y) < 4: ls[-1][1].append([x, x2, t])
            else: ls.append((y, [[x, x2, t]]))
        pages.append([l for l in ([(x, t) for x, _, t in sorted(ws) if not re.fullmatch(r'[.\s]+', t)] for _, ws in ls) if l])
    return pages

def said(ws):
    """The text of a line; a letter l printed for the digit 1 is put right ("l5 minutes"), and a number typed into the middle of a word is dropped ("Me1,334.66diastinum")."""
    t = re.sub(r'\s+', ' ', ' '.join(t for _, t in ws)).strip()
    return re.sub(r'(?<=[a-z]) ?[\d,]+\.\d\d(?=[a-z-])', '', re.sub(r'(?<![A-Za-z])l(?=\d)', '1', t))

def tidy(code):
    """The document prints a letter l for a 1 (K-l, B-6l9, P-l5), a zero for the letter O (0-3B) and once no dash (X3)."""
    return ('O' if code[0] == '0' else code[0]) + '-' + code[1:].lstrip('-').replace('l', '1')

def entries(page):
    """The parts of a page from the top down, as lists: ['section', 'A'], ['title', text], ['head', text], ['sub', text], ['row', code, mark, text, amount],
    ['more', text, amount] (an amount without a code of its own) and ['note', label, [line, ...]]."""
    out, row, note = [], None, None
    for ws in page:
        if len(ws) == 1 and re.fullmatch(r'\d{1,3}', ws[0][1]) and 290 < ws[0][0] < 310: continue                        # the page number
        mark = ws[0][1] if ws[0][1] in ('+', '*', '**') and len(ws) > 1 and ws[0][0] < WORDING else ''; body = ws[1:] if mark else ws
        m = CODE.fullmatch(body[0][1]) if body[0][0] < WORDING else None; body = body[1:] if m else body
        left, amount = said([w for w in body if w[0] < AMOUNTS]), said([w for w in body if w[0] >= AMOUNTS]); t = said(body)
        if m: row, note = ['row', tidy(m.group(2)), mark or m.group(1) or '', left, amount], None; out.append(row); continue
        s = re.fullmatch(r'(?:[\d,]+ )?SECTION ([A-Z])(?: \(.*\))?', t); x = ws[0][0]
        if s: row = note = None; out.append(['section', s.group(1)]); continue
        if x >= AMOUNTS and row: row[4] = (row[4] + ' ' + t).strip(); continue                                             # an amount below its line, or "to a maximum" / "of 1,172.97"
        n = re.match(r'(General [Nn]otes?|Notes?(?: générales?)?|Remarques?) ?:(?: |$)', t)
        if n: note = ['note', n.group(1), [re.sub(r' ([\d,]+\.\d\d)$', r': $\1', t[n.end():].strip())] if t[n.end():].strip() else []]; out.append(note); continue
        if note and x >= WORDING: note[2].append(f'{left}: {"$" + amount if MONEY.fullmatch(amount) else amount}' if amount else t); continue
        if x < WORDING: row = note = None; out.append(['head', re.sub(r' \$$', '', t)]); continue
        if row and not row[4] and not t.startswith('-'): row[3] = on(row[3], left).strip(); row[4] = amount; continue
        if value(amount) is not None: out.append(['more', left, amount]); continue
        prev = out[-1] if out else None
        if t.isupper() and x > 150: out.append(['title', t])
        elif prev and prev[0] == 'sub' and prev[2] == len(out): prev[1] = on(prev[1], t)                                     # a sub-heading on more than one line
        else: out.append(['sub', t, len(out) + 1])
    return out

def streams(pages):
    """(English, French): the Schedule's entries as [(page, entry), ...]. Every code is printed twice, first in English and then in French; an amount without a code shows its
    language by its decimal sign, and anything else has the language of the next amount on its page. So a page needs no language of its own: a few have rows in both."""
    out, seen, sections, lang = {'en': [], 'fr': []}, set(), set(), 'en'
    for i in range(FIRST - 1, len(pages)):
        if i + 1 in TABLE: continue
        es = entries(pages[i]); langs = []
        for e in es:
            langs.append('' if e[0] not in ('row', 'more') else 'fr' if (e[1] in seen if e[0] == 'row' else re.search(r',\d\d$|voir', e[2])) else 'en')
            if e[0] == 'row': seen.add(e[1])
        for k, e in enumerate(es):
            if e[0] == 'section': lang = 'fr' if e[1] in sections else 'en'; sections.add(e[1])
            elif e[0] != 'note' or k == 0: lang = next((l for l in langs[k:] if l), lang)       # a note goes with the row above it, which may be on the page before
            last = out[lang][-1][1] if out[lang] else ['']
            if e[0] == 'more' and not e[1] and last[0] == 'row' and not last[4]: last[4] = e[2]          # the amount of the last row stands at the top of the next page
            else: out[lang].append((i + 1, e))
    return out['en'], out['fr']

def paragraphs(note):
    """A note as the app shows it: one text for each numbered item or marked line ("* Maximum charge at one sitting: $99.16")."""
    out = []
    for l in note:
        if out and not re.match(r'\d\. |\*', l): out[-1] = on(out[-1], l)
        else: out.append(l)
    return [t + ('' if t.endswith('.') else '.') for t in out]

def rows(stream):
    """The rows of one language: c code, d wording, s section, h heading, p page, f amount, mk the mark in the margin ("+" is a designated procedure), n the notes printed with it.
    Wording that starts with a dash is completed with the wording above it. An amount without a code is one more row of the code above it (D-15, K-296). Surgical anaesthesia
    has amounts but no codes: these rows get the letter C, which the anaesthetist puts after the code of the operation (Section D, note 7)."""
    out, notes, letter, section, group, head, above, general, last = [], [], '', '', '', '', '', {}, ''
    def add(p, c, mk, d, f): out.append({'c': c, 'd': re.sub(r'\$ (?=\d)', '$', d), 's': section, 'h': head, 'p': p, 'f': f, 'mk': mk, 'n': [t for k in ('section', 'head') for t in general.get(k, [])]})
    low = lambda t: t[0].lower() + t[1:]
    for p, e in stream:
        kind = e[0]
        if kind == 'section': letter, head, above, general = e[1], '', '', {}
        elif kind == 'title': section = f'Section {letter} – {e[1].capitalize()}'
        elif kind == 'head':
            text = e[1].capitalize() if e[1].isupper() else e[1]
            if e[1].isupper() or group == GROUP: head = f'{group} › {text}'                              # EYELIDS below "Surgical Procedures"
            else: group = head = text
            above = head; general.pop('head', None)
        elif kind == 'sub' and (head in ANAESTHESIA or not head): general['head' if head else 'section'] = [e[1]]
        elif kind == 'sub': above = e[1]
        elif kind == 'note' and re.match('General|.*générale', e[1]):
            if head == COMPLICATED: notes += [(lambda r: r['c'] == 'C', t) for t in paragraphs(e[2])]
            else: general['head' if head else 'section'] = paragraphs(e[2])
        elif kind == 'note':
            for t in paragraphs(e[2]):
                mark = re.match(r'\*+', t)
                if mark: notes.append((lambda r, h=head, m=mark.group(): r['h'] == h and r['mk'] == m, t.lstrip('* ')))
                else: notes.append((lambda r, codes=SCOPE.get(last, [last]): r['c'] in codes, t))
        elif kind == 'row':
            last, mk, d, f = e[1:]; dash = d.startswith('-')
            if CHILD.fullmatch(d): d = f'{above} - {low(d)}'
            elif dash and last not in OWN_NAME: d = f'{above} {d}'
            elif not dash: above = FAMILY.get(last, d)
            d = d.lstrip('- '); add(p, last, mk, d[0].upper() + d[1:], value(f))
        elif head in ANAESTHESIA: add(p, 'C', '', f'{head}: {low(e[1])}', value(e[2]))
        elif e[1].startswith('-'):
            if out[-1]['f'] is None: out.pop()                                                          # D-15 has its three amounts on lines of their own
            add(p, last, '', f'{above} {e[1]}', value(e[2]))
        else: notes.append((lambda r, at=(section, head): (r['s'], r['h']) == at, f'{e[1]}: {e[2]}.'))   # "Non-referred hospital visits: see Section A."
    for about, t in notes:
        for r in out:
            if about(r): r['n'].append(t)
    return out

def headings(pages):
    """[(heading, page), ...] of the regulations themselves, in English (the left column): a line without a full stop that stands above the first line of a section ("37. ")."""
    out = []
    for i, page in enumerate(pages[:FIRST - 1]):
        left = [(ws[0][0], said([w for w in ws if w[0] < 306])) for ws in page if ws[0][0] < 306]
        out += [(a, i + 1) for (x, a), (y, b) in zip(left, left[1:]) if x > WORDING and y < WORDING and re.match(r'\d{1,2}\.', b) and not re.search(r'[.,;:]$', a)]
    return out

def label(pages, p):
    """The number printed at the foot of a page: the regulations are numbered one behind the PDF's own pages, the Schedule like them."""
    return next((ws[0][1] for ws in reversed(pages[p - 1]) if len(ws) == 1 and re.fullmatch(r'\d{1,3}', ws[0][1]) and 290 < ws[0][0] < 310), str(p))

def compare(en, fr):
    """The differences between the two languages: [(code, wording, English amount, French amount)]."""
    out, a, b = [], {}, {}
    for d, R in ((a, en), (b, fr)):
        for r in R: d.setdefault(r['c'], []).append(r)
    for c in sorted(set(a) | set(b)):
        x, y = a.get(c, []), b.get(c, [])
        out += [(c, r['d'] if r else '', r and r['f'], q and q['f']) for r, q in zip(x + [None] * (len(y) - len(x)), y + [None] * (len(x) - len(y))) if not r or not q or r['f'] != q['f']]
    return out
