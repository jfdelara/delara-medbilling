#!/usr/bin/env python3
"""Is a check of the official sources due, and was the last one complete?

    python3 scripts/check_log.py due --log log.json                  # prints run=true or run=false, and why
    python3 scripts/check_log.py record result.json --log log.json   # after scripts/data-pipeline.py: writes down what was read
    python3 scripts/check_log.py failed --log log.json               # the check itself stopped: counts as a try

A check is due every Friday, on the 15th of every month, and on the day a new edition takes effect that was published early. GitHub starts
scheduled work hours late or not at all, so the workflow asks twice a day and nothing depends on the hour: a check that is due runs at the
next chance, and one that could not read every source is repeated, TRIES times at most, before it is reported as failed.

The log is one small file on the branch check-log of this repository, so that main carries no commits that say "nothing new"."""
import argparse, datetime, json, os, sys

TRIES = 6                      # with two chances a day: three days
KEEP = 60                      # runs kept in the log
NOTE = 'Written by scripts/check_log.py: when the official sources were last read in full, and what each run found.'
day = datetime.date.fromisoformat

def last_due(today, coming=()):
    """The latest day on or before today on which a check was due."""
    t = day(today); friday = t - datetime.timedelta((t.weekday() - 4) % 7); fifteenth = t.replace(day=15) if t.day >= 15 else (t.replace(day=1) - datetime.timedelta(1)).replace(day=15)
    return max([friday.isoformat(), fifteenth.isoformat()] + [c for c in coming if c <= today])

def due(log, today):
    """(run it?, the day it was due, a sentence)"""
    d = last_due(today, log.get('coming', [])); done, tries = log.get('read', ''), log.get('tries', {}).get(d, 0)
    if done >= d: return False, d, f'The check that was due on {d} is done: every source was read on {done}.'
    if tries >= TRIES: return False, d, f'The check that was due on {d} was tried {tries} times without reading every source. It has been reported; the next one is due as usual.'
    return True, d, f'A check has been due since {d}' + (f' (tried {tries} times, not every source could be read)' if tries else '') + '.'

def record(log, result, by=''):
    """(the new log, whether this was the last try and sources are still missing)"""
    d = last_due(result['day'], log.get('coming', [])); tries = log.get('tries', {}).get(d, 0) + 1
    unread = [r['name'] for r in result['regions'] if 'unread' in (r.get('list'), r.get('papers')) or r.get('unopened')]
    new = {'note': NOTE, 'read': result['day'] if result['read'] else log.get('read', ''), 'coming': sorted({c for c in [*log.get('coming', []), *result.get('coming', [])] if c > result['day'] or not result['read']}),
           'tries': {} if result['read'] else {d: tries}, 'runs': ([{'day': result['day'], 'due': d, 'by': by, 'status': result['status'], 'unread': unread, 'attention': len(result.get('attention', []))}] + log.get('runs', []))[:KEEP]}
    return new, not result['read'] and tries >= TRIES

def load(path):
    if not path or not os.path.exists(path) or not os.path.getsize(path): return {}
    with open(path, encoding='utf-8') as f: return json.load(f)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('due'); a.add_argument('--log', required=True); a.add_argument('--today', default=datetime.date.today().isoformat())
    b = sp.add_parser('record'); b.add_argument('result'); b.add_argument('--log', required=True); b.add_argument('--by', default='')
    c = sp.add_parser('failed'); c.add_argument('--log', required=True); c.add_argument('--by', default=''); c.add_argument('--today', default=datetime.date.today().isoformat())
    a = ap.parse_args(argv); log = load(a.log)
    if a.cmd == 'due':
        run, _, why = due(log, a.today); out = f'run={str(run).lower()}\n'; print(why, file=sys.stderr)
    else:
        new, gave_up = record(log, load(a.result) if a.cmd == 'record' else {'day': a.today, 'status': 'stopped', 'read': False, 'regions': []}, a.by); out = f'gave_up={str(gave_up).lower()}\n'
        with open(a.log, 'w', encoding='utf-8') as f: json.dump(new, f, indent=1, ensure_ascii=False); f.write('\n')
    print(out, end='')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f: f.write(out)

if __name__ == '__main__': main()
