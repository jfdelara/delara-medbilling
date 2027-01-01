"""The headings of Manitoba's Physician's Manual: which tariffs stand below which heading.

The manual shows the rank of a heading by its type: capitals of 16 points for the title of a section, of 14 for a heading, of 12 for one inside it, and bold
ordinary letters of 10 or 11 points for the smallest. A heading holds, also over the end of a page, until the next one of its size or a larger one: "Lips", then
"Investigation", "Incision", "Resection", up to "Mouth". Where the type misleads, or a heading ends without another one after it, the table below says what
stands above the tariffs from there on, as read on the pages of the edition of April 1, 2026. A new heading needs no line there. When a line finds its heading
or tariff no more, the build says so: look at the page and correct or delete the line. heads.py lists the headings that are new or gone in a new edition."""
import html, re, subprocess

# "# section", then "a heading (how it begins) = the headings from there on, the widest first". "*": the printed heading itself, "^": the widest one in force,
# "*!": the printed heading, and it is said although it is a part of the name of the first tariff below it already.
# "a heading < a tariff": it ends before this tariff.
PLACES = '''
# Paediatrics (02)
Extended Clinic Hours Premium < 8009
# Psychiatry (03)
Community Psychiatric Care = *
Community Psychiatric Care < 8466
Psychiatric Care < 8007
# General Practice (11)
Extended Clinic Hours Premium < 8006
# Therapeutic Injections and Immunizations
Injection Tendon Sheath, Ligaments < 1048
Chemical/Biological Intravenous Cancer Therapy < 2224
# Integumentary System
Rhytidectomy = *
Repair Web Fingers = *
Hyperhidrosis = *
Hydradenitis Suppurative = *
Mohs Micrographically = *
Excision Of Skin Cancer = *
Repair Web Fingers < 0338
# Breast
Resection = *
# Musculoskeletal System
Posterior Fusion = Spine › Fusion-Cervical › *
Alif-( = Spine › ALIF Or PLIF
Plif-( = Spine › ALIF Or PLIF
Manipulation = Joints › *
Arthrodesis = Joints › *
Arthrectomy = Joints › *
Arthroplasty = Joints › *
Arthrotomy = Joints › *
Dislocation = Joints › *
Suture = Joints › *
Synovectomy = Joints › *
Revision Elbow Arthroplasty without Replacement < 1198
Foot and Ankle Arthroplasty < 1163
# Respiratory System
Pediatric Oximetry Studies = *
# Cardiovascular System
Vascular Testing < 2302
Arteriotomy < 2480
Anastomotic Aneurysm < 2453
Catheterization For Chemotherapy < 2536
Angiocardiograms < 6267
Prosthetic Graft Fistula = ^ › Revisions [after three (3) weeks post-op] › *
Autogenous Arterio-Venous Fistula = ^ › Revisions [after three (3) weeks post-op] › *
# Urinary System
Extra Corporeal Shock Wave = *
Percutaneous Transrenal = *
Cystoscopy Therapeutic < 3952
Urethroscopy Therapeutic < 3971
# Male Genital System
Hypospadias < 4133
# Nervous System
Botulinum Toxin = *
Pulsed Or Continuous = *
Implantable Intrathecal = *
Nerve Blocks = *
Fluoroscopic Control = Nerve Blocks › *
Epidural Blocks = ^ › *!
Nerve Block For Hand Surgery = Nerve Blocks
Nerve Blocks < 5062
Suture Of Nerves = Peripheral Nerves, Other Extracranial Nerves And Ganglia › *
Brachial Plexus = Peripheral Nerves, Other Extracranial Nerves And Ganglia › *
# Diagnostic Radiological Procedures
Supervision & Interpretation = ^ › *
Percutaneous Transrenal = Interventional Radiology › *
Transcatheter Procedures$ = Interventional Radiology › *
Percutaneous Transrenal < 6173
Angiocardiograms < 6267
Complex Spine < 7528
# Nuclear Medicine—In Vivo
Positron Emission Tomography (PET) = Diagnostic Isotope Procedures › *
Therapeutic Isotope Procedures = *
Therapeutic Radiology Radium Therapy = *
Radio-Therapy = *
Deep Therapy = *
'''

TEXT = re.compile(r'<text top="(-?\d+)" left="(-?\d+)" width="(-?\d+)" height="(-?\d+)" font="(\d+)">(.*?)</text>')
APART = 6          # points between two pieces of a line that are words of their own: "vii." and "Senile dementia"; the letters of one word stand closer (small capitals)
ACRONYMS = {w.title(): w for w in 'ALIF BMI COE COVID CPAP ECG ECMO HIPEC PET PLIF STEMI TAVI'.split()}


def table():
    section, out = '', []
    for line in filter(None, PLACES.strip().split('\n')):
        if line[0] == '#': section = line[2:]; continue
        heading, kind, rest = re.match(r'(.+?) ([=<]) (.+)', line).groups()
        out.append({'section': section, 'line': line, 'heading': heading, 'path': rest.split(' › ') if kind == '=' else [], 'tariff': rest if kind == '<' else '', 'used': False})
    return out


def meant(line, words): return words == line['heading'][:-1] if line['heading'].endswith('$') else words.startswith(line['heading'])


def lines(pdf):
    """Every page as its printed lines from top to bottom: {'y': base line, 'x': left edge, 'size': largest type, 'bold', 'italic', 'text'}."""
    xml = subprocess.run(['pdftohtml', '-xml', '-i', '-zoom', '1', '-stdout', pdf], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    size, pages = {}, []
    for page in xml.split('<page ')[1:]:
        for number, points in re.findall(r'<fontspec id="(\d+)" size="(\d+)"', page): size[number] = int(points)
        found = []
        for top, left, width, height, font, body in TEXT.findall(page):
            top = int(top); y = top + int(height)                                                          # small capitals: "R" of 14 points and "ESECTION" of 11 on one base line;
            at = next((l for l in found if abs(l['y'] - y) <= 3 or size[font] < 8 and abs(l['top'] - top) < 2), None)  # raised letters: "1" of 10 points and "st" of 6 with about one upper edge
            if at is None: at = {'y': y, 'top': top, 'parts': []}; found.append(at)
            at['parts'].append((int(left), html.unescape(re.sub('<[^>]+>', '', body)), size[font], '<b>' in body, '<i>' in body, int(left) + int(width)))
        for l in found:
            del l['top']; parts = sorted(l.pop('parts'), key=lambda p: p[0]); said = [p for p in parts if p[1].strip()] or [(0, '', 0, False, False)]
            text = ''.join(' ' * (p[0] - before[5] > APART) + p[1] for before, p in zip(parts[:1] + parts, parts))
            l.update(text=re.sub(r'\s+', ' ', text).strip(), x=said[0][0], size=max(p[2] for p in said), bold=all(p[3] for p in said), italic=all(p[4] for p in said))
        pages.append(sorted((l for l in found if l['text']), key=lambda l: l['y']))
    return pages


def letters(text): return re.sub(r'[^A-Z]', '', text.upper())


def types(pages):
    """Per page, the letters of the lines in bold type (headings) and of those in italics (notes)."""
    return [({letters(l['text']) for l in page if l['bold'] and not re.match(r'Notes?\b', l['text'])}, {letters(l['text']) for l in page if l['italic'] and not l['bold']}) for page in pages]


def shown(text):
    """A printed heading as the app shows it: "TRUNK, ARMS, LEGS UNIT VALUE" -> "Trunk, Arms, Legs"."""
    text = re.sub(r'(?<=\))\.$', '', re.sub(r'(?: COLUMN C)? UNIT VALUE$', '', text).rstrip(' :,'))
    return re.sub(r'[A-Z][a-z]+', lambda m: ACRONYMS.get(m[0], m[0]), text.title()) if text.upper() == text else text


def read(page, tariffs):
    """A page in printed order: (size, words, line) for a heading, (None, number, line) for a tariff, (0, text, line) for every other line."""
    out, last = [], None                          # last: the heading above, as its place in out and its last line
    code = [next((c for c in re.findall(r'^~? ?(\d{4,5})(?=[*+]?(?: |$))', l['text']) if c in tariffs), None) if not l['italic'] else None for l in page]

    def heading(i, l):
        text, size, capitals = l['text'], l['size'], l['text'].upper() == l['text']
        if not l['bold'] or size < (11 if l['italic'] else 10) or len(letters(text)) < 2 or re.match(r'Notes?\b|By Report', text) or size > 11 and not capitals: return False
        if size > 11 or capitals: return True     # one of the smallest, but only when a tariff follows, with no more than notes or a line of text between them
        after = next((j for j in range(i + 1, len(page)) if code[j] or page[j]['bold'] and page[j]['size'] > 11), None)
        return after is not None and sum(not x['bold'] and not x['italic'] for x in page[i + 1:after]) < 2

    for i, l in enumerate(page):
        text, size = l['text'], l['size']
        if code[i]: out.append((None, code[i], l)); last = None
        elif not heading(i, l): out.append((0, text, l))
        elif last and (last[1]['size'] == size and l['y'] - last[1]['y'] < 1.3 * size and (size > 11 or text[0].islower()) or text[0] == '(' and size <= 11):
            at = last[0]; out[at] = (out[at][0], out[at][1] + ' ' + shown(text), out[at][2]); last = at, l         # a heading of two lines, or "Pelvis" and "(Ilium, ischium, pubis including acetabulum)"
        else: last = len(out), l; out.append((max(size, 11), shown(text), l))
    return out


def headings(page, tariffs): return [(size, what) for size, what, _ in read(page, tariffs) if size != 0]


def place(rows, pages, order=None):
    """Gives every row its headings, the widest first: "Tongue › Resection". pages: lines(). Returns a message for every line of the table that found nothing, and for
    every tariff that is not printed where the list has it (it gets the headings in force). order: a list that gets the manual in printed order, for mb_notes.py:
    (kind, page, what, headings in force, line) of 'section' (its title), 'heading' (its words), 'tariff' and 'lost' (a row, found or not found on the page) or 'line'."""
    places, above, section, here, lost, at = table(), [], '', [], [], {}          # above: the headings in force, [size, words, whether to say them]
    order = [] if order is None else order
    for r in rows: at.setdefault(r['p'], []).append(r)

    def enter(size, words):
        """A heading takes the place of those of its size and of the smaller ones, or the place that the table gives it."""
        nonlocal above
        line = next((t for t in here if t['path'] and meant(t, words)), None)
        if line:
            line['used'], now = True, []
            for w in line['path']:
                if w == '^': now += above[:1]
                elif w[0] == '*': now.append([min(size, now[-1][0] - .5) if now else size, words, w == '*!' or None])
                else: now.append(next((h for h in above if h[1] == w), [14, w, None]))
            above = now; return
        above = [h for h in above if h[0] > size]
        if letters(words) == letters(section): above = []                                         # the title of the section, or its last heading, for "Unlisted" in the whole of it
        elif not re.match(r'[^(]*(?:—| – )See ', words): above.append([size, words, None])                # no heading: "Special Call—See General Schedule"

    def give(r):
        nonlocal above
        for t in here:
            end = next((i for i, h in enumerate(above) if t['tariff'] == r['c'] and meant(t, h[1])), None)
            if end is not None: above, t['used'] = above[:end], True
        if r['d'].startswith('Unlisted'): above = [h for h in above if h[0] > 11]
        for h in above:
            if h[2] is None: h[2] = h[0] > 11 or letters(h[1]) not in letters(r.get('u', ''))     # a small heading that is a part of the names of its tariffs already is not said twice
        say = [h[1] for h in above if h[2]]
        r['h'] = ' › '.join(w for w, after in zip(say, say[1:] + ['']) if w != after)

    for n in range(min(at), max(at) + 1):
        page, todo = pages[n - 1], at.get(n, [])
        if page and page[0]['text'] != section: section, above = page[0]['text'], []; here = [t for t in places if t['section'] == section]; order.append(('section', n, section, [], None))
        for size, what, line in read(page[1:], {r['c'] for r in todo}):
            i = next((i for i, r in enumerate(todo) if r['c'] == what), None) if size is None else None
            if size: enter(size, what); order.append(('heading', n, what, above[:], line)); continue
            if i is None: order.append(('line', n, what, above[:], line)); continue
            for r in todo[:i + 1]: give(r); order.append(('tariff' if r is todo[i] else 'lost', n, r, above[:], line))
            lost += todo[:i]; todo = todo[i + 1:]
        for r in todo: give(r); order.append(('lost', n, r, above[:], None))
        lost += todo
    return ([f'MB: mb_heads.py: nothing found in {t["section"]} for "{t["line"]}"' for t in places if not t['used']]
            + [f'MB: mb_heads.py: {r["c"]} was not found in its place on page {r["p"]}: is "{r["h"]}" its heading?' for r in lost])
