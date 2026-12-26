"""Which fee codes does a bulletin name? The app lists a bulletin under each of these codes and opens the page where the code stands."""
import importlib.util, json, os, sys, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'provinces'))
import bulletins   # noqa: E402
spec = importlib.util.spec_from_file_location('update_data', os.path.join(ROOT, 'scripts', 'update-data.py'))
alberta = importlib.util.module_from_spec(spec); spec.loader.exec_module(alberta)

AB = {'03.01C', '03.03A', '03.03B', '03.04H', '03.04HB', '08.38', '08.44D', '08.44DV', '15.3', '19.1', '81.99A', '81.99AA', '99.09A', '99.09B', '99.09C', '99.09D', 'X27C', 'X27D'}


class AlbertaBulletins(unittest.TestCase):
    def named(self, text): return list(alberta.codes_named(text, AB - alberta.rule_numbers(text)))

    def test_a_code_at_the_end_of_a_sentence(self):
        self.assertEqual(self.named('Hysterectomy should be claimed using HSC 81.99AA. It may'), ['81.99AA'])

    def test_a_code_is_never_cut_short(self):
        self.assertEqual(self.named('therapy (HSC 08.44DV.) and 03.04HB.'), ['08.44DV', '03.04HB'])
        self.assertEqual(self.named('HSC 03.01CC may be claimed. Please hold all 03.01CC.'), [], '03.01CC is no longer listed, and it is not 03.01C')

    def test_a_modifier_or_word_after_the_code_is_not_part_of_it(self):
        self.assertEqual(self.named('08.38 PSYC 87.80 117.06'), ['08.38'])
        self.assertEqual(self.named('a completed 99.09 Claim Summary form'), [])

    def test_a_space_before_the_letters(self):
        self.assertEqual(self.named('claimed with HSCs 81.99 A. and X 27C'), ['81.99A', 'X27C'])

    def test_a_list_of_letters_also_over_the_end_of_a_line(self):
        self.assertEqual(self.named('the health service codes 99.09A, B,\n        C and D.'), ['99.09A', '99.09B', '99.09C', '99.09D'])
        self.assertEqual(self.named('HSC 03.03A, BMI and TEV'), ['03.03A'])

    def test_the_number_of_a_governing_rule_is_no_fee_code(self):
        self.assertEqual(self.named('refer to GR 15.3.'), [])
        self.assertEqual(self.named('its associated rule (General Rule 19.1) in the Schedule ...\n  19.1     Deleted'), [])
        self.assertEqual(alberta.rule_numbers('see GRs 13.1, 15.3 and\n 19.1, and HSC 03.04A'), {'13.1', '15.3', '19.1'})

    def test_codes_and_bulletins_tell_the_same(self):
        with open(os.path.join(ROOT, 'site', 'data', 'codes.json'), encoding='utf-8') as f: codes = json.load(f)
        with open(os.path.join(ROOT, 'site', 'data', 'bulletins.json'), encoding='utf-8') as f: bulls = json.load(f)
        under = {(b['num'], c['code']) for c in codes for b in c.get('bulletins') or []}
        self.assertEqual(under, {(b['num'], c) for b in bulls for c in b['codes']})
        self.assertGreater(len(under), 1000)


class OtherRegions(unittest.TestCase):
    def test_newfoundland_five_and_six_digits_wherever_they_stand(self):
        known = {'604100', '604150', '604200', '611010', '54486', '54487'}; on = lambda t: bulletins.codes_on(t, 'NL', known)
        self.assertEqual(on('MAiD Fee Codes (604100 / 604150 / 604200) $199.62'), ['604100', '604150', '604200'])
        self.assertEqual(on('Usual Salary $825/day 611010'), ['611010'])
        self.assertEqual(on('peritoneal cannula or catheter (54486 and 54487)'), ['54486', '54487'])
        self.assertEqual(on('total $54486, 54486.00, fax 709-54487, file 26/54486'), [])

    def test_saskatchewan_a_range_with_one_letter(self):
        known = {'204A', '205A', '206A', '333J'}
        self.assertEqual(bulletins.codes_on('VC 204-206A - not approved', 'SK', known), ['204A', '205A', '206A'])
        self.assertNotIn('205A', bulletins.codes_on('October 12-206A', 'SK', known))

    def test_manitoba_a_list_after_a_colon_and_a_numbered_sentence(self):
        known = {'5311', '5319', '4877', '8340', '2024'}
        self.assertEqual(bulletins.codes_on('3. The following tariffs listed in Appendix B: 5311, 5319, 4877. 4) x', 'MB', known), ['5311', '5319', '4877'])
        self.assertEqual(bulletins.codes_on('   5) 8340 shall be limited to patients', 'MB', known), ['8340'])
        self.assertEqual(bulletins.codes_on('Phone 204 786 8340 or room 5311', 'MB', known), [])


if __name__ == '__main__': unittest.main()
