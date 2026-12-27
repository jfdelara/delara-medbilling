#!/usr/bin/env python3
"""A second look at the notes of Manitoba's tariffs and at the rules of Saskatchewan's codes, read by another program (pdftotext): is every text of the list printed like that, and
is everything that is printed in the list? Of Manitoba's manual it asks for every "Note", of Saskatchewan's schedule for every line: what the list leaves out on purpose (references
to other sections, titles, the general rules on premiums) stands in sk_left_out.txt. Prints what to look up on the pages and then ends with exit code 1. No amount depends on it.

python3 scripts/provinces/notes.py MB SK        (after the new lists were built)
python3 scripts/provinces/notes.py --keep       (when every line that it printed for Saskatchewan was read on its page and is left out on purpose: writes sk_left_out.txt again)"""
import collections, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OURS = re.compile(r'^(?:On page [\w-]+(?:, |: ))?(?:(?:below (?:tariffs? [\d, and]+|\d+[A-Z])|(?:under )?“.*?”): )?', re.I)          # what the list says of a text that is printed elsewhere
CUT = re.compile(r' … |\[\d+ (?:tariffs|codes), this one among them\]|(?:,? \d+[A-Z](?: to \d+[A-Z])?){9,}\.$')                       # where it shortens one, or adds the codes of a table
FURNITURE = {'MB': re.compile(r'^\s*(?:\w+ \d{1,2}, \d{4} \S+|\S+ \w+ \d{1,2}, \d{4})\s*$|^These benefits cannot be correctly|^Application\.?$|^(?:UNIT|VALUE|UNIT VALUE|PROCEDURE|TARIFF PROCEDURE UNITS|COLUMN.*)$'),
             'SK': re.compile(r'^\s*(?:\w+ \d{1,2}, \d{4} Page \d+|S E C T I O N [A-Z] ?[–-].*|(?:Specialist|General|Practitioner|Class|Anes|Referred|Unreferred/|Not [Rr]eferred|By [Ee]ntitlement|\s)+)\s*$')}
NOTE = re.compile(r'\s*(?:Notes?|NOTES?|Rules)\s*:\s*(.*)')
FIRST = re.compile(r'^\s*(?:\d+\.?\)|a\)|•)\s*')
ROW = re.compile(r'^\s*\d{1,3}[A-Z]\s|(?:\s*(?:\$?[\d,]+\.\d\d|by report|\b(?:D|0|10|42|L|M|H|LB|X)\b)[*#@^†]*)+\s*$', re.I)          # a code in front of a line of Saskatchewan's, and the amounts behind it
# read on the pages of Manitoba's manual of April 1, 2026: they belong to an example, to the rules of all surgery, to a mark that has its own explanation in the app, or only point to another page
LEFT_OUT = ('If any of these days falls on', 'There is no charge for the cardiopulmonary', 'All services were provided', 'Tariffs 8515, 2616, 2301 and the first two', 'When a surgical procedure is indicated by an asterisk',
            'Those benefits denoted by +', 'Nuclear medicine—in Vitro—See')
SK_LEFT_OUT = os.path.join(HERE, 'sk_left_out.txt')
REWORDED = ('“BY REPORT” is printed below the amount.', 'Classification of Bones for Payment Purposes: Long: ')          # sk.py says these in its own order: a second amount, a table with crosses


def letters(text): return re.sub(r'[^a-z0-9%$]', '', text.lower())


def read(pages, region='MB'):
    """The lines of every page, without its title, its date and number, and the heads of its columns."""
    titles = {p[0].strip() for p in pages if p}
    return [[l for l in p if l.strip() not in titles and not FURNITURE[region].match(l)] for p in pages]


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


def misread(notes, pages):
    """The texts of the list that are not printed like that. pages: as read() gives them."""
    body, out = letters(' '.join(l for p in pages for l in p)), []
    for n in dict.fromkeys(OURS.sub('', n) for n in notes):
        for part in [] if n.startswith(REWORDED) else CUT.split(n):
            found = pieces(part, body)
            if len(found) > 3 or any(len(x) < 12 for x in found[1:] or found if len(letters(part)) > 12): out.append(f'not printed like this, from "{found[0][-30:]}" on: "{n[:90]}"')
    return out


def look(notes, pages):
    """Manitoba, what to look up: the notes that are not printed like that, and the printed ones that the list does not have. pages: the text of each page as its lines."""
    pages = read(pages); out, have = misread(notes, pages), letters(' '.join(OURS.sub('', n) for n in notes))
    for n, p in enumerate(pages):
        for i, l in enumerate(p):
            m = NOTE.match(l)
            if not m: continue
            words = FIRST.sub('', m[1] if len(m[1]) > 30 or m[1].rstrip().endswith('.') or i + 1 == len(p) else (m[1] + ' ' + p[i + 1]).strip())          # "Note:", then the words
            if not words.startswith(LEFT_OUT) and letters(words)[:45] not in have: out.append((n, l.strip()[:90]))
    return out


def unsaid(listed, pages, first, left_out):
    """Saskatchewan: the printed lines that are neither in the list nor in left_out, each with its page. pages: as read() gives them, the first one is page number first.
    A name and a heading have to stand at a code of that page or of the page beside it (a name can begin on one page and end on the next), a remark or a rule anywhere."""
    rules, left, names, out = letters(' '.join(listed['meta']['notes'])), letters(left_out), collections.defaultdict(str), []
    for r in listed['rows']:
        for n in (r['p'] - 1, r['p'], r['p'] + 1): names[n] += letters(' '.join([r['c'], r['d'], r.get('o', ''), r.get('u', ''), listed['subs'][r['h']]])) + ' '
    for n, p in enumerate(pages, first):
        for l in p:
            words = letters(ROW.sub('', ROW.sub('', l)))
            if len(words) > 3 and words not in names[n] and words not in rules and words not in left: out.append((n, l.strip()))
    return out


if __name__ == '__main__':
    keep, found = '--keep' in sys.argv, []
    with open(os.path.join(HERE, 'editions.json'), encoding='utf-8') as f: editions = json.load(f)
    for region in ['SK'] if keep else sys.argv[1:] or ['MB', 'SK']:
        with open(os.path.join(ROOT, 'site', 'data', 'prov', region + '.json'), encoding='utf-8') as f: listed = json.load(f)
        text = subprocess.run(['pdftotext', '-raw', os.path.join(ROOT, 'raw', 'provinces', editions[region]['file']), '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace').split('\f')
        first, last = min(r['p'] for r in listed['rows']), max(r['p'] for r in listed['rows']); pages, notes = [p.split('\n') for p in text[first - 1:last]], listed['meta']['notes']
        if region == 'MB': news = [f'page {first + x[0]} of the PDF: not in the list: "{x[1]}"' if isinstance(x, tuple) else x for x in look(notes, pages)]
        else:
            pages = read(pages, region)
            if keep:
                lines = dict.fromkeys(l for _, l in unsaid(listed, pages, first, ''))
                with open(SK_LEFT_OUT, 'w', encoding='utf-8') as f: f.write('\n'.join(lines) + '\n')
            with open(SK_LEFT_OUT, encoding='utf-8') as f: left_out = f.read()
            news = misread(notes, pages) + [f'page {n} of the PDF: not in the list: "{l}"' for n, l in unsaid(listed, pages, first, left_out)]
        found += news; print('\n'.join(f'{region}: {x}' for x in news) or f'{region}: {len(notes)} notes: all of them are printed in the document, and every {"“Note”" if region == "MB" else "line"} of it is ' + ('among them.' if region == 'MB' else 'in the list or in sk_left_out.txt.'))
    sys.exit(bool(found))
