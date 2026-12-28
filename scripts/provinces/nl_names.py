"""The names and headings of Newfoundland and Labrador's Medical Payment Schedule: what each coded line is about.

The schedule prints a service once and lists its variants below it, each beginning with a dash:

    Pericranial flap to orbit or face - unilateral      92284
                                      - bilateral       92286
      - when in conjunction with coronal approach for main operation
      - unilateral                                      92288

nl.py reads the amounts; here every line is placed below the words it depends on, by its position on the page: a line that begins with a dash continues
the last words that stand to the left of that dash. Bold headings are kept apart (CAPITALS › Title), notes are no headings."""
import html, json, os, re, subprocess
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
RUN = re.compile(r'<text top="(-?\d+)" left="(-?\d+)" width="(-?\d+)" height="(-?\d+)" font="\d+">(.*?)</text>', re.S)
VALUE = re.compile(r'(\d[\d,]*\.\d\d|\.\d\d|\d{1,2}(\.\d)?|NC|IC|I\.C\.|BR|VF|\d{1,3}%|units?|\+|time)$'); MONEY = re.compile(r'(\d[\d,]*\.\d\d|\.\d\d|NC|IC|BR|VF)$')
TITLE = re.compile(r'[A-Z][A-Z]'); LEADER = re.compile(r'[.…]{2,}|…'); GLUED = re.compile(r'[-–]\w'); CONTINUED = re.compile(r'\s*\(\s*cont[’\'`]?d?\.?\)', re.I)
NOTE = re.compile(r'\(?(?:Special )?Notes?\b ?:?'); ITEM = re.compile(r'\(?(?:\d{1,2}|[a-z]|[ivx]{2,4})[.)] '); UNITS = re.compile(r'\d units? –'); CROSS = re.compile(r'[-–] see fee codes? \d')
SAME, BESIDE, NEAR = 3, 5, 14.5                                            # points: at the same place; a dash below another dash; no blank line in between (lines are 10 to 11 apart)
ROOM = {'CONSULTATIONS AND VISITS': 470, 'VIRTUAL HEALTH': 495, 'DIAGNOSTIC AND THERAPEUTIC SERVICES': 430, 'RADIOLOGY': 490, 'NUCLEAR MEDICINE': 490, 'OBSTETRICS': 410, 'SURGICAL PROCEDURES': 395}   # where a full line ends
# What the page does not show by position or print:
REMARK = re.compile(r'\(NC ?= ?No Charge|For complex cardiac ablations|Retinal photographs must|PDT is insured only|The benefits? for |Vital capacity and flow volume loop cannot|The rate listed includes|Includes |Advancement flap fees|Verrucae, papilloma, keratosis|The following outlines|Spinal segments recognized|Fee code items which|Single or multiple sites, uni or bilateral$|\((?:payable with, add-on to code|not to be charged if)|Fees for Anaesthesiology Consultations')      # printed like a heading, but a remark
ALONE = re.compile(r'Extra patient seen premiums|Premiums on|Echography – neck|Doppler echocardiography|Aorta only|Vena cava only|Comedones|Foreign body removal –|Nasal bones')                         # begins something new, although no blank line stands above it
ENDS = {'90620', '96106', '97164', '97950', '98338'}                                       # a heading above ends at these codes
UNDER = re.compile(r'Ultrasonic amniocentesis|Mandible$|Extrophy')                                                 # no part of the group of the service printed above it
BOLD = {'90': (None, ''), '54180': ('', 'Hyperbaric Oxygen Therapy'), '54450': ('DIALYSIS', None), '54702': (None, ''), '75227': ('', None), '75250': ('', None), '90246': (None, 'Excision of Malignant and Premalignant Lesions: Simple excision'),
        '01': ('SURGICAL PREMIUMS', 'After Hours Surgical Procedure Premiums'), '04': ('SURGICAL PREMIUMS', 'Morbidly Obese Patients')}      # and the bold headings are these from here on
# A bold heading goes on over codes it is not about: the page begins a new group there, or a service of another kind, without a heading. code -> (the heading that ends, the one from here on)
STOPS = {'54030': ('Provocative Testing', ''), '54164': ('Nerve Blocks', ''), '54226': ('Vascular Cannulation', ''), '54378': ('Cardiography: (includes technical component)', ''), '71950': ('IV Injections', ''), '73838': ('Pelvis', ''),
         '81014': ('Induction', ''), '84190': ('Cheiloplasty (lip shave)', ''), '84406': ('Fractures, Reduction, Alveolar', ''), '84464': ('Osteotomy, Maxilla', ''), '84516': ('Genioplasty', ''), '90336': ('Muscle Repair', 'Repair'),
         '90460': ('Full Thickness Grafts', ''), '90540': ('Free Island Flaps', 'Repair'), '91904': ('Excision – Joint', 'Excision'), '91908': ('Excision', 'Excision – Joint'), '94480': ('Excision', ''), '95830': ('Suture', ''),
         '96450': ('Formal Anatomical Resection', 'Excision'), '97452': ('Hypospadias or Epispadias', 'Repair'), '99504': ('Permanent Cochlear Prosthesis Insertion', '')}
# A bold heading with further bold headings below it: first code -> (the heading, the last code it holds for)
OVER = {'80': ('Hospital Out-Patient and Emergency – see applicable Preamble section', '99'), '54280': ('Cardiac Catheterization', '54366'), '90440': ('Skin Grafts (includes taking the skin for grafting)', '90534'),
        '97070': ('Endoscopy-Cystoscopy', '97110'), '97441': ('Repair', '97450')}
PAID = {'VF': 'visit fee (VF)', 'NC': 'no charge (NC)'}                                    # what stands beside a service without a code of its own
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

def read(pdf, log=None, L=None, say=print):
    """One entry for each coded line, in the order printed: {'p', 'c', 'caps', 'over', 'title', 'up': [heading, ...], 'own', 'units'}"""
    out = []; note_ = (lambda *a: log.append(a)) if log is not None else (lambda *a: None); caps, sec = '', None; remarks = []; over = until = title = ''; fresh, bare = False, []
    def here(): return {'p': P['p'], 'sec': P['sec'], 'n': len(out), 'after': out[-1]['c'] if out and out[-1]['p'] == P['p'] else '', 'caps': caps, 'title': title}
    def remark(t, first):
        """Keep the text of a remark with the place it stands: below which code, above which code."""
        if first or not remarks or remarks[-1]['p'] != P['p'] or remarks[-1]['n'] != len(out) or 'head' in remarks[-1]: remarks.append({**here(), 't': [t]})
        elif r['gap'] < NEAR and 'head' not in remarks[-1] and not (NOTE.match(t) or ITEM.match(t)): remarks[-1]['t'][-1] = on(remarks[-1]['t'][-1], t)
        else: remarks[-1]['t'].append(t)
    def uncoded(ps, v):
        """A service without a code of its own ("Clavicle - no reduction ... VF"): the codes beside it say what it is paid with, else nobody finds it."""
        n = fit([shorter(clean(q['t'])) for q in above] or [title] * dashed(ps[0][1]), [clean(q[1]) for q in ps]); paid = ', '.join(dict.fromkeys(PAID.get(q, q) for q in v))
        remarks.append({**here(), 'apart': True, 't': [f'“{n}” has no code of its own: {paid}' if paid else n]})
    def unshown(p):
        """A bold heading without a code below it: no code would show it. (Printed again on the next page, the codes before it show it.)"""
        if fresh and not (out and out[-1]['title'] == title): bare.append({**here(), 'p': p, 'apart': True, 't': [title]})
    for P in L or listing(pdf):
        above, cur, free, before, wide, note, said = Above(), None, None, None, None, False, False
        unshown(P['p'] - 1)
        title = ''; fresh = False; caps = caps if P['sec'] == sec else ''; sec = P['sec']                             # a bold heading is printed again on every page it goes on, with "(Cont'd)"; four pages leave out the one in capitals
        room = ROOM.get(sec[0] if sec else '', 480)
        if P['said']: remarks.append({**here(), 't': re.split(r'(?<=[.:]) (?=[A-Z])', ' '.join(P['said'])) if len(sec) == 1 and sec[0].startswith('CLINICAL') else list(P['said'])})
        for i, r in enumerate(P['rows']):
            ps = pieces(r['w']); x = ps[0][0] if ps else 0; t = text(ps); dash = dashed(t); near = r['gap'] < NEAR
            if r['code']:
                small = t[:1].islower()
                if r['code'] in ENDS: above.clear()
                new = BOLD.get(r['code'], (None, None)); caps, title = caps if new[0] is None else new[0], title if new[1] is None else new[1]
                if r['code'] in STOPS:
                    if title == STOPS[r['code']][0]: title = STOPS[r['code']][1]
                    else: say(f"NL: {r['code']} stands below {title!r} now, not below {STOPS[r['code']][0]!r}: read page {P['p']} again (STOPS in nl_names.py)")
                if r['code'] in OVER: over, until = OVER[r['code']]
                remarks += [b for b in bare if b['t'][0] not in (over, title) and not title.startswith(b['t'][0] + ':')]; fresh, bare = False, []       # a bold heading that no code would show
                if dash: above.dash(x, True)
                else: above.plain(x, near, small)
                cur = {'p': P['p'], 'c': r['code'], 'sec': P['sec'], 'caps': caps, 'over': over, 'title': title, 'up': [q['t'] for q in above], 'of': [q.get('c', '') for q in above], 'own': ps, 'v': list(r['v']), 'dash': dash, 'x': x, 'gap': r['gap']}
                for q in above: q['used'] = True
                under = above and above[-1]['head'] and abs(above[-1]['x'] - x) <= SAME and not dash
                above += [{'x': q[0], 't': q[1], 'head': False, 'c': r['code'], **({'below': 1} if under and not k else {})} for k, q in enumerate(ps)]; out.append(cur); free = wide = None; note = False
                if r['code'] == until: over = until = ''
                continue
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
                if not wrapped: unshown(P['p'])
                if capital: caps, title = (caps + ' ' + t if wrapped else t), ''
                else: title = title + ' ' + t if wrapped else t
                fresh = not capital
                if wrapped: note_('bold wrapped', P['p'], caps, title)
                continue
            wide = None
            if t == 'Physician in-hospital': uncoded([[x, '- ' + t]], ['NC']); continue                                                         # (its "NC NC" is printed two lines higher)
            if REMARK.match(t): remark(t, not note); note = not t.startswith('Spinal segments'); continue                                            # (one line; a heading follows)
            full = free is not None and before['w'][-1][1] + 2.8 + r['w'][0][1] - r['w'][0][0] > (room if x <= free['x'] + 6 else room - 15)
            if free is not None and near and not dash and (full or t[:1].islower() or x > free['x'] + 6 and not t[:1].isupper()):          # the rest of a heading: indented, or its first word had no room above
                free['t'] = on(free['t'], t); free['cut'][-1][1] = on(free['cut'][-1][1], t); before = r; continue
            entry = bool(r['v'] or CROSS.search(t))                                                                                       # a line without a code of its own: "- simple ... VF" is paid as a visit
            if dash and free is not None and near and abs(x - before['w'][0][0]) <= SAME and before['w'][0][0] > free['x'] + 6: free['t'] += ' ' + t; before = r; continue      # "– to be billed in addition ..." goes on with the heading
            if entry:
                if dash: above.dash(x, True)
                else: above.plain(x, near, t[:1].islower())
                uncoded(ps, r['v']); above += [{'x': q[0], 't': q[1], 'head': False, 'entry': True} for q in ps]; free = None; continue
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
        if blocks and not ('apart' in q or 'apart' in blocks[-1]) and (blocks[-1]['p'], blocks[-1]['n'], blocks[-1]['caps'], blocks[-1]['title']) == (q['p'], q['n'], q['caps'], q['title']): blocks[-1]['t'] += q['t']
        else: blocks.append(q)
    return out, blocks

def above_x(P): return min(r['w'][0][0] for r in P['rows'] if r['w'])


# ------------------------------------------------------------------------------------------------------------------------------------ names
DASH = re.compile(r'^[-–] ?'); LONG = 100
SMALL = {'and', 'or', 'of', 'for', 'the', 'in', 'to', 'on', 'with', 'by', 'a', 'an'}
KEEP = {'SPECT', 'CSF', 'ICU', 'CCU', 'MRI', 'CT', 'IV', 'TMJ', 'LeFort'}
FIX = [('tointramedullary', 'to intramedullary'), ('Directo r.', 'Director.'), ('Crico- thyroidotomy', 'Crico-thyroidotomy'), ('in – utero', 'in-utero'), ('in–utero', 'in-utero'), (' of of ', ' of ')]                                  # a space the document lacks or has too many
# Words above a line that are a sentence or carry a definition: the part that names the service (the full words stay in the place of the code)
INSTEAD = [(re.compile(a), b) for a, b in [
    (r'(Special visit to the (office|home) premiums) [-–] .*', r'\1'), (r'(Premiums on (in-patient services|Emergency or OPD services)) – .*', r'\1'), (r'(Extra patient seen premiums – \(in-patient\)).*', r'\1'),
    (r'(Level [ABC]: Infant in Neonatal Intensive Care Unit) .*', r'\1'), (r'((Comprehensive|Critical|Observatory) Care|Ventilatory Support): .*', r'\1'), (r'(Arrhythmias): .*', r'\1'), (r'(Myringotomy), to include aspiration when indicated', r'\1'),
    (r'(Excision of fascia for Dupuytren’s) \(palmar.*', r'\1'), (r'(Ocular Photodynamic Therapy \(PDT\)) – is,.*', r'\1'), (r'(Exercise Assessment) – physician must be.*', r'\1'), (r'(Foreign body removal) – not to be claimed.*', r'\1'),
    (r'(Plastic planing, dermabrasion – face for acne)\. Maximum.*', r'\1'), (r'(Group 1 – verruca, papilloma, benign keratosis), .*', r'\1 …'), (r'(Removal by electrocoagulation),? and/or curetting and/or cryosurgery.*', r'\1 …'),
    (r'(Botulinum Toxin Injection) for the following.*', r'\1'), (r'(Venous [Ee]valuation – [Dd]uplex [Ss]can) i\.e\..*', r'\1'), (r'OPERATIVE DELIVERY, excluding .*', 'Operative delivery'), (r'(Extremities), including Doppler examination.*', r'\1'),
    (r'The fee for each class of (plastic surgical procedures) is as follows:?', 'Plastic surgical procedures'),
    (r'For procedures on the (oesophagus) the following (basic fees for Anaesthesiologists and Assistants) .*', r'Procedures on the \1, \2'),
    (r'For operations on the (spinal cord and nerve roots), the (basic Assistants’ and Anaesthesiologists’ fees) .*', r'Operations on the \1, \2'),
    (r'(Lacerated major vein), e\.g\., .* (or microscopic repair of digital vein)', r'\1 … \2'), (r'(Laminectomy for intradural neurolysis or unusual lesions), e\.g\., .*', r'\1 …'), (r'(Polygraphic recording of parameters in addition to EEG), e\.g\., .*', r'\1 …'),
    (r'(With excision of tumour or tumours including base and adjacent muscles) and electrocoagulation.*', r'\1 …'), (r'(Composite repair for facial paralysis), plication of .*', r'\1 …'), (r'(Transvaginal assessment of cervical length in pregnancy) at increased.*', r'\1 …'),
    (r'(Percutaneous Denervation of sensory nerve\(s\)) using .*', r'\1 …'), (r'(Excision or operative obliteration) with or without evacuation of haematoma', r'\1 …'), (r'(Onlay bone grafts to face) when not part of .*', r'\1 …'),
    (r'(- when in conjunction with coronal approach) for main operation', r'\1 …'),
    (r'For (burn care requiring Anaesthesiologist’s and/or assistant’s services), .*', 'Burn care requiring Anaesthesiologist’s and/or assistant’s services')]]
# Shorter words for the list of results (row_names.py), where a cut at the end of a phrase would lose what the code is for; the page of the code keeps the printed words
DAY, NIGHT, FREE = 'Mon–Fri 8 a.m.–6 p.m.', 'midnight–8 a.m.', 'weekend, holiday or 6 p.m.–midnight'
BRIEF = [(re.compile(a), b) for a, b in [
    (r' ?\(?(per ½ hour|per hour),? (or )?major part thereof\)?', r' \1'), (r'^Special visit to the (office|home) premiums: ', r'Special visit, \1: '), (r'^Premiums on in-patient services: ', 'In-patient premium: '),
    (r'^Premiums on Emergency or OPD services: ', 'Emergency or OPD premium: '), (r'^Extra patient seen premiums – \((in-patient|Emergency or OPD)\): ', r'Extra patient seen, \1: '), (r'^Extra patient seen premiums: ', 'Extra patient seen, home: '),
    (r'Monday to Friday between 8:00 a\.m\. and 6:00 p\.m\. - (?:special visit, )?(with(?:out)? sacrifice of office hours)', r'Mon–Fri, \1'), (r'Monday to Friday between 8:00 a\.m\. and 6:00 p\.m\. outside regular scheduled office hours', DAY + ', outside office hours'),
    (r'Monday to Friday, 8:00 a\.m\. to 6:00 p\.m\.', DAY), (r'Saturdays, Sundays,? or Statutory Holidays, or 6:00 p\.m\. to midnight', FREE), (r'Saturdays, Sundays or Statutory Holidays, 8:00 a\.m\. to midnight', 'weekend or holiday 8 a.m.–midnight'),
    (r'(Patient initiated non|Non)-elective \(special\) service rendered between midnight and 8:00 a\.m\.', 'special service ' + NIGHT), (r'[Mm]idnight to 8:00 a\.m\.', NIGHT),
    (r'^(Special visit, .*: )Daytime special visit \(Monday to Friday\)', r'\1Mon–Fri, daytime'), (r'^(Special visit, .*: )Evening \(6(?::00)? p\.m\. to midnight\), Saturdays?, Sundays?,? and Statutory Holidays', r'\1' + FREE),
    (r'^(Special visit, .*: )Night \(midnight(?: to |–)8(?::00)? a\.m\.\)', r'\1' + NIGHT),
    (r'^Procedures that qualify and commence between 6:00 p\.m\. and midnight or on Saturdays, Sundays or Statutory Holidays', 'Procedures commencing 6 p.m.–midnight, weekend or holiday'), (r'^(Procedures commencing .*) \((Anaesthesiologists) only\)', r'\2 only: \1'),
    (r'^Procedures that qualify and commence any night between midnight and 7:00 a\.m\.', 'Procedures commencing midnight–7 a.m.'),
    (r'^Telemedicine partial assessment\b', 'Partial assessment'), (r'artial assessment of a patient who is ', 'artial assessment, '), (r'^Partial assessment of a patient who received a WorkplaceNL service .*', 'Partial assessment, WorkplaceNL service at the same visit'), (r'^Chronic Disease Management of a patient ', 'Chronic Disease Management, '),
    (r'^(Family Medicine Counselling), bill using fee code 121, 123, or 124,', r'\1,'), (r'^Add on fee for patients seen in scheduled after hours clinics.*', 'Patients seen in scheduled after hours clinics (add)'),
    (r'^(Driver medical examination) of a patient who is (75 years of age or older).*', r'\1, \2'), (r'^Add on fee for patient encounter between 6:00 p\.m\. and midnight on weekdays, on weekends, or on MCP Statutory Holidays', 'Add on fee, 6 p.m.–midnight, weekend or holiday'),
    (r'^\(a\) (nursing home visit )?“elective” and rendered any hour on any day.*', r'\1“elective” any hour, or “non-elective” ' + DAY), (r'(“Non-elective”(?: nursing home visit)?) rendered between 8:00 a\.m\. and midnight on a Saturday, Sunday or Statutory Holiday.*', r'\1 8 a.m.–midnight, weekend or holiday'),
    (r'(“Non-elective”(?: nursing home visit)?) rendered between 6:00 p\.m\. and midnight.*', r'\1 6 p.m.–midnight'), (r'(“Non-elective”(?: nursing home visit)?) rendered between midnight and 8:00 a\.m\..*', r'\1 ' + NIGHT),
    (r'^(Emergency (?:nursing home )?visit with sacrifice of office hours) – .*', r'\1'), (r'^(Diagnostic or therapeutic interview) with a parent, guardian, foster parent.*', r'\1, parent or guardian'), (r'^(Diagnostic or therapeutic interview) with (?:the )?(substitute decision maker).*', r'\1, \2'),
    (r'^Case consultation with a Child Protection (?:and Youth )?Services or correctional worker, .*', 'Case consultation on behalf of a child or adolescent'), (r'^(Interview with parent or guardian) on behalf of (seriously ill patient).*', r'\1 of \2'), (r'^(Initial interview with parent or guardian) .*', r'\1'),
    (r'^(Scheduled interview) with parent or teacher for investigation/management of a (child’s learning disability).*', r'\1, \2'), (r'^(Scheduled interview) with parent, guardian or other professional .*', r'\1, patient’s disability'),
    (r'^Psychotherapy: Family, where at least one member is an in-patient, .*', 'Psychotherapy, Family, at least one in-patient'), (r'^(Psychiatric care, per unit) based on .*', r'\1'), (r'^(Medical Assistance in Dying \(MAID\)) related hospital in-patient during (Contemplative Phase)', r'\1, in-patient, \2'),
    (r'^(Complex evoked potential studies) .*\((partial supervision) by.*', r'\1, \2'), (r'^(Complex evoked potential studies) performed completely under the (direct supervision).*', r'\1, \2'),
    (r'^(Subsequent visits: .*) – per diem \(visit type \d\)', r'\1'), (r'^(Paediatric visit) \(patients? less than 18 years\) (add to fee codes .*)', r'\1, \2'),
    (r'^On-call, (?:call back group, )?(.*?), per (?:hour|day)\b.*', r'On-call \1'), (r'^((?:Influenza|COVID-19) immunization); .*', r'\1'), (r'^(Category B emergency department coverage, (?:fee-for-service physicians|all-inclusive rate)), .*', r'\1'),
    (r'^Category B Bonus \(Monday to Friday, 8 am to 6 pm\).*', 'Category B Bonus, ' + DAY), (r'^Category B Bonus \(Monday to Friday, after hours, 6 pm to 8 am\).*', 'Category B Bonus, Mon–Fri 6 p.m.–8 a.m.'), (r'^Category B Bonus \(Saturday, Sunday and statutory holidays, 24 hours\).*', 'Category B Bonus, weekend or holiday'),
    (r'^Medical Assistance in Dying \(MAiD\), (?:(First|Second) Clinician Comprehensive Assessment|(Completion of the MAiD Action Stage)) .*', lambda m: 'MAiD, ' + (m[1] + ' Clinician Comprehensive Assessment' if m[1] else m[2])), (r'^(Neonatal block funding, Level I+ – .*?)(?:, excl\. holiday)?, per unit', r'\1'),
    (r'^For patients of any age with an incapacitating systemic disease .*\(ASA V\).*', 'Incapacitating systemic disease (ASA IV) or moribund patient (ASA V)'), (r'^Maintenance: claim 1 unit for each .*', 'Maintenance, per unit'),
    (r'^Operative delivery - (Caesarean Section) with or without sterilization, (procedure and post-operative care only)', r'\1, \2'), (r'^Impaction, requires (incision of overlying soft tissue and removal)', r'Impaction, \1'),
    (r'^(Impaction), requires incision of overlying soft tissue, (elevation of flap), removal of bone and/or sectioning of tooth for removal and/or presents (unusual .*)', r'\1, \2, bone removal and/or sectioning, or \3'),
    (r'^(Impaction), requires incision of overlying soft tissue, (elevation of flap,? and .*)', r'\1, \2'), (r'(up to|to) ([\d.]+ cm)\. if on (face) and/or requires (tying of bleeders and/or closure in layers)', r'\1 \2, \3, \4'),
    (r'^Physician attendance commences between 6:00 p\.m\. and midnight or on Saturdays, Sundays or Statutory Holidays .*', 'Physician attendance commences 6 p.m.–midnight, weekend or holiday (add 46%)'),
    (r'^Physician attendance commences any night between midnight and 7:00 a\.m\. add 50% .*', 'Physician attendance commences midnight–7 a.m. (add 50%)'),
    (r'^(Electrophysiologic Pacing, Mapping and Ablation) - with the use of an advanced .*', r'\1, with advanced mapping system and/or procedure duration >4 hours'),
    (r'^(Diagnostic curettage) - \((with or without cauterization biopsy of cervix), .*', r'\1, \2, removal of polypi or Rubin’s test'), (r'^(Removal .*) \((listed after “.*”)\)$', r'\1, \2')]]
def brief(t):
    for rx, b in BRIEF: t = rx.sub(b, t)
    return t
# A service listed in two places under one number: what is true for both
BOTH = {('Hospital Out-Patient and Emergency', 'Physician on Duty at Designated 24 Hour On-Site Emergency Department'): 'Hospital Out-Patient or Emergency', ('Home', 'HCS Designated Long-Term Care Facilities With Long Term Beds'): 'Home or Long-Term Care Facility'}
# Lines whose place on the page says too little or something else, read by a person: code -> (what is printed, the words above or None: as read, its own words or None: as printed)
READ = {
    '54596': ('Per patient, once per month', ['Opioid Agonist Maintenance Therapy – Monthly stipend'], None),
    '70521': ('Mammography | - with tomosynthesis add', ['Mammography - unilateral'], None), '70523': ('Mammography | - with tomosynthesis add', ['Mammography - bilateral'], None),
    '74520': ('Image-guided biopsy, any organ, by any radiographic technique See biopsy codes', None, 'Image-guided biopsy, any organ, by any radiographic technique'),
    '75075': ('Single site', [], 'Single site (listed after “Bone marrow scintigraphy”)'),
    '90428': ('Lower transverse rectus abdominus flap | - different surgeon', ['Lower transverse rectus abdominus flap', '- repair of abdominal defect'], None),
    '90984': ('Removal only', [], 'Removal only (listed after “Wrist - total”)'), '90994': ('Removal only', [], 'Removal only (listed after “Multiple joints – total”)'),
    '93684': ('Removal of prosthesis without replacement', None, 'Removal of prosthesis without replacement (listed after “Revision total arthroplasty ankle”)'),
    '93702': ('Removal - prosthesis without replacement', None, 'Removal - prosthesis without replacement (listed after “Metatarsophalangeal - multiple”)'),
    '96772': ('Epigastric | - recurrent - all types add', [], 'Recurrent hernia - all types add')}
# These say little without the heading they stand below
OPENS = re.compile(r'(Subsequent|First unit|Each|Additional|Repeat|Maintenance|With|Per|After|Before|Initial|Other|Same|Second|Removal only|Revision|For|Selective|Bilateral|Unilateral|Single|Multiple|Complete|Limited|Very minor|Minor|Intermediate|Major|Extensive|Complex|Small|Large) ', re.I)
ALWAYS = {'Hyperbaric Oxygen Therapy', 'Cardiac Arrest'}
APART = dict.fromkeys(('96060', '96064', '96066', '96074', '96076'), ['Enterotomy'])      # an ileostomy or colostomy is printed below "Enterotomy" (of the small, of the large intestine) but is none
ANY = {'92556', '92558', '96122'}                                                         # "opening of dura (associated with any posterior ...)": not only with the service printed above
ADD = re.compile(r',? add$')
IMAGING = {'GENERAL RADIOLOGY', 'COMPUTED TOMOGRAPHY', 'MAGNETIC RESONANCE IMAGING', 'DIAGNOSTIC ULTRASOUND'}; SCAN = re.compile(r'echo|doppler|ultraso|scan|sonogra', re.I)
STOP = SMALL | {'procedures', 'procedure', 'treatment', 'management', 'operations', 'surgical', 'surgery', 'miscellaneous', 'other', 'iop', 'studies', 'e.g.', 'fees', 'general'}
VISITS, VIRTUAL, PREMIUMS, SURGERY = 'CONSULTATIONS AND VISITS', 'VIRTUAL HEALTH', 'SPECIAL VISIT PREMIUMS', 'SURGICAL PROCEDURES'

def low(t):
    """HAND AND WRIST -> Hand and Wrist"""
    out = []
    for i, w in enumerate(t.split()):
        if w.strip('(),/') in KEEP: out.append(w)
        else: out.append(w.lower() if i and w.lower() in SMALL else re.sub(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ’']*", lambda m: m[0][0].upper() + m[0][1:].lower(), w))
    return ' '.join(out)
def shorter(t):
    for rx, b in INSTEAD:
        m = rx.fullmatch(t)
        if m: return m.expand(b)
    return t
def join(parts):
    """Words above and own words in one line: "Pericranial flap to orbit or face - bilateral"; a service of its own below a heading follows a colon."""
    out = ''
    for t in parts:
        t = t.strip()
        if not out: out = DASH.sub('', t)
        elif DASH.match(t): out = out.rstrip(' :') + f' {t[0]} ' + DASH.sub('', t)
        elif re.search(r' (above|below|of|for|to|with|in|by|and|or)$', out): out += ' ' + t[:1].lower() + t[1:]
        else: out = out.rstrip(' :') + ': ' + t
    return out
def without_brackets(up):
    """The words above without their longest remark in parentheses, or None when there is none."""
    best = max(((len(m[0]), i, m) for i, u in enumerate(up) for m in re.finditer(r' ?\([^()]{20,}\)', u)), default=None, key=lambda b: b[:2])
    if not best: return None
    _, i, m = best; up = list(up); up[i] = (up[i][:m.start()] + up[i][m.end():]).strip(); return up
def fit(up, own):
    """The name, with fewer remarks from the words above when it is long."""
    n = join(up + own)
    while len(n) > LONG:
        up = without_brackets(up)
        if up is None: break
        n = join(up + own)
    return n
def title_(t):
    """A bold heading without what is no name: "Home (or visit to ...) - see applicable Preamble section" -> "Home"."""
    t = shorter(t); t = re.sub(r' ?\((or visit to|see App|includes tech|for use ONLY|to include|includes under|includes Dop|includes fix|ICU, CCU)[^)]*\)', '', t)
    t = re.sub(r' \((same|subsequent) session\)', r', \1 session', t); t = re.sub(r' ?\([^()]*\)?', '', t)
    t = re.sub(r' (–|-)? ?see applicable Preamble section$| Not applicable to Family Medicine.*$', '', t, flags=re.I); t = re.sub(r'^Premiums for physicians doing (dedicated on-site)', r'\1', t); return t.strip(' :–-')
def stems(t): return {re.sub(r'(ies|es|s)$', '', w) for w in re.findall(r"[a-z0-9][a-z0-9.\-]*", t.lower()) if w not in STOP}
def says(a, b): return bool(stems(a)) and (stems(a) <= stems(' '.join(DASH.sub('', b).split()[:3])) or DASH.sub('', b).lower().startswith(DASH.sub('', a).lower()))       # "Myringotomy" above "- myringotomy under local anaesthetic": said twice
def clean(n):
    for a, b in FIX: n = n.replace(a, b)
    n = re.sub(r'([a-z])- (?!(?:or|and|to)\b)([a-z])', r'\1 - \2', re.sub(r'\s+', ' ', n)).strip(' …')                               # "abscess- complete care"
    if n.endswith('.') and not re.search(r'(\b[ap]\.m|\betc|\bcm|\bmm|\bincl|\bmax|\bmin|\bI\.C|\bV\.F|\bmos)\.$', n): n = n[:-1]
    return n

def place(e):
    """The headings above a coded line, from general to special: CAPITALS › Title (some have a title above it) › the lines without a code that it is indented below."""
    title = re.sub(r'^[A-Z ]{8,}', lambda m: low(m[0]) + ' ' * m[0].endswith(' '), e['title']); up = [re.sub(r'^[-–] ', '', clean(u)) for u, code in zip(e['up'], e['of']) if not code]
    return ' › '.join(clean(q).rstrip(' :') for q in [title if e['sec'][0] == VIRTUAL else low(e['caps']), e['over'], '' if e['sec'][0] == VIRTUAL else title] + up if q)
def name(entries, say=print):
    """Give every coded line its name 'd' (its own words behind those it depends on, then the heading in brackets where the name says too little without it), its place 'h' (the headings
    above it, in full) and 'plain' (the name without the heading)."""
    N, same = [], {}
    for r in entries:
        own = [clean(q[1]) for q in r['own']]; r['star'] = any('*' in q for q in own); own = [q.replace('*', '').strip() for q in own]; up, of = [clean(u) for u in r['up']], list(r['of'])
        t, c = title_(r['title']), low(r['caps'] or (r['sec'][-1] if not r['title'] and (len(r['sec']) > 1 or r['sec'][0].startswith('CLINICAL PROCEDURE')) else ''))
        r['h'] = place(r)
        if r['c'] in READ and own and not is_list(r):
            was, a, b = READ[r['c']]; now = ' | '.join(up + [' '.join(own)])
            if was != now: say(f"NL: {r['c']} is printed differently now, read it again (READ in nl_names.py): {now}")
            else: up, of = (up, of) if a is None else (a, [''] * len(a)); own = own if b is None else [b]
        told = set(re.findall(r'\b\d{5}\b', ' '.join(own))) - {r['c']}; alone = r['c'] in ANY                                     # "- bilateral, to 92540, 92542 add" adds to several services, not only to the one printed above it
        while up and of[-1] and (alone or told and not told <= {of[-1]}): up.pop(); of.pop(); alone = True
        if r['c'] in APART and up[:1] == APART[r['c']]: up = up[1:]; alone = True
        base = '' if alone else shorter(up[0]) if up else None
        up = [shorter(u) for u in up]; up[-1:] = [re.sub(r',? unilateral$', '', u) if own and re.match(r'[-–] bilateral\b', own[0]) else u for u in up[-1:]]; up = up or ([t or c] if own and dashed(own[0]) and not alone else [])
        up = [u for i, u in enumerate(up) if not says(u, (up + own)[i + 1])] if own else up
        n = clean(fit(up, own)); n = n[:1].upper() + n[1:]; m = ADD.search(n); n = n[:m.start()] + ' (add)' if m else n
        x = {'c': r['c'], 'n': n, 't': t, 'g': c, 'sec': r['sec'], 'base': n if base is None else base}; N.append(x); same.setdefault(n.lower(), set()).add(r['c'])
    def context(x, both):
        have = stems(x['n']) | ({'hospital'} if x['sec'][1:] == [PREMIUMS] else set()); t = x['t'] if x['t'] and stems(x['t']) - have else ''; g = x['g'] if x['g'] and not stems(x['g']) & have else ''
        return ': '.join(q for q in ((g, t) if both else (t if x['t'] else g,)) if q)
    for x in N:
        visit = x['sec'][0] == VISITS; imaging = x['g'].upper() in IMAGING and not (x['g'].upper() == 'DIAGNOSTIC ULTRASOUND' and SCAN.search(x['n'])); telemed = x['sec'][0] == VIRTUAL
        short = len(x['base']) <= 50 or (OPENS.match(x['base']) and len(x['n']) <= 90) or x['t'] in ALWAYS; both = x['sec'][0] == SURGERY and len(x['sec']) > 1 or imaging or x['t'] in ALWAYS
        q = context(x, both) if not telemed and (short or visit or imaging or len(same[x['n'].lower()]) > 1) else ''
        x['d'] = f"{q}: {x['n']}" if visit and len(x['n']) > 90 and q else x['n'] + (f' ({q})' if q else '')
    called = {}
    for x in N: called.setdefault(x['d'].lower(), set()).add(x['c'])
    for x in N:                                                                                                                       # two codes with one name: with all headings, else with the section
        if len(called[x['d'].lower()]) > 1 and x['sec'][0] != VIRTUAL: q = context(x, True); x['d'] = x['n'] + (f' ({q})' if q else '')
    called = {}
    for x in N: called.setdefault(x['d'].lower(), set()).add(x['c'])
    for x in N:
        if len(called[x['d'].lower()]) > 1 and x['sec'][0] != VIRTUAL: q = context(x, True); x['d'] = x['n'] + f" ({low(x['sec'][0])}{': ' + q if q else ''})"
    for r, x in zip(entries, N):
        r['d'] = x['d'][:1].upper() + x['d'][1:]; r['plain'] = x['n']; imaging = x['g'].upper() in IMAGING and not (x['g'].upper() == 'DIAGNOSTIC ULTRASOUND' and SCAN.search(x['n']))
        r['at'] = [low(x['sec'][0])] * (f"({low(x['sec'][0])}" in x['d']) + ['Telemedicine'] * (x['sec'][0] == VIRTUAL) + [x['g'], '' if x['sec'][0] == VIRTUAL else x['t']]; r['at'] = [h for h in r['at'] if h]      # from general to special
        r['say'] = 0 if imaging or x['sec'][0] == VIRTUAL else -1 if OPENS.match(brief(x['n'])) and not r['up'] else None                                                                             # the one its short name must say
    return entries

# ---------------------------------------------------------------------------------------------------------------------------------- remarks
NAMED = re.compile(r'(?<![\d$.])(\d{5})(?:\s*(?:-|–|to|through)\s*(\d{5}|\d{2})\b)?')
ALL_04 = 'Premium code 04 is only payable with the following fee codes:'
def is_list(e): return bool(re.match(r'(\d{5}\b|$)', ' '.join(q[1] for q in e['own'])))                      # a line of a list of codes ("81002 81004 81030"), no service
def told(t, every):
    """The codes a text names: "54280 to 54366", "96722 – 40"."""
    out = []
    for a, b in NAMED.findall(t):
        b = a[:3] + b if len(b) == 2 else b; out += [c for c in every if (a <= c <= b if b else c == a) and c not in out]
    return out
def beside(entries, b, every):
    """The codes a remark is printed for, as far as its place and its words tell."""
    t = ' '.join(b['t']); n = told(t, every); same = lambda r: (r['sec'], r['caps'], r['title']) == (b['sec'], b['caps'], b['title']); run = []
    if b['after'] and same(entries[b['n'] - 1]):                                                              # below its codes
        for r in reversed(entries[:b['n']]):
            if r['p'] != b['p'] or not same(r): break
            run.insert(0, r['c'])
        return [c for c in run if c in n] or (run if not n and re.search(r'\b([Tt]hese|above|listed|listings)\b', t) else [b['after']])
    for r in entries[b['n']:]:                                                                                # above them, below a heading of its own
        if not same(r): break
        run.append(r['c'])
    return [c for c in run if c in n] or run
def approved(pdf, page):
    """The codes that premium 04 is payable with: printed below its remark and on the pages after it, by kind of operation."""
    out = []
    for i, ws in enumerate(words(pdf)[page - 1:]):
        ls = [' '.join(w[4] for w in l) for _, l in lines(ws)]; start = next((k for k, t in enumerate(ls) if t.startswith(ALL_04[:40])), None) if not i else next((k for k, t in enumerate(ls) if t.startswith('These Listings')), None)
        if start is None or i and any(t.startswith('Code ') for t in ls): break
        for t in ls[start + 1:-1]:
            if re.fullmatch(r'[\d ]+', t): out[-1][1] += t.split()
            elif not t.startswith('FP/'): out.append([t, []])
    return ALL_04 + ' ' + '; '.join(f"{t} {', '.join(sorted(c))}" for t, c in out)
def paragraph(t):
    """A paragraph as the app says it: without "Note:", the star it answers to and brackets around all of it."""
    t = re.sub(r'^(Special )?Notes?\b ?:? ?|^\* ?', '', clean(t).replace('\uf0b7', '•').replace('\uf09e', '•'), flags=re.I); t = re.sub(r'^[-–] ', '', t)
    if re.fullmatch(r'(\d[.)] )?\(?NC ?= ?No Charge\)?', t, re.I): return ''
    m = re.fullmatch(r'\((?!\w{1,3}\))(?:Note: )?([^()]*(?:\([^()]*\)[^()]*)*)\)?', t); t = re.sub(r'([.,]) ”', r'\1”', (m[1] if m else t).strip())
    return t[:-1] if t.endswith(')') and re.sub(r'\([^()]*\)', '', t).count(')') == 1 and not re.match(r'\w{1,4}\) ', t) else t                         # a bracket that was never opened

def conditions(pdf, entries, blocks, say=print):
    """Give every coded line 'nt': the remarks printed for it, one text for each paragraph. nl_remarks.json says which codes a remark is for (read on the page); one that it does not know is
    given to the codes beside it and reported, so that somebody reads it."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nl_remarks.json'), encoding='utf-8') as f: table = {(q['below'], q['begins']): q for q in json.load(f)}
    real = [r for r in entries if not is_list(r)]; every = list(dict.fromkeys(r['c'] for r in real if len(r['c']) == 5)); seen = set()
    def give(codes, text, sec):
        for r in real:
            if r['c'] in codes and (len(r['c']) == 5 or r['sec'] == sec) and text not in r.setdefault('nt', []): r['nt'].append(text)
    for b in blocks:
        first = next((t for t in b['t'] if not re.fullmatch(r'(Special )?Notes?:?', t, re.I)), ''); key = (b['after'], first[:60]); q = table.get(key); seen.add(key)
        if q is None: q = {'codes': ' '.join(beside(entries, b, every))}; say(f"NL: a remark to read (page {b['p']}, below {b['after'] or 'the title'}), given to {q['codes'] or 'no code'}: {first[:120]}")
        main = q['codes'].split(); keep = [i for i, t in enumerate(b['t'], 1) if i not in q.get('drop', []) and paragraph(t)]
        for i, t in [(i, t) for i in keep for t in q.get('text', {}).get(str(i), b['t'][i - 1]).split('\n')]:
            t = paragraph(t); t = approved(pdf, b['p']) if t == ALL_04 else t
            if len(keep) == 1: t = re.sub(r'^\d[.)] ', '', t)
            only = q.get('only', {}).get(str(i)); give(only.split() if only else main, t, b['sec']); also = q.get('also', {}).get(str(i))
            if also:                                                                                          # a code that is named here, though the remark is printed for another one
                own = only.split() if only else main; t = re.sub(r'^\d[.)] ', '', t); at = own[0] if len(own) == 1 else f'{own[0]} and {own[1]}' if len(own) == 2 else f'{own[0]} to {own[-1]}'
                give(also.split(), t if set(told(t, every)) & set(own) else f"At code{'s' * (len(own) > 1)} {at}: {t}", b['sec'])
    for key in table.keys() - seen: say(f'NL: a remark is no longer printed (below {key[0] or "a title"}): {key[1]}')
    for r in real:
        if r.get('units'): r.setdefault('nt', []).append('; '.join(clean(u) for u in r['units']) + '.')

def describe(pdf, rows, say=print):
    """Give the rows of nl.extract() their name, place and remarks; -> the texts of the remarks (the rows hold their numbers). The amounts are not touched."""
    entries, blocks = read(pdf, say=say); name(entries, say); conditions(pdf, entries, blocks, say); left, notes, number = {}, [], {}
    for c in sorted({*BOLD, *STOPS, *ENDS, *OVER, *(c for _, c in OVER.values())} - {e['c'] for e in entries}): say(f'NL: {c} is no longer printed, but a heading begins or ends there: read the page again (BOLD, STOPS, OVER, ENDS in nl_names.py)')
    for e in entries:
        if not is_list(e): left.setdefault((e['p'], e['c']), []).append(e)
    for r in rows:
        if not left.get((r['p'], r['c'])): raise SystemExit(f"nl_names.py: no name for {r['c']} on page {r['p']}: {r['d']!r}")
        e = left[r['p'], r['c']].pop(0); r['d'], r['h'] = e['d'], e['h']
        r['plain'], r['at'], r['say'] = e['plain'], e['at'], e['say']
        if re.fullmatch(r'Special Visit Premiums?', e['title']): r['plain'] = f"Special visit, {e['sec'][0].lower()}: {e['plain']}"          # radiology and nuclear medicine have the same three premiums, with other amounts
        if e['sec'][0] == VIRTUAL: r['spec'] = e['caps']; r['h'] = r['h'] or e['caps']; r['printed'] = clean(text(e['own']))                 # nl.telemedicine() files it under this specialty
        for t in e.get('nt', []):
            if t not in number: number[t] = len(notes); notes.append(t)
        if e.get('nt'): r['nt'] = [number[t] for t in e['nt']]
    for (p, c), es in left.items():
        if es: say(f'NL: {c} on page {p} is printed but not in the list: {es[0]["d"]}')
    return notes

def labels(rows, give, say=print):
    """The short names for the list of results (give of row_names.py), after the rows of the newsletters are in."""
    for r in rows:
        t = r.get('plain') or r['d']; tail = ' (virtual care)' if t.endswith(' (virtual care)') else ''; b = brief(t.removesuffix(tail)) + tail; r['plain'], r['whole'] = b, b != t
        if r.get('mk') == 'callback': r['at'] = ['call back group']
    for rs in {r['c']: [q for q in rows if q['c'] == r['c']] for r in rows if r.get('at')}.values():
        for pair, place in BOTH.items():
            if any(all(any(q['plain'] == r['plain'] and h in q.get('at', []) for q in rs) for h in pair) for r in rs):
                for r in rs: r['at'] = [place if h in pair else h for h in r.get('at', [])]
    left = give(rows)
    for r in rows:
        for k in ('plain', 'whole', 'at', 'say'): r.pop(k, None)
    for v in left: say('NL: these codes have the same short name in a list of results: ' + ', '.join(f"{r['c']} {r['n']!r}" for r in v))
