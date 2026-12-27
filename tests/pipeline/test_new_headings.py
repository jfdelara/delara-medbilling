"""heads.py: the headings that a new edition of a region's document has added or dropped, for a person to look up."""
import copy, importlib.util, os, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
spec = importlib.util.spec_from_file_location('heads', os.path.join(ROOT, 'scripts', 'provinces', 'heads.py')); heads = importlib.util.module_from_spec(spec); spec.loader.exec_module(heads)

class ANewEdition(unittest.TestCase):
    def test_new_and_missing_headings_are_listed_with_their_pages_and_codes(self):
        old = {'subs': ['', 'Thorax'], 'rows': [{'c': '10L', 'p': 200, 'h': 0}, {'c': '20L', 'p': 201, 'h': 1}]}; new = copy.deepcopy(old); new['subs'][1] = 'Chest'
        self.assertEqual(heads.news(old, new), ['new, page 201: Chest: 20L', 'gone, page 201: Thorax: 20L']); self.assertEqual(heads.news(old, old), [])

    def test_a_long_list_of_codes_is_shortened(self):
        old = {'subs': [''], 'rows': [{'c': str(n), 'p': 7, 'h': 0} for n in range(20)]}; new = copy.deepcopy(old); new['subs'] = ['Knee']
        self.assertEqual(heads.news(old, new)[0], 'new, page 7: Knee: 0 to 19 (20 codes)')

if __name__ == '__main__': unittest.main()
