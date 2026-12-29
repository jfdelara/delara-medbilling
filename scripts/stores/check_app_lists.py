#!/usr/bin/env python3
"""Does an app file hold the fee lists that are live on the website?

  python3 check_app_lists.py MedibrisaFeeDesk-1.3.6-android.aab
  python3 check_app_lists.py App.ipa            (or an .xcarchive, an .app, or the web/ folder of feedesk-ios)
  python3 check_app_lists.py App.aab site/data  (compares with this folder of the repository instead of the website)

It compares the 25 fee and rule lists (data/) inside the app with https://feedesk.medibrisa.com/web/data/, byte for byte, and changes nothing.
It also looks whether the app's program (js/app.js) can show the codes of these lists: Alberta's 430 anaesthetist codes need the program of
delara-medbilling PR 41 or newer; an older one would show them without their fee.
A list that differs only in links to official documents (headings of the billing rules, PR 42; which bulletins stand under a code, PR 44) is named, but does
not stop the file: its codes, names and fees are the same.
Exit code 0: all the same. Exit code 1: do not send this file to a store."""
import json, os, sys, urllib.request, zipfile
SITE = 'https://feedesk.medibrisa.com/web/data/'
LISTS = ['bulletins.json', 'changes.json', 'codes.json', 'explanatory.json', 'icd9.json', 'meta.json', 'modifier-search.json', 'modifiers.json', 'resources.json',
         'rules.json', 'top-sources.json', 'prov/index.json', 'prov/dx-icd9cm.json'] + \
        [f'{d}/{j}.json' for d, js in (('prov', 'MB NL NT SK YT'), ('bull', 'MB NL NT SK YT'), ('expl', 'MB SK')) for j in js.split()]

def name(path):
    """data/prov/MB.json -> prov/MB.json; js/app.js -> app.js; everything else -> None."""
    p = '/' + path.replace(os.sep, '/')
    return p.rsplit('/data/', 1)[1] if '/data/' in p and p.endswith('.json') else 'app.js' if p.endswith('/js/app.js') else None

def inside(path):
    """{name: contents} of an app file or folder."""
    if os.path.isdir(path):
        files = [os.path.join(d, f) for d, _, fs in os.walk(path) for f in fs]
        return {name(f): open(f, 'rb').read() for f in files if name(f)}
    with zipfile.ZipFile(path) as z: return {name(n): z.read(n) for n in z.namelist() if name(n)}

def cannot_show(app):
    """Codes that are in the lists of this app but that its program can't show rightly."""
    lists = {c['list'] for c in json.loads(app['codes.json']) if c.get('list')}
    return sorted(k for k in lists if k.encode() not in app.get('app.js', b''))

def without_links(name, data):
    """A list without what only leads to an official document: headings of the billing rules, and which bulletins stand under a code."""
    d = json.loads(data); drop = lambda x, *keys: {k: v for k, v in x.items() if k not in keys}
    if name == 'codes.json': return [drop(c, 'bulletins') for c in d]
    if name == 'bulletins.json': return [drop(b, 'codes') for b in d]
    if name == 'meta.json': return {**drop(d, 'builtAt'), 'counts': drop(d['counts'], 'codesFlaggedByBulletin')}
    if name.startswith('bull/'): return {**d, 'meta': drop(d['meta'], 'checked'), 'items': [drop(i, 'c', 't') for i in d['items']]}
    if name.startswith('prov/') and 'rows' in d: return drop(d, 'rules')
    return d

def only_links(name, app, web):
    """True when two versions hold the same codes, names and fees and differ only in links to official documents."""
    return bool(app) and without_links(name, app) == without_links(name, web)

def live(name, folder=None):
    if folder: return open(os.path.join(folder, *name.split('/')), 'rb').read()
    with urllib.request.urlopen(urllib.request.Request(SITE + name, headers={'User-Agent': 'fee-list-check', 'Cache-Control': 'no-cache'}), timeout=60) as r: return r.read()

if __name__ == '__main__':
    if len(sys.argv) not in (2, 3): sys.exit(__doc__)
    app = inside(sys.argv[1]); web = {n: live(n, *sys.argv[2:]) for n in LISTS}; bad = [n for n in LISTS if app.get(n) != web[n]]; links = [n for n in bad if only_links(n, app.get(n), web[n])]; bad = [n for n in bad if n not in links]
    if links: print('Codes, names and fees are the same, only links to the official documents differ: ' + ', '.join(links))
    print(f'{len(LISTS) - len(bad)} of {len(LISTS)} fee lists in {os.path.basename(sys.argv[1].rstrip("/"))} are the ones on the website.')
    if bad: print('Do not send this file to a store. Old or missing: ' + ', '.join(bad)); sys.exit(1)
    old = cannot_show(app)
    if old: print('Do not send this file to a store. Its js/app.js is too old for these lists of Alberta: ' + ', '.join(old)); sys.exit(1)
    print('This file may go to the store as far as the fee lists are concerned.')
