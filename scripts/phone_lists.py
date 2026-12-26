#!/usr/bin/env python3
"""site/data/lists.json: name, fingerprint (SHA-256) and size of every list on the website, for the iPhone and Android apps.

    python3 scripts/phone_lists.py      # bring it up to date

The apps carry a copy of site/data. When they are online they read https://feedesk.medibrisa.com/web/data/lists.json and download the lists
that differ from their own (native/fresh-lists.js in the app project). So this address must stay, also if the web version ever moves.
The app project gets the whole folder, this file included. Never write it there: its date would be later than the website's, and phones would
keep their older lists.

Nobody has to remember this file: the check of the official sources writes it, .github/workflows/pages.yml puts it right on main after any
other change, and scripts/landing-bundle.py publishes no website without a fitting one. "made" is the date of the edition. It changes only
when a list has changed, and only forwards: a phone takes over an edition only if it is newer than the one it has.

FORMAT: released apps stay on phones for years. Raise it, here and in native/fresh-lists.js, when they can't work with the lists any more
(a list is gone, or its parts have other names or another meaning). New lists, new regions and additional parts are no reason. An app that
is too old keeps its last lists and asks for an update, so the new app versions must be in the stores first."""
import datetime, hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'site', 'data')
NAME = 'lists.json'
FORMAT = 1
STAMP = '%Y-%m-%dT%H:%M:%SZ'

def fingerprints(data=DATA):
    """{'prov/MB.json': [sha256, bytes], ...} of every list in the folder."""
    out = {}
    for d, _, names in os.walk(data):
        for n in names:
            p = os.path.join(d, n); rel = os.path.relpath(p, data).replace(os.sep, '/')
            if not n.endswith('.json') or rel == NAME: continue
            with open(p, 'rb') as f: b = f.read()
            out[rel] = [hashlib.sha256(b).hexdigest(), len(b)]
    return dict(sorted(out.items()))

def read(data=DATA):
    try:
        with open(os.path.join(data, NAME), encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return {}

def gone(data=DATA):
    """Lists that released apps ask for and that are no longer there."""
    old = read(data); return sorted(set(old.get('files', {})) - set(fingerprints(data))) if old.get('format') == FORMAT else []

def write(data=DATA, now=None):
    """Bring lists.json up to date. True when it had to be changed."""
    old, files = read(data), fingerprints(data)
    if (old.get('format'), old.get('files')) == (FORMAT, files): return False
    if gone(data): raise SystemExit(f"phone_lists: {', '.join(gone(data))} is gone, and the released apps need it. Put it back, or raise FORMAT (see the top of scripts/phone_lists.py).")
    made = (now or datetime.datetime.now(datetime.timezone.utc)).strftime(STAMP)
    if old.get('made', '') >= made: made = (datetime.datetime.strptime(old['made'], STAMP) + datetime.timedelta(seconds=1)).strftime(STAMP)
    with open(os.path.join(data, NAME), 'w', encoding='utf-8') as f: json.dump({'format': FORMAT, 'made': made, 'files': files}, f, indent=0); f.write('\n')
    return True

if __name__ == '__main__':
    if sys.argv[1:]: raise SystemExit('phone_lists: this is for site/data of the website only. The app project gets a copy of that whole folder, lists.json included.')
    print('lists.json brought up to date' if write() else 'lists.json fits the lists', f"({read()['made']})")
