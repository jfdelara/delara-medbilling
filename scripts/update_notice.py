#!/usr/bin/env python3
"""What an update changed: every code added, removed or changed with its amount before and after, and the notice that tells the owner.

scripts/data-pipeline.py calls details() with a region's data before and after, notice() for the text (Markdown) and lines() for
changes.csv, the complete list. Nothing here decides whether a change is right: that is the second reading's work."""
import json, os, re

REGIONS = {'AB': 'Alberta', 'MB': 'Manitoba', 'NL': 'Newfoundland and Labrador', 'SK': 'Saskatchewan', 'NT': 'Northwest Territories', 'NU': 'Nunavut', 'YT': 'Yukon'}
LABEL = {'f': 'Fee', 'fp': 'Family physician', 'sp': 'Specialist', 'gp': 'General practitioner', 'ref': 'Referred', 'nr': 'Not referred', 'tec': 'Technical', 'pro': 'Professional',
         'int': 'Interpretation', 'tot': 'Total', 'as': 'Assist', 'an': 'Anaesthetic', 'au': 'Anaesthetic units', 'cls': 'Class'}
PLAIN = ('an', 'au', 'cls')                      # printed as units or letters, not as dollars
PRICE = ('Fee', 'Specialist', 'General practitioner', 'Family physician', 'Referred', 'Not referred', 'Total')   # what a code pays, in the order to name it

def read(folder, name, other=None):
    p = os.path.join(folder, name)
    if not os.path.exists(p): return other
    with open(p, encoding='utf-8') as f: return json.load(f)

def dollars(v):
    if isinstance(v, str) and re.fullmatch(r'\d+\.\d\d', v): v = float(v)      # Alberta's specialty rates are kept as printed
    if isinstance(v, (int, float)): return f'${v:,.2f}' if round(v, 2) == v else f'${v:,.3f}'
    return {'BR': 'By report', 'FS': 'Fee for service', 'IC': 'Independent consideration', 'NC': 'No charge', 'VF': 'Visit fee'}.get(v, '' if v is None else str(v))

# ------------------------------------------------------------------ one form for every region: {code: [{'at': where it is listed, 'd': wording, 'a': amounts, 't': text}]}
def alberta(codes, heads=None):
    """heads: headingNotes of meta.json, the remarks printed under a heading. They count for every code below it."""
    out = {}
    for c in codes:
        alone = c.get('base') is None and not c.get('byAssess')                              # only the anaesthetist bills it: that amount is its fee
        a = {'Fee': 'By assessment' if c.get('byAssess') else dollars(c.get('ane' if alone else 'base'))}
        if c.get('ane') is not None and not alone: a['Anaesthetic'] = dollars(c['ane'])
        a.update({f'Fee for {k}': dollars(v) for k, v in c.get('skill', {}).items()})
        for kind, code, _, action, amount, calls in c.get('mods', []):
            a[f'Modifier {kind} {code}'.replace(f'{kind} {kind}', kind)] = '; '.join(' '.join(x for x in p if x) for p in [(action, amount)] + (calls or []) if any(p))
        out[c['code']] = [{'at': c.get('section', ''), 'd': c.get('desc', ''), 'a': a, 't': {'Wording': c.get('desc', ''), 'Note': c.get('notes', ''), 'Remark under the heading': ' '.join((heads or {}).get(k, ('', ''))[1] for k in c.get('hn', [])), 'Category': c.get('cat', '')}}]
    return out

def region(prov):
    out = {}; heads = prov.get('subs') or []; texts = prov.get('meta', {}).get('notes') or []; marks = prov.get('meta', {}).get('markNotes') or {}
    for r in prov['rows']:
        a = {LABEL[k]: str(r[k]) if k in PLAIN else dollars(r[k]) for k in LABEL if r.get(k) not in (None, '')}
        out.setdefault(r['c'], []).append({'at': prov['secs'][r['s']], 'h': heads[r['h']] if heads else '', 'd': r['d'], 'a': a, 't': {'Wording': r['d'], 'Unit or column': r.get('fl', ''), 'Asterisk': '*' if r.get('ast') else '', 'Mark': marks.get(str(r.get('mk')), str(r.get('mk', ''))), 'Condition': ' '.join(texts[i] for i in r.get('mt', [])), 'Note': ' '.join(texts[i] for i in r.get('nt', []))}})
    return out

def pair(old, new):
    """The rows of one code in two editions that belong together: the same place, else the same section, else in the order printed."""
    old, new, out = list(old), list(new), []
    for same in (lambda a, b: (a['at'], a.get('h'), a['d']) == (b['at'], b.get('h'), b['d']), lambda a, b: (a['at'], a.get('h')) == (b['at'], b.get('h')), lambda a, b: a['at'] == b['at'], lambda a, b: True):
        for a in list(old):
            b = next((x for x in new if same(a, x)), None)
            if b is not None: out.append((a, b)); old.remove(a); new.remove(b)
    return out, old, new

def price(rows):
    """What a code pays, in a few words: '$61.43', or 'Specialist $140.00, General practitioner $75.00'."""
    a = rows[0]['a']; main = [k for k in PRICE if a.get(k)] or list(a)[:1]
    return a[main[0]] if main == ['Fee'] else ', '.join(f'{k} {a[k]}' for k in main[:3])

def compare(old, new):
    """{'added': [[code, wording, price]], 'removed': same, 'amounts': [[code, wording, where, what, before, after]], 'wording': same}"""
    out = {'added': [[c, new[c][0]['d'], price(new[c])] for c in new if c not in old], 'removed': [[c, old[c][0]['d'], price(old[c])] for c in old if c not in new], 'amounts': [], 'wording': []}
    for c in new:
        if c not in old: continue
        pairs, gone, fresh = pair(old[c], new[c]); many = len(new[c]) > 1 or len(old[c]) > 1
        for a, b in pairs:
            where = b['at'] if many else ''
            out['amounts'] += [[c, b['d'], where, k, a['a'].get(k, ''), b['a'].get(k, '')] for k in {**a['a'], **b['a']} if a['a'].get(k, '') != b['a'].get(k, '')]
            out['wording'] += [[c, b['d'], where, k, a['t'].get(k, ''), b['t'].get(k, '')] for k in b['t'] if a['t'].get(k, '') != b['t'].get(k, '')]
        out['amounts'] += [[c, x['d'], x['at'], 'Listed here too', '', price([x])] for x in fresh] + [[c, x['d'], x['at'], 'No longer listed here', price([x]), ''] for x in gone]
    return out

def text_list(old, new, key, text):
    """The same for rules, explanations and modifiers: entries with a key and a text."""
    a, b = {key(x): text(x) for x in old or []}, {key(x): text(x) for x in new or []}
    return {'added': [[k, b[k]] for k in b if k not in a], 'removed': [[k, a[k]] for k in a if k not in b], 'changed': [[k, a[k], b[k]] for k in b if k in a and a[k] != b[k]]}

def fees(jid, was, now):
    """What changed in the fee list of a region: was and now are data folders (site/data before and after)."""
    if jid == 'AB':
        out = compare(*(alberta(read(d, 'codes.json', []), read(d, 'meta.json', {}).get('headingNotes')) for d in (was, now)))
        rules = lambda d: read(d, 'rules.json', []); mods = lambda d: [{**c, 'type': t['type']} for t in read(d, 'modifiers.json', []) for c in t['codes']]
        out['rules'] = text_list(rules(was), rules(now), lambda r: 'GR ' + r['id'], lambda r: r['text'])
        out['modifiers'] = text_list(mods(was), mods(now), lambda m: f"{m['type']} {m['code']}", lambda m: m['text'])
        icd, code = [read(d, 'icd9.json', []) for d in (was, now)], lambda x: x['code']; whole = lambda x: ' | '.join(t for t in (x['desc'], x.get('block'), x.get('excl')) if t)
        out['diagnoses'] = {**text_list(*icd, code, lambda x: x['desc']), 'changed': text_list(*icd, code, whole)['changed']}     # also another heading or another "Excludes" note
        return out
    name = os.path.join('prov', jid + '.json'); return compare(region(read(was, name, {'rows': [], 'secs': []})), region(read(now, name)))

def explanations(jid, was, now):
    if jid == 'AB': return text_list(read(was, 'explanatory.json'), read(now, 'explanatory.json'), lambda e: e['code'], lambda e: ': '.join(x for x in (e.get('title'), e.get('text')) if x))
    items = lambda d: (read(d, os.path.join('expl', jid + '.json')) or {}).get('items', [])
    return text_list(items(was), items(now), lambda e: e['c'], lambda e: ' '.join(x for x in (e['x'], e.get('a', '')) if x))

def bulletins(jid, was, now):
    """New, amended and taken-down bulletins, each as {n: name, t: title, d: date, u: address}, those whose official link stopped working or works
    again, and how many got other links to fee codes only. Amended: something else that the app says about it is different, also that a newer one supersedes it."""
    if jid == 'AB':
        items = lambda d: {b['num']: b for b in read(d, 'bulletins.json', [])}
        show = lambda b: {'n': f"MED {b['num']}", 't': b['title'], 'd': b.get('date') or b.get('created', ''), 'u': b['url'], 'c': b.get('codes', []), 'x': '' if b.get('downloaded') else 'closed'}
    else:
        items = lambda d: {b['id']: b for b in (read(d, os.path.join('bull', jid + '.json')) or {}).get('items', [])}
        show = lambda b: {'t': '', **{k: b[k] for k in ('n', 't', 'u', 'ch', 'x') if k in b}, 'd': b.get('d') or b.get('dm', ''), 'c': list(b.get('c', {}))}
    a, b = items(was), items(now); links = lambda x: x.get('c', x.get('codes')); shut = lambda x: show(x).get('x') == 'closed'
    says = lambda x: {k: v for k, v in x.items() if k not in ('c', 'codes', 'downloaded') and (k, v) != ('x', 'closed')}
    turned = {k: 'shut' if shut(b[k]) else 'opened' for k in b if k in a and shut(a[k]) != shut(b[k])}
    return {'added': [show(b[k]) for k in b if k not in a], 'amended': [show(b[k]) for k in b if k in a and k not in turned and says(a[k]) != says(b[k])], 'removed': [show(a[k]) for k in a if k not in b],
            **{w: [show(b[k]) for k in turned if turned[k] == w] for w in ('shut', 'opened')},
            'linked': sum(1 for k in b if k in a and k not in turned and says(a[k]) == says(b[k]) and links(a[k]) != links(b[k]))}

def number(s): return float(s[1:].replace(',', '')) if s.startswith('$') else None

def jumps(f, factor=2.0):
    """Codes whose fee more than doubled or fell to less than half. A real change now and then; many at once mean that a column was misread."""
    return [[c, d, what, a, b] for c, d, _, what, a, b in f['amounts'] if what in PRICE and number(a) and number(b) and not 1 / factor <= number(b) / number(a) <= factor]

# ------------------------------------------------------------------ the complete list, for a spreadsheet
def lines(regions):
    out = [['Region', 'Change', 'Code', 'Description', 'Where', 'What', 'Before', 'After']]
    for r in regions:
        name, f, e = r['name'], r.get('fees') or {}, r.get('explanations') or {}
        out += [[name, 'New code', c, d, '', 'Fee', '', p] for c, d, p in f.get('added', [])] + [[name, 'Removed code', c, d, '', 'Fee', p, ''] for c, d, p in f.get('removed', [])]
        out += [[name, PLACED.get(k, 'Changed amount'), c, d, w, k, a, b] for c, d, w, k, a, b in f.get('amounts', [])] + [[name, 'Changed page number' if turned(x) else 'Changed wording', *x] for x in f.get('wording', [])]
        for what, x in (('rule', f.get('rules')), ('modifier', f.get('modifiers')), ('diagnostic code', f.get('diagnoses')), ('explanation code', e)):
            out += [[name, 'New ' + what, k, t, '', '', '', ''] for k, t in (x or {}).get('added', [])] + [[name, 'Removed ' + what, k, t, '', '', '', ''] for k, t in (x or {}).get('removed', [])]
            out += [[name, 'Changed ' + what, k, '', '', 'Text', a, b] for k, a, b in (x or {}).get('changed', [])]
        for kind, l in [x for x in (r.get('bulletins') or {}).items() if x[0] != 'linked']: out += [[name, {'added': 'New bulletin', 'amended': 'Amended bulletin', 'removed': 'Bulletin taken down', 'shut': 'Bulletin that no longer opens', 'opened': 'Bulletin that opens again'}[kind], b['n'], b['t'], '', b['d'], '', b['u']] for b in l]
    return out

# ------------------------------------------------------------------ the notice
def day(d):
    y, m, x = d.split('-'); return f"{int(x)} {'January February March April May June July August September October November December'.split()[int(m) - 1]} {y}"
def n(k, one, many=None): return f'{k:,} {one if k == 1 else many or one + "s"}'
def short(t, k=70): t = ' '.join(t.split()); return t if len(t) <= k else t[:k].rsplit(' ', 1)[0] + ' …'
def some(l, show, k=8): return '; '.join(show(x) for x in l[:k]) + (f'; and {len(l) - k:,} more in the list' if len(l) > k else '')

PLACED = {'Listed here too': 'Now also listed', 'No longer listed here': 'No longer listed'}
PAGE = re.compile(r'\b(pages?) (?:[A-Z]{1,2}-)?\d+', re.I)
def turned(x): return PAGE.sub(r'\1', x[4]) == PAGE.sub(r'\1', x[5])          # a text that says the same, and only names another page of the document
def pays(what): return what not in ('Anaesthetic', 'Anaesthetic units', 'Class') and not what.startswith('Modifier ')   # what a physician is paid, as edition_changes.py counts it
def move(x):
    """By how much an amount moved: 0.05 for +5%; None when one of the two is not an amount in dollars."""
    a, b = number(x[4]), number(x[5]); return b / a - 1 if a and b else None
def printed_day(d):
    m = re.fullmatch(r'([A-Z][a-z]+) (\d{1,2}), (\d{4})', d); return f'{m.group(2)} {m.group(1)} {m.group(3)}' if m else d if len(d) != 10 else day(d)

STATE = {'unchanged': 'nothing new', 'unread': 'could not be read', 'held': 'something new, held back', 'waiting': 'nothing new in force', 'by hand': 'not looked at in this run', 'none': 'no fee schedule in the app'}
def region_lines(r):
    f, e, b = r.get('fees') or {}, r.get('explanations') or {}, r.get('bulletins') or {}; out = []
    if r.get('edition') and r.get('edition') != r.get('before'): out.append(f"New edition: {r['edition']} (before: {r['before']}).")
    if f.get('added'): out.append(f"Added {n(len(f['added']), 'code')}: " + some(f['added'], lambda x: f'{x[0]} {short(x[1])} ({x[2]})') + '.')
    if f.get('removed'): out.append(f"Removed {n(len(f['removed']), 'code')}: " + some(f['removed'], lambda x: f'{x[0]} {short(x[1])}') + '.')
    for what, words in PLACED.items():
        l = [x for x in f.get('amounts', []) if x[3] == what]
        if l: out.append(f'{words}: ' + some(l, lambda x: f'{x[0]} under {x[2]} ({x[5] or x[4]})') + '.')
    first = {}; [first.setdefault(x[0], x) for x in sorted((x for x in f.get('amounts', []) if x[3] not in PLACED), key=lambda x: (not pays(x[3]), x[3] not in PRICE, -abs(move(x) or 0)))]   # one line per code: what it pays first
    paid = sorted((x for x in first.values() if pays(x[3])), key=lambda x: -abs(move(x) or 0)); rest = [x for x in first.values() if not pays(x[3])]
    show = lambda x: f'{x[0]} {x[4] or "none"} → {x[5] or "none"}' + ('' if x[3] == 'Fee' else f' ({x[3]})'); by = sorted(m for m in map(move, paid) if m is not None)
    if paid: out.append(f"Changed fees on {n(len(paid), 'code')}" + (f' ({by[0]:+.1%} to {by[-1]:+.1%}, typically {by[len(by) // 2]:+.1%}), the largest first' if len(paid) > 8 and by else '') + ': ' + some(paid, show) + '.')
    if rest: out.append(f"Another amount (anaesthetic, maximum or modifier), not the fee, changed on {n(len(rest), 'more code' if paid else 'code')}: " + some(rest, show, 4) + '.')
    worded = list(dict.fromkeys(x[0] for x in f.get('wording', []) if not turned(x))); moved = {x[0] for x in f.get('wording', [])} - set(worded)
    if worded: out.append(f"Changed wording or notes on {n(len(worded), 'code')}: " + some(worded, str, 12) + '.')
    if moved: out.append(f"On {n(len(moved), 'more code' if worded else 'code')} only a page number in the notes is another one.")
    if r.get('missed'): out.append(f"Of the added codes, {n(len(r['missed']), 'was', 'were')} already in the official list before and missing from the app: " + some(r['missed'], str, 12) + '.')
    for what, x in (('billing rule', f.get('rules')), ('modifier', f.get('modifiers')), ('diagnostic code', f.get('diagnoses')), ('explanation code', e)):
        parts = [f"{len(x[k]):,} {w} ({some(x[k], lambda y: y[0], 10)})" for k, w in (('added', 'new'), ('removed', 'removed'), ('changed', 'changed')) if (x or {}).get(k)]
        if parts: out.append(what.capitalize() + 's: ' + ', '.join(parts) + '.')
    link = lambda x: f"[{x['n']}{': ' + short(x['t'], 90) if x['t'] else ''}]({x['u']})" + (f" ({printed_day(x['d'])})" if x['d'] and len(x['d']) != 4 else '')
    for k, w in (('added', 'New bulletins'), ('amended', 'Bulletins with another title, date, status or change line than before'), ('removed', 'Bulletins the health authority took down'),
                 ('shut', 'Bulletins that no longer open at their official address, so the app lists their title only'), ('opened', 'Bulletins that open again')):
        if b.get(k): out.append(f'{w}: ' + some(b[k], link) + '.')
    if b.get('linked'): out.append(f"{n(b['linked'], 'bulletin now links', 'bulletins now link')} to other fee codes than before.")
    return out

def notice(result):
    """The text for the owner: one paragraph per region, what needs a look first."""
    out = [f"Checked on {day(result['day'])}.", '']
    for r in result['regions']:
        l = region_lines(r); states = [r[k] for k in ('list', 'papers') if r.get(k)]; new = 'changed' in states
        told = [f"{w}: {STATE[r[k]]}" for k, w in (('list', 'fee list'), ('papers', 'bulletins and explanations')) if r.get(k) in ('unread', 'held')]
        if not new and not told: out.append(f"**{r['name']}**: {STATE[r.get('list') or 'unchanged']}." + (f" In the app: {r['before']}." if r.get('before') else ''))
        else: out.append(f"**{r['name']}**: " + ('updated' + ('; ' if told else '.') if new else '') + '; '.join(told) + ('.' if told else ''))
        if r.get('coming'): l.insert(0, f"Published already, takes effect on {day(r['coming'])}: it goes into the app on that day.")
        out += ['- ' + x for x in l + r.get('why', []) + r.get('look', []) + r.get('notes', [])]
    return '\n'.join(out) + '\n'
