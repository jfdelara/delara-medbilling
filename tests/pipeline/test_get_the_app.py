"""Get the app (the root of feedesk.medibrisa.com) links both stores: Fee Desk is on Google Play since 25 Dec 2026 (Android 1.3.5,
Canada). The links go to Medibrisa's developer page on Google Play, because Fee Desk's own store address carries the owner's handle
in its app id, which no public page may show (see test_data_pipeline.py). No network. Run: python3 -m unittest discover -s tests/pipeline -v"""
import importlib.util, os, shutil, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP_STORE = 'https://apps.apple.com/ca/app/id6819118647'
PLAY = 'https://play.google.com/store/apps/developer?id=Medibrisa+Software+Ltd.'

def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as f: return f.read()

class GetTheApp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.out = os.path.join(self.tmp, 'dist')
        spec = importlib.util.spec_from_file_location('landing_bundle_stores', os.path.join(ROOT, 'scripts', 'landing-bundle.py'))
        self.lb = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.lb)
        self.lb.WEB_ADS_SLOT, self.lb.WEB_ADS_DATE = '', ''
        self.lb.build(self.out)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def test_both_stores_are_buttons(self):
        page = read(self.out, 'index.html')
        self.assertIn(f'<a class="btn" href="{APP_STORE}">Download on the App Store</a>', page)
        self.assertIn(f'<a class="btn" href="{PLAY}">Get it on Google Play</a>', page)
        self.assertNotIn('coming soon</span>', page)
        self.assertIn('offline on your iPhone, iPad or Android phone.', page)

    def test_support_names_google_play_for_android(self):
        for folder in ('', 'web'):
            page = read(self.out, folder, 'support.html')
            self.assertIn(f'and <a href="{PLAY}">Google Play</a> for Android.', page)
            self.assertNotIn('coming to Google Play', page)

if __name__ == '__main__':
    unittest.main()
