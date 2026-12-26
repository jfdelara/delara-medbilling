"""The list of lists that the iPhone and Android apps read (scripts/phone_lists.py, site/data/lists.json): every list with its real fingerprint,
a new date only when a list has changed, and never a website without it. No network. Run: python3 -m unittest discover -s tests/pipeline -v"""
import contextlib, datetime, hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', file)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
pl = load('phone_lists_t', 'phone_lists.py')
def read(*parts):
    with open(os.path.join(*parts), 'rb') as f: return f.read()
def day(d, hour=9): return datetime.datetime(2027, 1, d, hour, tzinfo=datetime.timezone.utc)

class ListOfLists(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='fd-lists-'); self.addCleanup(shutil.rmtree, self.dir, True); os.makedirs(os.path.join(self.dir, 'prov'))
        self.put('codes.json', '[{"code":"03.03A","desc":"Médecin"}]'); self.put('prov/MB.json', '{"rows":[]}'); self.put('notes.txt', 'no list')
    def put(self, rel, text):
        with open(os.path.join(self.dir, rel), 'w', encoding='utf-8') as f: f.write(text)
    def lists(self): return json.loads(read(self.dir, 'lists.json'))

    def test_every_list_is_there_with_its_fingerprint_and_size(self):
        self.assertTrue(pl.write(self.dir, day(15)))
        self.assertEqual(self.lists(), {'format': 1, 'made': '2027-01-15T09:00:00Z', 'files': {f: [hashlib.sha256(read(self.dir, f)).hexdigest(), len(read(self.dir, f))] for f in ('codes.json', 'prov/MB.json')}})
    def test_the_date_stays_while_the_lists_stay(self):
        pl.write(self.dir, day(15)); before = read(self.dir, 'lists.json')
        self.assertFalse(pl.write(self.dir, day(22))); self.assertEqual(read(self.dir, 'lists.json'), before)
    def test_a_changed_list_makes_a_newer_edition_also_when_the_clock_is_behind(self):
        pl.write(self.dir, day(15)); first = self.lists()['files']; self.put('codes.json', '[]')
        self.assertTrue(pl.write(self.dir, day(14))); self.assertEqual(self.lists()['made'], '2027-01-15T09:00:01Z')     # phones only go forwards
        self.assertEqual([f for f, was in first.items() if self.lists()['files'][f] != was], ['codes.json'])
        self.put('codes.json', '[1]'); pl.write(self.dir, day(16)); self.assertEqual(self.lists()['made'], '2027-01-16T09:00:00Z')
    def test_a_new_list_is_no_problem_for_released_apps(self):
        pl.write(self.dir, day(15)); self.put('prov/NU.json', '{"rows":[]}'); self.assertEqual(pl.gone(self.dir), []); self.assertTrue(pl.write(self.dir, day(16))); self.assertIn('prov/NU.json', self.lists()['files'])
    def test_a_list_that_released_apps_need_cannot_disappear_unnoticed(self):
        pl.write(self.dir, day(15)); before = read(self.dir, 'lists.json'); os.remove(os.path.join(self.dir, 'prov', 'MB.json')); self.assertEqual(pl.gone(self.dir), ['prov/MB.json'])
        with self.assertRaisesRegex(SystemExit, r'prov/MB\.json is gone.*raise FORMAT'): pl.write(self.dir, day(16))
        self.assertEqual(read(self.dir, 'lists.json'), before)
        old = pl.FORMAT; self.addCleanup(setattr, pl, 'FORMAT', old); pl.FORMAT = old + 1     # the apps that need it are told to update
        self.assertTrue(pl.write(self.dir, day(16))); self.assertEqual((self.lists()['format'], list(self.lists()['files'])), (old + 1, ['codes.json']))
    def test_a_damaged_file_is_made_new(self):
        self.put('lists.json', '{"format": 1, "made":'); self.assertTrue(pl.write(self.dir, day(15))); self.assertEqual(self.lists()['files'], pl.fingerprints(self.dir))

    def test_it_is_never_written_for_a_copy(self):
        """The app project gets the website's own file. One made there has a later date, and phones would keep their older lists."""
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'phone_lists.py'), self.dir], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn('copy of that whole folder', r.stderr); self.assertFalse(os.path.exists(os.path.join(self.dir, 'lists.json')))

class InTheProject(unittest.TestCase):
    def test_no_list_of_the_released_apps_is_gone(self):
        self.assertEqual(pl.gone(), [], 'the released apps need these lists: put them back, or raise FORMAT (see the top of scripts/phone_lists.py)')
        self.assertRegex(pl.read()['made'], r'^20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
    def test_the_website_always_has_one_that_fits(self):
        """Whatever was changed in site/data, with or without lists.json: what is published names every list exactly as it is."""
        lb = load('landing_bundle_lists', 'landing-bundle.py'); tmp = tempfile.mkdtemp(prefix='fd-web-'); self.addCleanup(shutil.rmtree, tmp, True)
        for d in ('site', 'landing'): shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d))
        shutil.copy(os.path.join(ROOT, 'medibrisa-pass-verify.js'), tmp); lb.ROOT = tmp; data = os.path.join(tmp, 'site', 'data'); pl.write(data); made = pl.read(data)['made']
        def published(note=''):
            with contextlib.redirect_stderr(io.StringIO()) as said: lb.build(os.path.join(tmp, 'out'))
            self.assertIn(note, said.getvalue()); web = os.path.join(tmp, 'out', 'web', 'data'); got = pl.read(web); self.assertEqual((got['format'], got['files']), (pl.FORMAT, pl.fingerprints(web)))
            self.assertEqual([f for f in got['files'] if read(web, f) != read(data, f)], []); self.assertEqual(sorted(got['files']), sorted(pl.fingerprints(data))); return got
        self.assertEqual(published()['made'], made)
        with open(os.path.join(data, 'prov', 'MB.json'), 'a') as f: f.write('\n')
        self.assertGreater(published('did not fit')['made'], made)
        lb.INCLUDE_WEB_PREVIEW = False; self.assertGreater(published('did not fit')['made'], made)     # the phone apps need it without a web version too
    def test_a_push_to_main_puts_it_right(self):
        flow = read(ROOT, '.github', 'workflows', 'pages.yml').decode(); fix, add, split = (flow.index(s) for s in ('python3 scripts/phone_lists.py', 'git add -A site &&', 'git subtree split')); self.assertTrue(fix < add < split)
    def test_the_pages_say_that_the_apps_fetch_lists(self):
        for page, words in (('privacy.html', 'look for newer fee lists on our own website'), ('support.html', 'fetch the new lists from our website')): self.assertTrue(words in read(ROOT, 'site', page).decode(), (page, words))
    def test_the_support_page_names_no_edition(self):
        months = 'January|February|March|April|May|June|July|August|September|October|November|December'     # the next update would make it wrong; the app footer has the edition
        self.assertEqual(re.findall(rf'(?:{months}) \d{{1,2}}, 20\d\d|\d{{1,2}} (?:{months}) 20\d\d|(?:{months}) 20\d\d edition', read(ROOT, 'site', 'support.html').decode()), [])

if __name__ == '__main__': unittest.main()
