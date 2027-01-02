#!/usr/bin/env python3
"""Manitoba Physician's Manual -> site/data/prov/MB.json (rows only; build_prov.py adds meta).
Source: Manitoba Health, Seniors and Long-Term Care, Physician's Manual (PDF), parsed from `pdftotext -layout`.
Each tariff row keeps its own section, sub-heading and PDF page: visit tariffs repeat per specialty with different fees.
Amounts are read separately, from the position of each word on the page (`pdftotext -bbox`): the manual prints one or two
columns of amounts, and the headers above them say what they are (TEC/PRO, GP/Specialist, Column C, Unit Value).
Anaesthetic unit values printed only in Appendix A of Section C are added from there."""
import functools, html, json, re, subprocess, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mb_heads, mb_notes  # noqa: E402
from oneline import on, raised  # noqa: E402
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PDF = os.path.join(ROOT, 'raw', 'provinces', 'mb_physmanual.pdf')

LABEL = re.compile(r'^\s*(?:[A-Z][a-z]+ \d{1,2}, \d{4})\s+(\S+)\s*$|^\s*(\S+)\s+(?:[A-Z][a-z]+ \d{1,2}, \d{4})\s*$')
CODE = re.compile(r'^(\s{0,12})~?(\d{4,5})([*+]?)\s+(\S.*)$')    # "~" before a tariff: extended visits and other tariffs with their own claim rules; "+" after it: PLUS
AMT = r'By Report|F/S|\d+%|[\d,]+\.\d+|\d+\.(?=\s*$)'
TAIL = r'(?:\s+(?:to payable fee|premium))?'                       # "20% to payable fee", "30% premium"
FEE = re.compile(r'(?:\.{2,}\s*(?:Add\s+)?|\s{8,})((?:' + AMT + r')(?:\s+(?:' + AMT + r'))*)' + TAIL + r'\s*$')

# ---- amounts by position
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
HEADW = {'COLUMN': None, 'UNIT': None, 'GENERAL': None, 'TEC': 'tec', 'PRO': 'pro', 'C': 'colc', 'VALUE': 'au', 'PRACTITIONER': 'gp', 'SPECIALIST': 'sp'}
SPLIT = 505      # points: the first column of amounts ends before this, the second starts after it (left-hand pages; right-hand pages are printed 36 points further right)

def printed_amounts(pdf):
    """Per page, every tariff line in printed order: {'c': code, 'x': where its description starts, 'cols': {column: printed amount}}.
    Column 'f' is the benefit."""
    out = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True, check=True).stdout
    pages, last = [], ('', None)
    for n, pg in enumerate(out.split('<page ')[1:], 1):
        right = 36 if n % 2 else 0
        lines = []
        for m in WORD.finditer(pg):
            x0, y0, x1, y1, t = float(m[1]), float(m[2]), float(m[3]), float(m[4]), html.unescape(m[5])
            mid = (y0 + y1) / 2
            ln = next((l for l in lines if abs(l[0] - mid) < 3.2), None)
            if ln is None: ln = (mid, []); lines.append(ln)
            ln[1].append((x0, x1, t))
        lines.sort(key=lambda l: l[0])
        section = ' '.join(w[2] for w in sorted(lines[0][1])) if lines else ''
        # a page of professional fees may go on without its header (page T-9); no other column is assumed from the page before
        rows, cur, kinds = [], None, {1: 'f', 2: 'pro' if last == (section, 'pro') else None}
        for mid, ws in lines:
            ws.sort()
            for i in range(len(ws) - 1, 0, -1):          # small capitals arrive in two pieces: "C" "OLUMN"
                if re.fullmatch('[A-Z]', ws[i - 1][2]) and ws[i][2].isupper() and ws[i][0] - ws[i - 1][1] < .6: ws[i - 1:i + 1] = [(ws[i - 1][0], ws[i][1], ws[i - 1][2] + ws[i][2])]
            txt = [w[2] for w in ws]
            if all(t in HEADW for t in txt):
                for x0, x1, t in ws:
                    k = HEADW[t]
                    if k: kinds[2 if k in ('au', 'pro', 'sp') or (k == 'colc' and (x0 + x1) / 2 - right > SPLIT) else 1] = k
                if kinds[2] == 'pro': kinds[1] = 'tec'      # the first column of a radiology page is the technical fee, also where only PRO is printed (page T-8)
                continue
            m = re.fullmatch(r'~?(\d{4,5})[*+]?', txt[0])
            if txt[0] == '~' and len(txt) > 1: m = re.fullmatch(r'(\d{4,5})[*+]?', txt[1])
            if m and ws[0][0] - right < 80 and len(txt) > 1:
                at = next((w[0] for w in ws[1:] if w[2] not in ('*',) and not re.fullmatch(r'\d{4,5}[*+]?', w[2])), 0)
                cur = {'c': m[1], 'x': at - right, 'cols': {}}; rows.append(cur)
            elif re.match(r'Notes?:?$', txt[0], re.I): cur = None
            if (cur is None or cur['cols']) and '...' in ''.join(txt) and txt[-1].lstrip('.') == 'F/S': rows.append({'c': None, 'x': ws[0][0] - right, 'cols': {}})
            if cur is None or cur['cols']: continue
            lead = max((i for i, t in enumerate(txt) if '...' in t), default=None)
            for i, (x0, x1, t) in enumerate(ws):
                v = re.split(r'\.{3,}', t)[-1].lstrip('.')          # the dot leader may touch the last word and the amount
                if not re.fullmatch(r'By|F/S|\d+%|[\d,]*\d\.\d+|\d+\.', v) or (v == 'By' and 'Report' not in txt[i + 1:i + 2]): continue
                if not (lead is not None and i >= lead) and x0 - right < 430: continue
                if v == 'By': v, x1 = 'By Report', ws[i + 1][1]
                k = 1 if x1 - 5 - right < SPLIT else 2
                unit = k == 2 and kinds[2] in (None, 'au') and re.fullmatch(r'\d{2}\.\d{3}', v)
                cur['cols'].setdefault('au' if unit else kinds[k] or 'f', v)
        pages.append(rows); last = (section, kinds[2])
    return pages

def unspace(s):
    """A heading in small capitals, whose first letters arrive on their own: "B Y C ELL S EPARATOR"."""
    s = re.sub(r'\bA (?=[A-Z] [A-Z]{2,})', 'A\0', s)          # the word "A"
    s = re.sub(r'\b([A-Z]) ([A-Z]+)\b', r'\1\2', s).replace('\0', ' ')
    s = re.sub(r' ?([-–/]) ?', r'\1', re.sub(r'\s+', ' ', s))
    return re.sub(r' (?=[,:)—])', '', s).strip()

ACRONYMS = {'Tavi': 'TAVI', 'Ecmo': 'ECMO', 'Alif': 'ALIF', 'Plif': 'PLIF', 'Bmi': 'BMI', 'Ecg': 'ECG', 'Stemi': 'STEMI', 'Cpap': 'CPAP'}
def heading(st):
    return re.sub(r'[A-Z][a-z]+', lambda m: ACRONYMS.get(m[0], m[0]), unspace(re.sub(r'\s{20,}U.*$', '', st)).title())

# Headings that stand above others, with the headings that belong to them: "Adjacent Tissue Transfer" > "Trunk"
AREAS = r'Trunk\b|Arms, Legs\b|Face, Scalp\b|Eyelids, Ears\b|Axilla, Cheeks\b|Ears, Eyelids\b'
GROUPS = [(r'Excision And/Or Repair\b|Adjacent Tissue Transfer', AREAS), (r'Nipple And Areola Reconstruction', r'Nipple$|Areola$'), (r'Amputation$', r'(?:Upper|Lower) Extremity$'), (r'Tongue$', r'Investigation$'),
          (r'Magnetic Resonance Imaging Services$', r'Head$|Neck$|Thorax$|Abdomen$|Pelvis$|Extremities$|(?:Limited|Intermediate|Complex) Spine\b')]
# Headings whose tariffs are named only by a part of the body, a size or a number: "carotid" under "Arteriotomy, For Removal Of Embolus"
NAMING = (r'After Hours Premiums|Psychotherapy|E-Consultations|Therapeutic (?:Plasmapheresis|Injections)|Full Thickness Grafts|Excision Of Bone|Osteomyelitis|Manipulation|Arthrodesis|Arthrectomy|'
          r'Arthrotomy|Synovectomy|^Aneurysm|Arterio-Venous Fistula|Arteriotomy|Grafting, Bypass|Thromboendarterectomy|Wound Or Injury|Aortograms|Selective|Femoral Arteriograms|Venograms|'
          r'Angiocardiograms|Nephrologists|Hyperhidrosis|Neonatal Intensive Care|Psychiatric Care|Vulva|Conjunctiva|Sclera And Anterior Chamber|Sinuses')
# ... and those where every tariff needs its heading
ALWAYS = (r'Amputation|Nipple$|Areola$|Excision Of Skin Cancer|Mohs|Benign And Malignant|Induction Of Labor|Thyroid$|Eye$|Lung$|Revision And Repair—Cleft|Plaster Casts|Feces$')
# a name made of nothing but such words says nothing without its heading
BARE = re.compile(r'(?:(?:total|professional|technical|components?|first|second|fifth|sixth|one|two|three|four|five|six|multiple|single|additional|each|or|and|to|of|for|more|other|specify|levels?|per|side|'
                  r'individual|group|patients|hours|referring|general|practitioner|physician|complete|bilateral|unilateral|left|right|both|great|upper|lower|limb|extremity|internal|external|inferior|superior|common|'
                  r'lumbar|caudal|thoracic|cervical|cervico-thoracic|smithwicke|type|supra|infra-diaphragmatic|subdural|spinal|differential|peripheral|nerves?|major|plexus|root|days?|onwards|'
                  r'shoulder|elbow|wrist|hip|knee|ankle|spine|patella|fingers?|thumb|toes?|joints?|tarsal|sacroiliac|temporomandibular|hallux rigidus|tendons?|trunk|arms|legs|scalp|axilla|cheeks|chin|feet|'
                  r'forehead|genitalia|hands|mouth|neck|ears|eyelids|lips|nose|maxillary|sq|cm|abdominal|arch|intravenous|intramuscular|subcutaneous|translumbar|axillary|brachial|cerebral|bronchial|carotid|celiac|'
                  r'iliac|hepatic|mesenteric|innominate|renal|subclavian|splenic|vertebral|mammary|gastric|gastroduodenal|femoral|intraosseous|jugular|adrenal|atrial|ventricular|congenital|'
                  r'biopsy|injections?|regardless|number|aspiration|diagnostic|suture|laceration|add)\b|\([^)]*\)|\[[^]]*\]|[\s\d.,/–—-])+', re.I)

def amount(g):
    if g == 'By Report': return 'BR'
    if g == 'F/S': return 'FS'
    if g.endswith('%'): return g
    if g.endswith('.'): return g + ' (as printed)'      # an amount printed without its cents
    return float(g.replace(',', ''))

def is_colhead(l):
    st = l.strip()
    return bool(st) and len(l) - len(l.lstrip()) > 50 and re.fullmatch(r'[A-Z][A-Z .()/&]*', st) is not None and not re.search(r'\b[A-Z] [A-Z] [A-Z]', st)

def appendix_units(pages):
    """Appendix A of Section C: pages of nothing but tariff numbers and unit values."""
    au = {}
    for p in pages:
        got = re.findall(r'(?m)(?:^|\s{2,})(\d{4})\s{2,}(\d{2}\. ?\d{3})\b', p)
        if len(got) < 20: continue
        for c, v in got: au.setdefault(c, float(v.replace(' ', '')))
    return au

# "bilateral" printed under "Orchiectomy, simple, unilateral" is "Orchiectomy, simple, bilateral": words on the left take the place of those on the right
REDUCTION = r'(?:open|closed) reduction|skeletal pinning|prosthetic replacement|reconstruction$'
INSTEAD = [(REDUCTION, r'closed reduction'), (r'bilateral', r'unilateral'), (r'unilateral', r'bilateral'), (r'right', r'left'), (r'extracranial', r'intracranial'),
           (r'subsequent|recurrent', r'initial'), (r'secondary', r'primary'), (r'total', r'partial$'), (r'vein$', r'prosthetic$'),
           (r'(?:total|professional|technical)\b', r'(?:total|professional|technical)(?: portion| component)?$'),
           (r'with\b', r'(?<!with or )without'), (r'without\b', r'with(?! or without)\b'),
           (r'(?:two|second|three|four|five|six|more than|each additional|additional|multiple)\b', r'(?:one \(1\)|(?:a )?single)(?:(?!one \(1\)|single)[^,])*$')]
JOINING = r'with|without|for|by|at|on|to|through'

def name_under(parent, own, nested, sites):
    """The full name of a tariff that is printed as a continuation of `parent`. `nested`: the parent is itself such a continuation.
    `sites`: a tariff for another part of the body stands between the two, so the part named in `parent` may not be the one meant."""
    def put(at):
        base = parent[:at].rstrip(' ,—–:-')
        return base + (' ' if re.search(r'\b(?:of|with|for|by|to|through)$', base) else ', ') + own
    for a, b in INSTEAD:
        if re.match(a, own) and not (a == REDUCTION and sites):
            m = list(re.finditer(r'[ ,—-]+(?:' + b + r')', parent))
            if m: return put(m[-1].start())
    if not nested and not own.startswith('each additional'):
        w = re.escape(own.split()[0].strip(',').lower())
        m = re.search((r'[ ,—-]' if re.fullmatch(JOINING, w) else r'(?:, |—)') + w + r'\b', parent.lower())
        if m and m.start() > 3: return put(m.start())
        parts = re.split(r',(?![^(]*\))', parent)              # the words before the first comma are common to the tariffs below
        keep = 2 if own.endswith(', add') and len(parts) > 2 else 1       # an extra benefit belongs to the procedure it is added to
        if len(parts) > 1: return put(len(','.join(parts[:keep])))
    return parent.rstrip(' ,—–:-') + ' — ' + own

def sentence(h):
    """A heading as the first words of a name: "Arteriotomy, For Removal Of Embolus" -> "Arteriotomy, for removal of embolus"."""
    return re.sub(r'(?<=[\s,(—/-])(?:[A-Z][a-z]+|A\b)', lambda m: m[0].lower(), h)

PLUS = 'Marked “+” in the manual: this benefit includes harvesting of bone and cartilage grafts.'

# printed at the margin and with a capital letter, and yet it goes on from the tariff above it: "Spine, two (2) vertebrae", then "More than five (5) vertebrae"
GOES_ON = re.compile(r'(?:More|Greater) than (?!\d)|On (?:two|three)\b|For each additional\b|Complex, stellate\b')

def parse(txt, printed, types):
    """types: per page the lines in bold and in italics (mb_heads.types)."""
    pages = txt.split('\f')
    AU = appendix_units(pages)
    rows = []
    started = False
    chain, head, before = [], [], ''          # the tariffs the next indented one may belong to (outermost first), and the heading lines above them
    last_sub = group = ''                     # the heading in capitals in force, and the one that stands above it (GROUPS)
    for pi, p in enumerate(pages):
        lines = p.split('\n')
        ne = [l for l in lines if l.strip()]
        if not ne: continue
        m = LABEL.match(ne[-1]); label = (m.group(1) or m.group(2)) if m else ''
        header = ne[0].strip()
        if not started and pi > 40 and header.startswith('Visits/Examinations'): started = True
        if not started or header in ('Anesthesia', 'Appendices') or header.startswith('Numeric Tariff'): continue      # Section C: see section_c()
        section = header
        if section != before: chain, head, last_sub, group = [], [], '', ''        # a list may run on over the page
        before, sub, cur, note, bare = section, '', None, False, False
        rows_since, grp, main, area = 0, '', '', ''                # the heading in ordinary letters above the tariffs, and the kind of graft a note speaks of
        todo, (bold, italic) = list(printed[pi]), types[pi]
        def flush():
            nonlocal cur, chain, bare
            c = cur; cur = None
            if not c or c['amts'] is None: return
            d = own = o = re.sub(r'\s+', ' ', c['desc']).strip(' .')
            above, heading = '', functools.reduce(on, head, '').strip(' :—-')
            if GOES_ON.match(own):
                own = own[0].lower() + own[1:]
                if chain and not heading: c['x'] = chain[0]['x'] + 5
            while chain and chain[-1]['x'] >= c['x'] - 3: chain.pop()
            if chain:
                front, front_u = chain[-1].get('front', ('', ''))
                above = ' › '.join(([heading] if heading else []) + [e['o'] for e in chain])
                if own.startswith('With '): own = 'w' + own[1:]          # "With preretinal membrane peeling", printed further right than the tariff it goes on from
                if own[:1].islower() or re.match(r'\d|[A-Z]\.', own): d = name_under(chain[-1]['d'], own, len(chain) > 1 or bool(heading), chain[-1].get('sites'))
                if ', closed reduction' in own: chain[-1]['sites'] = True
            elif c['lower'] and heading:
                above = heading
                d = heading.rstrip(' ,—-:') + ' — ' + own
            elif c['lower']: bare = True          # a list directly under a heading in capitals
            if not chain: front, front_u = in_front(own, c, bool(heading and c['lower']))
            if c['lower'] or not (bare and re.search(r'\badd$', own)): chain.append({'x': c['x'], 'o': o, 'd': d, 'front': (front, front_u)})      # an extra benefit printed in the middle of such a list (2637) heads nothing
            r = {'c': c['code'], 'd': d, 's': section, 'h': '', 'p': pi + 1, 'l': label}          # its heading: mb_heads.place()
            if front: r['d'] = front + ' — ' + d + (area if own.startswith('Area ') else ''); above = front_u + (' › ' + above if above else '')
            if above: r['o'] = o; r['u'] = above
            if c['ast']: r['ast'] = 1
            if c['plus']: r['note'] = PLUS
            for k, v in c['amts'].items(): r[k] = amount(v)
            if 'colc' in r: r['f'] = r.pop('colc'); r['fl'] = 'Column C'
            if 'gp' in r and 'sp' in r and r['gp'] == r['sp']: r['f'] = r.pop('gp'); r.pop('sp')
            if 'tec' in r and 'pro' not in r and own.startswith('Consultation'): r['f'] = r.pop('tec')       # a visit in a list of tests (page U-4)
            if c['code'] in AU and 'au' not in r: r['au'] = AU[c['code']]
            rows.append(r)
        def in_front(own, c, listed):
            """The heading that a tariff's name needs in front of it, and the same as printed. `listed`: the heading above the list is in the name already."""
            cap, up = c['sub'] or last_sub, c['group']
            capital = (sentence(up) + ' (' + cap.lower().replace(' (', ', ').strip(')') + ')', up + ' › ' + cap) if up and up != cap else (sentence(cap), cap)
            if c['grp'] and not c['lower'] and (BARE.fullmatch(own) or own.startswith('This tariff')) and re.match(r'(?!With|Of|On|No|Fusion|Excision|Seven|Friday)[A-Z]', c['grp']) and not re.search(r'\b(?:See|means)\b', c['grp']):
                return re.split(r'; |—includes', c['grp'])[0].rstrip('.'), c['grp']
            if not cap or listed and not re.search(NAMING, cap) or own.startswith(('Unlisted', 'eConsultation')): return '', ''
            if re.match(r'Added views|With\b|For (?:two|three) \(\d\) examinations', own) or c['lower'] or re.search(NAMING, cap) and BARE.fullmatch(own): return capital
            if re.search(ALWAYS, up or cap) and not re.match(r'Wound', own) and not (cap[-6:].lower() in own.lower()): return capital
            if up and up != cap and not re.search(ALWAYS, up) and '(applies to' not in own: return capital
            return '', ''
        for li, l in enumerate(lines[1:], 1):
            if not l.strip() or LABEL.match(l): continue
            st = l.strip()
            if is_colhead(l): continue
            if re.fullmatch(r'(?:[A-Z][\s-]?){3,}.*', st) and st.upper() == st and re.search(r'\b[A-Z] [A-Z]', st) and not re.search(r'\d{4}', st) and len(l) - len(l.lstrip()) < 20:
                flush(); now = heading(st)
                if sub and not lines[li - 1].strip() == '' and len(last_sub) > 50 and not rows_since: now = last_sub + ' ' + now       # a heading of two lines
                sub = last_sub = now; rows_since = 0
                if any(re.match(a, now) for a, b in GROUPS): group = now
                elif not any(re.match(a, group) and re.match(b, now) for a, b in GROUPS): group = ''
                head, chain, note, bare, grp, main, area = [], [], False, False, '', '', ''; continue
            if st.startswith('These benefits cannot') or st.startswith('COLUMN C:'): continue
            m = CODE.match(l)
            if not m and l[0].isalpha() and len(st) < 110 and '...' not in st and not re.match(r'Notes?\b', st):
                below = [x for x in lines[li + 1:] if x.strip() and not is_colhead(x)][:2]
                if below and (CODE.match(below[0]) or (below[0][0].islower() and '...' not in below[0] and len(below) > 1 and CODE.match(below[1]))):
                    flush(); head = [st] if l[0].isupper() else head + [st]        # a heading at the margin, directly above its tariffs
                    chain, note = [], False; continue
            if m:
                flush(); note = False
                desc = m.group(4); lower = desc[:1].islower() or bool(GOES_ON.match(desc))
                if not lower:
                    if head:
                        grp = (head[-1] if head[-1].endswith('telephone consultation:') else functools.reduce(on, head)).strip(' :,')
                        if grp.endswith(', add') and main: grp = main + ' — ' + grp[0].lower() + grp[1:]       # "Repeat after drug administration, add"
                        else: main = grp
                    head = []
                rows_since += 1
                cur = {'code': m.group(2), 'ast': m.group(3) == '*', 'plus': m.group(3) == '+', 'desc': '', 'amts': None, 'sub': sub, 'group': group, 'grp': grp, 'lower': lower,
                       'x': next((t['x'] for t in todo if t['c'] == m.group(2)), 0)}
                rest, off = desc, m.start(4)
            elif cur and not note:
                rest, off = st, len(l) - len(l.lstrip())
            else:
                graft = re.search(r'when the recipient area for (split skin|full thickness)', st)
                if graft: area = f' (recipient area for {graft[1]} grafting)'          # two lists of the same three sizes, told apart only by their notes (page D-12)
                if re.match(r'^(Note|NOTE)s?\b', st): note = True; continue
                if note and st[:1].isupper() and not st.endswith('.'):          # a heading that follows a note: in bold, or at the margin of the tariff below it (pages A-68, G-8, G-10)
                    below = next((CODE.match(x) for x in lines[li + 1:] if x.strip()), None)
                    if mb_heads.letters(st) in bold or below and len(l) - len(l.lstrip()) <= len(below[1]) + 1: note = False
                fs = re.match(r'(.*?)\s*\.{3,}\s*F/S$', st)
                if fs:                     # a service without a tariff number ("fee for service"); indented tariffs may belong to it
                    x = max(90, next((t['x'] for t in todo if t['c'] is None), 0))
                    while todo and todo[0]['c'] is None: todo.pop(0); break
                    own = ' '.join((head if st[:1] in '(' or st[:1].islower() else []) + [fs.group(1)]).strip(' .')
                    while chain and chain[-1]['x'] >= x - 3: chain.pop()
                    chain.append({'x': x, 'o': own, 'd': name_under(chain[-1]['d'], own, len(chain) > 1, False) if chain else own}); head, note = [], False
                    continue
                if note: continue
                if cur is None and mb_heads.letters(st) not in italic and not re.search(r'\.{3,}', st) and len(st) < 160 and l[:1] == ' ' and not st[:1].isdigit():
                    if chain or (head and st[:1].isupper() and not head[-1].endswith(('—', '-', ',', 'and', 'or', 'of', 'with'))): head = []
                    head.append(st); chain = []
                continue
            if re.match(r'^(Note|NOTE)s?\b', rest.strip()):
                note = True; cur = None if cur and cur['amts'] is None else cur; continue
            fm = FEE.search(rest)
            if fm:
                cur['desc'] = on(cur['desc'], rest[:fm.start()].strip())
                while todo and todo[0]['c'] != cur['code']: todo.pop(0)
                cur['amts'] = todo.pop(0)['cols'] if todo else {}
                if not cur['amts']: raise SystemExit(f"MB: no amount found by position for {cur['code']} on page {pi + 1}")
                flush()
            else:
                cur['desc'] = on(cur['desc'], rest.strip())
        flush()
    return rows

# ---- Section C, Anesthesia: tariffs named only in its rules and in Appendix B, paid in units of the unit value rate or in dollars
ANESTHESIOLOGY = 'Anesthesiology (10)'
UNITS = r'[a-z-]+ \((\d+)\) units'
PER15 = r' per fifteen \(15\) minute period or portion thereof'
CLINIC = 'Chronic Pain Management'
C_RULES = [      # tariff, name, part of Section C, the words that set its unit value; time-based where they end in PER15
    ('8515', 'Pre-anesthetic evaluation', 'Pre-Anesthetic Evaluation', r'unit value of tariff 8515 is ' + UNITS),
    ('8508', 'Pre-anesthetic evaluation leading to delay in surgery (instead of tariff 8515)', 'Pre-Anesthetic Evaluation', r'unit value of tariff 8508 is ' + UNITS),
    ('8550', 'Consultation', 'Consultation', r'unit value of a consultation \(tariffs? 8550 or 8516\) is ' + UNITS),
    ('8516', 'Anesthetic consultation', 'Consultation', r'unit value of a consultation \(tariffs? 8550 or 8516\) is ' + UNITS),
    ('5113', 'Titration of a long-term percutaneous catheter', 'Diagnostic And Therapeutic Anesthetic Procedures', r'unit value of tariff 5113 is ' + UNITS + PER15),
    ('8570', CLINIC + ', initial assessment', CLINIC, r'\) ' + CLINIC + ' Initial Assessment tariff 8570 unit value is ' + UNITS + PER15),
    ('8437', CLINIC + ', initial assessment, virtual', CLINIC, r'Virtual ' + CLINIC + ', Initial Assessment tariff 8437 unit value is ' + UNITS + PER15),
    ('8571', CLINIC + ', follow-up assessment', CLINIC, r'\) ' + CLINIC + ' Follow-up Assessment tariff 8571 unit value is ' + UNITS + PER15),
    ('8438', CLINIC + ', follow-up assessment, virtual', CLINIC, r'Virtual ' + CLINIC + ', Follow-up Assessment tariff 8438 unit value is ' + UNITS + PER15),
    ('8517', 'Pre-operative anesthesia clinic services', 'Pre-Operative Anesthesia Clinics', r'provided in a pre-operative anesthesia clinic is ' + UNITS + PER15 + ', and claimed under tariff 8517'),
    ('8277', 'Fast Track Recovery Intensive Care Cardiac Sciences service', 'Fast Track Recovery', r'Fast Track Recovery Intensive Care Cardiac Sciences service is ([\d.]+) units' + PER15 + ', and claimed under tariff 8277')]
BLOCKS = {'A': 'evening, Monday to Friday, 1600 to 2359 hours', 'B': 'night, Monday to Sunday, 2400 to 0700 hours', 'C': 'Saturday, Sunday and Holidays, 0701 to 2359 hours'}
C_IN_FRONT = {   # headings of Appendix B that their tariffs need to be understood, and the tariffs that say it all themselves
    'Epidural Blocks': '$', 'Nerve Root or Facet Blocks': 'Nerve Root', 'Subarachnoid (spinal) Blocks': '$', 'Sympathetic Nerve Blocks': '$', 'Permanent Cryosection and/or Neurolysis': '$', 'Injection Tendon Sheath, Ligaments': 'IV ',
    'Percutaneous Insertion of long term epidural catheters': '$', 'Percutaneous Insertion of long term intrathecal catheters': 'Implantation|Percutaneous|Incision|Revision', 'Electro-Convulsive Therapy': '$', 'Patient Controlled Analgesia': '$'}
FACILITIES = {'8210': 'community facilities', '8213': 'tertiary facilities', '8216': 'rural facilities'}

def page_label(p):
    m = LABEL.match([l for l in p.split('\n') if l.strip()][-1])
    return (m[1] or m[2]) if m else ''

def unit_rate(pages):
    """The unit value rate as printed (Section C, Rule 2), and the label of its page."""
    for p in pages:
        m = re.search(r'The unit value rate is [a-z ]+\(\$([\d.]+)\)', ' '.join(p.split()))
        if m: return m[1], page_label(p)
    raise SystemExit('MB: Section C no longer reads as expected: the unit value rate')

def unit_note(txt):
    return 'The anaesthetic units beside a tariff are per 15 minutes or part of 15 minutes, paid at the unit value rate of ${} (Section C, page {}).'.format(*unit_rate(txt.split('\f')))

def section_c(pages, rows):
    """The anaesthetist's side of the manual. Every wording above must be found, or the build stops: a new edition then needs a look."""
    text, starts = '', []
    for i, p in enumerate(pages):
        ne = [l for l in p.split('\n') if l.strip()]
        if ne and ne[0].strip() in ('Anesthesia', 'Appendices') and i > 100: starts.append((len(text), i)); text += ' '.join(re.sub(r'\.{3,}', ' … ', p).split()) + ' '
    def find(rx, what):
        m = re.search(rx, text)
        if not m: raise SystemExit('MB: Section C no longer reads as expected: ' + what)
        return m
    (rate, on_page), out = unit_rate(pages), []
    def add(c, d, h, at, f, per=''):
        """`f`: units as printed (text), dollars (a number) or a percentage. `at`: a place in the text, or a page."""
        pi = (at if isinstance(at, tuple) else max(x for x in starts if x[0] <= at))[1]
        r = {'c': c, 'd': d, 's': ANESTHESIOLOGY, 'h': 'Section C: ' + h, 'p': pi + 1, 'l': page_label(pages[pi]), 'f': f}
        if isinstance(f, float):
            if per: r['fl'] = per.strip()
        elif not f.endswith('%'):
            r['f'] = f + ' units' + per
            r['note'] = f'Paid to anaesthetists by units: {f} units × the unit value rate of ${rate} (Section C, page {on_page}) = ${float(f) * float(rate) + 1e-9:,.2f}{per}.'
        out.append(r)
    for c, d, h, rx in C_RULES:
        m = find(rx, 'tariff ' + c)
        add(c, d, h, m.start(1), m[1], ' per 15 minutes' if PER15 in rx else '')
    m = find(r'unit values of the anesthetic procedural modifiers are as follows: (.+?) Note:', 'the procedural modifiers')
    got = re.findall(r'(26\d\d) (.+?) … (\d+) units', m[1])
    if [g[0] for g in got] != ['2615', '2616', '2600', '2617']: raise SystemExit('MB: Section C procedural modifiers changed')
    for c, d, n in got: add(c, 'Anesthetic procedural modifier — ' + d, 'Anesthetic Procedural Modifiers', m.start(1), n)
    for a, b, h, codes in (('unit values of the special invasive procedures are as follows:', 'Where clinical circumstances warrant', 'Special Invasive Procedures', ['2300', '2301', '9834', '2303']),
                           ('Acute pain services and unit values are as follows:', 'The tariffs listed in Rule', 'Acute Pain Services', ['8951', '8953', '8955', '8956', '8958', '8942', '8943', '8944', '8940'])):
        m = find(re.escape(a) + r'(.+?)' + re.escape(b), h)
        got = list(re.finditer(r'Tariff (\d{4})—(.+?) … (\d+) units', m[1]))
        if [g[1] for g in got] != codes: raise SystemExit(f'MB: Section C {h} changed: ' + ' '.join(g[1] for g in got))
        for g in got: add(g[1], re.split(r'(?<=[a-z)])\. ', g[2])[0].rstrip(' .'), h, m.start(1) + g.start(), g[3])
    m = find(r'1700 to 2359 hours 5556 \(5:00 p\.m\. to 11:59\) (\d+%) Seven days per week 2400 to 0700 hours 5557 \(Midnight to 7:00 a\.m\.\) (\d+%) Seven days per week '
             r'0701 to 1659 hours \(7:01 a\.m\. to 4:59 p\.m\.\) 5558 (\d+%) Saturday, Sunday and Holidays', 'the out-of-hours premiums')
    for c, d, n in (('5556', '1700 to 2359 hours (5:00 p.m. to 11:59 p.m.), seven days per week', 1), ('5557', '2400 to 0700 hours (midnight to 7:00 a.m.), seven days per week', 2),
                    ('5558', '0701 to 1659 hours (7:01 a.m. to 4:59 p.m.), Saturday, Sunday and Holidays', 3)): add(c, 'Out-of-hours premium on anesthetic services, ' + d, 'Out-Of-Hours Premiums', m.start(n), m[n])
    m = find(r'8201 St\. Boniface General Hospital Obstetrics ([\d.]+) Obstetrics and 8202 Brandon Regional Health Centre ([\d.]+) Emergency Surgery 8203 Health Sciences Centre Obstetrics ([\d.]+) '
             r'8204 Health Sciences Centre Emergency Surgery ([\d.]+) .+? 8205 St\. Boniface General Hospital Emergency Surgery ([\d.]+) 8206 Grace Hospital Emergency Surgery ([\d.]+)', 'in-hospital on-call')
    for n, d in enumerate(('St. Boniface General Hospital, obstetrics', 'Brandon Regional Health Centre, obstetrics and emergency surgery', 'Health Sciences Centre, obstetrics', 'Health Sciences Centre, emergency surgery',
                           'St. Boniface General Hospital, emergency surgery', 'Grace Hospital, emergency surgery'), 1):
        add(f'820{n}', 'In-hospital on-call anesthesia coverage, ' + d, 'In-Hospital On-Call Anesthesia Coverage', m.start(n), float(m[n]), ' per 15 minutes')
    got = {}
    for m in re.finditer(r'Tariff (82(?:1[0-8]))—Block ([ABC])(?:—one anesthetist)? at \$([\d.]+) per hour', text):
        if got.setdefault(m[1], m)[3] != m[3]: raise SystemExit('MB: two amounts for on-call tariff ' + m[1])
    if sorted(got) != [str(n) for n in range(8210, 8219)]: raise SystemExit('MB: Section C out-of-hospital on-call changed')
    for c, m in sorted(got.items()):
        where = FACILITIES[str(int(c) - 'ABC'.index(m[2]))]
        add(c, f'Out-of-hospital on-call anesthesia coverage, {where}, Block {m[2]} ({BLOCKS[m[2]]})', 'Out-Of-Hospital On-Call Anesthesia Coverage', m.start(), float(m[3]), ' per hour')
    m = find(r'Tariff 8219—Health Sciences Centre Paediatric Back-up Block C rate at \$([\d.]+) per hour', 'tariff 8219')
    add('8219', 'Out-of-hospital on-call anesthesia coverage, Health Sciences Centre paediatric back-up, Block C (24 hours on Saturday, Sunday and Holidays)', 'Out-Of-Hospital On-Call Anesthesia Coverage', m.start(), float(m[1]), ' per hour')
    # Appendix B: a list of tariffs with their unit value (dollars where two decimals are printed: the same tariffs and amounts as in Section Q)
    main = {}
    for r in rows: main.setdefault(r['c'], []).append(r)
    on, heads, cur, last = False, [], None, None
    for at in starts:
        listed = False      # a second "TARIFF PROCEDURE" line on a page starts a list of its own
        for l in pages[at[1]].split('\n'):
            st, ind = l.strip(), len(l) - len(l.lstrip())
            if re.match(r'A PPENDIX [BC]—', st): on, heads, cur, last = st[10] == 'B', [], None, None; continue
            if not on or not st or st == 'Appendices' or LABEL.match(l): continue
            if st.startswith('TARIFF PROCEDURE'):
                if listed: heads = []
                continue
            m = re.match(r'\s{0,12}(\d{4,5})(\*?\s+)(\S.*)$', l)
            if m: cur, last, listed = [m[1], '', m.start(1), m.start(3)], None, True; st = m[3]
            elif st.startswith('Note:'): cur = last = None; continue
            elif cur is None:
                if last and ind == last[1]: last[0]['d'] += ' ' + st.rstrip(' .')
                elif ind <= 12 and re.fullmatch(r'[A-Z][^.;:]{3,60}', st): heads, last = [h for h in heads if h[0] < ind - 2] + [(ind, st)], None
                continue
            v = re.search(r'\.{3,}\s*([\d,]+(?:\.\d+)?)$', st)
            cur[1] = (cur[1] + ' ' + (st[:v.start()] if v else st)).strip()
            if not v: continue
            (c, d, left, col), n, cur = cur, v[1], None
            if re.fullmatch(r'[\d,]+\.\d\d', n):
                if float(n.replace(',', '')) not in [r.get('f') for r in main.get(c, [])]: raise SystemExit(f'MB: Appendix B pays {n} for {c}, unlike the other sections')
                continue
            d, group = d.strip(' .'), ([''] + [h[1] for h in heads if h[0] <= left + 2])[-1]
            if not group and c in main: d = main[c][0]['d']
            elif group in C_IN_FRONT and not re.match(C_IN_FRONT[group], d): d = group + ' — ' + d
            add(c, d, 'Appendix B' + (', ' + group if group else ''), at, n, ' per 15 minutes' if '.' in n else '')
            last = [out[-1], col]
    return out

def rules_toc(txt):
    """Rules of Application (General Rules) titles with page labels, from the table of contents."""
    out = []
    for p in txt.split('\f')[:4]:
        for l in p.split('\n'):
            m = re.match(r'^\s*(\d{1,2})\s*[—-]\s*(.+?)\s*\.{3,}\s*(\S+)\s*$', l)
            if m: out.append({'n': int(m.group(1)), 'title': re.sub(r'\s+', ' ', m.group(2)), 'label': m.group(3)})
    return out

def label_pages(txt):
    lab = {}
    for i, p in enumerate(txt.split('\f')):
        ne = [l for l in p.split('\n') if l.strip()]
        if ne:
            m = LABEL.match(ne[-1])
            if m: lab.setdefault(m.group(1) or m.group(2), i + 1)
    return lab

VISITS = re.compile(r'\(\d{2}(?:-\d+)?(?:, \d{2}(?:-\d+)?)*\)$')           # a section of one specialty: "Rheumatology Medicine (01-3)"

# ---- tariffs whose benefit is set in the text around them (pages B-25 and B-27)
RATES = [        # tariff, name, what it pays (short: it stands where the fee does), the words of the manual
    ('8480', 'Live Telemedicine Service — Receiving Physician', 'Consultation rate', 'Claim rate equal to consultation rate for receiving physician’s bloc of practice.'),
    ('8479', 'Live Telemedicine Service — Individual Psychotherapy — Receiving Psychiatrist', 'Psychotherapy rate', 'Claim rate equal to individual psychotherapy (psychiatry rate).'),
    ('8478', 'Live Telemedicine Service — Psychiatric Care — Receiving Psychiatrist', 'Psychiatric care rate', 'Claim rate equal to psychiatric care rate.'),
    ('8481', 'Store and Forward Telemedicine Service — Receiving Physician', 'Regional exam rate', 'Claim rate equal to appropriate regional history and examination rate for receiving physician’s bloc of practice. '
     'Dermatology; Plastic & Reconstructive Surgery; Psychiatry claim rate equal to subsequent visit rate. Obstetrics and Gynaecology claim rate equal to 8505 rate. Paediatrics or General Practice claim rate equal to 8529 rate.')]

def set_in_text(pages, rows):
    visits, out = list(dict.fromkeys(r['s'] for r in rows if VISITS.search(r['s']))), []
    for pi, p in enumerate(pages):
        words = p.split()
        if 'Eligible Blocs:' in p and 'Tariff 8416' in ' '.join(words):
            for bloc, f in re.findall(r'^\s+([A-Z][A-Za-z ]+?)\s*\.{3,}\s*\$([\d,.]+)\s*$', p.split('Eligible Blocs:')[1], re.M):
                s = next((s for s in visits if bloc[:9] in s), None)        # "Anesthesia" is the section "Anesthesiology (10)"
                if not s: raise SystemExit('MB: no section for the bloc of practice ' + bloc)
                out.append({'c': '8416', 'd': 'Midwifery Assessment and Report', 's': s, 'h': 'Midwifery Assessment And Report', 'p': pi + 1, 'l': page_label(p), 'f': float(f.replace(',', ''))})
        if re.search(r'8480\s+Live Telemedicine Service', p):
            for c, d, f, said in RATES:
                gone = [w for w in said.split() if w not in words] or c not in words
                if gone: raise SystemExit(f'MB: the benefit of tariff {c} is no longer described as before')
                out.append({'c': c, 'd': d, 's': 'General Schedule', 'h': 'Telemedicine', 'p': pi + 1, 'l': page_label(p), 'f': f, 'note': 'In the words of the manual: ' + said})
    if len({r['c'] for r in out}) != 1 + len(RATES): raise SystemExit('MB: tariff 8416 or the telemedicine tariffs are no longer where they were')
    return out

def check_index(pages, rows):
    """Every tariff of the manual's own numeric index that begins a line in its pages must have been read, however it is marked."""
    have, body = {r['c'] for r in rows}, next(i for i, p in enumerate(pages) if i > 40 and p.strip().startswith('Visits/Examinations'))
    index = {c for p in pages[:body] for c in re.findall(r'(?<!\d)(\d{4,5})\s*\.{3,}\s*[A-Z]-?\d', p)}
    # Appendix A gives a unit value to a few tariffs (4307, 4308) that the manual describes nowhere
    printed = {c for p in pages[body:] for c in re.findall(r'^[^\S\n]*[^\w\s]?[^\S\n]*(\d{4,5})(?!\d)(?!\s+\d\d\.\d{3}\b)', p, re.M)}
    missed = sorted(index & printed - have)
    if len(index) < 3000 or missed: raise SystemExit(f'MB: {len(index)} tariffs in the index; not read: ' + ' '.join(missed))

def add_notes(rows, units, rate):
    """What a clinician must know before using an amount, in the row's `note`: the manual contradicts itself in these places."""
    def said(r): return ', '.join(n + f'${r[k]:,.2f}' for k, n in (('f', ''), ('tec', 'TEC '), ('pro', 'PRO ')) if isinstance(r.get(k), float))
    visits, places = {r['c'] for r in rows if VISITS.search(r['s'])}, {}
    for r in rows: places.setdefault((r['c'], r['s'] if r['c'] in visits else ''), []).append(r)        # a visit is paid by specialty; anything else is one tariff wherever it is printed
    for rs in places.values():
        amounts = {}
        for r in rs:
            if said(r): amounts.setdefault(said(r), r)
        if len(amounts) < 2: continue
        steps = [sorted({r[k] for r in amounts.values() if k in r}) for k in ('f', 'tec', 'pro')]
        raised = all(abs(b - a * 1.02) < 0.011 for v in steps for a, b in zip(v, v[1:]))
        text = [f"{a} (page {r['l']})" for a, r in amounts.items()]
        text = f"The manual prints {({2: 'two', 3: 'three'}).get(len(text), 'several')} amounts for this tariff: " + ', '.join(text[:-1]) + ' and ' + text[-1] + '.'
        if raised and len(amounts) == 2: text += ' The higher one is exactly 2% more, the size of the April 1, 2026 increase, so the lower one may be out of date.'
        elif raised: text += ' Each is exactly 2% more than the one below it, the size of the increases of April 1, 2025 and April 1, 2026, so the lower ones may be out of date.'
        for r in rs: r['note'] = text + ' Confirm with Manitoba Health before billing.'
    flat = {r['c']: r for r in units if re.fullmatch(r'[\d.]+ units', str(r['f']))}
    for r in rows:
        u = flat.get(r['c'])
        if not u or r['c'] in visits or not isinstance(r.get('f'), float): continue
        n = float(u['f'].split()[0])
        if abs(r['f'] - n * rate) > 0.02: r['note'] = (r.get('note', '') + f" Anaesthetists are paid {n:g} units for this tariff (page {u['l']}): ${n * rate + 1e-9:,.2f} at the current unit value of ${rate}.").strip()
    parts = {r['c']: r for r in rows if r['c'] in ('8869', '8870', '8871')}
    if str(parts['8871']['f']).startswith('98. '):
        a, b = parts['8869']['f'], parts['8870']['f']
        parts['8871']['note'] = f'The manual prints this amount as “98.”, without its cents. The two parts, tariffs 8869 (${a:.2f}) and 8870 (${b:.2f}), add up to ${a + b:.2f}.'

def extract(pdf=PDF):
    txt = raised(subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True, check=True).stdout)
    pages, printed = txt.split('\f'), mb_heads.lines(pdf)
    rows = parse(txt, printed_amounts(pdf), mb_heads.types(printed))
    for lost in mb_heads.place(rows, printed): print(lost)
    if any('note' in r for r in rows) and 'Those benefits denoted by + include harvesting of bone and cartilage grafts.' not in ' '.join(txt.split()): raise SystemExit('MB: “+” beside a tariff has another meaning now')
    units, rows = section_c(pages, rows), rows + set_in_text(pages, rows)
    add_notes(rows, units, float(unit_rate(pages)[0]))
    check_index(pages, rows + units)
    for said in mb_notes.add(rows + units, printed, {r['c'] for r in rows if VISITS.search(r['s'])}): print(said)
    return txt, rows + units

if __name__ == '__main__':
    txt, rows = extract()
    print(len(rows), 'rows', len({r['c'] for r in rows}), 'codes')
    json.dump(rows, open('/tmp/mb_rows.json', 'w'), indent=0)
