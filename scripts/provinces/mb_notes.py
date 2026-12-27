"""The notes of Manitoba's Physician's Manual, each at the tariffs it is about.

Below a tariff the manual prints when it may be claimed, how often, by whom and together with what; above a group it prints what holds for all of its tariffs.
The page of one tariff has to say both, so every such text goes, in the words of the manual, to
- the tariff above it, and every tariff that it names in one list with that one ("Tariffs 1250, 1252, 1253 and 1254 include ..."),
- all tariffs above it since the last heading, when it speaks of "the above tariffs",
- the tariffs below it, when it stands below a heading: those that it names, or else all that stand below that heading.
Where these rules say too much or too little, the table says it, as read on the pages of the edition of April 1, 2026. A paragraph that begins at the margin is about
its group or about the whole section: only the table knows. The build tells of every paragraph that the table does not have, and of every line of the table that finds
nothing: look at the page and add, correct or delete the line."""
import re
import mb_heads

# "# section" ("*": any), then "how a text begins (after "Note: 1)") = the tariffs it is about": their numbers, "0307 … 0310" for all that are printed from the one to
# the other, or: own (the tariff above it), above (all above it since the last heading), below (all below the heading it stands under), section (all of the section),
# named (all of the section that it names), - (it is not shown). A text is parted where a line of the manual begins like a line of the table.
TABLE = '''
# *
Hospital Care Premium = named
The Hospital Care Premium also applies = named
Extended clinic hour premiums shall apply = 5530 5531
When 8345, or 8321 is provided by telephone = named
“Unassigned Patient” means = own
Guideline = -
Preamble = -
Add 50% to fee payable = named
# Geriatric Medicine (01-2)
A Geriatric Social Interview is defined = 8436
# Paediatrics (02)
These fees apply to physicians providing intensive care to neonate = 8300 … 8308
Level A Infants = 8300 8301 8302
Level B Infants = 8303 8304 8305
Level C Infants = 8306 8307 8308
These fees apply to physicians who provide = below
# Psychiatry (03)
In addition to the visit codes = -
“Unassigned Patient” means = 8595 8596
Patient must be under eighteen (18) years of age = own
Community psychiatric care following patient discharge = below
The Psychiatry Intake Registry must be located = 8466 8467 8468
A Child and Youth Management Conference is defined = 8472
A Patient Care Family Conference is defined = 8475
A Psychiatric Social Interview is defined = 8476
Group psychotherapy is defined = 8444 8446
Tariff rate is payable for each of the first two full fifteen (15) minute = 8444 8446
Psychiatric care means = 8584
Enhanced psychiatric treatment administration = 8488
Payable to a Psychiatrist for a two-way = 8007 8008
# General Practice (11)
10% will automatically be applied to tariffs = named
# General Schedule
On weekdays, excluding Saturday, Sunday and Holidays = own
Seven days per week = own
On Saturday, Sunday and Holidays = own
After Hours Premiums shall apply = 5555 5553 5550
For obstetrical deliveries, including caesarean sections = 5555 5553 5550
Whenever a physician is required to make a special trip = 8561 8598 8566 8567 8563
Exclusions: = 8561 8598 8566 8567 8563
Detention time means the doctor = 8572 8573 8574 8565 8630
An appropriate examination/visit tariff may be claimed in lieu of 8572 = 8572 8573 8574 8565
Detention time means the physician = 8632
Group psychotherapy is defined = 8589
Palliative care is the care = 8585
See Rule 18 = own
One (1) Surgical BMI Supplement is payable = 0021 0022 0023 0024 0050
A BMI Supplement may be claimed where = 0021 0022 0023 0024
A Midwifery Assessment and Report is the situation = 8416
Eligible Blocs: = -
Definitions = 8480 8479 8478 8481 8482
# Therapeutic Injections and Immunizations
These benefits under this section are for the procedure alone = section
No visit benefit will be paid in addition to the following procedures = below
These patients are defined as = 8409
Immunizations are an excluded service = 8731 … 8800
# Allergy
The benefits under this section are for the procedure alone = section
Allergy Tests as an aid = 9860 … 9867
Office visits will be paid in addition to the allergy injection = 9865 9864
# Surgical Assistant
A Surgical Assistant is defined = -
# Anesthesia
Tariff 8515 is for a pre-anesthetic evaluation = 8515 8508
Tariffs 2615, 2616, 2600 and 2617 are anesthetic procedural modifiers = 2615 2616 2600 2617
The unit values of the anesthetic procedural modifiers = -
Tariff 5113 is Titration of a Long-Term Percutaneous Catheter = 5113
Chronic Pain Management Services shall only be claimable = 8570 8437 8571 8438
Chronic Pain Management Initial Assessment tariff 8570 = 8570 8437
Chronic Pain Management Follow-up Assessment tariff 8571 = 8571 8438
Out-of-hours premiums do not apply to the first case = 5556 5557 5558
Pre-operative anesthesia clinics shall only be held = 8517
Sessions approved and funded = -
Special invasive procedures for the purpose of monitoring = 2300 2301 9834 2303
The unit values of the special invasive = -
Where clinical circumstances warrant, an anesthetist may claim more than one = 2300 2301 9834 2303
Tariff 8956 = 8956
Tariff 8958 = 8958
Tariff 8942 = -
Tariff 8943 = 8943
Tariff 8944 = -
Tariff 8940 = -
The tariffs listed in Rule of Application for Anesthesia Services 14 a) = 8951 8953 8955 8956 8958 8942 8943 8944 8940
A consultation (tariff 8550) may be claimed by an anesthetist = 8550 8516
In-Hospital On-Call Anesthesia Coverage is time based = 8201 … 8206
Out-of-Hospital On-Call Anesthesia Coverage is time-based = 8210 … 8219
Where an anesthetist who is providing On-Call Out-of-Hospital = 8210 … 8219
# Appendices
The unit value of the Fast Track Recovery = 8277
Anesthesia Miscellaneous = -
Patient controlled analgesia means = 8406 8407
Tariffs 5396 and 5398 are limited = -
Bilateral lesioning shall be claimed = -
If any of these days falls on a Saturday = -
HSC Paediatric backup is for = -
There is no charge for the cardiopulmonary bypass operator = -
All services were provided = -
Tariffs 8515, 2616, 2301 and the first two = -
# Integumentary System
When a surgical procedure is indicated by an asterisk = -
In multiple surgical services done on the same day = below
The following tariffs are not to be used for ordinary = 0104 … 0227
Excision and/or repair by adjacent tissue transfer = below
For each additional 19 sq. cm. in the above procedures = 0307 0308 0309 0310
Definition/Required Elements of Service = 0133 0134
Benefits for the following tariffs do not include extensive immobilization = below
Benefits for revision will be calculated = 0347 0348 0378 0379
A ratio of 2:1 mesh or greater is utilized = 0480 0481
For benign and malignant lesions, when the recipient area for split skin = 0121 0122 0123
For benign and malignant lesions, when the recipient area for full = 0124 0126 0127
# Breast
These procedures have certain restrictions under the Regulations = below
# Musculoskeletal System
Benefits include the application of first cast = 0549 … 0989
Biopsy preceding definitive surgery = 0549 0551 0550
The assignment of the grade of an open fracture = 0990 0991 0992 0993
Those benefits denoted by + = -
When anterior and posterior spinal procedures are performed = 1230 … 1210
Payable only as add-ons to maxillo-facial procedures = 0651 0652
Each add-on is payable at 100% = above
A maximum of five (5) add-ons may be claimed per joint = above
Repair of periprosthetic femoral fracture = below
All arthroplasty fees include associated bone and soft tissue procedures = above
Manitoba will pay an additional $80 for the first digit = 1540 1542 1543 1544 1545 1546 1547
# Respiratory System
These items may be claimed by appropriately trained specialists = 2030 2031
Intercostal neurolysis for non-union = 2213 2214 2215 2216 2217
No visit benefit will be paid in addition to the following procedures = below 8862 8860 8861 8865 8863 8864 8868 8866 8867 8871 8869 8870
The following complex lung function tests = 8815 … 8846
The Notes 1, 2 and 3, under LUNG FUNCTION TESTS apply = below
Tariffs 8875 and 8876 may only be claimed = 8875 8876
# Cardiovascular System
Numbers (1) through (4) are applicable = 9836 9837 9838
For multiple open heart procedures = below
Graft Replacement of Anastomotic Aneurysm include = below
Above procedures apply to any vascular surgical service = 2431 2433
These procedural benefits are intended to cover compensation = 6200 … 6266
COLUMN C: = -
# Digestive System
Patients will have previously undergone some or all of the following: a = 3215 3216
“Symptomatic patient” includes = 3185 3186
Payable only for echo-endoscope = below
Tariff 3024 through tariff 3036 may be claimed = 3020 3022 3024 3026 3028 3030 3034 3036
Tariff 3020 may not be claimed with tariff 3022 for the same sitting = 3020 3022 3024 3026 3028 3030 3034 3036
# Urinary System
Fees listed for urodynamic services are payable in hospital = above
The Rules of Application apply in the urinary system = -
# Hemodialysis
Performance of hemodialysis includes = 9798 9799 9801 9802 9805 9807 9806 9819
When chronic dialysis patients require acute dialysis services = 9798 9799
# Male Genital System
Only one (1) service, total, of tariffs 4305*, 4314* or 4315* = 4305 4314 4315
# Female Genital System
Tariff 3540, 3572*, and 3574* may not be claimed in addition = own
# Obstetrics
Please refer to General Schedule = -
Obstetrics (Amended = -
# Nervous System
Are paid as benefits only when injections are made = 5311 … 5301
Tariff 5319 may be claimed for major nerve blocks = 5319
The benefit includes whatever number of injections = 5311 … 5319
May be claimed by physicians designated as Physiatrists = 8925 8926 8927
Botulinum toxin injections are indicated = 9731 9733 9735
See Rules 25 to 29 = -
# Ocular System
For bilateral ultrasonography procedures = 9890 9891 9892 9893 9894 9895
The following procedure has a single benefit = 5500
Excimer laser surgery is an insured service = 5453 5454
# Audio-Vestibular System
A maximum of three (3) advanced tests are payable = below
# Diagnostic Radiological Procedures
Column Tec. = -
Column C: = -
For Column C = -
When examination includes routine views of two (2) areas = 7035 7037 7036 7038 7193 7054 7194 7061 7034 7057 7402
Additional CT scans of different anatomic regions = 7112 … 7231
For all above Angiography procedures = 7120 … 7178
These procedural benefits are intended to cover compensation = 6200 … 6266
The following tariffs may be claimed by neurosurgeons = below
Where a sonologist provides interventional = -
# Nuclear Medicine—In Vivo
Column Tec. = -
This is the fee for the professional services only = -
Nuclear medicine—in Vitro = -
# Laboratory Procedures (Short List)
Claims for the following procedures will be accepted = section
For two (2) or more of the following hematology procedures = 9312 9147 9150
Claims are to be made under the tariff numbers = 9312 9147 9150
'''

MARGIN = 85          # a tariff and a paragraph begin left of it, a note right of it
SMALL = 10           # type under this size: the title and the number of the page, footnotes about a specialty, the heads of columns
RULES = re.compile(r'Anesthesia$|Appendices$|\d')          # pages of rules and tables: only what the table takes from them
FURNITURE = re.compile(r'^These benefits cannot be correctly interpreted|^application\.?$|^TARIFF PROCEDURE UNITS$', re.I)
ENDS = re.compile(r'\.{3,}|\d\.\d\d$|F/S$|By Report$')          # the last line of a tariff's name: dots, an amount
ITEM = re.compile(r'\.{4,}')          # a service without a tariff: "Removal of sutures by other than the surgeon ....... F/S"
NOTE = re.compile(r'(?:Notes?|NOTES?|Rules)(?::| (?=\d\)))\s*|Notes? (?=[A-Z])')
FIRST = re.compile(r'^(?:(\d{1,2})\.?\)|[a-z]\)|[ivx]+\)|•)\s*')
ROMAN = 'i ii iii iv v vi vii viii ix x xi'.split()
POINTER = re.compile(r'\d{4,5}\*? [^(]*— ?See ')          # a tariff that has its amount elsewhere: "8416 Midwifery Assessment & Report—See General Schedule"
ENDED = re.compile(r'(?:[.!?]["”)]?|\.html?)$')
TARIFF = r'(?<![\d$.,])\d{4,5}(?![\d%]|\.\d|,\d{3})\*?'
LIST = re.compile(rf'{TARIFF}(?:(?: ?(?:,|and/or|and|or|to|through|&|-|–|—|/))+ ?(?:tariffs? )?{TARIFF})*')
SUBJECT = re.compile(rf'(?:(?:For|Fees for|The fees for|Only one(?: \(1\))?(?: service, total,)? of)\s+)?(?:[Tt]ariffs?\s+)?({LIST.pattern})')          # "Tariffs 4481, 4484 and/or 4494 are payable at 75% ..."
ONLY = re.compile(rf'[Aa]pplies only to tariffs? ({LIST.pattern})')
ABOVE = re.compile(r'\babove (?:\w+ (?:\(\d+\) )?)?(?:tariffs|services|procedures|fees|aneurysms|Angiography procedures|are payable)\b|\blisted above\b', re.I)
PLACE = re.compile(r'^(?:Below tariffs? [\d, and]+|Under “.*?”): ')          # what add() says of a note that is printed elsewhere
FOLLOWING = re.compile(r'\bfollowing\b')
ELSEWHERE = re.compile(r'^(?:.{0,110}(?:[-—–,(]\s*|\s)|)see\b[^.]{0,60}\.?$|^.{0,90}(?<!\.)$', re.I)          # "Skull, depressed—See Nervous System", or the heading of a few tariffs in ordinary type


def table():
    section, out = '', []
    for line in filter(None, TABLE.strip().split('\n')):
        if line[0] == '#': section = line[2:]; continue
        begins, about = line.rsplit(' = ', 1)
        out.append({'section': section, 'line': line, 'begins': begins, 'about': about.split(), 'used': False})
    return out


def bare(words):
    """A text without the "Note: 1)" in front of it."""
    return FIRST.sub('', NOTE.sub('', words, count=1) if NOTE.match(words) else words, count=1)


def texts(order, places):
    """The printed texts between the tariffs: {'page', 'at': its place in order, 'last': the place of the tariff above it, 'own': the same, but None for a paragraph,
    'under': the headings in force, 'section', 'words', 'line': its line of the table}."""
    out, last, text, name, here, section = [], None, None, False, [], ''
    for at, (kind, n, what, under, line) in enumerate(order):
        if kind == 'section': last, text, name, section, here = None, None, False, what, [p for p in places if p['section'] == what] + [p for p in places if p['section'] == '*']
        elif kind == 'heading': last, text, name = None, None, False
        elif kind == 'tariff': last, text, name = at, None, not ENDS.search(line['text'])
        elif kind == 'lost' or line['size'] < SMALL or FURNITURE.search(what): pass
        elif POINTER.match(what): text, name = None, False
        else:
            entry, note = next((p for p in here if bare(what).startswith(p['begins'])), None), bool(NOTE.match(what))
            if name and not entry and not note: name = not ENDS.search(what); continue
            name, margin, number = False, line['x'] - (36 if n % 2 else 0) < MARGIN, FIRST.match(what)
            if not text or note: goes_on = False
            elif entry: goes_on = entry is text['line']
            elif number and number[1] and number[1] != '1': goes_on = f'{int(number[1]) - 1})' in text['words'] or not ENDED.search(text['words'])
            else: goes_on = margin == text['margin'] or not ENDED.search(text['words'])         # "Tariff 5319 may be claimed ... when:", then "1) No anaesthetist ..." further in
            if not goes_on:
                text = {'page': n, 'at': at, 'last': last, 'own': None if margin and not note else last, 'under': under, 'section': section, 'words': '', 'line': entry, 'note': note}; out.append(text)
                if entry: entry['used'] = True
            text['words'] += (':' if text['words'] and text['title'] else '') + ('' if not text['words'] or re.search(r'\S[-—–/]$', text['words']) else ' ') + what
            text['margin'], text['title'] = margin, (line['bold'] or entry and bare(what) == entry['begins']) and not re.search(r'\W$', what)          # "Hospital Care Premium", then its text
            if ITEM.search(what) and not text['note']: text = None
    return out


def lists(words, known):
    """The tariffs that a text names, in the lists it names them in; "4022 to 4026" and "1236-1240" are all the known tariffs between the two."""
    out = []
    for m in LIST.finditer(words):
        parts = re.split(rf'({TARIFF})', m[0]); found = []
        for i in range(1, len(parts), 2):
            c, link = parts[i].rstrip('*'), parts[i - 1]
            if re.search(r'to|through|-|–|—', link) and found and found[-1] < c: found += [k for k in known if len(k) == len(c) and found[-1] < k < c]
            found.append(c)
        out.append([c for c in dict.fromkeys(found) if c in known])
    return [l for l in out if l]


def about(text, order, here, lost):
    """The places in order of the tariffs a text is about; None when only the table can say it. here: the places of the tariffs of its section."""
    code = lambda at: order[at][2]['c']
    known, words = sorted({code(at) for at in here}), bare(text['words']); named = lists(words, known)
    heading = next(at for at in range(text['at'], -1, -1) if order[at][0] in ('heading', 'section'))
    group = [at for at in here if heading < at < text['at']]          # the tariffs since the last heading
    below = [at for at in here if at > text['at'] and text['under'] and any(h is text['under'][-1] for h in order[at][3])]

    def rows(codes, among):
        """The rows of these tariffs: of one that is printed several times, those of the group before those elsewhere in the section."""
        return [at for at in here if code(at) in codes and (at in among or not any(code(x) == code(at) for x in among))]
    everyone = rows({c for l in named for c in l}, group + below)
    if text['line']:
        out, says = [], text['line']['about']
        for i, w in enumerate(says):
            if w == '…': continue
            found = {'own': [text['last']] if text['last'] else [], 'above': group, 'below': below, 'section': here, 'named': everyone, '-': []}.get(w)
            if found is None: found = rows({w}, group + below) or [at for at, o in enumerate(order) if o[0] in ('tariff', 'lost') and o[2]['c'] == w]
            if says[i - 1] == '…' and i > 1 and out and found: found = [at for at in here if out[-1] < at <= next((x for x in found if x > out[-1]), out[-1])]
            if not found and w.isdigit(): lost.append(f'MB: mb_notes.py: tariff {w} was not found for "{text["line"]["line"]}" of {text["section"]}')
            out += found
        return sorted(set(out))
    if not text['note']:
        if RULES.match(text['section']): return []
        after = next((order[at][2] for at in here if at > text['at']), {})          # the common part of a few names stands above them: "Abrasion of skin, total face for removal of scars and acne scars", "primary", "secondary"
        if ITEM.search(text['words']) or ELSEWHERE.search(text['words']) or mb_heads.letters(words) in mb_heads.letters(after.get('u', '') + after.get('d', '')): return []
    only = {c for m in ONLY.findall(words) for l in lists(m, known) for c in l}
    if only: return rows(only, group)
    if text['own'] is not None:
        own = code(text['own']); first = SUBJECT.match(words); together = {c for l in named if own in l for c in l}
        with_it = together | {c for l in lists(first[1] if first else '', known) for c in l}
        more = group if ABOVE.search(words) and not together else rows(with_it - {own}, group)
        return sorted({text['own'], *more})
    if group or text['margin'] and not text['note']: return None
    return below if FOLLOWING.search(words[:160]) and below else [at for at in everyone if at in below] or everyone or below or None


def letters(words): return re.sub(r'\W', '', PLACE.sub('', words)).lower()


def shown(words):
    """A text as the app says it: without "Note:" and without a lone "1)" in front, and with a full stop."""
    said = re.sub(r'\s*\.{4,}\s*', ' … ', re.sub(r'\s*\.{4,}\s*\d+ units$', '', NOTE.sub('', words, count=1) if NOTE.match(words) else words))
    said = re.sub(r' +(?=[.,;](?: |$))', '', said).strip(); first = FIRST.match(said)
    if first:
        mark = first[0].strip().rstrip('.)')
        after = mark if mark == '•' else str(int(mark) + 1) if mark.isdigit() else ROMAN[ROMAN.index(mark) + 1] if mark in ROMAN else chr(ord(mark) + 1)
        if not re.search(rf'(?<!\w){after}' + (r'\.?\)' if mark != '•' else ''), said[first.end():]): said = said[first.end():]
    return said + ('' if re.search(r'[.!?:;]["”)\]]*$', said) else '.')


def in_print(rows, pages):
    """The rows in printed order (the list has the tariffs of the anesthesia tables and of running text at its end). Of a tariff printed twice on a page, the first row is the
    first line; a tariff whose number begins no line stands at the end of its page."""
    out, at = [], {}
    for i, r in enumerate(rows): at.setdefault(r['p'], []).append({**r, 'row': i})
    for n in sorted(at):
        spots = {}
        for y, (size, what, _) in enumerate(mb_heads.read(pages[n - 1][1:], {r['c'] for r in at[n]})):
            if size is None: spots.setdefault(what, []).append(y)
        keys = [spots[r['c']].pop(0) if spots.get(r['c']) else len(pages[n - 1]) for r in at[n]]
        out += [r for _, _, r in sorted(zip(keys, range(len(keys)), at[n]))]
    return out


def add(rows, pages, visits):
    """Gives every row its notes, as a list of texts in row['n']: its own, those printed below another tariff, those of its groups (the narrowest first), and those
    printed where the manual has the same tariff again (visits: the numbers of the visits, which are tariffs of each specialty). Returns a message for every paragraph
    that the table does not have and every line of the table that finds nothing. pages: mb_heads.lines()."""
    order, here, lost, said, same = [], [], [], {}, {}          # said: the place of a row -> {words: [rank, the tariffs above, the heading]}
    mb_heads.place(in_print(rows, pages), pages, order)
    places, starts = table(), [at for at, o in enumerate(order) if o[0] == 'section'] + [len(order)]
    for text in texts(order, places):
        if text['at'] not in here: here = range(max(at for at in starts if at <= text['at']), min(at for at in starts if at > text['at']))
        to = about(text, order, [at for at in here if order[at][0] in ('tariff', 'lost')], lost)
        if to is None: lost.append(f'MB: mb_notes.py: page {text["page"]} of the PDF: which tariffs is this about? "{text["words"][:90]}"'); continue
        words, own = shown(text['words']), order[text['last']][2]['c'] if text['last'] else ''
        names = {m.rstrip('*') for m in re.findall(TARIFF, words)}; many = len(names) > 30
        brief = LIST.sub(lambda m: f'[{len(names)} tariffs, this one among them]' if len(re.findall(TARIFF, m[0])) > 30 else m[0], words)
        for at in to:
            c, over = order[at][2]['c'], [h[1] for h in text['under'] if RULES.match(text['section']) or any(h is x for x in order[at][3])]
            note = text['own'] is not None and not (text['line'] and to[0] > text['at'])          # a note below a tariff; or else a rule above the tariffs
            rank = 0 if at == text['last'] else 1 if note else 2
            entry = said.setdefault(at, {}).setdefault(brief if many and c in names - {own} else words, [(3,), [], ''])
            entry[0] = min(entry[0], (rank, -len(over) if rank == 2 else 0, text['at']))
            if c in names and (own in names or not note): pass
            elif note: entry[1].append(own)
            else: entry[2] = over[-1] if over else '' if text['under'] else text['section']
    for at, found in said.items():
        notes = []
        for words, (rank, below, over) in sorted(found.items(), key=lambda x: x[1][0]):
            notes.append(('' if not rank[0] else f'Below tariff{"s" * (len(below) > 1)} {" and ".join(filter(None, [", ".join(below[:-1]), below[-1]]))}: ' if below else f'Under “{over}”: ' if over else '') + words)
        rows[order[at][2]['row']]['n'] = notes
    key = lambda r: (r['c'], r['s'] if r['c'] in visits else '')
    for r in rows: same.setdefault(key(r), []).append((r['l'], list(r.get('n', []))))
    for r in rows:
        have = {letters(n) for n in r.get('n', [])}
        for page, notes in same[key(r)]:
            for n in notes:
                if letters(n) in have: continue
                have.add(letters(n)); r.setdefault('n', []).append(f'On page {page}' + (', ' + n[0].lower() + n[1:] if PLACE.match(n) else ': ' + n))
    lost += [f'MB: mb_notes.py: nothing found in {p["section"]} for "{p["line"]}"' for p in places if not p['used']]
    return lost
