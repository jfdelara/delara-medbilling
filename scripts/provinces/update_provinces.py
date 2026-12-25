#!/usr/bin/env python3
"""Download the official fee schedules of the provinces and territories, each on its own: one that fails never stops the others.

    python3 scripts/provinces/update_provinces.py            # download, rebuild site/data/prov/*.json, spot-check (by hand)
    python3 scripts/provinces/update_provinces.py --offline  # rebuild from the files already in raw/provinces/
    python3 scripts/provinces/update_provinces.py --download-only  # download and report only

The weekly and monthly run is scripts/data-pipeline.py: it uses read_region() below, compares each file's SHA-256 with
data-sources.lock.json (Manitoba and Newfoundland re-issue a schedule at the same address), rebuilds only what changed and checks it with a
second reading before anything is kept. Which edition the app holds is written in editions.json; editions.py finds the newest one."""
import datetime, hashlib, json, os, re, subprocess, sys, tempfile, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
RAW = os.path.join(ROOT, 'raw', 'provinces')
UA = 'Mozilla/5.0 (X11; Linux x86_64) MedBillingFeeDesk-updater'
if HERE not in sys.path: sys.path.insert(0, HERE)
import editions
FACTS = editions.load()
LIVE = ['MB', 'SK', 'NL', 'NT']       # published, and downloadable without a person
SOURCES = {
    **{j: {'file': FACTS[j]['file'], 'url': FACTS[j]['url'], 'landing': editions.PAGES[j]} for j in LIVE},
    # Held: downloaded for the record, never published, never a reason to stop
    'NS': {'file': 'ns_msi_physicians_manual_2026-08.pdf', 'url': 'http://msi.medavie.bluecross.ca/wp-content/uploads/sites/3/2026/08/Physicians-Manual-1.pdf',
           'landing': 'https://msi.medavie.bluecross.ca/physicians-manual/'},
    'NB': {'file': 'nb_physicians_manual.pdf', 'url': 'https://www2.gnb.ca/content/dam/gnb/Departments/h-s/pdf/en/Physicians/new_brunswick_physicians_manual.pdf'},
    'PE': {'file': 'pei_psa_2024-2029.pdf', 'url': 'https://www.princeedwardisland.ca/sites/default/files/publications/physician_services_agreement_2024-2029.pdf'},
}
MANUAL = {
    'YT': 'Yukon: yukon.ca and apps.gov.yk.ca refuse automatic checks. Read https://yukon.ca/payment-schedule in a browser; when its "Last updated" date is later than pageUpdated in editions.json, open Physician Resources, "Print fee schedule", save it as raw/provinces/yk_fee_guide_<year>.pdf, update editions.json and run build_prov.py YT.',
    'NT': 'NWT: after a new tariff, look at the AN-025/AN-026 percentage rows, which build_nt copies as printed.',
    'NS': 'Nova Scotia (held): the manual\'s address carries the year and month of the upload; look for a new link by hand. Units are shown as printed; no rate is stored.',
    'PE': 'Prince Edward Island (held): Schedule A has rate columns 1 Apr 2025 to 1 Oct 2028. On each column date change defaultSkill in build_pe; look for amending agreements.',
    'NB': 'New Brunswick (held: awaiting permission, built to raw/held/NB.json): same address each edition; when the file changes, update edition/effective in build_nb and look again at the unit values of section 1.5 quoted in unitNote. To publish after permission, remove NB from AWAITING and SOON in build_prov.py.',
}

def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else ''

SYSTEM_CA_FILES = ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt', '/etc/ssl/cert.pem')

def chain_bundle(url):
    """Some government servers send only their own certificate, without the intermediate CA that signed it
    (publications.saskatchewan.ca, Dec 2026). Browsers and macOS fetch the missing certificate themselves; curl on
    Linux does not and stops with exit 60, so the Friday run on GitHub could not download Saskatchewan.
    Fetch the issuer the server certificate names (Authority Information Access), keep it only if it chains to a
    root this machine already trusts, and return a CA bundle file = those roots + that certificate. None on any failure."""
    host = urllib.parse.urlsplit(url).hostname
    roots = next((f for f in SYSTEM_CA_FILES if os.path.exists(f)), None)
    if not host or not roots: return None
    try:
        s = subprocess.run(['openssl', 's_client', '-connect', f'{host}:443', '-servername', host], input='', capture_output=True, text=True, timeout=60).stdout
        leaf = re.search(r'-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----', s, re.S).group(0)
        text = subprocess.run(['openssl', 'x509', '-noout', '-text'], input=leaf, capture_output=True, text=True, timeout=30).stdout
        issuer_url = re.search(r'CA Issuers - URI:(\S+)', text).group(1)
        raw = subprocess.run(['curl', '-sSfL', '-m', '60', issuer_url], capture_output=True, timeout=90).stdout
        pem = subprocess.run(['openssl', 'x509', '-inform', 'PEM' if raw.lstrip().startswith(b'-----') else 'DER'], input=raw, capture_output=True, timeout=30).stdout
        if b'BEGIN CERTIFICATE' not in pem: return None
        if subprocess.run(['openssl', 'verify', '-CAfile', roots], input=pem, capture_output=True, timeout=30).returncode != 0:
            return None  # not signed by a trusted root: never trust it
        fd, bundle = tempfile.mkstemp(prefix='ca-', suffix='.pem')
        with os.fdopen(fd, 'wb') as f: f.write(open(roots, 'rb').read() + b'\n' + pem)
        sys.stderr.write(f'  {host} sends no intermediate certificate: using its issuer from {issuer_url}, checked against the system roots\n')
        return bundle
    except (AttributeError, OSError, subprocess.SubprocessError):
        return None

def kept_bundle(folder=os.path.join(HERE, 'ca')):
    """The trusted roots + the public intermediate certificates kept in ca/ (for a computer that cannot fetch them itself), each one only
    if it chains to a root this machine already trusts. None when there is none."""
    roots = next((f for f in SYSTEM_CA_FILES if os.path.exists(f)), None); good = []
    if not roots or not os.path.isdir(folder): return None
    for n in sorted(os.listdir(folder)):
        with open(os.path.join(folder, n), 'rb') as f: pem = f.read()
        try: ok = subprocess.run(['openssl', 'verify', '-CAfile', roots], input=pem, capture_output=True, timeout=30).returncode == 0
        except (OSError, subprocess.SubprocessError): ok = False
        if ok: good.append(pem)
    if not good: return None
    fd, bundle = tempfile.mkstemp(prefix='ca-', suffix='.pem')
    with os.fdopen(fd, 'wb') as f, open(roots, 'rb') as r: f.write(r.read() + b'\n' + b'\n'.join(good))
    return bundle

def ca_bundles(url):
    """CA files that can complete a server's certificate chain, quickest first. The connection is always verified; it is never skipped."""
    for make in (kept_bundle, lambda: chain_bundle(url)):
        b = make()
        if b: yield b

def fetch(url, dest, pauses=(20, 60)):
    """Download url next to dest (dest + '.new') and return that path, or None when no PDF came back.
    Government sites fail in short bursts, so a failed try is repeated after each pause (seconds) before giving up."""
    tmp = dest + '.new'; cacert = []
    def curl():
        return subprocess.run(['curl', '-sSL', '-A', UA, '--connect-timeout', '20', '--retry', '2', '-m', '300'] + cacert + ['-o', tmp, '-w', '%{http_code}', url], capture_output=True, text=True)
    for pause in (0,) + tuple(pauses):
        if pause: time.sleep(pause)
        r = curl()
        if r.returncode == 60 and not cacert:  # certificate chain incomplete: complete it, then try again at once
            for bundle in ca_bundles(url):
                cacert = ['--cacert', bundle]; r = curl()
                if r.returncode != 60: break
        if r.stdout.strip() == '200' and os.path.exists(tmp) and open(tmp, 'rb').read(5) == b'%PDF-':
            return tmp
        size = os.path.getsize(tmp) if os.path.exists(tmp) else 0
        sys.stderr.write(f'  {os.path.basename(dest)}: HTTP {r.stdout.strip() or "none"}, curl exit {r.returncode}, {size} bytes, not a PDF'
                         f'{(": " + r.stderr.strip()[:200]) if r.stderr.strip() else ""}\n')
        if os.path.exists(tmp): os.remove(tmp)
    return None

def read_region(jid, have=None, raw=RAW, get=None, today=None, have_sha=''):
    """Download the edition in force that the official page offers today. Returns (facts, coming, notes): the facts in the form of
    editions.json, or None when the only edition offered takes effect later (coming; it is kept as coming-<file> and never replaces the one
    in force). have_sha = fingerprint of the document that the app's list was built from. Raises LookupError, with a sentence that says what
    could not be read, when the schedule cannot be trusted to be the newest."""
    have = have or editions.load()[jid]; today = today or datetime.date.today().isoformat(); notes = []
    if get is None: from bulletins import curl as get
    try: facts, coming = editions.newest(jid, get, today)
    except LookupError as e:
        # Manitoba and the NWT keep one address for every edition, so the file itself still shows whether anything changed
        if jid not in ('MB', 'NT'): raise LookupError(f'the official page could not be read: {e}') from None
        facts, coming = dict(have), None; notes.append(f'the official page could not be read ({e}); the document was read at its usual address')
    if not facts: return None, coming, notes
    dest = os.path.join(raw, facts['file']); tmp = fetch(facts['url'], dest)
    if not tmp: raise LookupError(f"the document could not be downloaded: {facts['url']}")
    try:
        if notes and sha(tmp) != (have_sha or sha(dest)): raise LookupError('the document changed, and ' + notes[0])
        facts = editions.complete(jid, facts, tmp); later = facts['effective'] > today
        os.replace(tmp, os.path.join(raw, 'coming-' + facts['file']) if later else dest)
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    return (None, facts, notes) if later else (facts, coming, notes)

def remember_day(names, raw=RAW):
    """checked.json: the day each file was last downloaded; the app shows it as "Checked"."""
    p = os.path.join(raw, 'checked.json'); d = {}
    if os.path.exists(p):
        with open(p) as f: d = json.load(f)
    d.update({n: datetime.date.today().isoformat() for n in names})
    with open(p, 'w') as f: json.dump(d, f, indent=1)

def main(argv):
    os.makedirs(RAW, exist_ok=True); report = []; facts = editions.load()
    if '--offline' not in argv:
        for jid in LIVE:
            try: got, coming, notes = read_region(jid, facts[jid])
            except LookupError as e: report.append(f'{jid}: NOT READ, the app keeps what it has: {e}'); continue
            if coming: notes.append(f"already published, takes effect later: {coming.get('effectiveLabel')}")
            if not got: report.append(f'{jid}: ' + '; '.join(notes)); continue
            new = not editions.same(got, facts[jid]); remember_day([got['file']])
            report.append(f"{jid}: {got['edition']}" + (f" (NEW: the app has {facts[jid]['edition']})" if new else '') + ''.join('; ' + n for n in notes))
            if new and '--download-only' not in argv: facts[jid] = {**facts[jid], **got}; editions.save(facts)
        for jid in [j for j in SOURCES if j not in LIVE]:
            dest = os.path.join(RAW, SOURCES[jid]['file']); tmp = fetch(SOURCES[jid]['url'], dest, pauses=())
            if tmp: os.replace(tmp, dest); remember_day([SOURCES[jid]['file']])
            report.append(f"{jid} (held, for the record): {'downloaded' if tmp else 'not downloaded'}")
    print('\n'.join(report))
    if '--download-only' in argv: return
    subprocess.run([sys.executable, os.path.join(HERE, 'build_prov.py')] + LIVE, check=True)
    for jid in LIVE: subprocess.run([sys.executable, os.path.join(HERE, 'spotcheck.py'), jid], check=False)
    print('\nBy hand:'); [print(f'  {v}') for v in MANUAL.values()]

if __name__ == '__main__':
    main(sys.argv[1:])
