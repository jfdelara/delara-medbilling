"""The ad on /web/ as scripts/landing-bundle.py builds it. No network. Run: python3 -m unittest discover -s tests/pipeline -v
How the ad behaves in a browser is in tests/browser/web-ads.test.mjs."""
import importlib.util, json, os, re, shutil, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AD = re.compile(r'web-?ads|adsbygoogle|googlesyndication|ca-pub-', re.I)
AD_OR_PASS = re.compile(AD.pattern + r'|medibrisa-?pass|web-pass', re.I)
UNTRUE = re.compile(r'you type is sent anywhere|website has no ads|no cookies|No analytics or trackers|private Alberta SOMB billing lookup|codes are never sent')

def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as f: return f.read()
def pages(folder, kinds=('.html', '.js', '.css', '.webmanifest', '.md')):
    for base, _, names in os.walk(folder):
        for n in names:
            if n.endswith(kinds): yield os.path.join(base, n)

class WebAds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.out = os.path.join(self.tmp, 'dist')
        spec = importlib.util.spec_from_file_location('landing_bundle_ads', os.path.join(ROOT, 'scripts', 'landing-bundle.py'))
        self.lb = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.lb)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def build(self, slot='1234567890', date='January 15, 2027'):
        self.lb.WEB_ADS_SLOT, self.lb.WEB_ADS_DATE = slot, date
        self.lb.build(self.out)
        return read(self.out, 'web', 'index.html')

    def test_without_a_slot_nothing_about_ads_is_published(self):
        self.build(slot='', date='')
        self.assertEqual([p for p in pages(self.out) if AD.search(os.path.basename(p) + read(p))], [])

    def test_the_app_source_stays_free_of_web_ads_and_pass_codes(self):
        # the phone apps are built from site/: rule 5 keeps Medibrisa Pass codes out of App Store and Google Play builds
        self.assertEqual([p for p in pages(os.path.join(ROOT, 'site')) if AD_OR_PASS.search(os.path.basename(p) + read(p))], [])

    def test_one_ad_on_web_only_with_a_pass_field_in_settings(self):
        page = self.build()
        self.assertEqual(page.count('id="webad"'), 1)
        self.assertIn('data-client="ca-pub-4400728693104323" data-slot="1234567890"', page)
        self.assertLess(page.index('</main>'), page.index('id="webad"'), 'the ad comes after the fee information')
        settings = page[page.index('id="tab-settings"'):page.index('</main>')]
        self.assertIn('Enter Medibrisa Pass', settings)
        for f in ('js/web-ads.js', 'css/web-ads.css'): self.assertEqual(page.count(f'"{f}"'), 1)
        self.assertNotRegex(read(self.out, 'index.html'), AD_OR_PASS)

    def test_no_ad_with_a_schedule_whose_licence_says_non_commercial(self):
        prov = os.path.join(ROOT, 'site', 'data', 'prov')
        live = [j for j in json.loads(read(prov, 'index.json'))['list'] if j['status'] == 'live' and j.get('file')]
        limited = {j['id'] for j in live if re.search('non-commercial', json.dumps(json.loads(read(prov, j['file']))['meta']), re.I)}
        listed = re.search(r'NON_COMMERCIAL = \[([^\]]*)\]', read(ROOT, 'landing', 'web-ads.js'))[1]
        self.assertEqual(set(re.findall(r"'([A-Z]{2})'", listed)), limited)

    def test_policy_opens_for_google_and_the_strict_one_is_kept_for_everyone_else(self):
        strict = re.search(r'Content-Security-Policy" content="([^"]+)"', read(ROOT, 'site', 'index.html'))[1]
        page = self.build()
        policies = re.findall(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', page)
        self.assertEqual(policies, [self.lb.WEB_ADS_CSP])
        self.assertIn(f'data-policy="{strict}"', page)
        self.assertNotIn('https:', strict)
        self.assertLess(page.index('Content-Security-Policy'), page.index('<script'))

    def test_no_wording_that_ads_make_untrue(self):
        self.assertTrue(any(UNTRUE.search(read(p)) for p in pages(os.path.join(ROOT, 'site'))), 'the wording changed: update UNTRUE and landing/web-ads-wording.json')
        self.build()
        self.assertEqual([(os.path.relpath(p, self.out), m[0]) for p in pages(self.out, ('.html', '.js')) if (m := UNTRUE.search(read(p)))], [])
        for folder in ('', 'web'):
            self.assertIn('Google AdSense', read(self.out, folder, 'privacy.html')); self.assertIn('Google AdSense', read(self.out, folder, 'terms.html'))

    def test_legal_pages_carry_the_later_date(self):
        for date, shown in (('January 15, 2030', 'January 15, 2030'), ('January 15, 2020', None)):
            self.build(date=date)
            for f in ('privacy.html', 'terms.html'):
                was = re.search(r'Last updated: ([^<]+)', read(ROOT, 'site', f))[1]
                for folder in ('', 'web'): self.assertEqual(re.search(r'Last updated: ([^<]+)', read(self.out, folder, f))[1], shown or was)

    def test_files_are_there_for_offline_use_and_name_nobody(self):
        self.build(); web = os.path.join(self.out, 'web'); sw = read(web, 'sw.js')
        self.assertRegex(sw, r"(?m)^const V = '[^']+-webpreview-ads';")
        for f in ('css/web-ads.css', 'js/web-ads.js', 'js/medibrisa-pass-verify.js'):
            self.assertIn(f"'{f}'", sw); self.assertTrue(os.path.isfile(os.path.join(web, f)))
        self.assertRegex(read(web, 'js', 'medibrisa-pass-verify.js'), r"PUBLIC_KEY = '[\w-]{43}'")
        self.assertEqual([p for p in pages(self.out) if re.search(r'\bJose\b|jfdelara', read(p), re.I)], [])

    def test_a_wrong_number_or_date_stops_the_build(self):
        for slot, date in (('12345', 'January 15, 2027'), ('ca-pub-4400728693104323', 'January 15, 2027'), ('1234567890', ''), ('1234567890', '2027-01-15')):
            with self.assertRaises((SystemExit, ValueError), msg=(slot, date)): self.build(slot, date)

if __name__ == '__main__': unittest.main()
