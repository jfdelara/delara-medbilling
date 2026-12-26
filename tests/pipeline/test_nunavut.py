"""Nunavut: its fee list is built from the Schedule to the Medical Care Regulations, and stays out of the app until the owner decides about the government's
terms of use (personal use only). The lines read here are made up, not copied from the Schedule. No network. Run: python3 -m unittest discover -s tests/pipeline -v"""
import importlib.util, json, os, re, types, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def load(name):
    spec = importlib.util.spec_from_file_location(name + '_nu', os.path.join(ROOT, 'scripts', 'provinces', name + '.py')); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
nu, sl = load('nu'), load('second_look')

def line(x, text, amount='', code='', mark=''):
    """A printed line as nu.lines() gives it: the mark in the margin, the code at 82, the wording from x and the amount at the right."""
    return ([(72, mark)] if mark else []) + ([(82, code)] if code else []) + [(x + 5 * i, w) for i, w in enumerate(text.split())] + ([(500 + 5 * i, w) for i, w in enumerate(amount.split())])
def row(code, text, amount, mark=''): return line(118, text, amount, code, mark)

ENGLISH = [line(280, 'SECTION A'), line(240, 'GENERAL WORK'), line(72, 'Small Things'), row('A-l', 'Mending of a wing', '1,010.50', '+'), row('A-2', '- second wing', '20.00'),
           row('A-3', 'Washing', 'by assessment'), row('0-4', 'Painting', 'by assessment to a maximum of 1,200.00', '*'), line(118, 'Note: * Once a year.'),
           line(72, 'Large Things'), row('A-5', 'Mending of a roof', '55.00', '*'), row('A-6', 'Mending of a wall', '44.00')]
FRENCH = [line(280, 'SECTION A'), line(240, 'TRAVAUX'), line(72, 'Petites choses'), row('A-l', 'Réparation d’une aile', '1 010,50', '+'), row('A2', '- deuxième aile', '20,00'),
          row('A-3', 'Lavage', 'par évaluation'), row('0-4', 'Peinture', 'par évaluation jusqu’à concurrence de 1 200,00', '*'), line(118, 'Note : * Une fois par an.')]
REST = [line(72, 'Grandes choses'), row('A-5', 'Réparation d’un toit', '56,00', '*'), row('A-6', 'Réparation d’un mur', '44,00')]

class TheReader(unittest.TestCase):
    def setUp(self):
        # the last English row stands at the foot of the French page, as a few do in the Schedule; A-5 has another amount in French
        pages = [[] for _ in range(nu.FIRST - 1)] + [ENGLISH[:-1], FRENCH + ENGLISH[-1:], REST]
        self.en, self.fr = (nu.rows(s) for s in nu.streams(pages))

    def test_codes_names_and_amounts(self):
        self.assertEqual([(r['c'], r['d'], r['f'], r['mk']) for r in self.en], [('A-1', 'Mending of a wing', 1010.5, '+'), ('A-2', 'Mending of a wing - second wing', 20.0, ''),
            ('A-3', 'Washing', 'By assessment', ''), ('O-4', 'Painting', 'By assessment, to a maximum of $1,200.00', '*'), ('A-5', 'Mending of a roof', 55.0, '*'), ('A-6', 'Mending of a wall', 44.0, '')])
        self.assertEqual({(r['s'], r['h']) for r in self.en}, {('Section A – General work', 'Small Things'), ('Section A – General work', 'Large Things')})
        self.assertEqual([r['p'] for r in self.en], [23, 23, 23, 23, 23, 24])

    def test_a_star_is_explained_by_the_note_below_the_same_heading(self):
        self.assertEqual({r['c']: r['n'] for r in self.en if r['n']}, {'O-4': ['Once a year.']})

    def test_every_difference_between_the_two_languages_is_found(self):
        self.assertEqual([r['c'] for r in self.fr], [r['c'] for r in self.en])
        self.assertEqual(nu.compare(self.en, self.fr), [('A-5', 'Mending of a roof', 55.0, 56.0)])

    def test_the_second_reading_knows_how_the_codes_are_printed(self):
        text = '+ A-l Mending of a wing . . 1,010.50\n0-4 Painting by assessment to a maximum of\n1,200.00\n**A-5 Mending of a roof . . 55.00\nFor the first hour . . 118.00\n'
        with mock.patch.object(sl.subprocess, 'run', return_value=types.SimpleNamespace(stdout=text.encode())): pages = sl.raw_pages('any.pdf', 'NU')
        self.assertEqual(sl.listed('NU', pages), {'A-1', 'O-4', 'A-5', 'C'})
        for r in self.en:
            if r['c'] in ('A-1', 'O-4', 'A-5'): self.assertEqual(sl.printed_amounts(r, sl.beside('NU', r['c'], pages[0])[0]), [], r['c'])
        self.assertEqual(sl.printed_amounts({'f': 56.0}, sl.beside('NU', 'A-5', pages[0])[0]), ['f=56.0'])

class NotPublished(unittest.TestCase):
    """It can be built (build_prov.py NU writes raw/held/NU.json, which stays out of the repository). When the owner says yes, the app's list, the sentence on the
    legal pages and the list of schedules without ads change together, and this test with them."""
    def test_the_app_holds_no_list_for_nunavut_and_says_so(self):
        with open(os.path.join(ROOT, 'site', 'data', 'prov', 'index.json'), encoding='utf-8') as f: nunavut = next(j for j in json.load(f)['list'] if j['id'] == 'NU')
        self.assertEqual((nunavut['status'], 'file' in nunavut), ('none', False))
        self.assertFalse(os.path.exists(os.path.join(ROOT, 'site', 'data', 'prov', 'NU.json')))
        self.assertIn('NU', load('build_prov').AWAITING)
        for page in ('terms.html', 'privacy.html'):
            with open(os.path.join(ROOT, 'site', page), encoding='utf-8') as f: self.assertIn(nunavut['message'], f.read(), page)

if __name__ == '__main__': unittest.main()
