"""The headings of Newfoundland and Labrador's Medical Payment Schedule: what each coded line is printed below.

The schedule prints a service once and lists its variants below it, each beginning with a dash:

    Pericranial flap to orbit or face - unilateral      92284
                                      - bilateral       92286
      - when in conjunction with coronal approach for main operation
      - unilateral                                      92288

nl.py reads the amounts; here every line is placed below the words it depends on, by its position on the page: a line that begins with a dash continues
the last words that stand to the left of that dash. Bold headings are kept apart (CAPITALS › Title), notes are no headings."""
import html, re, subprocess
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
RUN = re.compile(r'<text top="(-?\d+)" left="(-?\d+)" width="(-?\d+)" height="(-?\d+)" font="\d+">(.*?)</text>', re.S)
VALUE = re.compile(r'(\d[\d,]*\.\d\d|\.\d\d|\d{1,2}(\.\d)?|NC|IC|I\.C\.|BR|\d{1,3}%|units?|\+|time)$'); MONEY = re.compile(r'(\d[\d,]*\.\d\d|\.\d\d|NC|IC|BR)$')
TITLE = re.compile(r'[A-Z][A-Z]'); LEADER = re.compile(r'[.…]{2,}|…'); GLUED = re.compile(r'[-–]\w'); CONTINUED = re.compile(r'\s*\(\s*cont[’\'`]?d?\.?\)', re.I)
NOTE = re.compile(r'\(?(?:Special )?Notes?\b ?:?'); ITEM = re.compile(r'\(?(?:\d{1,2}|[a-z]|[ivx]{2,4})[.)] '); UNITS = re.compile(r'\d units? –'); VISIT = re.compile(r'\bV\.?F\.?$'); CROSS = re.compile(r'[-–] see fee codes? \d')
SAME, BESIDE, NEAR = 3, 5, 14.5                                            # points: at the same place; a dash below another dash; no blank line in between (lines are 10 to 11 apart)
ROOM = {'CONSULTATIONS AND VISITS': 470, 'VIRTUAL HEALTH': 495, 'DIAGNOSTIC AND THERAPEUTIC SERVICES': 430, 'RADIOLOGY': 490, 'NUCLEAR MEDICINE': 490, 'OBSTETRICS': 410, 'SURGICAL PROCEDURES': 395}   # where a full line ends
# What the page does not show by position or print:
REMARK = re.compile(r'\(NC ?= ?No Charge|For complex cardiac ablations|Retinal photographs must|PDT is insured only|The benefits? for |Vital capacity and flow volume loop cannot|The rate listed includes|Includes |Advancement flap fees|Verrucae, papilloma, keratosis|The following outlines|Spinal segments recognized|Fee code items which|\((?:payable with, add-on to code|not to be charged if)|Fees for Anaesthesiology Consultations')      # printed like a heading, but a remark
ALONE = re.compile(r'Extra patient seen premiums|Premiums on|Echography – neck|Doppler echocardiography|Aorta only|Vena cava only|Comedones|Foreign body removal –|Nasal bones')                         # begins something new, although no blank line stands above it
ENDS = {'90620', '96106', '97164', '97950', '98338'}                                       # a heading above ends at these codes
UNDER = re.compile(r'Ultrasonic amniocentesis|Mandible$|Extrophy')                                                 # no part of the group of the service printed above it
BOLD = {'90': (None, ''), '54180': ('', 'Hyperbaric Oxygen Therapy'), '54450': ('DIALYSIS', None), '54702': (None, ''), '75250': ('', None), '90246': (None, 'Excision of Malignant and Premalignant Lesions: Simple excision')}      # and the bold headings are these from here on
HALF = {'90656', '90662'}                                       # "- scalp, less than 10%" with "- up to 50%" below "less": the lines below continue the words before the comma
PART = re.compile(r'Other Areas$')                                                                                                                             # and a blank line above, but still part of the group (Group 4)

def words(pdf):
    out = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True, check=True).stdout
    return [[(float(m[1]), float(m[2]), float(m[3]), float(m[4]), html.unescape(m[5])) for m in WORD.finditer(p)] for p in out.split('<page ')[1:]]

def bold(pdf):
    """For each page the bold print: [(centre y, left, right), ...]."""
    out = subprocess.run(['pdftohtml', '-xml', '-i', '-zoom', '1', '-stdout', pdf], capture_output=True, text=True, errors='replace', check=True).stdout
    return [[(int(t) + int(h) / 2, int(x), int(x) + int(w)) for t, x, w, h, s in RUN.findall(p) if s.startswith('<b>') and re.sub(r'<[^>]+>|[\s.…]', '', s)] for p in out.split('<page ')[1:]]

def lines(ws):
    """Words -> [(y, [word, ...])]. Small print (the 2 of CO2, the th of 6th) belongs to the line it is nearest to, and to the word it touches."""
    if not ws: return []
    mid = lambda w: (w[1] + w[3]) / 2; tall = sorted(w[3] - w[1] for w in ws)[len(ws) // 2]; small = [w for w in ws if w[3] - w[1] < tall * .8]; ls = []
    for w in sorted((w for w in ws if w not in small), key=lambda w: (mid(w), w[0])):
        if ls and mid(w) - ls[-1][0] < 4: ls[-1][1].append(w)
        else: ls.append([mid(w), [w]])
    for w in small:
        l = min(ls, key=lambda l: abs(l[0] - mid(w)), default=None)
        if l and abs(l[0] - mid(w)) < 6: l[1].append(w)
        else: ls.append([mid(w), [w]])
    out = []
    for y, l in sorted(ls, key=lambda l: l[0]):
        l.sort(key=lambda w: w[0]); one = []
        for w in l:
            if w in small and one and w[0] - one[-1][2] < 1.5 and not LEADER.search(one[-1][4]): one[-1] = (*one[-1][:2], w[2], one[-1][3], one[-1][4] + w[4])
            else: one.append(w)
        out.append((y, one))
    return out

def unglue(ws):
    """The words of a line without the dots that lead to its amount; a word printed right behind the dots ("......add") stays."""
    out = []
    for w in ws:
        if not LEADER.search(w[4]): out.append(w); continue
        parts = [p for p in LEADER.split(w[4]) if p.strip('.…')]
        for i, p in enumerate(parts):
            if i == len(parts) - 1 and w[4].endswith(p) and not w[4].startswith(p): out.append((w[2] - 4.5 * len(p), w[1], w[2], w[3], p))
            else: out.append((w[0], w[1], w[0] + 4.5 * len(p), w[3], p.rstrip('.…')))
    return out

def listing(pdf):
    """The pages that list codes: [{'p': page, 'sec': [title line, ...], 'rows': [{'gap', 'code', 'w': [(left, right, word)], 'bold', 'v': amounts}]}]"""
    out = []
    for page, (ws, bs) in enumerate(zip(words(pdf), bold(pdf)), 1):
        ls = lines(ws); say = lambda l: ' '.join(w[4] for w in l[1])
        head = next((k for k, (y, l) in enumerate(ls) if l[0][4] == 'Code' and l[0][0] < 90 and len(l) > 1), None)
        if head is None or re.match(r'(X|Table)', say(ls[-1])) or 'Table' in ' '.join(say(l) for l in ls[:3]): continue
        heads = [w for w in ls[head][1] if w[4] in ('Rate', 'Assist', 'Anaes.', 'Spec.', 'FP')]; cols = [w[0] for w in heads]
        if not cols: continue
        edge = min(w[2] for w in heads) - 28                                # as in nl.py: what ends well before the first column is no amount
        top = next((k for k, l in enumerate(ls) if say(l).startswith('These Listings')), head)
        sec = [say(l) for l in ls[:top] if not re.search(r'\b20\d\d$', say(l)) and say(l).strip() not in ('FP/', 'Prem FP/')]; rows = []; prev = ls[head][0]
        said, sec = [t for t in sec if not TITLE.match(t)], [t for t in sec if TITLE.match(t)]                                               # sentences between the title and the list
        for k in range(top + 1, head):
            if re.fullmatch(r'(Prem )?FP/?|Prem', say(ls[k])): continue
            if said and ls[k][0] - ls[k - 1][0] < NEAR: said[-1] += ' ' + say(ls[k])
            else: said.append(say(ls[k]))
        for i in range(len(sec) - 1, 0, -1):
            if sec[i - 1].endswith(' DIAGNOSTIC'): sec[i - 1:i + 1] = [sec[i - 1] + ' ' + sec[i]]                                        # a title in two lines
        for y, l in ls[head + 1:-1]:
            v = []
            for w in reversed(l):
                if w[0] >= min(cols) - 50 and VALUE.match(w[4]): v.insert(0, w)
                else: break
            if not v: v = [w for w in l if w[0] >= min(cols) - 50 and re.match(r'\d[\d,]*\.\d\d$|\.\d\d$', w[4])]; v = v if len(v) == 1 else []       # "103.69 See biopsy codes"
            v = [w for w in v if MONEY.match(w[4]) or w[2] >= edge or w[4].endswith('%') and l[l.index(w) - 1][4].endswith('add')]                       # "within 4" over "weeks of ..." is wording, "add 30%" a rate
            t = [w for w in l if w not in v]; code = ''
            if t and re.match(r'\d{2,6}$', t[0][4]) and t[0][2] < 110 and t[0][0] < 95: code = t[0][4]; t = t[1:]
            if not code and v and not any(MONEY.match(w[4]) for w in v) and v[0][0] < min(cols) - 10: t, v = t + v, []                                           # "once per patient per 24" hours
            t = unglue(t); b = [any(q[1] - 2 <= (w[0] + w[2]) / 2 <= q[2] + 2 and abs(q[0] - y) < 5 for q in bs) for w in t]
            if t or code or v: rows.append({'gap': y - prev, 'code': code, 'w': [(w[0], w[2], w[4]) for w in t], 'bold': bool(b) and sum(b) / len(b) >= .5, 'v': [w[4] for w in v]}); prev = y
        out.append({'p': page, 'said': said, 'sec': sec or (out[-1]['sec'] if out else []), 'rows': rows})
    return out

def pieces(ws):
    """[[x, text], ...]: a line cut at every dash that stands alone ("-with" counts as one) and not between parentheses."""
    out, deep = [], 0
    for i, (a, _, t) in enumerate(ws):
        if not out or deep <= 0 and (t in ('-', '–') or GLUED.match(t)): out.append([a, t[0] + ' ' + t[1:] if GLUED.match(t) else t])
        else: out[-1][1] += ' ' + t
        deep += t.count('(') - t.count(')')
        if deep > 0 and not any(')' in w[2] for w in ws[i + 1:]): deep = 0
    return out
def text(ps): return ' '.join(p[1] for p in ps)
def dashed(t): return bool(re.match(r'[-–]( |$)', t))
def on(a, b): return a + b if re.search(r'[a-z]-$', a) and re.match(r'(?!(or|and|to)\b)[a-z]', b) else a + ' ' + b            # the next printed line goes on: "post-" + "operative"; "uni-" + "or bilateral" stay two words

class Above(list):
    """What the next line can depend on: {'x', 't', 'code': it stands in a coded line, 'cut': the pieces of a heading, 'kids': how the lines directly below a heading begin}"""
    def dash(s, x, coded):
        """A line that begins with a dash at x continues the last words to the left of it. A heading may also stand exactly above the dash."""
        while s and (s[-1]['x'] > x + SAME or (s[-1]['x'] >= x - (BESIDE if dashed(s[-1]['t']) else SAME) and not (coded and s[-1]['head'] and not dashed(s[-1]['t'])))): s.pop()
        if not s: return
        q = s[-1]
        if q.get('c') in HALF: q['t'] = q['t'].split(',')[0]
        k = next((k for k, c in enumerate(q.get('cut') or []) if k and abs(c[0] - x) <= BESIDE), None)
        if k: q['t'] = text(q['cut'][:k]); q['cut'] = q['cut'][:k]           # "Heading - first" with "- second" exactly below "- first"
        if q['head'] and coded: q.setdefault('kids', 'in')
    def plain(s, x, near, small):
        """A coded line without a dash is a service of its own. It keeps the heading above it: one that stands further left, or right above at the same place."""
        slip = False
        while s and (s[-1]['x'] > x + SAME or not s[-1]['head'] and not (small and s[-1]['x'] < x - SAME)):
            q = s.pop(); slip = slip or (dashed(q['t']) and abs(q['x'] - x) <= SAME)       # the lines beside it begin with a dash, so this one is not part of their group
        if small or not s: return
        if slip or not near:
            while s and (slip or s[-1]['x'] >= x - SAME): s.pop(); slip = False
        elif s[-1]['x'] >= x - SAME and s[-1].get('kids') == 'in': s.pop()                  # its lines are the indented ones above
        if s: s[-1].setdefault('kids', 'in' if s[-1]['x'] < x - SAME else 'below')

def read(pdf, log=None, L=None):
    """One entry for each coded line, in the order printed: {'p', 'c', 'caps', 'title', 'up': [heading, ...], 'own', 'units'}"""
    out = []; note_ = (lambda *a: log.append(a)) if log is not None else (lambda *a: None); caps, sec = '', None; remarks = []
    def here(): return {'p': P['p'], 'sec': P['sec'], 'n': len(out), 'after': out[-1]['c'] if out and out[-1]['p'] == P['p'] else '', 'caps': caps, 'title': title}
    def remark(t, first):
        """Keep the text of a remark with the place it stands: below which code, above which code."""
        if first or not remarks or remarks[-1]['p'] != P['p'] or remarks[-1]['n'] != len(out) or 'head' in remarks[-1]: remarks.append({**here(), 't': [t]})
        elif r['gap'] < NEAR and 'head' not in remarks[-1] and not (NOTE.match(t) or ITEM.match(t)): remarks[-1]['t'][-1] = on(remarks[-1]['t'][-1], t)
        else: remarks[-1]['t'].append(t)
    for P in L or listing(pdf):
        above, cur, free, before, wide, note, said = Above(), None, None, None, None, False, False
        title = ''; caps = caps if P['sec'] == sec else ''; sec = P['sec']                             # a bold heading is printed again on every page it goes on, with "(Cont'd)"; four pages leave out the one in capitals
        room = ROOM.get(sec[0] if sec else '', 480)
        if P['said']: remarks.append({**here(), 't': re.split(r'(?<=[.:]) (?=[A-Z])', ' '.join(P['said'])) if len(sec) == 1 and sec[0].startswith('CLINICAL') else list(P['said'])})
        for i, r in enumerate(P['rows']):
            ps = pieces(r['w']); x = ps[0][0] if ps else 0; t = text(ps); dash = dashed(t); near = r['gap'] < NEAR
            if r['code']:
                small = t[:1].islower()
                if r['code'] in ENDS: above.clear()
                new = BOLD.get(r['code'], (None, None)); caps, title = caps if new[0] is None else new[0], title if new[1] is None else new[1]
                if dash: above.dash(x, True)
                else: above.plain(x, near, small)
                cur = {'p': P['p'], 'c': r['code'], 'sec': P['sec'], 'caps': caps, 'title': title, 'up': [q['t'] for q in above], 'of': [q.get('c', '') for q in above], 'own': ps, 'v': list(r['v']), 'dash': dash, 'x': x, 'gap': r['gap']}
                for q in above: q['used'] = True
                under = above and above[-1]['head'] and abs(above[-1]['x'] - x) <= SAME and not dash
                above += [{'x': q[0], 't': q[1], 'head': False, 'c': r['code'], **({'below': 1} if under and not k else {})} for k, q in enumerate(ps)]; out.append(cur); free = wide = None; note = False; continue
            if cur is not None:
                if near and (not cur['v'] or not ps or (not r['bold'] and x > cur['x'] + 6 and not dash and not NOTE.match(t))):          # the rest of a coded line
                    if ps:
                        if dash or not cur['own']: more = ps
                        else: cur['own'][-1][1] = above[-1]['t'] = on(cur['own'][-1][1], ps[0][1]); more = ps[1:]
                        cur['own'] += more; above += [{'x': q[0], 't': q[1], 'head': False, 'c': cur['c']} for q in more]
                    cur['v'] += r['v']; continue
                cur = None
            if not ps: continue
            t = CONTINUED.sub('', t).strip()
            if NOTE.match(t) or ITEM.match(t) or t == 'Preamble': remark(t, not note); note = True; said = r['bold']; free = wide = None; continue
            if note and (near or dash or x > above_x(P) + 10) and not (note == 'bold' and not r['bold']) and not (r['bold'] and note != 'bold' and not said and not t.endswith(('.', ':', ',')) and '(' not in remarks[-1]['t'][-1].split(')')[-1]): remark(t, False); said = r['bold']; continue
            note = False
            if r['bold'] and not t.startswith('Extra patient seen premiums'):
                if UNITS.match(t): out[-1].setdefault('units', []).append(t); continue                                                    # "1 unit – 15 to 44 minutes" explains the code above it
                if REMARK.match(t) or t.endswith(('.', ':')): remark(t, not note); note = 'bold' if REMARK.match(t) else True; continue
                capital = re.sub(r'[^A-Za-z]', '', t).isupper(); wrapped = wide == capital and near; wide = capital; free = None
                above.clear()
                if capital: caps, title = (caps + ' ' + t if wrapped else t), ''
                else: title = title + ' ' + t if wrapped else t
                if wrapped: note_('bold wrapped', P['p'], caps, title)
                continue
            wide = None
            if t == 'Physician in-hospital': continue                                                                                         # an entry without a code (NC)
            if REMARK.match(t): remark(t, not note); note = not t.startswith('Spinal segments'); continue                                            # (one line; a heading follows)
            full = free is not None and before['w'][-1][1] + 2.8 + r['w'][0][1] - r['w'][0][0] > (room if x <= free['x'] + 6 else room - 15)
            if free is not None and near and not dash and (full or t[:1].islower() or x > free['x'] + 6 and not t[:1].isupper()):          # the rest of a heading: indented, or its first word had no room above
                free['t'] = on(free['t'], t); free['cut'][-1][1] = on(free['cut'][-1][1], t); before = r; continue
            entry = bool(r['v'] or VISIT.search(t) or CROSS.search(t))                                                                                       # a line without a code of its own: "- simple ... VF" is paid as a visit
            if dash and free is not None and near and abs(x - before['w'][0][0]) <= SAME and before['w'][0][0] > free['x'] + 6: free['t'] += ' ' + t; before = r; continue      # "– to be billed in addition ..." goes on with the heading
            if entry:
                if dash: above.dash(x, True)
                else: above.plain(x, near, t[:1].islower())
                above += [{'x': q[0], 't': q[1], 'head': False, 'entry': True} for q in ps]; free = None; note_('entry without a code', P['p'], t); continue
            if dash: above.dash(x, False)
            elif not (free is not None and near):                                                                                         # two headings one below the other: the second is part of the first
                beside = False
                while above and (above[-1]['x'] > x + SAME or not above[-1]['head'] or dashed(above[-1]['t'])): q = above.pop(); beside = beside or (near and abs(q['x'] - x) <= SAME and ('entry' in q or 'below' in q) and not UNDER.match(t) and not ALONE.match(t))
                alone = ALONE.match(t) or (not near and not PART.match(t))
                while above and above[-1]['x'] >= x - SAME and not beside and (alone or not PART.match(t) or len(above) > 1):         # (beside a service: below the same heading as that service)
                    above.pop()
                    if not alone and not PART.match(t): break                                                                             # no blank line above: it stands beside the last heading, below the one before that
            nxt = next((q for q in P['rows'][i + 1:i + 2]), None)
            left = dash and nxt and nxt['code'] and nxt['w'] and dashed(nxt['w'][0][2]) and abs(nxt['w'][0][0] - x) <= SAME     # "- when in conjunction with ..." and its lines begin at the same place
            free = {'x': x - 2 * SAME if left else x, 't': t, 'head': True, 'cut': [list(q) for q in ps]}; above.append(free); before = r
            remarks.append({**here(), 'head': free})
    blocks = []
    for q in remarks:                                                                                                                  # a heading without a code below it is a remark
        if 'head' in q:
            h = q.pop('head')
            if h.get('used'): continue
            q['t'] = [h['t']]
        if blocks and (blocks[-1]['p'], blocks[-1]['n'], blocks[-1]['caps'], blocks[-1]['title']) == (q['p'], q['n'], q['caps'], q['title']): blocks[-1]['t'] += q['t']
        else: blocks.append(q)
    return out, blocks

def above_x(P): return min(r['w'][0][0] for r in P['rows'] if r['w'])


# ------------------------------------------------------------------------------------------------------------------------------- headings
SMALL = {'and', 'or', 'of', 'for', 'the', 'in', 'to', 'on', 'with', 'by', 'a', 'an'}
KEEP = {'SPECT', 'CSF', 'ICU', 'CCU', 'MRI', 'CT', 'IV', 'TMJ', 'LeFort'}
FIX = [('tointramedullary', 'to intramedullary'), ('Directo r.', 'Director.'), ('Crico- thyroidotomy', 'Crico-thyroidotomy'), ('in – utero', 'in-utero'), ('in–utero', 'in-utero'), (' of of ', ' of ')]                                  # a space the document lacks or has too many
VIRTUAL = 'VIRTUAL HEALTH'
def low(t):
    """HAND AND WRIST -> Hand and Wrist"""
    out = []
    for i, w in enumerate(t.split()):
        if w.strip('(),/') in KEEP: out.append(w)
        else: out.append(w.lower() if i and w.lower() in SMALL else re.sub(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ’']*", lambda m: m[0][0].upper() + m[0][1:].lower(), w))
    return ' '.join(out)
def clean(n):
    for a, b in FIX: n = n.replace(a, b)
    n = re.sub(r'([a-z])- (?!(?:or|and|to)\b)([a-z])', r'\1 - \2', re.sub(r'\s+', ' ', n)).strip(' …')                               # "abscess- complete care"
    if n.endswith('.') and not re.search(r'(\b[ap]\.m|\betc|\bcm|\bmm|\bincl|\bmax|\bmin|\bI\.C|\bV\.F|\bmos)\.$', n): n = n[:-1]
    return n
def is_list(e): return bool(re.match(r'(\d{5}\b|$)', ' '.join(q[1] for q in e['own'])))                      # a line of a list of codes ("81002 81004 81030"), no service

def place(e):
    """The headings above a coded line, from general to special: CAPITALS › Title › the lines without a code that it is indented below."""
    title = re.sub(r'^[A-Z ]{8,}', lambda m: low(m[0]) + ' ' * m[0].endswith(' '), e['title']); up = [re.sub(r'^[-–] ', '', clean(u)) for u, code in zip(e['up'], e['of']) if not code]
    return ' › '.join(clean(q).rstrip(' :') for q in [title if e['sec'][0] == VIRTUAL else low(e['caps']), '' if e['sec'][0] == VIRTUAL else title] + up if q)

def without(d, tail):
    """The words of d without those of tail at its end."""
    a, b = d.split(), clean(tail).split()
    return ' '.join(a[:-len(b)]) if b and len(a) > len(b) and clean(' '.join(a[-len(b):])).split() == b else d

def places(pdf, rows, say=print):
    """Give the rows of nl.extract() the headings they are printed below, and take the words that are printed for the lines below them out of their description. Codes and amounts are not touched."""
    entries, _ = read(pdf); entries = [e for e in entries if not is_list(e)]; left = {}
    for e, below in zip(entries, entries[1:] + [None]): left.setdefault((e['p'], e['c']), []).append((e, below))
    for r in rows:
        if not left.get((r['p'], r['c'])): raise SystemExit(f"nl_names.py: no place for {r['c']} on page {r['p']}: {r['d']!r}")
        e, below = left[r['p'], r['c']].pop(0); r['h'] = place(e)
        if e['sec'][0] == VIRTUAL: r['spec'] = e['caps']; r['h'] = r['h'] or e['caps']                                          # nl.telemedicine() files it under this specialty
        own = clean(text(e['own']))
        for t in [*reversed(below['up']), below['title'], below['caps']] if below and len(r['d']) > len(own) else []: r['d'] = without(r['d'], t)
        if len(r['d']) > len(own): r['d'] = re.sub(r'(?<=\S) [-–] [^-–]{3,30} V\.?F\.?$', '', r['d'])                                             # "- hospital ... VF" below "- home": a line without a code, paid as a visit
    for (p, c), es in left.items():
        if es: say(f'NL: {c} on page {p} is printed but not in the list: {text(es[0][0]["own"])}')
