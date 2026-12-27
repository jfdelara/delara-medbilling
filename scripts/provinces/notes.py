#!/usr/bin/env python3
"""A second look at the notes of Manitoba's tariffs, read by another program (pdftotext): is every note of the list printed like that, and is every "Note" of the manual in
the list? Prints what to look up on the pages and then ends with exit code 1. No amount depends on it.

python3 scripts/provinces/notes.py        (after the new list was built)"""
import json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OURS = re.compile(r'^(?:On page [\w-]+(?:, |: ))?(?:(?:below tariffs? [\d, and]+|under “.*?”): )?', re.I)          # what the list says of a note that is printed elsewhere
CUT = re.compile(r' … |\[\d+ tariffs, this one among them\]')                                                       # where it shortens one
FURNITURE = re.compile(r'^\s*(?:\w+ \d{1,2}, \d{4} \S+|\S+ \w+ \d{1,2}, \d{4})\s*$|^These benefits cannot be correctly|^Application\.?$|^(?:UNIT|VALUE|UNIT VALUE|PROCEDURE|TARIFF PROCEDURE UNITS|COLUMN.*)$')
NOTE = re.compile(r'\s*(?:Notes?|NOTES?|Rules)\s*:\s*(.*)')
FIRST = re.compile(r'^\s*(?:\d+\.?\)|a\)|•)\s*')
# read on the pages of April 1, 2026: they belong to an example, to the rules of all surgery, to a mark that has its own explanation in the app, or only point to another page
LEFT_OUT = ('If any of these days falls on', 'There is no charge for the cardiopulmonary', 'All services were provided', 'Tariffs 8515, 2616, 2301 and the first two', 'When a surgical procedure is indicated by an asterisk',
            'Those benefits denoted by +', 'Nuclear medicine—in Vitro—See')


def letters(text): return re.sub(r'[^a-z0-9%$]', '', text.lower())


def read(pages):
    """The lines of every page, without its title, its date and number, and the heads of its columns."""
    titles = {p[0].strip() for p in pages if p}
    return [[l for l in p if l.strip() not in titles and not FURNITURE.match(l)] for p in pages]


def pieces(words, body):
    """The pieces in which the letters of a note are found, one after the other: pdftotext can put a footnote or a column between two parts of it."""
    words, out = letters(words), []
    while words:
        a, b = 0, len(words)
        while a < b:
            m = (a + b + 1) // 2
            if words[:m] in body: a = m
            else: b = m - 1
        out.append(words[:max(a, 1)]); words = words[max(a, 1):]
    return out


def look(notes, pages):
    """What to look up: the notes that are not printed like that, and the printed ones that the list does not have. pages: the text of each page as its lines."""
    pages, said, out = read(pages), list(dict.fromkeys(OURS.sub('', n) for n in notes)), []
    body, have = letters(' '.join(l for p in pages for l in p)), letters(' '.join(said))
    for n in said:
        for part in CUT.split(n):
            found = pieces(part, body)
            if len(found) > 3 or any(len(x) < 12 for x in found[1:] or found if len(letters(part)) > 12): out.append(f'not printed like this, from "{found[0][-30:]}" on: "{n[:90]}"')
    for n, p in enumerate(pages):
        for i, l in enumerate(p):
            m = NOTE.match(l)
            if not m: continue
            words = FIRST.sub('', m[1] if len(m[1]) > 30 or m[1].rstrip().endswith('.') or i + 1 == len(p) else (m[1] + ' ' + p[i + 1]).strip())          # "Note:", then the words
            if not words.startswith(LEFT_OUT) and letters(words)[:45] not in have: out.append((n, l.strip()[:90]))
    return out


if __name__ == '__main__':
    with open(os.path.join(ROOT, 'site', 'data', 'prov', 'MB.json'), encoding='utf-8') as f: listed = json.load(f)
    text = subprocess.run(['pdftotext', '-raw', os.path.join(ROOT, 'raw', 'provinces', 'mb_physmanual.pdf'), '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace').split('\f')
    first, last = min(r['p'] for r in listed['rows']), max(r['p'] for r in listed['rows'])
    found = [f'MB: page {first + x[0]} of the PDF: not in the list: "{x[1]}"' if isinstance(x, tuple) else 'MB: ' + x for x in look(listed['meta']['notes'], [p.split('\n') for p in text[first - 1:last]])]
    print('\n'.join(found) or f'MB: {len(listed["meta"]["notes"])} notes: all of them are printed in the manual, and every "Note" of the manual is among them.')
    sys.exit(bool(found))
