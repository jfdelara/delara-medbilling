"""The rules of Saskatchewan's Payment Schedule, each at the codes it is about.

Below a code the schedule prints its remarks. Above a group, between two groups and at the foot of a table it prints what holds for several codes: what a visit includes, how often
it may be billed, by whom and together with what. The page of one code has to say both, and nothing in the layout tells which codes such a text is about. So the table says it, as
read on the pages of the edition of October 1, 2026. The build tells of every text that no code carries and the table does not have, and of every line of the table that finds
nothing: look at the page and add, correct or delete the line."""
import functools, re
import sk_heads
from oneline import on

# "# section" ("*": any), then "how a text begins = the codes it is about": numbers of that section ("25-28 35"), codes of another one ("3B"), or: own (the code above it),
# below (all codes under the heading it stands under), section (all of the section), rest (all that follow in the section), list (the codes of the table that it introduces),
# - (it is not shown). A text ends at the next code, the next heading and the next text of the table; one that begins with a number,
# "a)" or "•" may also begin inside a line.
TABLE = '''
# *
A formal consultation for the same or related condition repeated = own
A formal virtual consultation for the same or related condition repeated = own
Hospital care is billable by the physician responsible = below
Post-operative hospital care is included = below
Hospital care may be billed for short term acute = below
1. Must be a formal scheduled session = below
BMI supplements are not payable to the surgical assistant = below
Please see Virtual Care preamble = -
Additional payments for diagnostic service excluding ECGs = -
For billing of technical component = -
# A
1. The services listed on this page are paid by MSB = 70 71 74
The following form is covered under this fee code = own
1. Billable on a third party basis = below
The following service codes are billable for physician services required under The Youth = 85-90
a) History, examination, assessment, diagnosis & treatment plan = below
a) History review, examination, reassessment = below
1. When provided by other than the attending physician or surgeon = 182-184
1. Botox is not insured = 190-199
Endoscopy for achalasia = -
1. These service codes are all inclusive, for medically required attendance because of code = 220-226
Being in constant attendance = 220-223
1. Other Resuscitation - is different = 224-226
The intent of payment under surcharge codes 615A and 915A = 615 915
To be sent for a special test = 204-206
A. Preamble = -
Clinical procedures listed below associated with diagnostic radiology = 328-338 493
1. # Echocardiography is an insured service = 320-324 520-536 556 557
Example: = -
Date of Service: Claim: = -
1. To include insertion of transducer = 324 534
1. Group Counselling of 5 or more patients = 680 681
The routine continuous management (both indirect and direct) = 627-629
This service includes all necessary non-acute indirect patient care = own
The fee is only payable for weeks in which continuous = own
This fee is for a non-urgent medically necessary visit = own
1. Payment for a special call will be made only if = 700 701 721 815-819 836-839
Per Documentation Requirements for the Purposes of Billing, the time and location = 815-819 836-839
• This supplement includes all diagnostic, 0, 10 or 42 day procedure(s) including applicable section W and X code, surgical = -
• This supplement includes all diagnostic, 0, 10 or 42 day procedure(s) including applicable section W and X codes in = 893-895
1. You are not required to submit any codes = -
1. Pediatric Weight Supplements are based on = 893-895
Pediatric Visit Age Supplement for patients 0 to 5 = -
1. These supplements provide the physician with increased compensation when they provide an eligible visit = -
1. The out-of-hours premium provides = -
Example: If a 500H was provided = -
1. The after-hours-clinic premium provides = -
1. Payment for Emergency Room Coverage is intended = 708-710 714-718
1. Emergency Room Coverage - Category = 708-710
Designated Category 'A' Facilities = 708-710
5 p.m. to 12:00 a.m. -- Fridays = own
5 p.m. to 12 a.m. -- Fridays = own
12:00 a.m.to 8 a.m. -- Monday = own
12 a.m. to 8 a.m. -- Monday = own
1. Payment is made to physicians who provide emergency room coverage to eligible = 714-716
Designated Category 'B' Facilities = 714-716
1. Payment is made to physicians who provide on-call coverage = 717 718
Designated Family Physician Coverage Facilities = 717 718
Payment is limited to Medical Services Branch (MSB) approved facilities = 732 734 729 728
a) Payable in addition to appropriate visit codes only = 732 734
a) Must be a formal scheduled session with an approved out-of-province = 726 727
Monthly fees for monitoring and managing patients with insulin-dependent = 764-768
1. Allied health care personnel includes = 790 791 796 797
1. This code is billable for patients designated as palliative = 793
1. Payment is restricted to prescription renewals = 794 795
1. This service code is all inclusive, for medically required personal attendance = 918
1. These service codes are all inclusive, for medically required attendance during patient transfer = 926-928
1. This service code is limited to emergency situations = 919
The administration and supervision (direct continuous = 935-937
First 15 minutes of direct continuous attendance = own
Non-continuous indirect supervision = own
# B
Visit age supplement for patients 55 years of age and older = 3 5 55 9 11 14 15 20 73 85
Use 55B instead of 5B = 5 55
Palliative hospital care is billable = 35
1. Counselling is where the physician engages = 40 41
1. Supportive Care is billable = 52 53
1. Monthly stipend for managing the treatment = 57
1. No restarts in the payment program = 60-62
1. Chronic disease management (CDM) fees = 64-68
Add one or more of the following fees = 65-68
For the purposes of entering times on the claim = 64-68
1. The following apply to services provided by scheduled on-site physicians = 73 85
The Spinal Pathway code provides = 200
Entitlement Criteria: Chronic Pain Management = 205 206
The initial assessment is payable to general practitioners = 205
The follow-up assessment is payable = 206
HIV/AIDS management is payable = 207
Billable time includes history taking = 163 164
Use 855B instead of 805B = 805 855
1. Virtual counselling is where the physician engages = 840 841
1. Virtual Chronic Disease Management (VCDM) fees = 864
# C
a) physical exam; b) review of history/lab/x-ray = 12 13
1. Stop and start times must be included on the claim and in the patient record = below
Pediatric Counselling - where the pediatrician engages = 15 16
Virtual pediatric counselling is where = 815 816
The following codes are for use by pediatric cardiologists = below
# D
Comprehensive Geriatric Consultation = 12 13
Maximum payable for any combination of above non-technical tests (pulmonary) = 266 268 69
1. No visit service will be paid in addition to the following procedures = 600-603 610-613
• Must include FVC, FEV1 = 600-603
• FVC, FEV1, FEV1/FVC, FEF25-75, flow volume loop = 610-613
1. Clinic supervision, review of interrogation record = below
Codes 281D to 291D are limited = 281-291
# E
Consultations (8E, 9E, 10E, 11E, 12E, 13E) = 8-13
a) all visits necessary; b) history; c) review = 808-813
1. Interview for a minimum of 15 minutes by a psychiatrist = below
Is where a psychiatrist confers = 142-144
Psychotherapy is the informed and intentional application = below
Per “Documentation Requirements for the Purposes of Billing”, all time-based codes = below
A maximum of 2 hours applies to a combination = 33 34
1. Billed in the name of the primary patient = 35-37
1. Payment for this service implies a planned series of sessions = 38 39
Complex psychological testing applies = own
Psychiatric Care is defined as = below
1. Billed in the name of head of family = 835-837
1. Payment for this service implies a planned series of at least 30 = 838 839
Virtual Psychiatric Care is defined = below
# F
Limited to 6 per patient, per physician = own
Visit service not paid same day as 34F or 35F = 34 35
Only one of the codes below can be claimed per case (110F-112F) = 110-112
Only one of the codes below can be claimed per case (121F, 122F) = 121 122
# G
This Section is restricted to those physicians = section
Billed in the name of the patient and indicating person interviewed = 31
Per “Documentation Requirements for the Purposes of Billing”, all time-based codes = 38 39
# H
General Considerations = -
1. Payment for anesthesia is for professional services = 500-507
a) all visits necessary; b) history and examination = 9 11
Anesthetics -- any type; excluding local = 500-507
Where the anesthetic category is listed as = -
Anesthesia premiums are payable to the anesthetist = 580 585 540 545
Example: A procedure provided on a weekday = own
Anesthesia is paid on the basis of the complexity = 500-505
1. HEAD = 500-505
2. NECK = 500-505
3. THORAX = 500-505
4. SPINE AND CORD = 500-505
5. ABDOMEN = 500-505
6. PERINEUM = 500-505
7. EXTREMITY SURGERY = 500-505
If a visit service has been provided within the previous 30 days = 94-158
Note: 94H/95H is not billable = 94 95
Instances where more than two injections are required = 96 97
Note: 98H/99H is not billable = 98 99
The following codes apply to services to patients with severe or chronic pain = 201 203 805
A. Preamble = -
1. The intensive care payment section = 335-339 400-424
B. INTENSIVE CARE PER DIEM LISTINGS = -
1. The fees under physician-in-charge = 400-424
1. Payment of these fees is for care of less intensive patients = 335-339
1. Includes provision of all aspects of care = 400-404
Includes: a) endotracheal intubation = 410-414
1. These fees apply to Intensive Care physicians = 420-424
# J
1. Calculation of the payment to a surgical assistant = 30-31 40 50 60-61 70 80 81
Billable by office-based physicians = 80 81
1. The following procedures, because of their complexity = 332-334 list
# K
Physicians may not use hospital care to cover = 25-28
NOTE: Standby time is billable as 50J = 210-212
a) Clinic supervision, patient monitoring and adjustment = below
Fee codes 507K & 508K are not billable = 507 508
For the purpose of fusion and instrumentation, a level is defined = 557-600
# L
Frenectomy -- See = -
For augmentation or reduction mammoplasty = -
Trans-thoracic exposure = -
Transabdominal exposure = -
Burns: Emergency treatment = -
Pacemaker Clinic Services -- see = -
In instances of combined total and partial thyroidectomy = 70-72 77 78
1. For management of chronic pleural effusion = 104 105
a) *If saphenous vein graft - add 769L = 175-180
a) Codes 281L to 284L only apply = 281-284
Microvascular or loupe magnification revascularization = 281-284
a) 769L paid in addition for harvesting = below
a) A thromboendarterectomy at site of a regular arterial bypass = 790 791
1. Profundoplasty up to the first major branch = 465-467
Injection of spider veins is uninsured = 218 618
Not paid in addition to other laparoscopic abdominal surgery = below
Herniotomy with orchidopexy, only the larger fee = 262 263
Ablation of seborrheic keratoses = 603-605
Pulsed dye tuned laser ablation of facial port wine stains = 780 781
The various diameter categories below = 857-866
These codes are intended for removal = 857-866
1. Lipomas etc. are insured only = below
1. Physician must indicate on the electronic claim the total duration = own
Plantar warts -- treatment by cryotherapy = 877-879
1. Repair of lacerations where approximation = below
1) Payable when debridement = 701-703
1) Payment approved for general surgeons with additional training = 710-726
Applicable to ultrasound vascular studies = 750-756
Preamble: = -
1. Base fees include full endoscopic exam = below
Percutaneous gastrostomy under gastroscopic control = 443-446
Polypectomy (any GI site) -- by loop = 482 483
# M
Classification of Bones for Payment Purposes: Long = 93-96 100 101 103 104 124 125
Not paid in addition to or part of another orthopedic procedure = below
1. Definitions = below
6. Unless otherwise listed = below
b) Unless otherwise indicated = below
Major meniscal tears & extensive articular debridement are each paid = 397 399 841
The fee for open or arthroscopic meniscectomy = 397 399 841
1. Plastic or reconstructive operation on joint = below
The payment listed includes: a) all manipulations = below
Club foot -- non operative management = -
Hip -- congenital -- closed treatment = -
Removal of calcareous deposits -- other joints -- see = -
Radical excision of bursae = -
(Excision of ganglion see 671M) = -
1. Service codes 800M to 822M are payable = 800-825
a) Billable only when the physician personally applies the brace = 830
# N
Surgery to restore or improve function = -
1. Revision of scars due to trauma = 290-292
2. Correction of functionally disabling = -
5. Repair of protruding or congenitally deformed ears = 311
6. Rhinoplasty is insured if = 300 301
7. Ablation of facial or neck port-wine stain = 780L 781L
1. Scar revision is insured if = 292
2. The injection of keloids is only insured = 120-122F
3. Tattoo ablation or excision = -
4. Augmentation mammoplasty is insured = 352 396
5. Reduction mammoplasty is insured = 350
6. Abdominal panniculectomy (354N) is insured when = 354
7. Spider vein (telangiectasia) treatment = 218L 618L
a) Grafting codes 100N to 111N = 100-111 241-244 280
a) Initial management of severe burns = 120-125 130 132
a) Wound repair codes (140N-144N = 140-144 382 383 420 421
• Under general or regional anesthesia = 140-144
• Single or multiple = 382 383
Documentation must include the reconstructive effort = 260-268
Note: The following codes (260-268N) = 260-268
For the purposes of billing, 395N is billable = 395
Benign -- non-facial (see Section L) = -
Codes 684N and 685N are for removal = 684 685
For excision of malignant skin lesions with skin graft = 684 685
1. Codes apply only when provided by a recognized microvascular surgeon = 500-506
# P
1. Payment for pre-natal care and post-natal office visits = 42 40 41 44-49 241 246 248 269 279
Vaginal delivery and post-natal care in hospital -- see item 4 = -
1. Two of these codes may be paid per patient per pregnancy = 200-218
Note: 50P and 250P cannot be billed = 50 250
a) Payable to specialists in Obstetrics & Gynecology only = 144 145
1. For laser therapy of venereal warts = 150 151 251
Obstetrics and Gynecology supplement (580P and 581P) may be billed = 580 581
# R
Surgical correction of penis curvature = 55-57
1. Only one of the three procedures below billable = 55-57
- Not billable in multiples = own
Electrocoagulation or chemocoagulation of venereal warts = 420-422
All services are billed in the name of the recipient = 300-308 311 340
# S
A. 6S -- Routine examination of eyes = 6
B. Payment for retinal detachment includes = 169 177
Not to be used for routine screening of patients = 581 582
a) Apparatus owned by physician and injection by physician = 40-41
1. When one eyelid is altered = 61 62 276 277
Blepharoplasty included in the fees for ptosis repair = 75 439-442
Excision – repair with sutures (use 380N) = -
Pre-authorization required = own
Complicated with vitrectomy, use vitrectomy codes = own
Maximum benefit payable under codes 175S and 176S = 175 176
1. Grid and focal therapy not paid together = 493-496
# V
Note: Tests performed on the Ames Glucometer = 31 32
Includes the following list of markers = 370 371
Laboratory services in lists 1, 2, and 3 = -
The following services are insured when provided = -
1. The following services are insured when provided = -
A Category II laboratory must employ = -
a) A Category III laboratory is = rest
# W
Ultrasound is an insured service where = section
Documentation: Complete and limited obstetric scans = below
First trimester complete ultrasound must include = 401
NOTES: The following services are not payable in the first trimester = 401 20 50
Second trimester complete ultrasound must include = 402 412 422
Second and third trimester limited ultrasounds are = 432 433
Third trimester complete ultrasounds = 403 413 423
1. Doppler flow studies are not payable = 50 51 34 54
a) First trimester in an approved facility = 149 150
1. Soft tissue ultrasounds are not billable = 120-136
Additional units/scans done for comparison purposes = 200-218
# X
1. A diagnostic x-ray procedure is an insured service = 100-336
1. The following procedures are insured services where provided by a radiologist = 501-683
a) These codes are for use by Radiologists only = 501-504
1. Clinical procedures associated with diagnostic radiology may be charged = below
2. Procedures 600X to 663X may be charged by other physicians = 600-663
Payable for solid tumors/cancer of lung, liver and kidney = 682 683
# Y
Therapeutic Radiology services are not listed = -
'''
CODE = re.compile(r'\b\d{1,3}[A-Z]\b')
CUT = re.compile(r'(?:\d\.|a\)|•) ')          # a line of the table that begins like this can also begin inside a printed line
MARK = re.compile(r'[*#†@^]{1,2} ?')
TORN = [(r'\bP ersonal\b', 'Personal'), (r'\bp rofiles\b', 'profiles'), (r'\bC T\b', 'CT'),          # gaps in the PDF; and after a hyphen where a line ends: "600D- 603D", "the 12- month period"
        (r'(?<=\w)- (?=(?:day|month|minute|term)\b|\d+[A-Z]\b)', '-'), (r' (?=[;,] )', '')]


def whole(words):
    for torn, one in TORN: words = re.sub(torn, one, words)
    return words


def letters(words): return re.sub(r'\W', '', words).lower()


def table():
    section, out = '', []
    for line in TABLE.strip().split('\n'):
        if line.startswith('# '): section = line[2:]; continue
        begins, about = line.rsplit(' = ', 1)
        out.append({'section': section, 'line': line, 'begins': begins, 'about': about.split(), 'used': False})
    return out


def parts(text, here):
    """A printed line, cut where a line of the table begins: [(words, line of the table or None)]."""
    cuts = {}
    for p in here:
        if letters(text).startswith(letters(p['begins'])): cuts.setdefault(0, []).append(p)
        elif CUT.match(p['begins']):
            for m in re.finditer(r'(?<= )' + re.escape(p['begins']), text): cuts.setdefault(m.start(), []).append(p)
    at = sorted({0, *cuts})
    return [(text[a:b].strip(), max(cuts.get(a, [None]), key=lambda p: len(p['begins']) if p else 0)) for a, b in zip(at, at[1:] + [len(text)])]


def rules(order, under, places):
    """The rules printed among the codes: {'at': the place in order, 'last': the place of the code above it, 'near': no heading between the two, 'page', 'section', 'words', 'line': its line
    of the table or None}. What belongs to a rule is taken out of the remarks of the code above it."""
    out, section, last, near, text, title, mark, first = [], 'A', None, False, None, [], False, False
    # title: what stands in front of the next text; mark: a condition goes on; first: the first code was seen (the pages before it are about the whole schedule)
    for at, (kind, what, *more) in enumerate(order):
        if kind == 'S': section, last, near, text, title, mark = what[8:9], None, False, None, [], False
        elif kind == 'C': last, near, text, title, mark, first = at, True, None, [], False, True
        elif kind == 'H':
            line = sk_heads.known(section, what, more[0])
            if line and 't' in line['flag']: title.append(what + ': ')
            elif more[0] or line: near, text, title, mark = False, None, [], False
        else:
            page, how = more; stay = []
            if re.fullmatch(r'\d\.|NOTES:', what): title.append(what + ' '); continue          # "1." can stand in a row of its own
            over = sk_heads.known(section, what, False)
            if over and 't' in over['flag']: over, how = None, ''          # a title inside a text: "Medium Complexity: a) All procedures on the skull ..."
            if how == 'name':
                near_by = [order[last][1] if last else {}, next((o[1] for o in order[at:] if o[0] == 'C'), {})]
                names = [r.get('d', '') + ' ' + r.get('u', '') for r in near_by]; said = sk_heads.shown(what)
                if over or any(letters(said) in letters(n) if len(said) > 5 else re.search(rf'\b{said}\b', n) for n in names): how = 'used'
            here = [p for p in places if p['section'] in (section, '*')]
            if over and not parts(what, here)[0][1]: what = what[len(over['words']):].strip() or what          # a heading that is not in bold, and the text behind it in the same line
            for words, line in parts(''.join(title) + what, here):
                m = MARK.match(words)
                if line: text, mark = {'at': at, 'last': last, 'near': near, 'page': page, 'section': section, 'words': words, 'line': line, 'under': under[at]}, False; out.append(text); line['used'] = True
                elif how == 'used': text = None; stay.append(words)
                elif m and not (text and m[0].strip() in text['words']): text, mark = None, words.endswith(':')
                elif text: text['words'] = on(text['words'], words)
                elif how == 'own': stay.append(words)
                elif first and not mark: text = {'at': at, 'last': last, 'near': near, 'page': page, 'section': section, 'words': words, 'line': None, 'under': under[at]}; out.append(text)
            title = []
            if how == 'own' and stay != [what] and what in order[last][1]['n']:
                own = order[last][1]['n']; i = own.index(what); own[i:i + 1] = stay
    return out


def numbers(word):
    """ "25-28" -> 25, 26, 27, 28 and "3B" -> 3, both with the letter of the section, or their own """
    a, _, b = re.sub('[A-Z]$', '', word).partition('-')
    return range(int(a), int(b or a) + 1), word[-1] if word[-1].isalpha() else ''


def about(rule, order, under, lost):
    """The places in order of the codes that a rule is about."""
    codes = [at for at, o in enumerate(order) if o[0] == 'C']; section = [at for at in codes if order[at][1]['s'][8:9] == rule['section']]
    out = []
    for w in rule['line']['about']:
        if w[0].isdigit():
            many, letter = numbers(w); letter = letter or rule['section']
            found = [at for at in codes if order[at][1]['c'][-1] == letter and int(order[at][1]['c'][:-1]) in many]
        else:
            found = {'own': [rule['last']] if rule['last'] else [], 'section': section, 'rest': [at for at in section if at > rule['at']], '-': [], 'list': [],
                     'below': [at for at in section if at > rule['at'] and rule['under'] and list(rule['under'])[-1] in under[at]]}[w]
        if not found and w[0] != '-' and w != 'list': lost.append(f'SK: sk_notes.py: nothing found in section {rule["section"]} for "{w}" of "{rule["line"]["line"]}"')
        out += found
    return sorted(set(out))


LISTED = re.compile(r'\d{1,3}[A-Z](?: to \d{1,3}[A-Z])?')
AMOUNTS = {'f', 'sp', 'gp', 'ref', 'nr', 'tec', 'int', 'tot'}


def listed(rule, order):
    """The codes in the table that a rule introduces ("57K  Craniotomy", "92K, 93K  Lateral canthal advancements", "281L to 284L  ..."), as they are printed."""
    out = []
    for kind, what, *_ in order[rule['at']:]:
        if kind == 'S': break
        if kind == 'C' and not AMOUNTS & set(what): out += [what['c'], *LISTED.findall(re.sub(r'\([^)]*\)', '', what['o'] if 'o' in what else what['d']))]
    return list(dict.fromkeys(out))


def shown(words):
    """A rule as the app says it: without a lone "1.", "a)" or "•" in front, with a full stop, and with a semicolon between the places of a table (their numbers have nine digits)."""
    first = re.match(r'(1\.|a\)|•) (?![A-Z]{4})', words)
    if first and not re.search({'1.': r'(?<!\S)2\. ', 'a)': r'(?<!\S)b\) ', '•': '•'}[first[1]], words[first.end():]): words = words[first.end():]
    words = re.sub(r'(\d{9}) (?=\S)', r'\1; ', re.sub(r'(City / Town) (Postal Code) ?\(s\) (Dummy HSN) \1 \2 ?\(s\) \3', r'\1, \2(s), \3', words))
    return whole(words) + ('' if re.search(r'[.!?:;]["”)\]]*$', words) else '.')


def place(rule, at, order, under):
    """What the app says before a rule that is not printed right below the code: where it is printed."""
    code, words = order[at][1], rule['words']
    if at == rule['last'] and rule['near'] or code['c'] in CODE.findall(words): return ''
    if at < rule['at'] and rule['near'] and code['s'][8:9] == rule['section']: return f'Below {order[rule["last"]][1]["c"]}: '
    over = [words for h, words in rule['under'].items() if h in under[at] and sk_heads.plain(words) != 'procedures']
    return f'Under “{over[-1]}”: ' if over else f'On page {rule["page"]}: '


def add(order, under):
    """Gives every row its rules, as a list of texts in row['rules']. order: what the schedule prints, one after the other (sk.py); under: sk_heads.place()."""
    lost, places, said, lists = [], table(), {}, []
    rank = lambda where: ['', 'Below', 'Under', 'On'].index(where.split(' ')[0])          # the nearest place first; a rule that is printed twice is said once, with the nearest place

    def say(at, words, where): said.setdefault(at, {}); said[at][words] = min(said[at].get(words, where), where, key=rank)
    for rule in rules(order, under, places):
        if not rule['line']: lost.append(f'SK: sk_notes.py: page {rule["page"]} of the PDF: which codes is this about? "{rule["words"][:90]}"'); continue
        to, words = about(rule, order, under, lost), shown(rule['words'])
        if rule['line']['about'][-1] == 'list':
            if rule['line'] in lists: continue          # printed again above the second page of the table
            codes, table_of = listed(rule, order), next((o[1] for o in order[rule['at']:] if o[0] == 'H' and o[2]), ''); lists.append(rule['line']); many = {f'{n}{c[-1]}' for c in codes for n in range(int(c.split()[0][:-1]), int(c.split()[-1][:-1]) + 1)}
            for at in [at for at, o in enumerate(order) if o[0] == 'C' and o[1]['c'] in many and AMOUNTS & set(o[1])]:
                say(at, f'{words} [{len(many)} codes, this one among them]', f'On page {rule["page"]}, “{table_of}”: ')
            words += ' ' + ', '.join(codes) + '.'
        for at in to: say(at, words, place(rule, at, order, under))
    for at, texts in said.items(): order[at][1]['rules'] = [where + words for words, where in sorted(texts.items(), key=lambda x: rank(x[1]))]
    return lost + [f'SK: sk_notes.py: nothing found in section {p["section"]} for "{p["line"]}"' for p in places if not p['used']]


def remarks(texts):
    """The remarks below a code as one text; a list that is printed in two columns ("a) ...; d) ...; b) ...; e) ...") in the order of its letters."""
    first, *items = re.split(r'(?<!\S)(?=[a-z]\) )', whole(functools.reduce(on, texts, ''))); in_order = sorted(items)
    if len(items) < 3 or [i[0] for i in in_order] != [chr(97 + n) for n in range(len(items))]: in_order = items
    return first + ' '.join(i.strip() for i in in_order)
