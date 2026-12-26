#!/usr/bin/env python3
"""What one official edition of a fee schedule changed against the edition before it: codes added, codes removed and how many amounts
changed. scripts/data-pipeline.py calls add() when a region's schedule gets a new edition; the result is site/data/changes.json, which the
app shows at the top of the Bulletins tab and when somebody searches for a code that is gone.

Only official editions belong here. A correction of our own list (a code our reader had missed) is not a change by the health authority and
is never written to this file: it goes in the pull request and the notice."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site', 'data', 'changes.json')
NOTE = ('What each official edition changed against the edition before it, newest first. Worked out from both official documents '
        'by scripts/edition_changes.py; corrections of our own list are not listed here.')
MONEY = ('f', 'fp', 'sp', 'gp', 'ref', 'nr', 'tec', 'pro', 'int', 'tot', 'as')   # the amounts in a region's row (not units, classes or marks)
KEEP = 6                                                                          # editions kept per region

def alberta(codes):
    """{code: (description, amounts)} from codes.json. Amounts: base rate, by-assessment flag and every specialty rate. A code without a base rate
    that isn't paid by assessment is billed by the anaesthetist only: there, that amount counts."""
    rows = codes if isinstance(codes, list) else codes['codes']; fee = lambda c: c.get('base') if c.get('base') is not None or c.get('byAssess') else c.get('ane')
    return {c['code']: (c.get('desc', ''), json.dumps([fee(c), bool(c.get('byAssess')), c.get('skill') or {}], sort_keys=True)) for c in rows}

def region(prov):
    """The same for a prov/<ID>.json file. A code listed several times (once per specialty) counts once."""
    out = {}; subs = prov.get('subs') or []
    for r in prov['rows']:
        h = r.get('h', ''); h = subs[h] if isinstance(h, int) and h < len(subs) else h if isinstance(h, str) else ''
        # "First Physician" says nothing without the heading it stands under
        d, a = out.setdefault(r['c'], (f"{h}: {r['d']}" if h and len(r['d']) < 30 and h.lower() not in r['d'].lower() else r['d'], set()))
        a.add(json.dumps({k: r[k] for k in MONEY if k in r}))
    return {c: (d, json.dumps(sorted(a))) for c, (d, a) in out.items()}

def diff(old, new):
    """{'added': [[code, description]], 'removed': [...], 'changed': [codes in both whose amounts differ]}"""
    return {'added': [[c, new[c][0]] for c in sorted(set(new) - set(old))], 'removed': [[c, old[c][0]] for c in sorted(set(old) - set(new))],
            'changed': sorted(c for c in set(old) & set(new) if old[c][1] != new[c][1])}

def expand(printed):
    """The codes in a printed cell: "85A-90A" is six codes, "144P, 145P" two. A list is returned as it is."""
    if isinstance(printed, list): return printed
    out = []
    for a, x, b, y in re.findall(r'(\d{1,6})([A-Z]?)(?:\s*[-–]\s*(\d{1,6})([A-Z]?))?', printed or ''):
        out += [f'{n:0{len(a)}d}{x}' for n in range(int(a), int(b) + 1)] if b and x == y and 0 < int(b) - int(a) < 200 else [a + x] + ([b + y] if b else [])
    return out

def words(bull, frm, to):
    """{(code, 'new'|'removed'): the health authority's own short words} from the bulletins issued with an edition (data/bull/<ID>.json)."""
    out = {}
    for i in (bull or {}).get('items', []):
        if not i.get('d') or not frm < i['d'] <= to: continue
        for c in i.get('ch', []):
            if c['t'] in ('new', 'removed') and c.get('g') != 'Explanatory codes':
                for code in expand(c.get('c')): out.setdefault((code, c['t']), c['x'])
    return out

def add(jid, frm, to, title, url, name, delta, path=OUT, words=None):
    """Put one edition change in the file (replacing an entry for the same edition) and return the entry. The app gets the number of changed
    amounts, not the list: the amounts themselves are on each code. Where the bulletin says what a code is in a few words, those are used."""
    w = words or {}; delta = {**delta, 'added': [[c, w.get((c, 'new'), d)] for c, d in delta['added']], 'removed': [[c, w.get((c, 'removed'), d)] for c, d in delta['removed']]}
    j = {'note': NOTE}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f: j = json.load(f)
    e = {'from': frm, 'to': to, 'title': title, 'n': name, 'u': url, 'added': delta['added'], 'removed': delta['removed'], 'amounts': len(delta['changed'])}
    j[jid] = sorted([e] + [x for x in j.get(jid, []) if x['to'] != to], key=lambda x: x['to'], reverse=True)[:KEEP]
    j = {'note': NOTE, **{k: j[k] for k in sorted(j) if k != 'note'}}
    with open(path, 'w', encoding='utf-8') as f: json.dump(j, f, ensure_ascii=False, separators=(',', ':'))
    return e
