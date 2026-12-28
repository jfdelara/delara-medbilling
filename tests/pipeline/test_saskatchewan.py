"""Saskatchewan: what the reader (scripts/provinces/sk.py) must get right in the Payment Schedule, checked on the committed data and on small printed
samples. No network and no PDF. Run: python3 -m unittest discover -s tests/pipeline -v"""
import importlib.util, json, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
spec = importlib.util.spec_from_file_location('sk', os.path.join(ROOT, 'scripts', 'provinces', 'sk.py')); sk = importlib.util.module_from_spec(spec); spec.loader.exec_module(sk)
FEES = ('f', 'sp', 'gp', 'ref', 'nr', 'tec', 'int', 'tot')

class SaskatchewanData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.D = json.load(open(os.path.join(ROOT, 'site', 'data', 'prov', 'SK.json'), encoding='utf-8')); cls.notes = cls.D['meta']['notes']
        cls.rows = [dict(r, s=cls.D['secs'][r['s']], h=cls.D['subs'][r['h']], told=[cls.notes[i] for i in r.get('mt', []) + r.get('nt', [])]) for r in cls.D['rows']]
    def of(self, code): return next(r for r in self.rows if r['c'] == code)

    def test_what_holds_for_every_edition(self):
        self.assertEqual([r['c'] for r in self.rows if not any(k in r for k in FEES)], [])
        self.assertEqual([(r['c'], r['d']) for r in self.rows if not re.match(r'[\w("]', r['d']) or len(r['d']) < 2], [])
        for r in self.rows:
            for i in r.get('mt', []) + r.get('nt', []): self.assertTrue(self.notes[i].strip())
        names = {}
        for r in self.rows: names.setdefault((r['p'], r['h'], r['d']), set()).add(r['c'])
        self.assertEqual({k: v for k, v in names.items() if len(v) > 1}, {})                      # two codes under one heading never share a name
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_the_28_codes_that_were_missing(self):
        # their amount stands beside a line below the code, is a share of another fee, or the row is printed without a code column of its own
        for code, fees in {'507M': {'ref': 51.3, 'nr': 51.3}, '80A': {'sp': 56.2, 'gp': 56.2}, '99H': {'sp': 49.1, 'gp': 49.1}, '300T': {'sp': 19.7, 'gp': 19.7}, '589K': {'sp': 254.9, 'gp': 229.4},
                           '337L': {'sp': 563.1, 'gp': 506.75}, '338L': {'sp': 564.2, 'gp': 507.85}, '350L': {'sp': 492.9, 'gp': 443.7}, '365L': {'sp': 614.3, 'gp': 552.85}, '440L': {'sp': 369.5, 'gp': 332.5},
                           '348N': {'sp': 410.0, 'gp': 369.0}, '700L': {'sp': 'BR'}, '893A': {'f': '25%'}, '894A': {'f': '40%'}, '895A': {'f': '15%'}, '130I': {'f': '50%'}, '332J': {'f': '1/3'}, '333J': {'f': '30%'},
                           '334J': {'f': '30%'}, '616K': {'f': '30%'}, '618K': {'f': '30%'}, '677K': {'f': '15%'}, '331K': {'f': '45%'}, '681K': {'f': '30%'}, '682K': {'f': '30%'}, '133M': {'f': 'add 50%'},
                           '134M': {'f': 'add 25%'}, '352M': {'f': 'add 100%'}}.items():
            self.assertEqual({k: self.of(code)[k] for k in FEES if k in self.of(code)}, fees, code)
        self.assertEqual(self.D['meta']['counts'], {'rows': 3199, 'codes': 3184})
        self.assertIn('50% of Electrophysiologist Fee', self.of('130I')['d'])                       # a share says of what
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_amounts_printed_without_a_dollar_sign_or_a_last_digit(self):
        self.assertEqual((self.of('306X')['tot'], self.of('657R')['gp']), (17.85, 1080.0)); self.assertEqual(self.of('62E')['nr'], 'See 63B')
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_names_make_sense_on_their_own(self):
        for code, name in {'401H': 'CRITICAL CARE (Intensive Care Area) -- Day 2 -- per diem', '504K': 'Anterior Decompression – Cervical -- Discectomy -- each additional level – add',
                           '549K': 'Posterior Decompression – Lumbar -- Laminectomy, Laminotomy, Foraminotomy -- discectomy – add', '44M': 'Osteotomy – with or without internal fixation -- Humerus or ulna or radius',
                           '502L': 'Endoscopic Retrograde Cholangiopancreatography -- with removal of common duct stones and sludge -- 1 to 4 stones and/or sludge -- add',
                           '894L': '(B) Other areas, including scalp -- up to 2.5 cm.', '379M': 'Open reduction internal fixation or excision sesamoid of the 1st MTP joint',
                           '337L': 'Ileostomy revision – major, service exempt from repeat surgical rule', '520M': 'Clubfoot a) Extensive posterior release',
                           '101H': 'Peripheral or Paravertebral Nerves -- With sclerosing agent -- each additional nerve to a maximum of 3 units, add',
                           '479S': 'Removal and replacement (printed after 336S, Prosthetic Intraocular lens – removal)'}.items(): self.assertEqual(self.of(code)['d'], name)
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_a_heading_of_a_few_lines_is_not_the_place_of_the_codes_after_them(self):
        for code, place in {'104L': 'Thorax › Indwelling tunnelled pleural catheter', '102L': 'Thorax', '300R': 'Renal Homotransplantation › Donor nephrectomy -- living donor or cadaver', '302R': 'Renal Homotransplantation',
                            '226A': 'Emergency Resuscitation - "Code" Situations › Other Life Threatening Resuscitation', '360M': 'Joints › Incision', '378M': 'Joints › Incision', '373V': 'List 3 – Microbiology - Virology'}.items(): self.assertEqual(self.of(code)['h'], place, code)
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_a_mark_beside_an_amount_comes_with_its_condition(self):
        self.assertEqual([r['c'] for r in self.rows if r.get('mk') and 'mt' not in r], ['14D', '201H', '203H', '351M', '334P'])      # no text is printed for these: the general note
        self.assertIn('advanced fellowship training', self.of('971L')['told'][0]); self.assertEqual(sum('mk' in r for r in self.rows), 218)
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_remarks_belong_to_the_code_above_them(self):
        self.assertTrue(self.of('507M')['told'][0].startswith('a) history review; b) functional enquiry;'))
        self.assertEqual(self.of('453L')['told'][0], '(Considered an inclusion when performed same day as 448L or 408L).')          # what stands above its group follows: test_saskatchewan_rules.py
        for code in ('60C', '725A', '13L', '39R'): self.assertEqual([t for t in self.of(code)['told'] if not t.startswith('@')], [], code)               # what follows them is about the next codes
    @quoted.from_document(*quoted.SASKATCHEWAN)
    def test_laboratory_services_printed_in_two_lists_say_which(self):
        both = [r for r in self.rows if r['c'] == '14V']
        self.assertEqual([(r['f'], r['h'][:6], r['told'][0][:7]) for r in both], [(6.0, 'List 1', 'List 1:'), (6.3, 'List 2', 'List 2:')]); self.assertIn('Category II licence', both[1]['told'][0])

def line(y, *cells):
    """One printed line as sk.cells() gives it: (x, text[, bold]) ..."""
    return [(c[0], y, len(c[1]) * 5, len(c) > 2, c[1]) for c in cells]
HEAD = line(60, (93, 'S E C T I ON', 1), (170, 'M – Orthopedic Surgery', 1), (410, 'Specialist', 1), (470, 'General', 1), (470, 'Practitioner', 1), (520, 'Class', 1), (560, 'Anes', 1))

class ReadingAPage(unittest.TestCase):
    def read(self, *lines): return {r['c']: r for r in sk.read([[]] * sk.FIRST + [HEAD + [c for l in lines for c in l]])}
    def test_a_short_name_takes_its_heading_not_the_code_above_it(self):
        got = self.read(line(80, (40, ''), (93, 'Osteotomy – with or without internal fixation', 1)), line(95, (40, '40M'), (93, 'Clavicle'), (410, '$600.00'), (470, '$540.55'), (525, '42'), (565, 'L')),
                        line(110, (40, '44M'), (93, 'Humerus or ulna or radius'), (410, '$600.00'), (470, '$540.55'), (525, '42'), (565, 'L')))
        self.assertEqual([got[c]['d'] for c in ('40M', '44M')], ['Osteotomy – with or without internal fixation -- ' + n for n in ('Clavicle', 'Humerus or ulna or radius')])
        self.assertEqual({k: got['44M'][k] for k in ('s', 'sp', 'gp', 'cls', 'an')}, {'s': 'Section M – Orthopedic Surgery', 'sp': 600.0, 'gp': 540.55, 'cls': '42', 'an': 'L'})
    def test_an_amount_beside_a_line_below_a_share_and_a_condition(self):
        got = self.read(line(80, (40, '507M'), (93, 'Virtual follow-up assessment -- includes:')), line(95, (40, ''), (93, 'a) history review;'), (410, '$51.30'), (470, '$51.30@')),
                        line(110, (40, '677K'), (93, 'Acute injury'), (410, '15% of'), (410, 'surgery')),
                        line(140, (40, ''), (93, '@'), (110, 'Payment approved for a physician with training.')))
        self.assertEqual((got['507M']['sp'], got['507M']['mk'], got['507M']['n'], got['507M']['cond']), (51.3, '@', ['a) history review;'], ['@ Payment approved for a physician with training.']))
        self.assertEqual((got['677K']['f'], got['677K']['d']), ('15%', 'Acute injury – 15% of surgery'))
    def test_two_amounts_in_one_column_stop_the_build(self):
        with self.assertRaisesRegex(SystemExit, 'two amounts in one column'): self.read(line(80, (40, '40M'), (93, 'Clavicle'), (410, '$600.00'), (412, '$500.00')))

if __name__ == '__main__': unittest.main()
