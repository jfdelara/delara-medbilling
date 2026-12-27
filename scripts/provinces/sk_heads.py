"""The headings of Saskatchewan's Payment Schedule: which codes stand below which heading.

The schedule prints a heading in bold above the first of its codes and does not say where it ends. Most headings hold up to the next one, also over the
end of a page ("Procedures", "Arthroplasty"). Three things cannot be seen on the page and are written down here, as read on the pages of the edition of
October 1, 2026: a heading that holds the headings below it ("FRACTURES", then "Upper Extremity"), one that is for a few codes only, after which the wider one
goes on ("Tongue": 45L to 49L, then again "Head and Neck"), and one that is not in bold. A new heading needs no line here. When a line finds no
heading any more, extract() says so: look at the page and correct or delete the line."""
import re

# section, level, heading (how it begins), "= the numbers of its codes" when it ends before the next heading.
# Level 1 Procedures: named only for codes that have no other heading. 3 and 4 hold the headings below them. 5 as every other heading. 6 and 7 stand inside one of level 5.
# With "!" the heading ends the holders above it, with "0" everything above it. "p": not printed in bold (or not alone), "c": what follows these words is left out,
# "~": not a part of the heading it interrupts. "x": no heading, but the one above ends here. "-": no heading.
PLACES = '''
A 5   sgi medical driver fitness review = 70-71 74
A 4   youth drug detoxification and stabilization = 85-90
A 4   emergency resuscitation = 220-226
A -   applies to codes
A 5   specimen collection and referral = 204-206
A 5c  angiography procedures for non-radiologists = 443-447 545 548 648
A 5p  procedures under fluoroscopic, ct or ultrasonic guidance for non-radiologists
A 4   echocardiography
A 0   geriatric assessment unit
A 4c  surcharges - special calls
A 5!  pediatric age supplement
A 4   emergency room coverage
A -   hours$
A -   designated
A -   city / town postal code
A -   facility postal code
A 5p  d. family physician on-call coverage - provincial and regional hospitals
A 5!  telemedicine supplement
A 5   remote consultation between physicians = 762 769
A 4   telephone calls/facsimile/email initiated by allied health care personnel
A 5!  telephone calls/facsimile/email on behalf of a palliative patient
B 5   case conference = 42-44
B 5p  supportive care = 52-53
B 5   hepatitis c - monthly stipend = 57
B 5   monthly stipend for overseeing methadone = 60-62
B 5p  emergency medicine-visits = 73 85
C 6   extended/complex pediatric consultation = 12-13
D 6   cardiopulmonary exercise testing = 64 67
D 4   pulmonary$
D -   spirometry - codes
D 5   simple spirometry = 600-603
D 5   full spirometry = 610-613
D 6   repeat after bronchodilators = 602-603 612-613
D 5!  gi tract
D 5   peritoneal dialysis = 121 130-132
D 5   polysomnography = 281-291
E 4   psychotherapy$ = 33-39
F 6   biopsy of skin = 100-103
G 5   genetic interview or counselling = 31
G 5p  counselling -- individual or family = 38-39
H 5   virtual care services = 809
H 5p  anesthetics = 500-507
H 5   complex anesthesia premiums = 540 545 580 585
H -   anesthesia categories
H -   low complexity
H -   medium complexity
H -   high complexity
H 5   nerve blocks = 94-158
H 6   peripheral or paravertebral nerves = 98-101
H 4   pain management = 190-203 600-601 667 805
H 5   epidural anesthesia = 600-601 667
H 4   intensive care$
J 5   surgical assistant for scheduled surgery = 80-81
K 4   spine surgery
K 5   instrumentation - below c2 = 590-594
L 6   tongue = 45-49
L 6   indwelling tunnelled pleural catheter = 104-105
L 6   pericardiectomy = 123 623
L 3   arteries
L 4   bypass graft (occlusive
L 5   bifurcation grafts = 460-461 568 668 768
L 4   bypass graft with thromboendarterectomy = 790-791
L 4   thromboendarterectomy = 469-474
L 5!  varicose veins
L 6   umbilical hernia = 251-253
L 6~  pancreas / spleen = 419-423 620-621
L 6   lesion removal by surgical excision
L 7   under 1 cm = 857-859
L 7   over 1 cm = 860-865
L 6   lipoma or subcutaneous tumor = 867-870
L 5c  plantar warts
L 5   lacerations = 890-896
L 5   split thickness skin grafts = 710-712
L 4   vascular laboratory
L 5!  endoscopy
L 6   endoscopic ultrasound = 490-497
M -   classification of bones
M 4   fractures
M 6   distal end of humerus = 209 212
M 4   joints
M 5   hammer and claw toe = 457-461
M 5!  bursae
M 4   tendons, tendon sheaths and fascia
M 6   hip adductors = 649-653
M 6   repair or suture - extensor tendon = 690-695
M 6   transfer or transplant of tendon = 698-702
M 5!  extremities - incision
N -   surgery of appearance
N -   preamble
N -   face and neck
N -   other body areas
N 3   treatment of soft tissue injury
N 4   grafts (
N 4   burns (
N 5   burns - surgical debridement
N 4   wounds (
N 5!  flaps or tubes of skin from a distance
N 5p  excision and/or repair by adjacent tissue transfer or rearrangement i.e. z-plasty, rotation flap, advancement flap, double pedicle flap, etc. = 260-268
N 5p  assessment rules for microvascular surgery = 500-506
P 4   obstetrics
P 5   procedures
P 4   gynecology
P 6   hysterectomy - open = 122-126
P 5   prolonged surgical treatment of complicated pelvic disease = 144-145
P 5   salpingostomy = 236-237
P 5!  bmi supplement
R 5   virtual care services = 807-811
R 6   penile curvature correction = 55-57
R 5   removal of calculi = 253-255
R 5   renal homotransplantation = 300-311 340
R 6   donor nephrectomy = 300-301 311
S x   ophthalmology$
S 5   cycloplegic retinoscopy = 15-16
S 5   optical coherence tomography = 581-582
S 4   eyelids
S 5   blepharoplasty = 61-62 276-277
S 5   trichiasis = 66 431-432
S 5   districhiasis = 436
S 5   lid lengthening = 444-446
S 5   lid laceration = 72-73 448-449 454
S 5!  lacrimal tract
S 5   extraocular muscles = 130-134
S 6   diabetic retinopathy = 175-176
S 4   vitreous = 136 141 220-226 230-234 252 254 285-286 325 515-518 755-757
S 5   posterior vitrectomy = 136 224-225 230-232 325 757
T 5   electronystagmography = 443-444
T 6~  sinus = 116-127 520
T -   transphenoidal exposure of pituitary
V 4   chemistry$
V 5!  chemistry - 
V 6~  hepatitis testing = 370-371
W 4   obstetrics
W 5   third trimester = 403 413 423 433
W 5!  gynecology
X 5   miscellaneous -- with contrast media = 320-336
X -   *note
X 6   portacath = 663-665
'''


def plain(text):
    """Capitals, dashes and spaces are not always printed the same way."""
    return re.sub(r'\s+', ' ', re.sub('[–—−]', '-', text)).strip().lower()


def numbers(text):
    """ "250-252 317" -> {250, 251, 252, 317} """
    out = set()
    for part in text.split(): a, _, b = part.partition('-'); out |= set(range(int(a), int(b or a) + 1))
    return out


def entry(text):
    """ "L 6  tongue = 45-49" -> a line of the table"""
    at, what, words, _, codes = re.match(r'(\w) (\S+) +(.*?)( = ([\d\- ]+))?$', text).groups()
    return {'s': at, 'level': re.sub(r'\D', '', what), 'flag': re.sub(r'\d', '', what), 'words': words, 'codes': numbers(codes or '')}


TABLE = [entry(t) for t in PLACES.strip().split('\n')]


def known(section, text, bold):
    """The line of the table for a printed heading."""
    said = plain(text)
    for t in TABLE:
        if t['s'] == section and (bold or 'p' in t['flag']) and (said == t['words'][:-1] if t['words'].endswith('$') else said.startswith(t['words'])): return t


def shown(text):
    """A heading without the list of its codes ("Burns (120N to 125N, 130N, 132N)"), the mark of a remark and the halves of a word divided at a line end."""
    text = re.sub(r'\s*(?:\((?:\d+[A-Z]|to|and|or|[,\s–-])+\)|[–-] \d+[A-Z](?:, \d+[A-Z])*)$', '', text.strip()).rstrip('*').strip()
    return re.sub(r'(?<=[a-z])- (?=(?!and\b|or\b|to\b)[a-z])', '-', re.sub(r'\s*\((?:continued|cont\'?d?\.?)\)$', '', text, flags=re.I))


def place(sequence):
    """sequence: ('S', section), ('H', words, bold) and ('C', row) in the order printed. Gives every row its heading, the widest first: "FRACTURES › Upper Extremity"."""
    above, section, found, before = [], '', set(), ''
    for kind, what, *bold in sequence:
        if kind == 'S':
            if what[8:9] != section: above, section = [], what[8:9]
        elif kind == 'H' and before == 'H' and what.startswith('Total care') and above: above[-1]['words'] += f' ({shown(what)})'        # "Treatment of ununited fractures by bone stimulator"
        elif kind == 'H':
            line = known(section, what, bold[0]); words = shown(what)
            if line: found.add(id(line))
            if not line and not bold[0] or line and line['flag'] == '-': continue
            flag, level = (line['flag'], int(line['level'] or 5)) if line else ('', 1 if plain(words) == 'procedures' else 5)
            if 'p' in flag or 'c' in flag: words = shown(what[:len(line['words'])])          # what plain() takes away stands behind it
            if 'x' in flag or not level: above = []
            elif '!' in flag: above = [h for h in above if h['level'] < 3]
            else: above = [h for h in above if h['level'] < level]
            if 'x' not in flag: above.append({'level': level or 5, 'words': words, 'codes': line['codes'] if line else set(), 'alone': '~' in flag, 'used': False})
        else:
            number = int(what['c'][:-1])
            for h in [h for h in above if h['codes'] and number not in h['codes']]:                          # it ended before this code, and with it what stood inside it; a heading printed since then is for this code
                above = [q for q in above if q is not h and not (q['used'] and q['level'] > h['level'])]
            say = [h for h, below in zip(above, above[1:] + [None]) if below is None or h['level'] > 1 and not below['alone'] and not below['words'].startswith(h['words'])]       # not "Burns › Burns - Surgical Debridement"
            what['h'] = ' › '.join(h['words'] for h in say)
            for h in above: h['used'] = True
        before = kind
    return [f'SK: sk_heads.py: no heading "{t["words"]}" in section {t["s"]}' for t in TABLE if id(t) not in found]


def news(old, new):
    """The headings that only one of two lists has: what to look up on the pages of a new edition."""
    out = []
    for word, a, b in (('new', new, old), ('gone', old, new)):
        for h in a['subs']:
            if h in b['subs']: continue
            rows = [r for r in a['rows'] if a['subs'][r['h']] == h]; codes = [r['c'] for r in rows]
            out.append(f'{word}, page {rows[0]["p"]}: {h or "(no heading)"}: ' + (', '.join(codes) if len(codes) < 9 else f'{codes[0]} to {codes[-1]} ({len(codes)} codes)'))
    return out


if __name__ == '__main__':
    import json, os, subprocess
    ROOT, FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')), 'site/data/prov/SK.json'
    committed = subprocess.run(['git', '-C', ROOT, 'show', 'HEAD:' + FILE], capture_output=True, text=True, check=True).stdout
    with open(os.path.join(ROOT, FILE), encoding='utf-8') as f: print('\n'.join(news(json.loads(committed), json.load(f))) or 'The same headings.')
