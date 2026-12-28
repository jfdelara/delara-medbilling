#!/usr/bin/env python3
"""The headings that are new or gone since the committed list of a region: what to look up on the pages of a new edition. No amount depends on them.

python3 scripts/provinces/heads.py MB SK        (after the new lists were built, before they are committed)"""
import json, os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))


def news(old, new):
    """The headings that only one of two lists has, each with its page and its codes."""
    out = []
    for word, a, b in (('new', new, old), ('gone', old, new)):
        for h in a['subs']:
            if h in b['subs']: continue
            rows = [r for r in a['rows'] if a['subs'][r['h']] == h]; codes = [r['c'] for r in rows]
            out.append(f'{word}, page {rows[0]["p"]}: {h or "(no heading)"}: ' + (', '.join(codes) if len(codes) < 9 else f'{codes[0]} to {codes[-1]} ({len(codes)} codes)'))
    return out


if __name__ == '__main__':
    for region in sys.argv[1:] or ['MB', 'SK']:
        path = f'site/data/prov/{region}.json'
        committed = subprocess.run(['git', '-C', ROOT, 'show', 'HEAD:' + path], capture_output=True, text=True, check=True).stdout
        with open(os.path.join(ROOT, path), encoding='utf-8') as f: print('\n'.join([region + ':'] + (news(json.loads(committed), json.load(f)) or ['The same headings.'])))
