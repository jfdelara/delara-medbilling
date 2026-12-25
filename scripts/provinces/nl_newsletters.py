#!/usr/bin/env python3
"""Newfoundland and Labrador fee codes that MCP announced in newsletters, or lists in the On-Call Payment Program Manual, and that the
payment schedule PDF does not print: influenza and COVID-19 immunization, the temporary virtual care codes, the COPD code of the Family
Practice Renewal Program, medical assistance in dying, Category B emergency departments, on-call payments and the other Alternate
Billing System rates, plus the percentages MCP pays on top of the schedule. "Newsletter" below means either kind of document.

They live in nl_newsletters.json, copied from the newsletters. add() puts them beside the schedule's own rows when NL.json is built.
`python3 scripts/provinces/nl_newsletters.py check [folder]` reads the newsletters themselves again (from the folder, or from gov.nl.ca),
compares every code, amount, specialty, source and percentage in the app with them, and keeps that reading in data-printed.json for the tests.
Without a folder it also looks at the ministry's page for a newer On-Call manual.
second_look.py asks the same of a newsletter code before a new edition may add it or change its amount."""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, 'nl_newsletters.json')
VIRTUAL = 'Temporary virtual care fee codes'
LANDING = 'https://www.gov.nl.ca/hcs/mcp/providers/'

def read(path=FILE):
    with open(path, encoding='utf-8') as f: return json.load(f)

def name(n, news): return news['newsletters'][n].get('title') or f'MCP Newsletter {n}'
def amounts(f): return re.findall(r'\d+\.\d\d', f) if isinstance(f, str) else [f'{f:.2f}']   # "$40.00 / $55.00 / $80.00": one for each tier of sites

def add(rows, rules, meta, news=None):
    """Add the newsletter codes to rows (p = 0: no schedule page), the percentages to rules, and their notes and links to meta."""
    news = news or read(); have = {(r['c'], r['s']) for r in rows}; known = {r['s'] for r in rows}; order = []
    if news['schedule'] != meta['effective']:
        raise SystemExit(f"nl_newsletters.json was checked against the payment schedule of {news['schedule']}, not {meta['effective']}: compare every newsletter code and percentage with the new schedule first")
    def src(n):
        if n not in order: order.append(n)
        return order.index(n)
    for b in news['codes']:
        for sec in b['sections']:
            if sec not in known and sec != 'Alternate Billing System': raise SystemExit(f'nl_newsletters.json: the schedule has no section {sec!r}')
            for c, d, f in b['rows']:
                if (c, sec) in have: raise SystemExit(f'nl_newsletters.json: the schedule itself now prints {c} under {sec}: take it out of the newsletter list')
                r = {'c': c, 'd': d, 's': sec, 'h': b.get('heading') or VIRTUAL, 'p': 0, 'l': '', 'f': f, 'mk': b['note'], 'src': src(b['from'])}
                if b.get('virtual'):
                    radio = b['printed'] == 'INTERVENTIONAL RADIOLOGY'   # the only radiologists with a virtual care code
                    r.update(d=d + (', interventional radiology' if radio else '') + ('' if 'Virtual' in d else ' (virtual care)'), o=d, u=VIRTUAL + (', Interventional Radiology' if radio else ''))
                    if r['d'] == d: del r['o'], r['u']
                rows.append(r); have.add((c, sec))
    # 25-16: "ATB adjustments only apply to FFS billings"; the 6xxxxx codes "will have their rates increased separately"
    p = news['percentages']; pc = dict(p['list']); rest = [v for n, v in p['list'] if n != 'Family Medicine']
    rules[:0] = [{'t': f"Percentages MCP adds to applicable fee-for-service billings from {p['shown']}, automatically every two weeks (claim the schedule rate)", 'p': 0, 'l': '', 'g': 'h', 'src': src(p['from'])}] + \
                [{'t': f'{n}: {v:.2f}% on top', 'p': 0, 'l': '', 'g': 's'} for n, v in p['list']]
    meta['markNotes'] = {**meta.get('markNotes', {}), **{b['note']: news['notes'][b['note']] for b in news['codes']}}
    meta['srcs'] = [{'t': name(n, news), 'url': news['newsletters'][n]['url']} for n in order]
    meta['onAsk'] = {'marks': ['oncall', 'callback'], 'words': r'\bon[- ]?call\b|\brotas?\b|\bcall ?back group'}   # app.js: searched only with these words, by number, or when nothing else matches
    meta['caveat'] = {'text': f"Claim the rate shown. On top of it, MCP adds a percentage to applicable fee-for-service billings automatically every two weeks: from {p['shown']}, {pc['Family Medicine']:.2f}% for Family Medicine and "
                              f"{min(rest):.2f}% to {max(rest):.2f}% for other specialties (listed under Rules). It is not added to Alternate Billing System codes (6 digits).",
                      'url': news['newsletters'][p['from']]['url'], 'urlLabel': f"MCP Newsletter {p['from']}"}
    return rows

# ---- second reading: what the newsletters themselves print, read without looking at nl_newsletters.json
LEAD = r'\s*(?:…|\.{4,})[….\s]*(?:[Aa]dd\s*)?\$?'
def fetch(url, f): subprocess.run(['curl', '-fsS', '--proto', '=https', '-m', '60', '-o', f, url], check=True)
def text_of(url, folder):
    f = os.path.join(folder, url.split('/')[-1])
    if not os.path.exists(f): fetch(url, f)
    return subprocess.run(['pdftotext', '-layout', f, '-'], capture_output=True, text=True, check=True).stdout.replace('\f', '\n')

def letters(folder=None, news=None):
    """{newsletter: [[specialty as printed or '', code, amount], ...]} for every code with an amount, and {'%': [[specialty, percentage], ...]}."""
    news = news or read()
    if not folder:
        with tempfile.TemporaryDirectory() as tmp: return letters(tmp, news)
    out = {}
    for n, i in news['newsletters'].items():
        t = text_of(i['url'], folder); head = re.sub(r'[\s,]+', ' ', t[:900] if n != 'On-Call' else t); got = []
        if i.get('title', n).split(' Manual')[0] not in head or i['shown'].replace(',', '') not in head: raise SystemExit(f"nl_newsletters: {i['url']} is not Newsletter {n} of {i['shown']}")
        if n == '26-09': got = [list(x) for x in re.findall(r'^\s*([A-Z][A-Za-z,/ ]*?)\s{2,}(\d{3,5})\s[^\n]*\$(\d+\.\d\d)\s*$', t, re.M)]
        elif n == '26-04':                                                 # a table for each tier of sites, 1 to 3: the rates of a line, then "Billing Code: 611030" for each of them
            rates = []
            for m in re.finditer(r'\$(\d+(?:\.\d\d)?)/hour|Billing Code: (6\d{5})', t):
                if m[1]: rates.append(m[1] if '.' in m[1] else m[1] + '.00')
                elif ['', m[2], rates[0]] not in got: got.append(['', m[2], rates.pop(0)])
                else: rates.pop(0)
            if rates or [t.find(f'Tier {k} Category B Facilities') > 0 for k in (1, 2, 3)] != [True] * 3: raise SystemExit('nl_newsletters: the Category B table of Newsletter 26-04 looks different')
        elif n == 'On-Call':                                               # a code can be listed under two regions
            got = [list(x) for x in dict.fromkeys(('per hour' if u == 'hr' else 'per day', c, a) for c, a, u in re.findall(r'^[^\n]*?\b(65\d{4})\b[^\n]*\$(\d+\.\d\d)/(hr|day)\s*$', t, re.M))]
        elif n == '26-06':
            got = [['', c, a.replace(',', '')] for c, a in re.findall(r'^\s*(6\d{5})\s[^\n]*\$([\d,]+\.\d\d)\s*$', t, re.M)]
            m = re.search(r'MAiD Fee Codes \((\d+) / (\d+) / (\d+)\)\s+\$(\d+\.\d\d)', t); got += [['', c, m[4]] for c in m.groups()[:3]]
            out['%'] = [list(x) for x in re.findall(r'^\s*([A-Z][A-Za-z/() ]+?)\s+\d+\.\d\d%\s+3\.5\d%\s+3\.50%\s+(\d+\.\d\d)%', t, re.M)]
        elif n != '18-06':                                                 # "253 Consultation ...... 95.20", in 20-09 under the specialty in capitals; the amount may be a line or two lower
            spec = code = ''
            for l in t.split('PANDEMIC VIRTUAL CARE CODES FOR CONSULTANTS')[-1].split('\n'):
                if n == '20-09' and re.fullmatch(r'\s*[A-Z][A-Z,/ ]{6,}', l): spec, code = l.strip(), ''
                m = re.match(r'\s*(\d{3,5})\s+\S', l); code = m[1] if m else code
                a = re.search(LEAD + r'(\d+\.\d\d)\s*$', l)
                if a and code: got.append([spec, code, a[1]]); code = ''
        else: got = [['', c, ''] for c in re.findall(r'^\s*(604\d{3})\s', t, re.M)]   # the three MAiD codes; their amount is in 26-06
        out[n] = got
    return out

same = lambda a, b: a.lower().replace('ae', 'e').replace(' ', '')[:7] == b.lower().replace('ae', 'e').replace(' ', '')[:7]   # Anesthesia = ANAESTHESIOLOGY, "General, Cardiac," = the whole name

def disagree(rows, meta, secs, got, news=None):
    """Sentences on every app row from a newsletter (code, amount, specialty, source) that its newsletter does not print. secs = names of the sections."""
    news = news or read(); bad = []
    for r in rows:
        s = r['s'] if isinstance(r['s'], str) else secs[r['s']]; x = meta['srcs'][r['src']]; n = next((n for n in news['newsletters'] if name(n, news) == x['t']), None)
        b = next((b for b in news['codes'] if b['from'] == n and s in b['sections'] and any(q[0] == r['c'] for q in b['rows'])), None)
        if not b: bad.append(f"{r['c']} ({s}): not in nl_newsletters.json for {x['t']}"); continue
        if x['url'] != news['newsletters'][n]['url']: bad.append(f"{r['c']}: links to {x['url']}, not to {x['t']}")
        if amounts(r['f']) != [a for sp, c, a in got.get(n, []) if c == r['c'] and same(sp, b.get('printed', '') if sp else '')]:
            bad.append(f"{r['c']} {b.get('printed', '')} {' / '.join(amounts(r['f']))}: {x['t']} does not print this amount beside the code")
    return bad

def missing(got, news=None):
    """The other way round: codes, amounts and percentages the newsletters print and nl_newsletters.json leaves out."""
    news = news or read(); have = {(b['from'], c, a) for b in news['codes'] for c, d, f in b['rows'] for a in amounts(f)}; new = [sp for sp, c, a in got['26-09']]
    bad = [f'{c} {sp} {a}: printed in {name(n, news)}, not in nl_newsletters.json' for n, l in got.items() if n not in ('%', '18-06') for sp, c, a in l
           if (n, c, a) not in have and not (n == '20-09' and any(same(sp, x) for x in new))]                       # 26-09 replaced the 2020 rates of these specialties
    if [[a, f'{v:.2f}'] for a, v in news['percentages']['list']] != got['%']: bad.append('the percentages differ from Newsletter ' + news['percentages']['from'])
    return bad

def newer(page, news=None):
    """A sentence when the ministry's page lists another On-Call manual first (the newest one) than the one read here."""
    first = re.search(r'href="([^"]+)"[^>]*>\s*On-Call Payment Program Manual', page); mine = (news or read())['newsletters']['On-Call']['url']
    return [] if first and first[1] == mine else [f"{LANDING} lists another On-Call Payment Program Manual first ({first[1] if first else 'none found'}): read it and update nl_newsletters.json"]

PRINTED = os.path.join(HERE, '..', '..', 'data-printed.json')
def remember(got, path=PRINTED):
    """Keep what the newsletters print in data-printed.json, so the tests can compare the app with it without a network."""
    with open(path, encoding='utf-8') as f: j = json.load(f)
    j['NL newsletters'] = {n: [' | '.join(x) for x in l] for n, l in got.items()}
    with open(path, 'w', encoding='utf-8') as f: json.dump(j, f, indent=0, ensure_ascii=False); f.write('\n')
def kept(path=PRINTED):
    with open(path, encoding='utf-8') as f: return {n: [x.split(' | ') for x in l] for n, l in json.load(f)['NL newsletters'].items()}

if __name__ == '__main__':
    if sys.argv[1:2] != ['check']: raise SystemExit(__doc__)
    got = letters(sys.argv[2] if len(sys.argv) > 2 else None)
    with open(os.path.join(HERE, '..', '..', 'site', 'data', 'prov', 'NL.json'), encoding='utf-8') as f: nl = json.load(f)
    mine = [r for r in nl['rows'] if 'src' in r]; bad = disagree(mine, nl['meta'], nl['secs'], got) + missing(got)
    if len(sys.argv) < 3:
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, 'page.html'); fetch(LANDING, f)
            with open(f, encoding='utf-8', errors='replace') as h: bad += newer(h.read())
    print({n: len(l) for n, l in got.items()}, '| rows in the app from newsletters:', len(mine))
    print('\n'.join(bad) or 'Every newsletter code, amount, specialty, source and percentage in the app agrees with the newsletters.')
    if not bad: remember(got)
    sys.exit(1 if bad else 0)
