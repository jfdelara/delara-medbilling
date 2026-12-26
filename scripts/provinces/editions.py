#!/usr/bin/env python3
"""Which edition of each region's fee schedule the app holds (editions.json), and which one its official page offers today.

    python3 scripts/provinces/editions.py        # compare the two for every region; changes nothing

editions.json is the only place where an edition is written down: update_provinces.py downloads the file it names and build_prov.py prints
its date in the app. scripts/data-pipeline.py asks newest(), and when the official page offers another edition it completes the facts from
the document itself (complete()), builds the region, checks it, and only then keeps the new facts here. An edition is often published weeks
before it takes effect: until that day the app keeps the one in force.

Alberta's edition comes with its list of documents (update-data.py). Yukon's website refuses automatic checks: its page is read once a month
by hand or by Claude (docs/monthly-check.md), and pageUpdated is the date that page showed when the app's Yukon list was made."""
import collections, datetime, html, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, 'editions.json')
MONTHS = 'January February March April May June July August September October November December'.split()
DATE = r'((?:' + '|'.join(MONTHS) + r')\s+\d{1,2},?\s+\d{4})'
PAGES = {'MB': 'https://www.manitoba.ca/health/manual/index.html', 'SK': 'https://publications.saskatchewan.ca/api/v1/products/129078',
         'NL': 'https://www.gov.nl.ca/hcs/mcp/providers/', 'NT': 'https://gnwt.ca/resources/insured-services-tariff'}

def load(path=FILE):
    with open(path, encoding='utf-8') as f: return json.load(f)

def save(facts, path=FILE):
    with open(path, 'w', encoding='utf-8') as f: json.dump(facts, f, indent=1, ensure_ascii=False); f.write('\n')

def iso(text):
    """'October 1, 2026' -> '2026-10-01', '' when there is no date in text."""
    m = re.search(DATE, re.sub(r'\s+', ' ', text or ''))
    if not m: return ''
    mon, day, year = re.match(r'(\w+)\s+(\d+),?\s+(\d+)', m.group(1)).groups()
    return f'{year}-{MONTHS.index(mon) + 1:02d}-{int(day):02d}'
def long(d): y, m, day = d.split('-'); return f'{int(day)} {MONTHS[int(m) - 1]} {y}'
def spoken(d): y, m, day = d.split('-'); return f'{MONTHS[int(m) - 1]} {int(day)}, {y}'

# ------------------------------------------------------------------ what the official page offers: every edition it names, as facts
def _mb(text):
    m = re.search(r"href=\"([^\"]*physmanual\.pdf)\"[^>]*>(?:\s|<[^>]+>)*[^<]*Physician(?:'|’|&rsquo;|&#8217;)s Manual updated " + DATE, text)
    if not m: raise LookupError("the page does not say when the Physician's Manual was updated")
    d = iso(m.group(2)); return [{'file': 'mb_physmanual.pdf', 'url': 'https://www.manitoba.ca/health/documents/physmanual.pdf', 'effective': d, 'effectiveLabel': 'Updated ' + long(d)}]

def _sk(text):
    out = []
    for f in json.loads(text).get('productFormats') or []:
        if f.get('inactiveTimestamp') or (f.get('language') or 'English') != 'English': continue
        d = f.get('formatPublicationDate') or iso(f.get('description'))
        if not d: raise LookupError(f"no date for {f.get('description')!r} in the list of Payment Schedules")    # never pass over one in silence
        out.append({'file': f'sk_payment_schedule_{d}.pdf', 'url': f'{PAGES["SK"]}/formats/{f["productFormatId"]}/download', 'effective': d, 'effectiveLabel': 'Effective ' + long(d), 'edition': f'{spoken(d)} edition'})
    if not out: raise LookupError('the list of Payment Schedules is empty')
    return out

def _nl(text):
    out = [(iso(html.unescape(t)), u) for u, t in re.findall(r'href="([^"]+\.pdf)"[^>]*>([^<]*Medical Payment Schedule[^<]*)<', text)]
    out = [{'file': f'nl_mcp_payment_schedule_{d}.pdf', 'url': u, 'effective': d, 'effectiveLabel': 'Effective ' + long(d), 'edition': f'Combined Medical Payment Schedule, {spoken(d)}'} for d, u in out if d]
    if not out: raise LookupError('the page names no Medical Payment Schedule with a date')
    return out

def _nt(text):
    # the page gives the day of issue; the day it takes effect is printed on the tariff itself, see complete()
    m = re.search(r'href="([^"]+\.pdf)"[^>]*>\s*<span class="text">\s*Insured Services Tariff\s*</span>.*?Issued ' + DATE, text, re.S)
    if not m: raise LookupError('the page names no Insured Services Tariff with a day of issue')
    return [{'file': 'nt_insured_services_tariff.pdf', 'url': m.group(1), 'issued': iso(m.group(2))}]

READ = {'MB': _mb, 'SK': _sk, 'NL': _nl, 'NT': _nt}

def newest(jid, get, today=None):
    """(the newest edition in force today, the next one that is already published but takes effect later), in the form of editions.json, or
    None where there is none; edition and, for the NWT, effective come from complete(). get(url) -> (HTTP status, body).
    Raises LookupError when the page cannot be read or does not name an edition."""
    today = today or datetime.date.today().isoformat()
    status, body = get(PAGES[jid])
    if status != '200': raise LookupError(f'{PAGES[jid]} answered {status}')
    day = lambda f: f.get('effective') or f['issued']
    found = sorted(READ[jid](body.decode('utf-8', 'replace') if isinstance(body, bytes) else body), key=day)
    return next((f for f in reversed(found) if day(f) <= today), None), next((f for f in found if day(f) > today), None)

# ------------------------------------------------------------------ what the document itself says
def printed_dates(pdf):
    """(dates on the first page, every date in the document with how often it is printed)"""
    t = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    return [iso(d) for d in re.findall(DATE, t.split('\f')[0])], collections.Counter(iso(d) for d in re.findall(DATE, t))

def complete(jid, facts, pdf):
    """The facts with everything that only the document says. Raises LookupError when the document does not carry the edition that the page
    announced, so that an old file under a new link is never published as the new edition."""
    first, every = printed_dates(pdf); f = dict(facts); common = every.most_common(1)[0][0] if every else ''
    if jid == 'NT':
        if not first: raise LookupError('the tariff does not print the day it takes effect on its first page')
        f.update(effective=first[0], effectiveLabel='Effective ' + long(first[0]), edition=f'Effective {spoken(first[0])}'); f.pop('issued', None); return f
    if jid == 'MB':
        if not common: raise LookupError('the manual prints no page dates')
        f['edition'] = f"Physician's Manual updated {long(f['effective'])}" + (f' (tariff pages dated {long(common)} unless amended)' if common != f['effective'] else ''); return f
    if f['effective'] not in first and common != f['effective']: raise LookupError(f"the document is dated {long(common) if common else 'nowhere'}, the page says {long(f['effective'])}")
    return f

def same(a, b): return a.get('effective') == b.get('effective') and a.get('url') == b.get('url')

if __name__ == '__main__':
    sys.path.insert(0, HERE); from bulletins import curl
    have = load(); day = lambda f: f.get('effective') or 'issued ' + f['issued']
    for jid in READ:
        try: now, later = newest(jid, curl); print(jid, 'in the app:', have[jid]['effective'], '| official page:', day(now) if now else 'no edition in force', f'| published, takes effect later: {day(later)}' if later else '')
        except LookupError as e: print(jid, 'in the app:', have[jid]['effective'], '| NOT READ:', e)
