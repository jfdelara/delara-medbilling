"""NWT Insured Services Tariff parser, using word positions (pdftotext -bbox).
Columns: Fee Code (left), Descriptor (middle), Price (right). An entry is a vertical run of lines without a blank-line gap;
the code may be split over two lines (e.g. "OB -" / "011F"). (+) markers are kept.
A heading is a row whose words stand in the middle of the descriptor column; the words of a service begin at its left edge. In smaller type and right
below one in larger type it is a part of that one, and so are those that follow: "Integumentary System" holds "Verrucae" to "Nail Surgery".
modifiers() reads the codes that the Preamble prints in its text and the table doesn't list: special visits, after hours, BMI, unlisted services."""
import os, re, subprocess, sys, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oneline import on  # noqa: E402
W = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
AMT = re.compile(r'^[\d,]+\.\d\d$')
MIDDLE = 0.327      # the middle of the descriptor column, as a share of the page's width
LARGE = 7.5         # points: most headings are higher (8.1); those of a part, and a few others that hold nothing, are not (6.8)

def words(pdf):
    out = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True).stdout
    pages = []
    for p in out.split('<page ')[1:]:
        pw = float(re.search(r'width="([\d.]+)"', p).group(1))
        pages.append((pw, [(float(m[1]), float(m[2]), float(m[3]), float(m[4]), html.unescape(m[5])) for m in W.finditer(p)]))
    return pages

def lines_of(ws):
    ls = []
    for w in sorted(ws, key=lambda w: (round(w[1]), w[0])):
        if ls and abs(ls[-1]['y'] - w[1]) < 3: ls[-1]['w'].append(w)
        else: ls.append({'y': w[1], 'h': w[3] - w[1], 'w': [w]})
    for l in ls: l['w'].sort(key=lambda w: w[0])
    return ls

def subscripts(ws):
    """A small word that touches the word before it belongs to it: "alveolar CO" and a low "2" are "CO2"."""
    out = []
    for w in ws:
        if re.fullmatch(r'\d', w[4]) and w[3] - w[1] < 6:
            k = next((k for k, o in enumerate(out) if abs(o[2] - w[0]) < 1.5 and abs(o[1] - w[1]) < 8), None)
            if k is not None: o = out[k]; out[k] = (o[0], o[1], w[2], o[3], o[4] + w[4]); continue
        out.append(w)
    return out

def wording(words):
    """The words of a text, each with its height on the page: (height, left, word)."""
    out, y = '', None
    for w in words: out = on(out, w[2]) if w[0] != y else out + ' ' + w[2]; y = w[0]
    return out

def heading(l, left, right):
    """Is this line a heading, or part of one? Every word is in the descriptor column, and the line is centred in it."""
    a, b = l['w'][0][0], l['w'][-1][2]
    return a > left + 3 and b < right and abs((a + b) / 2 - (left + right) / 2) < 2.5

def share(lines, ys):
    """Which code does each line of wording belong to? A code stands beside the middle of its wording, so the lines are cut into one run per code,
    in the way that leaves every code closest to the middle of its run. lines, ys: heights on the page, from the top down."""
    n, m = len(ys), len(lines); INF = float('inf')
    if n > m: return None
    best = [[INF] * (m + 1) for _ in range(n + 1)]; cut = [[0] * (m + 1) for _ in range(n + 1)]; best[0][0] = 0
    for k in range(1, n + 1):
        for j in range(k, m + 1):
            for i in range(k - 1, j):
                v = best[k - 1][i] + ((lines[i] + lines[j - 1]) / 2 - ys[k - 1]) ** 2
                if v < best[k][j]: best[k][j] = v; cut[k][j] = i
    own, j = [0] * m, m
    for k in range(n, 0, -1):
        i = cut[k][j]; own[i:j] = [k - 1] * (j - i); j = i
    return own

def desc_on_line(l, w):
    """True when w is preceded on its line by a description word (so it is description text, e.g. 'ASA III')."""
    return False

def extract(pdf):
    pages = words(pdf); rows = []; problems = []
    sec = sub = over = ''; bare = False               # over: the heading that the next ones may be parts of; bare: no code came after the last heading in larger type
    for pi, (pw, ws) in enumerate(pages):
        txt = ' '.join(w[4] for w in ws)
        if pi < 55 or not re.search(r'[A-Z]{2}\s?-\s?\d{3}', txt): continue
        ls = lines_of(subscripts(ws))
        # drop running header/footer (page number, EFFECTIVE line, column header)
        ls = [l for l in ls if not re.fullmatch(r'\d{1,3}|EFFECTIVE APRIL 1, 2025|Fee Code|Descriptor|Price|Fee Code Price|Descriptor Fee Code Price', ' '.join(w[4] for w in l['w']))]
        segs = []
        for l in ls:
            if segs and l['y'] - segs[-1][-1]['y'] < 1.6 * max(l['h'], 10): segs[-1].append(l)
            else: segs.append([l])
        CODEX, PRICEX = 0.20 * pw, 0.52 * pw
        # the descriptor column: from the left edge of the wording to as far right of the page's middle line of headings as that is left of it
        left = min((w[0] for l in ls for w in l['w'] if w[0] >= 0.16 * pw), default=0); right = 2 * MIDDLE * pw - left
        # a heading that touches the wording below it ("Monitoring of Advanced Renal Insufficiency or Dialysis") is a row of its own
        cut = []
        for sg in segs:
            coded = any(w[2] < left for l in sg for w in l['w'])
            for l in sg:
                if l is not sg[0] and (not coded or heading(l, left, right) == heading(cut[-1][-1], left, right)): cut[-1].append(l)
                else: cut.append([l])
        for sg in cut:
            codes, desc, price = [], [], []   # codes: [y, text, plus, y of its last line]
            pend_plus = False
            for l in sg:
                for w in l['w']:
                    t = w[4]
                    cur = codes[-1] if codes else None
                    incomplete = cur is not None and not re.fullmatch(r'[A-Z]{2,3}-\d{3}[A-Z]{0,2}|[A-Z]{2}\d{3}', cur[1])
                    if w[0] < CODEX and t in ('(+)', '+') and not desc_on_line(l, w):
                        pend_plus = True; continue
                    if w[0] < CODEX and re.fullmatch(r'[A-Z]{2,3}(?:\s?-\s?\d{3}[A-Z]{0,2}|-)?|[A-Z]{2}\d{3}', t) and not (cur and incomplete) and not (cur and cur[0] == l['y']):
                        codes.append([l['y'], t, pend_plus, l['y']]); pend_plus = False; continue
                    if w[0] < CODEX and cur and incomplete and re.fullmatch(r'-|-?\d{3}[A-Z]{0,2}|[A-Z]{1,2}', t):
                        cur[1] += t; cur[3] = l['y']; continue
                    if w[0] >= PRICEX and (AMT.match(t) or t in ('BR', 'IC', 'I.C.')): price.append((l['y'], t)); continue
                    desc.append((l['y'], w[0], t))
            if not codes:
                dtext = re.sub(r'\s+', ' ', ' '.join(t for _, _, t in desc)).strip()
                if dtext and not price:
                    m = re.match(r'^SECTION ([A-Z]{2,3}) (.+)$', dtext)
                    if m: sec = f'Section {m.group(1)} – ' + re.sub(r'\bAnd\b', 'and', m.group(2).title()); sub = over = ''
                    elif len(dtext) < 80 and not dtext.endswith(('.', ':')):
                        if sg[0]['h'] > LARGE: sub, over, bare = dtext, '', True
                        else: over = sub if bare else over; sub, bare = (over + ' › ' if over else '') + dtext, False
                    else: problems.append((pi + 1, 'text without code', dtext, []))
                elif price: problems.append((pi + 1, 'price without code', dtext[:80], price))
                continue
            bare = False
            if len(price) != len(codes) or any(not re.fullmatch(r'[A-Z]{2,3}-\d{3}[A-Z]{0,2}|[A-Z]{2}\d{3}', c[1]) for c in codes):
                problems.append((pi + 1, [c[1] for c in codes], ' '.join(t for _, _, t in desc)[:80], [p for _, p in price])); continue
            # each price and description line goes to the nearest code by vertical position
            ys = [(c[0] + c[3]) / 2 for c in codes]
            near = lambda y: min(range(len(ys)), key=lambda k: (abs(ys[k] - y), -k))
            pr = {}
            for y, t in price:
                k = near(y)
                if k in pr: problems.append((pi + 1, 'two prices for one code', codes[k][1], [p for _, p in price])); pr = None; break
                pr[k] = t
            if pr is None: continue
            dd = {}
            if len(codes) == 1: dd[0] = desc
            else:
                dl = sorted({y for y, _, _ in desc}); own = share(dl, ys)
                for d in desc: dd.setdefault(own[dl.index(d[0])] if own else near(d[0]), []).append(d)
            for k, (_, code, plus, _) in enumerate(codes):
                dtext = re.sub(r'\s+', ' ', wording(sorted(dd.get(k, []), key=lambda d: (round(d[0]), d[1])))).strip()
                pv = pr[k]
                rows.append({'c': code, 'd': dtext, 's': sec, 'h': sub, 'p': pi + 1,
                             'f': float(pv.replace(',', '')) if AMT.match(pv) else ('BR' if pv == 'BR' else 'IC'), **({'mk': '+'} if plus else {})})
    return pages, rows, problems

# ---- the codes that the Preamble prints in its text; the tariff's table doesn't list them
def flat(t):
    """A text as one line, without page footers ("Modifiers      32") and with words cut at a hyphen joined ("non-" / "elective")."""
    return re.sub(r'\s+', ' ', re.sub(r'(\w-)\s*\n\s*(?=[a-z])', r'\1', re.sub(r'(?m)^.*\S\s{3,}\d{1,2}\s*$', '', t))).strip()
PLACE = re.compile(r'^\s*(F\.\d{1,2})\s{2,}(\S.*\S)\s*$')                                      # "F.2      General Practice Special Visit Premiums"
ITEM = re.compile(r'^\s*(?:\d{1,2}|[a-h]|[ivx]+)\.\s+(\S.*)$')                               # "1. When specially called ...", "a. Special visit ...", "ii. 00:00 to 08:00"
PRICED = re.compile(r'^\s*([A-Z]{2}-\d{3})\s+(\$[\d,]+\.\d\d|\d{1,3}%)\s*$')                  # "SV-001    $95.00", "AH-001    50%"
PREMIUMS = 'Preamble F \u2013 Modifiers'
UNLISTED = 'Preamble E.14 \u2013 Unlisted Services'

def between(text, a, b):
    """The words of text from a up to b, or an error: a new edition that prints this differently must be read by a person."""
    m = re.search(re.escape(a) + r'.*?(?=' + re.escape(b) + ')', text) if b else re.search(re.escape(a) + r'.*$', text)
    if not m: raise ValueError(f'the Preamble no longer says "{a} \u2026 {b}"')
    return m.group().strip()

def modifiers(pages):
    """Rows for the codes in sections F (special visits SV-, after hours AH-, BMI BP-001) and E.14 (K-500) of the Preamble. pages: `pdftotext -layout`, by page.
    'n' holds the paragraphs that go with a code."""
    first = next(i for i, t in enumerate(pages) if re.search(r'^\s*F\.1\s+Eligibility for Special Visit Premiums\s*$', t, re.M))
    last = next(i for i in range(first, len(pages)) if re.search(r'^\s*F\.5\s+Body Mass Index Premium\s*$', pages[i], re.M))
    rows, place, item, intro = [], '', [], {}
    for i in range(first, last + 1):
        for l in pages[i].split('\n'):
            if not l.strip() or re.search(r'\S\s{3,}\d{1,2}\s*$', l): continue                    # a page footer, or a line of the index of section F
            m = PLACE.match(l)
            if m: place, item = f'{m.group(1)} {m.group(2)}', []; intro[place] = ''; continue
            m = PRICED.match(l)
            if m:
                rows.append({'c': m.group(1), 'd': re.sub(r'[:.]$', '', flat('\n'.join(item))), 's': PREMIUMS, 'h': place, 'p': i + 1,
                             'f': m.group(2) if m.group(2).endswith('%') else float(m.group(2)[1:].replace(',', ''))})
                continue
            m = ITEM.match(l)
            if m: item = [m.group(1)]
            elif item: item.append(l.strip())
            elif place: intro[place] += '\n' + l
    text = flat('\n'.join(pages[first:last + 1])); intro = {k: re.sub(r',? as follows:$', '.', flat(t)) for k, t in intro.items()}
    eligible = intro[next(k for k in intro if k.startswith('F.1'))]
    for r in rows:
        if r['h'].startswith('F.2'): r['d'] = 'Special visit premium, General Practice: ' + r['d'][0].lower() + r['d'][1:]; r['n'] = [intro[r['h']], eligible]
        elif r['h'].startswith('F.3'): r['n'] = [intro[r['h']], eligible]
        elif r['h'].startswith('F.4'):
            r['d'] = 'After hours premium: eligible non-elective service initiated from ' + r['d']
            r['n'] = [between(text, 'After hours premiums may be claimed', ' b. The after hours'), re.sub(r':$', '.', between(text, 'The after hours premiums are based', ' i. '))]
        else: raise ValueError(f'{r["c"]}: a price under {r["h"]}, which this reader does not know')
    bmi = intro[place]; pct = re.search(r'may be claimed if the BMI exceeds 40\. The premium is an additional (\d{1,3}%) applied to the surgical, anaesthetic, and surgical assistant fees, '
                                        r'using the code (BP-001) for surgical and surgical assisting claims', bmi)
    if not pct: raise ValueError('the Preamble (F.5) no longer describes the BMI premium BP-001 in the same words')
    rows.append({'c': pct.group(2), 'd': 'Body mass index (BMI) modifier, BMI over 40: surgical and surgical assisting claims, services performed in the operating room',
                 's': PREMIUMS, 'h': place, 'p': last + 1, 'f': pct.group(1), 'n': [bmi]})
    j = next(i for i, t in enumerate(pages) if re.search(r'^\s*E\.14\s+Unlisted Services\s*$', t, re.M)); own = flat(pages[j])
    rows.append({'c': 'K-500', 'd': 'Unlisted service: medically necessary service for which there is no service code or value in the Insured Services Tariff', 's': UNLISTED, 'h': '',
                 'p': j + 1, 'f': 'Assessment by the Medical Advisor',
                 'n': [between(own, 'Provision of a medically necessary service for which there is no service code or value in the Insured Services Tariff may be claimed using the code K-500.', 'It is anticipated'),
                       between(own, 'It is anticipated that the physician submitting a claim of K-500', '')]})
    return rows

def emergency(pages):
    """What the Preamble (G.8) says the words in the names of the emergency codes mean: {heading of the table: [paragraphs]}."""
    i = next(i for i, t in enumerate(pages) if re.search(r'^\s*G\.8\s+Emergency Medicine\s*$', t, re.M)); text = flat('\n'.join(pages[i:i + 3]))
    m = re.search(r'time designations for assessments and procedures in the emergency department are, as follows: i\. Day (\S+ \S+ \S+) ii\. Evening (\S+ \S+ \S+) iii\. Night (\S+ \S+ \S+) '
                  r'iv\. Weekend and Holiday services are defined as occurring from (.*?) c\. ', text)
    times = f'Times in the emergency department (Preamble G.8): Day {m.group(1)}; Evening {m.group(2)}; Night {m.group(3)}; Weekend and Holiday {m.group(4)}.'
    stops = {'I': ' e. ', 'II': ' f. ', 'III': ' g. '}
    return {f'Level {k} Emergency Care': [times, between(text, f'Level {k} visits in the emergency department', e)] for k, e in stops.items()}

if __name__ == '__main__':
    import sys, json, collections
    pages, rows, probs = extract(sys.argv[1])
    print(len(rows), 'rows', len({r['c'] for r in rows}), 'codes', len(probs), 'problems')
    for p in probs[:40]: print('PROB', p)
    print(collections.Counter(r['s'] for r in rows))
    json.dump(rows, open('/tmp/nt_rows.json', 'w'), indent=0, ensure_ascii=False)
