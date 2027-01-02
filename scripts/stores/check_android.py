#!/usr/bin/env python3
"""Looks into a finished Android bundle before it is signed and goes to Google Play: check_android.py FILE.aab VERSION

It must be the Fee Desk app in this version, made for Google Play (no owner or access codes: Medibrisa rule 5), with the company's ad account and without test
ads. The fee lists are compared by check_app_lists.py. Exit code 0: all is as it should be."""
import re, sys, zipfile
AD_APP, REFUSED_PUBLISHER, PAGES = b'ca-app-pub-4400728693104323~2778505210', b'7050571810032876', 'base/assets/public/'

def look(path, version):
    """[(what, is it right)] for a bundle."""
    with zipfile.ZipFile(path) as z: files = {n: z.read(n) for n in z.namelist()}
    manifest = files.get('base/manifest/AndroidManifest.xml', b''); web = {n[len(PAGES):]: d for n, d in files.items() if n.startswith(PAGES)}
    name = re.search(rb'versionName.{1,4}?(\d+\.\d+\.\d+)', manifest, re.S); number = re.search(rb'versionCode.{1,4}?(\d{7,9})', manifest, re.S)
    name, number = (m[1].decode() if m else 'none' for m in (name, number)); major, minor, patch = (version.split('.') + ['0', '0'])[:3]
    return [(f'version {name}', name == version),
            (f'number {number}', bool(re.fullmatch(rf'{int(major)}{int(minor):02}{int(patch):02}(?!00)\d\d', number))),
            ('the app is Fee Desk', b'ca.jfdelara.feedesk' in manifest and b'<title>' in web.get('index.html', b'')),
            ('ads of the company account', AD_APP in manifest),
            ('no test ads', not any(re.search(rb'(initializeForTesting|isTesting): *true|ca-app-pub-3940256099942544', d) for n, d in web.items() if n.endswith(('.js', '.html')))),
            ('no trace of the refused publisher', not any(REFUSED_PUBLISHER in d for d in files.values())),
            ('no owner or access codes', 'js/owner-access.js' not in web and not any('access-code' in n or 'owner' in n for n in web)),
            ('not a debug build', b'debuggable' not in manifest)]

if __name__ == '__main__':
    if len(sys.argv) != 3 or not re.fullmatch(r'\d+\.\d+\.\d+', sys.argv[2]): sys.exit(__doc__)
    found = look(*sys.argv[1:])
    for what, right in found: print(f'{"ok" if right else "FAIL":5}{what}')
    if not all(right for _, right in found): sys.exit('STOP: this file must not go to Google Play')
