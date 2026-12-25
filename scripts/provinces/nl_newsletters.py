#!/usr/bin/env python3
"""Newfoundland and Labrador fee codes that MCP announced in newsletters and that the payment schedule PDF does not print:
influenza and COVID-19 immunization, the temporary virtual care codes, the COPD code of the Family Practice Renewal Program,
medical assistance in dying and the Alternate Billing System rates, plus the percentages MCP pays on top of the schedule.

They live in nl_newsletters.json, copied from the newsletters. add() puts them beside the schedule's own rows when NL.json is built.
`python3 scripts/provinces/nl_newsletters.py check [folder]` reads the newsletters themselves again (from the folder, or from gov.nl.ca)
and compares every code, amount, specialty and percentage with the file."""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, 'nl_newsletters.json')
VIRTUAL = 'Temporary virtual care fee codes'

def read(path=FILE):
    with open(path, encoding='utf-8') as f: return json.load(f)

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
    meta['srcs'] = [{'t': f'MCP Newsletter {n}', 'url': news['newsletters'][n]['url']} for n in order]
    meta['caveat'] = {'text': f"Claim the rate shown. On top of it, MCP adds a percentage to applicable fee-for-service billings automatically every two weeks: from {p['shown']}, {pc['Family Medicine']:.2f}% for Family Medicine and "
                              f"{min(rest):.2f}% to {max(rest):.2f}% for other specialties (listed under Rules). It is not added to Alternate Billing System codes (6 digits).",
                      'url': news['newsletters'][p['from']]['url'], 'urlLabel': f"MCP Newsletter {p['from']}"}
    return rows

# ---- second reading of the newsletters
def text_of(n, info, folder):
    f = os.path.join(folder, info['url'].split('/')[-1])
    if not os.path.exists(f): subprocess.run(['curl', '-fsS', '--proto', '=https', '-m', '60', '-o', f, info['url']], check=True)
    return subprocess.run(['pdftotext', '-layout', f, '-'], capture_output=True, text=True, check=True).stdout.replace('\f', '\n')

def check(folder, news=None):
    """Sentences on everything in the file that the newsletters do not say; an empty list means that they agree."""
    news = news or read(); T = {n: text_of(n, i, folder) for n, i in news['newsletters'].items()}; bad = []; used = {n: [] for n in T}
    squash = lambda t: re.sub(r'\s+', ' ', t)
    for n, i in news['newsletters'].items():
        head = squash(T[n][:900])
        if n not in head or i['shown'].replace(',', '') not in head.replace(',', ''): bad.append(f"{n}: number or date {i['shown']} not found")
    for b in news['codes']:
        n, t = b['from'], T[b['from']]
        if n == '20-09':                                                 # capital heading, then "253 Consultation .... 95.20"
            t = re.search(r'^[ ]*' + re.escape(b['printed']) + r'[ ]*\n(.*?)(?=^[ ]*[A-Z][A-Z /,]{6,}[ ]*\n|\Z)', t, re.S | re.M); t = t.group(1) if t else ''
        for c, d, f in b['rows']:
            amt = re.escape(f'{f:,.2f}'); used[n].append((c, f))
            first = re.escape(b['printed'].split(' ')[0]) if n == '26-09' else ''  # the table repeats the specialty on every line
            hit = re.search(r'^[ ]*' + first + (r'[^\n]*?' if first else '') + r'\b' + c + r'\b((?:[^\n]*\n){0,5}?[^\n]*?)(?<![\d,.])\$?' + amt + r'(?!\d)', t, re.M)
            if n == '26-06' and c.startswith('604'): hit = re.search(r'MAiD Fee Codes \(604100 / 604150 / 604200\)\s+\$' + amt, t) and c in T[b['names']]
            if not hit: bad.append(f"{c} {b.get('printed', '')} {f:.2f}: not printed so in newsletter {n}")
            elif b.get('virtual') and n == '26-09' and not re.search(first + r'[^\n]*\b' + c + r'\b[^\n]*\$' + amt, t): bad.append(f"{c} {b['printed']}: the amount is not on the line of the code")
    # and the other way round: every code and amount of the two tables is in the file
    table = re.findall(r'\b(50000|2[56]\d)\b[^\n]*\$(\d+\.\d\d)', T['26-09'])
    if [(c, float(a)) for c, a in table] != used['26-09']: bad.append('26-09: the table and the file differ in order or number')
    abs_ = re.findall(r'^\s*(6[04]\d{4})\s[^\n]*\$([\d,]+\.\d\d)\s*$', T['26-06'], re.M)
    if sorted((c, float(a.replace(',', ''))) for c, a in abs_) != sorted(x for x in used['26-06'] if not x[0].startswith('604')): bad.append('26-06: the Alternate Billing System table and the file differ')
    old = re.findall(r'^\s*(2[56]\d)\s', T['20-09'].split('PANDEMIC VIRTUAL CARE CODES FOR CONSULTANTS')[-1], re.M)
    listed = {b['printed'].upper().split('/')[0].split(',')[0].replace('ANESTHESIA', 'ANAESTHESIOLOGY').strip() for b in news['codes'] if b.get('virtual')}
    for h in re.findall(r'^[ ]*([A-Z][A-Z /,]{6,}?)[ ]*\n\s*253\b', T['20-09'], re.M):
        if h.split('/')[0].split(',')[0].strip() not in listed: bad.append(f'20-09: the specialty {h} is not in the file')
    pt = re.findall(r'^\s*([A-Z][A-Za-z/() ]+?)\s+\d+\.\d\d%\s+3\.5\d%\s+3\.50%\s+(\d+\.\d\d)%', T['26-06'], re.M)
    if [[a.strip(), float(v)] for a, v in pt] != [[a, v] for a, v in news['percentages']['list']]: bad.append('26-06: the percentages and the file differ')
    return bad, {'codes': sum(map(len, used.values())), 'table 26-09': len(table), 'ABS': len(abs_), 'lines 20-09': len(old), 'percentages': len(pt)}

if __name__ == '__main__':
    if sys.argv[1:2] != ['check']: raise SystemExit(__doc__)
    with tempfile.TemporaryDirectory() as tmp:
        bad, n = check(sys.argv[2] if len(sys.argv) > 2 else tmp)
    print(n); print('\n'.join(bad) or 'Every code, amount, specialty and percentage agrees with the newsletters.'); sys.exit(1 if bad else 0)
