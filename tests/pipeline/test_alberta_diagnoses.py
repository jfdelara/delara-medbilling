"""Alberta's diagnosis codes: headings over two lines, chapters without headings, codes printed without a name, and the second reading.
The snippets are lines of the official list (January 2018). The whole list is compared with the official PDF by scripts/alberta_icd9_look.py, which needs that PDF."""
import collections, importlib.util, json, os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', file)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
ud, look = load('update_data', 'update-data.py'), load('alberta_icd9_look', 'alberta_icd9_look.py')
with open(os.path.join(ROOT, 'site', 'data', 'icd9.json'), encoding='utf-8') as f: LIST = json.load(f)
BY = {x['code']: x for x in LIST}

HEAD = '''                                             ALBERTA HEALTH                           2018/01/18
                                           CLAIMS ASSESSMENT                            14:24:22
                                    Alberta Health Diagnostic Codes

          As of: 2018/01/18                                                                  Page 1
'''
PAGES = [HEAD + '''
                              SUPPLEMENTARY CODES INFLUENCING HEALTH STATUS

                PERSONS WITH POTENTIAL HEALTH HAZARDS RELATED TO COMMUNICABLE
                DISEASES (V01-V07)

                Excludes:    Family history of infectious and parasitic diseases (V18.8)

         V01
           V01.0   Cholera

                PERSONS WITH POTENTIAL HEALTH HAZARDS RELATED TO PERSONAL AND FAMILY
                HISTORY (V10-19)
         V19     Family history of other conditions
           V19.8 Other condition

© Government of Alberta
''', HEAD + '''
                                         V.   MENTAL DISORDERS (cont'd)

                NEUROTIC DISORDERS, PERSONALITY DISORDERS AND OTHER NONPSYCHOTIC
                MENTAL DISORDERS (300-316)
         302    Sexual deviations and disorders
            302.2 Paedophilia
            302.3
                 Excludes: trans-sexualism (302.5)
''', HEAD + '''
                   III.  ENDOCRINE, NUTRITIONAL AND METABOLIC DISEASES AND IMMUNITY
                                              DISORDERS

                OTHER METABOLIC DISORDERS AND IMMUNITY DISORDERS (270-279)
         279    Disorders involving the immune mechanism
''', HEAD + '''
                             IV. DISEASES OF BLOOD AND BLOOD-FORMING ORGANS

         280    Iron deficiency anaemias
''', HEAD + '''
                SUPERFICIAL INJURY (910 -919)
                Excludes: Burn (blisters) (940-949)
         910    Superficial injury of face, neck and scalp except eye
           991.6 Hypothermia
                Excludes: hypothermia following anaesthesia (995.8)
                           hypothermia not associated with low environmental temperature
                ___________ (780.9)

                COMPLICATIONS OF SURGICAL AND MEDICAL CARE NOT ELSWHERE CLASSIFIED
                (996-999)
         999    Complications of medical care, not elsewhere classified
           999.9 Other and unspecified complications of medical care,
                Excludes: unspecified complication of:
                             phototherapy (990)


         Total Alberta Health Diagnostic Codes: 8422
''']

class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.got = {x['code']: x for x in ud.parse_icd9('\f'.join(PAGES))}

    def test_a_heading_over_two_lines_is_whole_and_stays_out_of_the_name_before_it(self):
        self.assertEqual(self.got['V01.0']['block'], 'Persons With Potential Health Hazards Related To Communicable Diseases (V01-V07)')
        self.assertEqual((self.got['V19.8']['block'], self.got['V19.8']['desc']), ('Persons With Potential Health Hazards Related To Personal And Family History (V10-19)', 'Other condition'))
        self.assertEqual((self.got['V01.0']['desc'], self.got['V01.0']['excl']), ('Cholera', ''))
        self.assertEqual(self.got['302.2']['block'], 'Neurotic Disorders, Personality Disorders And Other Nonpsychotic Mental Disorders (300-316)')
        self.assertEqual(self.got['999']['block'], 'Complications Of Surgical And Medical Care Not Elswhere Classified (996-999)')
        self.assertEqual(self.got['910']['block'], 'Superficial Injury (910-919)')

    def test_a_code_without_a_heading_of_its_own_stands_under_its_chapter(self):
        self.assertEqual(self.got['280']['block'], 'Diseases Of Blood And Blood-Forming Organs')

    def test_a_code_printed_without_a_name_is_kept_with_its_own_note(self):
        self.assertEqual((self.got['V01']['desc'], self.got['302.3']['desc']), ('', ''))
        self.assertEqual((self.got['302.2']['excl'], self.got['302.3']['excl']), ('', 'Excludes: trans-sexualism (302.5)'))

    def test_notes_are_whole_and_without_the_text_around_the_list(self):
        self.assertEqual(self.got['991.6']['excl'], 'Excludes: hypothermia following anaesthesia (995.8) hypothermia not associated with low environmental temperature (780.9)')
        self.assertEqual(self.got['999.9']['excl'], 'Excludes: unspecified complication of: phototherapy (990)')

class Published(unittest.TestCase):
    @quoted.from_document(*quoted.DIAGNOSES)
    def test_every_code_of_the_official_total(self):
        self.assertEqual(len(LIST), 8422); self.assertEqual(len(BY), 8422)
        self.assertEqual([x['code'] for x in LIST if not x['desc']], ['V01', '302.3'])
        with open(os.path.join(ROOT, 'site', 'data', 'meta.json'), encoding='utf-8') as f: self.assertEqual(json.load(f)['counts']['icd9'], 8422)

    def test_every_code_stands_under_a_heading_that_covers_it(self):
        wrong = []
        for x in LIST:
            m = re.search(r'\((V?)(\d+)(?:-V?(\d+))?\)$', x['block']); n = int(x['code'].lstrip('V').split('.')[0])
            if m and (m[1] != ('V' if x['code'][0] == 'V' else '') or not int(m[2]) <= n <= int(m[3] or m[2])): wrong.append((x['code'], x['block']))
        self.assertEqual(wrong, [])

    @quoted.from_document(*quoted.DIAGNOSES)
    def test_only_these_chapters_have_no_headings(self):
        chapters = collections.Counter(x['block'] for x in LIST if not re.search(r'\(V?\d+(?:-V?\d+)?\)$', x['block']))
        self.assertEqual(dict(chapters), {'Diseases Of Blood And Blood-Forming Organs': 71, 'Diseases Of The Digestive System': 11, 'Congenital Anomalies': 188, 'Certain Conditions Originating In The Perinatal Period': 184})
        self.assertEqual(BY['745.4']['block'], 'Congenital Anomalies')

    def test_no_heading_or_total_is_stuck_to_a_name_or_note(self):
        self.assertEqual([x['code'] for x in LIST if re.search(r'[A-Z]{4,}[ ,]+[A-Z]{3,}|Total Alberta|Government of', x['desc'] + ' ' + x['excl'])], [])

class SecondReading(unittest.TestCase):
    PRINTED = {'740': {'name': 'Anencephalus and similar anomalies', 'note': '', 'heading': 'CONGENITAL ANOMALIES'}, '302.3': {'name': '', 'note': 'Excludes: trans-sexualism (302.5)', 'heading': 'MENTAL DISORDERS (300-316)'}}
    SHOWN = [{'code': '740', 'desc': 'Anencephalus and similar anomalies', 'excl': '', 'block': 'Congenital Anomalies'}, {'code': '302.3', 'desc': '', 'excl': 'Excludes: trans-sexualism (302.5)', 'block': 'Mental Disorders (300-316)'}]

    def test_it_says_nothing_when_both_agree(self): self.assertEqual(look.differences(self.PRINTED, 2, self.SHOWN), [])

    def test_it_names_every_kind_of_difference(self):
        def out(total=2, **change): return ' | '.join(look.differences(self.PRINTED, total, [{**self.SHOWN[0], **change}, self.SHOWN[1]]))
        self.assertIn('740: name', out(desc='Anencephalus')); self.assertIn('740: heading', out(block='Deformities (730-739)')); self.assertIn('740: note', out(excl='Excludes: x'))
        self.assertIn('counts 3 codes', out(total=3)); self.assertIn('741: in the app, not printed', out(code='741')); self.assertIn('740: printed', out(code='741'))
        self.assertIn('no diagnosis codes were read', look.differences({}, None, self.SHOWN)); self.assertIn('the order', ' | '.join(look.differences(self.PRINTED, 2, self.SHOWN[::-1])))

    def test_a_word_over_two_lines_is_one_word_in_both_readings(self):
        class Page:
            def __init__(self, *lines): self.lines = lines
            def get_text(self, _): return [(x + 30 * i, y, 0, 0, w) for y, x, t in self.lines for i, w in enumerate(t.split())]
        page = Page((70, 200, 'SUPPLEMENTARY CODES'), (100, 80, '311 Depressive disorder'), (110, 130, 'Excludes: reaction specific to childhood and adoles-'), (120, 130, 'cence, with misery (313.-) after abortion (634-'), (130, 130, '638)'))
        codes, _ = look.read([page]); note = 'Excludes: reaction specific to childhood and adolescence, with misery (313.-) after abortion (634-638)'
        self.assertEqual(look.squeeze(codes['311']['note']), look.squeeze(note))
        lines = ['           311     Depressive disorder', '                   Excludes: reaction specific to childhood and adoles-', '                             cence, with misery (313.-) after abortion (634-', '                             638)']
        self.assertEqual({x['code']: x for x in ud.parse_icd9('\f'.join([PAGES[0], HEAD + '\n'.join(lines)]))}['311']['excl'], note)

if __name__ == '__main__': unittest.main()
