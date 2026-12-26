"""Some tests quote amounts, names or pages of one official document, copied from it by hand. They hold for that document only. When a newer one
comes, the second reading (scripts/provinces/second_look.py) confirms every amount before it goes into the app, and these examples are left out
until somebody copies new ones. Without this, every new edition would look like a fault of the update that brings it."""
import json, os, unittest

LOCK = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data-sources.lock.json')
def from_document(name, sha):
    """name: the document in data-sources.lock.json; sha: the first characters of its SHA-256."""
    with open(LOCK, encoding='utf-8') as f: now = json.load(f)['sources'].get(name, '')
    return unittest.skipUnless(now.startswith(sha), f'quotes an older issue of {name}')
MANITOBA = ('provinces/mb_physmanual.pdf', '36a36c2820d3')
SASKATCHEWAN = ('provinces/sk_payment_schedule_2026-10-01.pdf', '785496dce40f')
NEWFOUNDLAND = ('provinces/nl_mcp_payment_schedule_2026-10-01.pdf', '877981326649')
NORTHWEST = ('provinces/nt_insured_services_tariff.pdf', '95f47037411f')
ALBERTA = ('pphs-somb-medical-price-list-2026-11.pdf', 'ed64edd99204')   # one file for the whole edition: all its lists come together
DIAGNOSES = ('diagnostic-code-icd-9.pdf', '6b6bb02a0b03')
