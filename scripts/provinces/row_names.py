#!/usr/bin/env python3
"""The short name of a code in a list of results, where only the code, this name and its amount are shown (one or two lines on a phone).

It is cut from the code's own name where a phrase ends, never at a number of words, and codes never share one: where two would,
the words that tell them apart come first, then the heading they stand below. The full name stays on the code's page."""
import collections, re

FIT, MOST, ROOM = 52, 84, 116                                                       # characters: two lines on a phone; three; never more than four
TURN = re.compile(r'(?<!\d) (?=(?:with|without|including|includes|to include|for|by|when|due|using|in|under|who|as|at|after|before|from|to|on|during|per|if|through|via|where|which|that|not|e\.g\.|i\.e\.|requiring|performed|associated|involving|excluding|following)\b)')
CLAUSE = re.compile(r'[,;:](?= )|\. | – '); LIST = re.compile(r', [^,;:]{1,40}(, [^,;:]{1,40})*,? (or|and|and/or) ')                               # "Saturdays, Sundays or holidays" is one thing
LINK = r'(?:of|and|or|and/or|the|a|an|to|for|with|in|on|by|without|from|per|not|at|as|when|than|-|–|&|any|each|its)'
PLAIN = set('interpretation procedure technical professional component single multiple first second third each additional less more than over under with without and add per patient visit hour lesion lesions'.split())      # words that name no service
TELLS = re.compile(r'\b(open|closed|radical|local|general|unilateral|bilateral|multiple|single|additional|partial|total|subtotal|complete|initial|repeat|first|second|subsequent|with|without|interpretation|procedure|child|infant|adult|(?:fe)?male|only)\b', re.I)      # words that change what is billed: never left out
LEFT = re.compile(rf'(?:,? (?:{LINK}|when|if|where|must include|to include|includes|including|when rendered|when done|(?:when )?(?:done )?in (?:conjunction|association|addition)|(?:the )?use|suitable|already))+$', re.I)      # "Removal of the" -> "Removal"; "setup, includes" -> "setup"

PAIR = re.compile(r'\b(with|by|under|before|to) (and/or|and|or) (without|with|by|under|after|from)\b', re.I)                                       # "with or without", "before and after": one word for every cut
WHO = '(?:(?:fe)?male|adult|child|infant|newborn|unilateral|bilateral|open|closed|single|multiple)'
def bare(t):
    """without remarks in brackets, but "(male)" or "(child)" stays"""
    t = PAIR.sub('\\1\u00a0\\2\u00a0\\3', t)
    return re.sub(r'\s+', ' ', re.sub(rf' ?\((?!{WHO}\))[^()]*(\([^()]*\)[^()]*)*\)?', '', t)).strip(' ,;:-–') or t.strip('()')
def pieces(name):
    """'Femur - closed reduction (add)' -> (['Femur', 'closed reduction'], ' (add)')"""
    add = ' (add)' if name.endswith(' (add)') else ''; name = name[:len(name) - len(add)]; out, at, deep = [], 0, 0
    for m in re.finditer(r'[(“]|[)”]| - | – (?=[a-z(])|(?<=[a-z)…]): ', name):                                    # no cut inside brackets or quotation marks
        if m[0] in '(“': deep += 1
        elif m[0] in ')”': deep -= 1
        elif deep <= 0: out.append(name[at:m.start()]); at = m.end()
    return [p.strip() for p in out + [name[at:]] if p.strip()] or [name], add
def finer(ps):
    """The same words in smaller steps, remarks in brackets last, for codes whose names begin alike. A piece that goes on after a cut inside a phrase starts with a space."""
    out = []
    for p in ps:
        for q in re.split(r'(?<=[a-z)]), | – ', bare(p)):
            at = [0] + [m.start() for m in TURN.finditer(q)]
            out += [s for s in (q[a:b] for a, b in zip(at, at[1:] + [None])) if s.strip()]
        out += [m[1] for m in re.finditer(r'(?<= )\(([^()]{3,})\)', p) if m[1] != 'IOP' and bare(p) != m[1]]
    return out
def key(p): return p.strip().lower()
def telling(t): return bool(TELLS.search(re.sub(r"[\w/-]+[ \u00a0](?:or|and|and/or)[ \u00a0][\w/-]+", ' ', t)))                     # "single or multiple" says nothing, "multiple" does
def versions(p, chop=False):
    """The piece and its shorter forms, cut where a phrase ends -> [(words, cost)]; with chop also after any word but "or"."""
    out = {p: 0}; q = bare(p); out.setdefault(q, (len(p) - len(q)) * .4)
    def put(v, cost):
        v = LEFT.sub('', re.sub(r',? ?\b(e\.g|i\.e)\.?,?$', '', v)).rstrip(' ,;:')
        if len(v) > 2 and v.count('(') == v.count(')') and not re.fullmatch(LINK, v, re.I): out[v] = min(out.get(v, 1e9), cost + 25 * (' ' not in v) + 60 * telling(q[len(v):]))
    for m in CLAUSE.finditer(q):
        if not re.match(r'[,;:. –]+(?:or|and|and/or)\b', q[m.start():]) and not LIST.match(q[m.start():]): put(q[:m.start()], (len(p) - m.start()) * .8)
    for m in TURN.finditer(q): put(q[:m.start()], len(p) - m.start() + 4)
    w = q.split(' ')
    for k in range(2, len(w) if chop else 0):
        if not {w[k].lower(), w[k - 1].lower()} & {'or', 'and', 'and/or'}: put(' '.join(w[:k]), len(p) - len(' '.join(w[:k])) + 20)
    return sorted(out.items(), key=lambda v: v[1])
def short(ps, room, soft, need=None, chop=False):
    """The words of ps in at most room characters, or None if they don't fit: with the least lost, and not much longer than soft. The last piece counts most; or those in need do, and the others may go."""
    ps = [p for i, p in enumerate(ps) if key(p) not in [key(q) for q in ps[:i]] and not any(key(q).startswith(key(p)) for q in ps[i + 1:])]; best = [None]
    w = [.4 if key(p) not in need else 3 for p in ps] if need else [.8] * (len(ps) - 1) + [1]
    V = [versions(p.strip(), chop) + ([('', len(p) * .9 + 6 + 60 * telling(p))] if i and (w[i] < 1 if need else i < len(ps) - 1) else []) for i, p in enumerate(ps)]
    def go(i, txt, cost, whole):
        if len(txt) > room or best[0] and cost >= best[0][0]: return
        if i == len(ps):
            cost += max(0, len(txt) - soft) * .7 + max(0, len(txt) - soft - MOST + FIT)
            if not best[0] or cost < best[0][0]: best[0] = (cost, txt)
            return
        for v, c in V[i]: go(i + 1, txt + (' ' if whole and ps[i][0] == ' ' else ', ') + v if txt and v else txt or v, cost + (c if c >= 60 else c * w[i]), v == V[i][0][0])
    go(0, '', 0, False); return best[0] and best[0][1]
def heading(h, room=44):
    v = [q for q, c in versions(h) if len(q) <= room]
    return v[0] if v else bare(h)

def give(rows):
    """Set the short name 'n' of the row the app names a code after (the first with the name most of the code's rows have) -> the groups of codes that still share one.
    A row has its name 'd', or 'plain' for the name without headings, 'at' for its headings from general to special,
    'say' for the number of the heading that belongs to the short name in any case, and 'whole' when the name is short as it is."""
    X, by = [], {}
    for r in rows: by.setdefault(r['c'], []).append(r)
    for rs in by.values():
        n = collections.Counter(r['d'] for r in rs); top = max(n, key=lambda d: n[d]); r = next(r for r in rs if r['d'] == top); ps, add = pieces(r.get('plain') or r['d'])
        if r.get('whole'): ps = [(r['plain'][:1].upper() + r['plain'][1:]).removesuffix(' (add)').replace(' - ', ', ').replace(' – ', ', ')]
        X.append({'r': r, 'ps': ps, 'fine': ps if r.get('whole') else finer(ps), 'whole': r.get('whole'), 'add': add, 'at': [heading(h) for h in r.get('at', []) if h], 'with': [], 'say': None, 'need': set()})
        if r.get('say') is not None and X[-1]['at']: X[-1]['say'] = X[-1]['at'][r['say']]
    def full(x, n=None):
        n = re.sub(r'(?<=[a-z]{4})(?<!incl)\.$', '', n or x['n']); n = n[:-1] if n.endswith(')') and n.count(')') > n.count('(') else n                 # a full stop, a bracket the document never opened
        return n + x['add'] + (' · ' + ', '.join(x['with']) if x['with'] else '')
    def best(x):
        if x['whole']: return x['ps'][0]
        ps, more = x['fine'] if x['need'] else x['ps'], len(full(x, '-')) - 1
        return next(n for n in (short(ps, room - more, FIT - more, x['need'], chop) for room, chop in ((ROOM, False), (ROOM, True), (999, True))) if n)
    def place(x, hs): x['with'] = [h for h in x['at'] if (h in hs or h == x['say']) and h.lower() not in ' '.join(x['ps']).lower()]; x['n'] = best(x)
    for x in X: place(x, [])
    def groups():
        g = collections.defaultdict(list)
        for x in X: g[re.sub(r'[^a-z0-9<>½¼¾%+]+', ' ', full(x).lower()).strip()].append(x)                       # "up to 5 cm." and "up to 5 cm" look the same
        return [v for v in g.values() if len(v) > 1]
    def apart():
        """Codes that share a name: the words that not all of them have are needed from now on."""
        for _ in range(4):
            for v in groups():
                common = set.intersection(*(set(map(key, x['fine'])) for x in v))
                for x in v: x['need'] |= set(map(key, x['fine'])) - common; x['n'] = best(x)
    apart()
    for which in (slice(-1, None), slice(1), slice(None)):                                                    # the heading just above, or the first one ("Elbow and Forearm"), or all
        for v in groups():
            for x in v: place(x, x['at'][which])
        apart()
    for x in X:                                                                                                    # "Femoral (IOP)", "Home, technical component", "Less than 2 cm.": too little without a heading
        tell = [w for w in re.findall(r"[^\W\d_][\w’'-]{2,}", bare(x['n'])) if w.lower() not in PLAIN]
        for hs in (x['at'], x['at'][-1:], x['at'][:1]) if len(tell) < 3 else ():
            had, x['with'] = x['with'], [h for h in x['at'] if h in hs + x['with'] and h.lower() not in x['n'].lower()]
            if len(full(x)) <= FIT or not tell and hs == x['at'][-1:]: break
            x['with'] = had
    for x in X: x['r']['n'] = full(x)
    left = groups()
    for x in X: x['r']['n'] = x['r']['n'].replace('\u00a0', ' ')
    return [[x['r'] for x in v] for v in left]
