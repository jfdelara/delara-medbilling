#!/usr/bin/env python3
"""Alberta: what the anaesthetist is paid when a dentist, a podiatrist or a podiatric surgeon operates.

An edition of the Schedule of Medical Benefits holds more than the physicians' own services. Beside the medical lists Alberta Health publishes
three "Schedules of Anaesthetic Rates" (Part D), applicable to dentistry, to podiatry and to podiatric surgery (see also GR 12.4.7 and 12.5).
Each has a price list (RG121) and a procedure list (RG111), printed like the medical ones but with the anaesthetist's amount alone: the base
rate is 0.00 in the first and blank in the second. Until 25 Dec 2026 the app did not have their 430 codes.

update-data.py calls resources() when it looks for the newest edition and entries() when it builds codes.json. Each of these codes has a field
"list" (anaes_dental, anaes_podiatry, anaes_podiatric), by which the app and the second readings know it, and no "base". Its wording begins
with "Anaesthetic for dentistry: ", so that nobody takes the amount for the fee of the operation.

scripts/alberta_anaesthetic_look.py reads the same six files a second time, in another way, and compares."""
import re

LISTS = {'anaes_dental': 'dentistry', 'anaes_podiatry': 'podiatry', 'anaes_podiatric': 'podiatric surgery'}   # "... applicable to dentistry"
# "podiatric surgey - price list" is how one of them is published
NAME = re.compile(r'\s*Schedule of ana?esthetic rates applicable to (dent|podiatry|podiatric)\w*(?: surg\w*)?\s*-\s*(price|procedure) list', re.I)

def resources(published):
    """The files of these lists among all the files of an edition, in the form update-data.py keeps in raw/manifest.json."""
    out = []
    for r in published:
        m = NAME.match(r['name'])
        if m:
            which = 'anaes_dental' if m[1].lower() == 'dent' else 'anaes_' + m[1].lower()
            out.append({'key': f'{which}_{m[2].lower()}', 'name': r['name'], 'url': r['url'],
                        'lastModified': r.get('last_modified') or r.get('created'), 'file': r['url'].split('/')[-1]})
    return out

# ---------------------------------------------------------------- procedure list
FURNITURE = re.compile(r'^\s*1?RG111\b|^\s*Alberta Health Care Insurance Plan\b|^\s*Schedule Of Ana?esthetic Rates|^Generated 20|^\s*Classification: Public|^\s+BASE\s+ANE\s*$', re.I)
NUMBERED = re.compile(r'^ {0,12}(\d{2}(?:\.\d{1,2}(?: ?[A-Z]{1,3})?)?)\s+(\S.*)$')
SECTION = re.compile(r'^ {20,}([IVX]+)\.\s+([A-Z][A-Z ,&\'-]+)$')
TAIL = re.compile(r'(?:\s?\.){2,}\s*(By Assess|[\d,]+\.\d{2})?\s*$|\s{2,}(By Assess|[\d,]+\.\d{2})\s*$', re.I)   # dots, then the ANE column (it can be blank)
CONTD = re.compile(r"\s*\(cont'd\)\s*$")
LEVELS = ('section', 'chapter', 'sub', 'group', 'small')
MARGIN = 14   # a note, or the second line of a wording, starts to the right of this column; headings and codes start to its left

def lower_first(s): return s[:1].lower() + s[1:]

def parse_procedures(text, pages_of, known):
    """{code: {...}} in the order of the list. known: the codes of the price list, which tell the code 39.41 from the heading 39.52."""
    procs = {}; at = {}; last = cur = note = None; again = False   # again: what follows is printed a second time, at the top of a page
    def head(level, number, name):
        nonlocal last, cur, note, again
        for k in LEVELS[LEVELS.index(level):]: at.pop(k, None)
        at[level] = last = {'number': number, 'name': name, 'notes': []}; cur = note = None; again = False
    for phys, label, page in pages_of(text):
        if not label.isdigit(): continue   # the cover and the table of contents (i, ii, iii)
        for line in page.split('\n'):
            line = re.sub(r'(?<=\S)RG111$', '', line); s = line.strip()   # April 2026: the head of an empty page stood on the last line of the dental list, "By AssessRG111"
            if not s or FURNITURE.match(line): continue
            column = len(line) - len(line.lstrip()); more = CONTD.search(s); s = CONTD.sub('', s); line = CONTD.sub('', line)
            m = SECTION.match(line)
            if m:
                if not more: head('section', m[1], m[2].title())
                continue
            m = NUMBERED.match(line); number = m[1].replace(' ', '') if m else ''
            if m and (number in known or re.search('[A-Z]$', number)):   # one that the price list doesn't have is reported by entries()
                cur = procs[number] = {'code': number, 'display': m[1], 'text': m[2], 'fee': None, 'open': True, 'that': [], 'notes': [],
                                       'at': {k: at[k] for k in LEVELS if k in at}, 'page': phys, 'label': label}
                note = None; again = False
            elif m and column < MARGIN:
                level = 'chapter' if len(number) == 2 else 'sub' if len(number) == 4 else 'group'
                if level in at and at[level]['number'] == number: again = True
                else: head(level, number, m[2].title() if level == 'chapter' else m[2])
                continue
            elif cur and cur['open']: cur['text'] += ' ' + s
            elif s.startswith('NOTE'):
                note = [] if more else (cur or last)['notes']; note.append(re.sub(r'^NOTE:?\s*', '', s)); continue
            elif note is not None and column >= MARGIN - 1: note[-1] += ' ' + s; continue
            elif cur and column >= MARGIN: cur['notes' if 'refer to' in s else 'that'].append(s); continue   # "That where distal to ankle", under the code
            elif not cur and s.startswith('That '): last['name'] += f' ({lower_first(s)})'; continue   # the same, under a heading
            elif s[0].islower() and (again or not cur): last['name'] += '' if again else ' ' + s; continue   # a heading on two lines
            else: head('small', '', s.capitalize() if s.isupper() else s); continue
            if cur and cur['open']:
                t = TAIL.search(cur['text'])
                if t: cur.update(fee=t[1] or t[2] or '', open=False, text=re.sub(r'[\s.,]*$', '', cur['text'][:t.start()]))
    for p in procs.values():
        p['text'] = re.sub(r'\s{2,}', ' ', p['text']).strip()
        # one heading is misprinted ("93.03" over 98.03PA): a number that is not the code's own is not shown
        p['at'] = {k: h for k, h in p['at'].items() if not re.match(r'\d', h['number']) or p['code'].startswith(h['number'])}
    return procs

# ---------------------------------------------------------------- wording
EMPTY = {'other', 'others', 'with', 'without', 'unspecified', 'specified', 'unqualified', 'site', 'sites', 'operation', 'operations', 'that', 'from', 'including', 'procedure', 'procedures', 'surgical'}
EXTENT = {'single', 'double', 'triple', 'partial', 'complete', 'temporary'}
def stems(s): return {re.sub(r'(?:ies|es|s|d|y)$', '', w)[:8] for w in re.findall(r'[a-z]{4,}', s.lower()) if w not in EMPTY}

def wording(p, what):
    """'Anaesthetic for podiatry: Talus \u2014 Open reduction of fracture with internal fixation, tarsals and metatarsals'. The heading is added when the
    printed words say little without it, which is when not more than half of its own words are among them; but "Triple arthrodesis" says
    something else than "Single hindfoot joint fusion" below it, and then the wider heading is taken. Returns also whether the heading has no number."""
    said = p['text'] + ''.join(f' ({lower_first(t)})' for t in p['that'])
    place = p['at'].get('small')
    for h in [] if place else [p['at'][k] for k in ('group', 'sub') if k in p['at']]:
        if (EXTENT & set(re.findall('[a-z]+', h['name'].lower()))) - set(re.findall('[a-z]+', said.lower())): continue
        words = stems(h['name'])
        if words and 2 * len(words & stems(said)) <= len(words): place = h
        break
    return f'Anaesthetic for {what}: ' + said + (' \u2014 ' + place['name'] if place else ''), bool(place and not place['number'])

# A row in a list of results has room for a code, a short name and an amount. The name is the wording cut where a phrase ends, with the heading when
# the words before it don't name an operation and its place.
LOOSE = re.compile(r'[ ,;:\u2013-]+(?:of|and|or|and/or|the|a|an|to|up|for|with|in|on|by|without|from|per|when|than|that|excluding|including|includes|each|using|requiring|not|any|other|at|is|be|where|following|previous)$|[ ,;:\u2013-]+$', re.I)
PHRASE = (r'[;,:] | - |\. ', r' (?=(?:with|without|and|including|includes|for|by|when|using|utilizing|in|under|as|at|after|from|to|on|during|per|if|through|via|requiring|involving|excluding|not)\b)', ' ')
PLAIN = set('primary secondary minor major single multiple simple other others repeat initial first second each additional procedure procedures separate done when under with without that than more less including radical partial complete body'.split())
ACTION = re.compile(r'tomy|plasty|rrhaphy|scopy|desis|centesis|lysis|repair|remov|reduction|excision|incision|graft|reconstruct|release|biopsy|sutur|drain|debrid|amputat|fusion|applic|control|replace|harvest|lavage|aspirat|insertion|closure|transfer'
                    r'|manipul|resect|correction|lengthen|advancement|revision|dilat|explor|\bplicat|\borif\b|avulsion|inject|block|taking down|clipping|transpos|distraction|flap|wedging|contour|construct|procedures', re.I)

def cut(s, room):
    for sep in PHRASE if len(s) > room else ():
        at = [m.start() for m in re.finditer(sep, s) if 14 <= m.start() <= room]
        if at: s = s[:at[-1]]; break
    while LOOSE.search(s): s = LOOSE.sub('', s)
    return s

def short_name(desc, small, longer):
    """longer: 0, or 1 and 2 when another code has the same shorter name. small: the heading is one without a number, such as "Warts or keratoses"."""
    pre, rest = desc.split(': ', 1); own, _, place = (re.sub(r'\((closed)\)', r'\1', t, flags=re.I) for t in rest.partition(' \u2014 '))
    place = re.sub(r'^Other (?=\w+ion\b|\w+ing\b|repair|suture|transfer|change|arthro)', '', place)
    if longer == 0:
        bare = lambda t: re.sub(r'\s+', ' ', re.sub(r' ?\([^()]*\)', '', t)).strip(' ,;.')
        own, head = cut(bare(own), 60), bare(place).split(', ')[0]; telling = stems(own) - stems(' '.join(PLAIN))
        if own and head.lower().startswith(own.lower()): own, head = head, ''
        if not small and ACTION.search(own) and not re.match(r'(?:with|by|under)\b', own, re.I) and (len(telling) > 2 or len(telling) == 2 and telling & stems(head)): head = ''
        place = cut(head, 60)
    elif longer == 1:
        said = lambda t: re.sub(r' \((?:that )?([^()]*)\)', r', \1', t)
        own, place = cut(said(own), 84), cut(said(place).replace('other specified site, ', ''), 70)
    return pre + ': ' + own[:1].upper() + own[1:] + (', ' + lower_first(place) if place else '')

def short_names(wordings):
    """{code: (wording, small)} -> {code: short name}. Two codes share a name only where the official list prints the same words for both (88.29CA and 88.29DA)."""
    names = {c: short_name(*w, 0) for c, w in wordings.items()}
    for longer in (1, 2):
        said = [n.lower() for n in names.values()]
        names.update({c: short_name(*wordings[c], longer) for c, n in names.items() if sum(o.startswith(n.lower()) for o in said) > 1})   # the same, or the beginning of another
    return names

# ---------------------------------------------------------------- codes.json
def entries(texts, parse_price, pages_of, medical, before=()):
    """The codes of the three lists. texts: {'anaes_dental_price': text, ...}; medical: the codes of the medical lists; before: the codes.json of the
    last run. Returns (entries for codes.json, notes that stand under a heading, remarks for the notice)."""
    out, headings, remarks, wordings = [], {}, [], {}
    for which, what in LISTS.items():
        title = f'schedule of anaesthetic rates applicable to {what}'
        if not (texts.get(which + '_price') and texts.get(which + '_procedure')):
            kept = [dict(c) for c in before if c.get('list') == which]; out += kept
            remarks.append(f'the {title} is not in this edition: its {len(kept)} codes stay as they were'); continue
        price = parse_price(texts[which + '_price']); procs = parse_procedures(texts[which + '_procedure'], pages_of, price)
        for c in sorted(set(price) ^ set(procs)): remarks.append(f'{c} is in only one of the two files of the {title}')
        for c, p in price.items():
            pr = procs.get(c)
            if not pr: continue
            if c in medical: remarks.append(f'{c} is in the medical list and in the {title}: the medical one is shown'); continue
            ane = next((float(m['amount'].replace(',', '')) for m in p['mods'] if m['type'] == 'ROLE' and m['code'] == 'ANE'), None)
            if pr['fee'] is None: remarks.append(f'{c}: the end of its line in the procedure list could not be read ({title})'); pr['fee'] = ''
            printed = float(pr['fee'].replace(',', '')) if pr['fee'][:1].isdigit() else None
            if ane != printed: remarks.append(f'{c}: the price list says {ane}, the procedure list {printed} ({title})')
            hn = []
            for h in pr['at'].values():
                if h['notes']:
                    key = f"{which} {h['number'] or h['name']}"; hn.append(key)
                    headings[key] = [(h['number'] + ' ' + h['name']).strip(), ' '.join(h['notes'])]
            wordings[c] = wording(pr, what)
            name = lambda level, dot='': (lambda h: (h['number'] + dot + ' ' + h['name']).strip() if h else '')(pr['at'].get(level))
            out.append({'code': c, 'display': pr['display'], 'desc': wordings[c][0], 'base': None, 'ane': ane, 'visit': False, 'cat': p['cat'], 'list': which,
                        'section': name('section', '.'), 'chapter': name('chapter'), 'sub': name('sub'),
                        'group': ' \u203a '.join(x for x in (name('group'), name('small')) if x), 'notes': ' '.join(n if n[-1:] in '.;:' else n + '.' for n in pr['notes']), 'hn': hn, 'gr': [],
                        'skill': {}, 'mods': p['mods'], 'plPage': pr['page'], 'plLabel': pr['label'], 'byAssess': pr['fee'].lower() == 'by assess',
                        'pricePage': p['pricePage'], 'priceLabel': p['pricePageLabel']})
    short = short_names(wordings)
    for c in out: c['short'] = short.get(c['code']) or c.get('short')
    return out, headings, remarks
