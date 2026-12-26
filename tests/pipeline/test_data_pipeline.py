"""Unit tests for scripts/data-pipeline.py, scripts/cf-bundle.py and scripts/landing-bundle.py. No network. Run: python3 -m unittest discover -s tests/pipeline -v"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', file)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
dp = load('data_pipeline', 'data-pipeline.py')
cf = load('cf_bundle', 'cf-bundle.py')
lb = load('landing_bundle', 'landing-bundle.py')

class DiffLock(unittest.TestCase):
    def test_no_change(self):
        self.assertEqual(dp.diff_lock({'a': '1', 'b': '2'}, {'a': '1', 'b': '2'}), ([], [], []))
    def test_changed_added_removed(self):
        self.assertEqual(dp.diff_lock({'a': '1', 'b': '2'}, {'a': '9', 'c': '3'}), (['a'], ['c'], ['b']))
    def test_missing_download_is_not_a_removal_of_content(self):
        # a None hash means the file could not be fetched: the caller keeps the hash it had (alberta_sources), it is never taken for new content
        self.assertEqual(dp.diff_lock({'a': '1'}, {'a': None}), ([], [], ['a']))
    def test_empty_lock_marks_everything_added(self):
        self.assertEqual(dp.diff_lock({}, {'a': '1'}), ([], ['a'], []))
    def test_the_day_on_which_a_list_was_built_or_read_is_no_new_content(self):
        # a document that is issued again and says the same is rebuilt on a later day: that alone must not become an update
        def later(x):
            if isinstance(x, dict): return {k: '2099-01-01' if k in ('built', 'builtAt', 'checked', 'downloadedAt', 'lastModified') else later(v) for k, v in x.items()}
            return [later(v) for v in x] if isinstance(x, list) else x
        for f in ('meta.json', 'modifier-search.json', os.path.join('prov', 'SK.json'), os.path.join('expl', 'SK.json'), os.path.join('bull', 'SK.json')):
            now = dp.read_json(os.path.join(dp.DATA, f)); self.assertNotEqual(later(now), now, f); self.assertEqual(dp.content(later(now)), dp.content(now), f)
        self.assertNotEqual(dp.content({'effective': '2026-10-01'}), dp.content({'effective': '2027-04-01'}))

class SwBump(unittest.TestCase):
    def test_bump(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, 'sw.js')
        open(p, 'w').write("// x\nconst V = 'mb-v62-20261031-privacy-link-b-on-main-f';\nconst A = [];\n")
        old, new = dp.bump_sw('20261102', p)
        self.assertEqual(old, 'mb-v62-20261031-privacy-link-b-on-main-f'); self.assertEqual(new, 'mb-v63-20261102-data')
        self.assertIn("const V = 'mb-v63-20261102-data';", open(p).read())
        self.assertEqual(dp.bump_sw('20261102', p)[1], 'mb-v64-20261102-data')
    def test_missing_pattern_fails(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, 'sw.js'); open(p, 'w').write("const V = 'other';\n")
        with self.assertRaises(SystemExit): dp.bump_sw('20261102', p)
    def test_repo_sw_matches(self):
        self.assertTrue(dp.SW_RE.search(open(dp.SW, encoding='utf-8').read()))

class Verify(unittest.TestCase):
    """verify() against a copy of the committed site/ with one defect injected at a time."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.site = os.path.join(self.tmp, 'site'); shutil.copytree(dp.SITE, self.site)
        self.data = os.path.join(self.site, 'data'); self.base = os.path.join(self.tmp, 'base'); shutil.copytree(self.data, self.base)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def check(self): return dp.verify(self.data, self.base, self.site)
    def test_committed_data_is_clean(self): self.assertEqual(self.check(), [])
    def test_invalid_json(self):
        open(os.path.join(self.data, 'rules.json'), 'w').write('{nope')
        self.assertTrue(any('rules.json' in p and 'not valid JSON' in p for p in self.check()))
    def test_shrink_guard(self):
        p = os.path.join(self.data, 'codes.json'); j = json.load(open(p)); j = j[:len(j) // 2] if isinstance(j, list) else {**j, 'codes': j['codes'][:len(j['codes']) // 2]}
        json.dump(j, open(p, 'w'))
        self.assertTrue(any('codes.json: shrank' in p for p in self.check()))
    def test_shrink_guard_counts_the_rows_of_a_region(self):
        # until 25 Dec 2026 a region's file was counted by its five top-level keys, so losing half its codes went unnoticed
        p = os.path.join(self.site, 'data', 'prov', 'SK.json'); d = json.load(open(p)); d['rows'] = d['rows'][:len(d['rows']) // 2]; json.dump(d, open(p, 'w'))
        self.assertTrue(any('prov/SK.json: shrank' in x for x in self.check()))
    def test_shrink_guard_covers_bulletins_and_explanations(self):
        for rel in ('bull/NL.json', 'expl/MB.json'):
            p = os.path.join(self.site, 'data', rel); d = json.load(open(p)); d['items'] = d['items'][:10]; json.dump(d, open(p, 'w'))
            self.assertTrue(any(f'{rel}: shrank' in x for x in self.check()), rel)
    def test_what_changed_must_agree_with_the_fee_lists(self):
        p = os.path.join(self.site, 'data', 'changes.json'); d = json.load(open(p)); have = json.load(open(os.path.join(self.site, 'data', 'prov', 'SK.json')))['rows'][0]['c']
        d['SK'] = [{'from': '2026-04-01', 'to': '2026-10-01', 'added': [['999Z', 'not in the list']], 'removed': [[have, 'still in the list']], 'amounts': 0}]; json.dump(d, open(p, 'w'))
        self.assertEqual([x.split(' lists ')[1] for x in self.check()], ['999Z as added, but the fee list does not have it', f'{have} as removed, but the fee list still has it'])
    def test_documents_of_a_held_region_are_not_published(self):
        shutil.copy(os.path.join(self.site, 'data', 'bull', 'NL.json'), os.path.join(self.site, 'data', 'bull', 'ON.json'))
        self.assertTrue(any('ON is not a published region' in x for x in self.check()))
    def test_held_jurisdiction_in_index(self):
        p = os.path.join(self.data, 'prov', 'index.json'); j = json.load(open(p)); j['list'].append({'id': 'NS', 'status': 'live', 'file': 'NS.json'}); json.dump(j, open(p, 'w'))
        self.assertTrue(any('held jurisdiction NS' in p for p in self.check()))
    def test_held_file_published(self):
        open(os.path.join(self.data, 'prov', 'PE.json'), 'w').write('[]')
        self.assertTrue(any('PE.json' in p and 'held' in p for p in self.check()))
    def test_missing_required_file(self):
        os.remove(os.path.join(self.data, 'icd9.json'))
        self.assertTrue(any('icd9.json: missing' in p for p in self.check()))
    def test_placeholder_text(self):
        open(os.path.join(self.site, 'terms.html'), 'a').write('<p>[LAWYER]</p>')
        self.assertTrue(any('[LAWYER]' in p for p in self.check()))

class CfBundle(unittest.TestCase):
    def test_patch_applies_once_and_only_to_the_install_line(self):
        src = open(os.path.join(ROOT, 'site', 'sw.js'), encoding='utf-8').read(); out = cf.patch_sw(src)
        self.assertIn('r.redirected ? new Response(await r.blob()', out); self.assertEqual(out.count('r.redirected'), 1)
    def test_fails_when_pattern_missing(self):
        with self.assertRaises(SystemExit): cf.patch_sw('nothing to patch')
    def test_build_leaves_source_untouched(self):
        d = tempfile.mkdtemp(); out = cf.build(os.path.join(ROOT, 'site'), os.path.join(d, 'out'))
        self.assertIn('redirected', open(os.path.join(out, 'sw.js')).read()); self.assertNotIn('redirected', open(os.path.join(ROOT, 'site', 'sw.js')).read())
        self.assertFalse(os.path.exists(os.path.join(out, '.nojekyll')))

class WorkflowSchedule(unittest.TestCase):
    """GitHub starts scheduled work hours late or not at all. Until 25 Dec 2026 only the hour of 6 AM on a Friday counted, and the check never ran."""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, '.github', 'workflows', 'friday-data-update.yml'), encoding='utf-8') as f: cls.wf = f.read()
        cls.code = '\n'.join(l.split(' # ')[0] for l in cls.wf.split('\n') if not l.lstrip().startswith('#'))
    def test_two_chances_every_day_at_quiet_minutes(self):
        crons = re.findall(r"cron: '([^']+)'", self.wf); self.assertEqual(len(crons), 2)
        for c in crons: self.assertRegex(c, r'^\d+ \d+ \* \* \*$'); self.assertNotIn(int(c.split()[0]), (0, 15, 30, 45), 'GitHub is busiest at these minutes')
    def test_the_log_decides_and_no_hour_or_weekday_does(self):
        self.assertIn('python3 scripts/check_log.py due --log log.json', self.code); self.assertNotIn('date +%H', self.code); self.assertNotIn('date +%u', self.code)
        self.assertIn('check_log.py record result.json --log log.json', self.code); self.assertIn('check_log.py failed --log log.json', self.code); self.assertIn(':refs/heads/check-log', self.code)
    def test_days_are_counted_in_edmonton(self):
        self.assertIn('TZ: America/Edmonton', self.code)
    def test_what_needs_a_look_is_said_and_a_check_that_gives_up_is_red(self):
        self.assertIn('one-issue.sh "Fee data check: something needs a look"', self.code); self.assertRegex(self.code, r'gave_up.*\n?.*exit 1')
        with open(os.path.join(ROOT, 'docs', 'monthly-check.md'), encoding='utf-8') as f: self.assertIn('## When something is held back', f.read())
    def test_a_pull_request_that_changes_the_data_runs_the_tests(self):
        for p in ('scripts/**', 'site/**', 'tests/pipeline/**', '.github/**'): self.assertIn(f"- '{p}'", self.code)
    def test_it_publishes_nothing_and_uses_no_stored_key(self):
        # An update goes live only after somebody has read it and merged it (docs/monthly-check.md). Until 26 Dec 2026 a step here would have
        # uploaded it to feedesk.medibrisa.com before that, had anybody ever stored a Cloudflare key in GitHub.
        for word in ('secrets.', 'CLOUDFLARE', 'wrangler', 'pages deploy', '/dispatches', 'pr merge', '\n  push:'): self.assertNotIn(word, self.wf)
        self.assertIn('one-issue.sh "Fee data check: an update is ready"', self.wf)
    def test_keepalive_reenables_the_schedule(self):
        # public repos lose scheduled workflows after 60 days without activity; every scheduled start switches this one on again
        self.assertIn('actions/workflows/friday-data-update.yml/enable', self.wf)
        self.assertIn('actions: write', self.wf)
        self.assertIn("if: github.event_name == 'schedule'", self.wf)
    def test_no_pull_request_can_push_a_waiting_check_out_of_the_line(self):
        # GitHub cancels a waiting run as soon as a newer one of the same group waits
        self.assertIn("group: fee-data-check-${{ github.event_name == 'pull_request' && github.ref || 'check' }}", self.code)
    def test_the_website_is_built_once_with_the_new_data_before_anybody_merges_it(self):
        self.assertLess(self.code.index('landing-bundle.py --out dist-landing'), self.code.index('git push -q --force origin "$branch"'))

class LandingBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.out = os.path.join(self.tmp, 'dist-landing')
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def test_root_stays_get_the_app_and_web_gets_the_full_app(self):
        lb.build(self.out)
        root = os.listdir(self.out)
        self.assertIn('index.html', root); self.assertIn('privacy.html', root); self.assertIn('web', root)
        self.assertNotIn('js', root); self.assertNotIn('css', root); self.assertNotIn('data', root)
        self.assertNotIn('manifest.webmanifest', root)
        landing = open(os.path.join(self.out, 'index.html'), encoding='utf-8').read()
        self.assertIn('Get the app', landing); self.assertIn('href="web/"', landing)
        self.assertNotIn('id="q"', landing)
        web_index = open(os.path.join(self.out, 'web', 'index.html'), encoding='utf-8').read()
        self.assertIn('id="q"', web_index)
        self.assertIn('js/web-preview.js', web_index)
        self.assertIn('css/web-preview.css', web_index)
        self.assertIn('web-preview-banner', web_index)
        self.assertIn('web-preview-gate', web_index)
        self.assertIn('js/app.js', web_index)
        self.assertLess(web_index.find('Content-Security-Policy'), web_index.find('<script'))
        self.assertIn('https://apps.apple.com/ca/app/medbilling-fee-desk/id6819118647', web_index)
        self.assertIn('https://medibrisa.com/#apps', web_index)
        self.assertIn('admin@medibrisa.com', web_index)
        self.assertNotIn("href=\"/css/", web_index)
        self.assertNotIn("src=\"/js/", web_index)
        self.assertNotIn("href=\"/data/", web_index)
        preview = open(os.path.join(self.out, 'web', 'js', 'web-preview.js'), encoding='utf-8').read()
        self.assertIn("WEB_PREVIEW_ENABLED = true", preview)
        self.assertNotIn('EXPIRES', preview)   # no end date (JF, 25 Dec 2026); tests/pipeline/test_web_stays_online.py has the rest
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'web', 'js', 'app.js')))
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'web', 'css', 'app.css')))
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'web', 'data', 'meta.json')))
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'web', 'data', 'codes.json')))
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'web', 'icons', 'icon-192.png')))
        meta = json.load(open(os.path.join(self.out, 'web', 'data', 'meta.json')))
        self.assertTrue(meta)
        sw = open(os.path.join(self.out, 'web', 'sw.js'), encoding='utf-8').read()
        self.assertIn('web-preview.js', sw)
        self.assertIn('redirected', sw)
        self.assertIn('-webpreview', sw)
        # a Medibrisa Pass opens /web/ after the preview has ended, also offline
        self.assertEqual(web_index.count('src="js/web-pass.js"'), 1); self.assertEqual(web_index.count('id="gatePass"'), 1)
        for f in ('js/web-pass.js', 'js/medibrisa-pass-verify.js'):
            self.assertIn(f"'{f}'", sw); self.assertTrue(os.path.isfile(os.path.join(self.out, 'web', f)))
        redirects = open(os.path.join(self.out, '_redirects'), encoding='utf-8').read()
        self.assertIn('/web /web/ 308', redirects)
        leaked = []
        for dirpath, _, files in os.walk(self.out):
            for name in files:
                if not name.endswith(('.html', '.js', '.css', '.webmanifest', '.md')): continue
                text = open(os.path.join(dirpath, name), encoding='utf-8').read()
                if re.search(r'\bJose\b', text) or re.search(r'jfdelara', text, re.I):
                    leaked.append(os.path.join(dirpath, name))
        self.assertEqual(leaked, [])
    def test_include_flag_omits_web_and_landing_link(self):
        prev = lb.INCLUDE_WEB_PREVIEW
        lb.INCLUDE_WEB_PREVIEW = False
        try:
            out = os.path.join(self.tmp, 'no-web'); lb.build(out)
        finally:
            lb.INCLUDE_WEB_PREVIEW = prev
        self.assertEqual(os.listdir(os.path.join(out, 'web')), ['data'])   # the phone apps still read their new fee lists there
        self.assertFalse(os.path.exists(os.path.join(out, '_redirects')))
        landing = open(os.path.join(out, 'index.html'), encoding='utf-8').read()
        self.assertIn('Get the app', landing)
        self.assertNotIn('href="web/"', landing)
        self.assertNotIn('free web version', landing)


class SourceDownloads(unittest.TestCase):
    """A source that fails for a moment is asked again; the NWT tariff lives on gnwt.ca now."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def test_alberta_files_still_missing_get_another_round_after_a_pause(self):
        ud = load('update_data', 'update-data.py'); ud.RAW = self.tmp
        man = {'somb': {'resources': [{'url': 'u/somb.pdf', 'file': 'somb.pdf'}]}, 'icd9': {'url': 'u/icd9.pdf', 'file': 'icd9.pdf'},
               'bulletins': {'items': [{'url': 'u/b1.pdf', 'file': 'b1.pdf'}, {'url': 'u/b2.pdf', 'file': 'b2.pdf'}]}}
        calls = []
        def fake_download(url, dest):
            calls.append(url); ok = not (url == 'u/b2.pdf' and calls.count(url) == 1)  # b2 answers "Internal Server Error" once
            open(dest, 'wb').write(b'%PDF-1.7' if ok else b'Internal Server Error'); return ok
        with mock.patch.object(ud, 'download', side_effect=fake_download), mock.patch.object(ud.time, 'sleep') as pause:
            ud.fetch_all(man)
        self.assertEqual(calls.count('u/b2.pdf'), 2)
        self.assertEqual(calls.count('u/b1.pdf'), 1)
        pause.assert_called_once_with(ud.RETRY_PAUSES[0])
        self.assertTrue(all(ud.is_pdf(os.path.join(self.tmp, 'bulletins', f)) for f in ('b1.pdf', 'b2.pdf')))

    def test_alberta_gives_up_after_the_last_round(self):
        ud = load('update_data', 'update-data.py'); ud.RAW = self.tmp
        man = {'somb': {'resources': []}, 'icd9': {'url': 'u/icd9.pdf', 'file': 'icd9.pdf'}, 'bulletins': {'items': []}}
        with mock.patch.object(ud, 'download', return_value=False) as dl, mock.patch.object(ud.time, 'sleep') as pause:
            ud.fetch_all(man)
        self.assertEqual(dl.call_count, 1 + len(ud.RETRY_PAUSES))
        self.assertEqual([c.args[0] for c in pause.call_args_list], list(ud.RETRY_PAUSES))

    def test_province_download_tries_again_after_a_pause(self):
        up = load('update_provinces_t', os.path.join('provinces', 'update_provinces.py'))
        dest = os.path.join(self.tmp, 'x.pdf'); tries = []
        def fake_run(cmd, **kw):
            tries.append(cmd); ok = len(tries) > 1
            open(cmd[cmd.index('-o') + 1], 'wb').write(b'%PDF-1.7' if ok else b'<html>busy</html>')
            return subprocess.CompletedProcess(cmd, 0, stdout='200' if ok else '503', stderr='')
        with mock.patch.object(up.subprocess, 'run', side_effect=fake_run), mock.patch.object(up.time, 'sleep') as pause:
            self.assertEqual(up.fetch('https://example.invalid/x.pdf', dest), dest + '.new')
        self.assertEqual(len(tries), 2); pause.assert_called_once_with(20)

    def test_province_download_that_never_works_returns_none_and_leaves_no_temp_file(self):
        up = load('update_provinces_t', os.path.join('provinces', 'update_provinces.py'))
        dest = os.path.join(self.tmp, 'x.pdf')
        def fake_run(cmd, **kw):
            open(cmd[cmd.index('-o') + 1], 'wb').write(b'<html>moved</html>')
            return subprocess.CompletedProcess(cmd, 0, stdout='200', stderr='')
        with mock.patch.object(up.subprocess, 'run', side_effect=fake_run), mock.patch.object(up.time, 'sleep'):
            self.assertIsNone(up.fetch('https://example.invalid/x.pdf', dest))
        self.assertFalse(os.path.exists(dest + '.new'))

    def test_incomplete_certificate_chain_is_completed_and_retried_at_once(self):
        up = load('update_provinces_t', os.path.join('provinces', 'update_provinces.py'))
        dest = os.path.join(self.tmp, 'sk.pdf'); tries = []
        def fake_run(cmd, **kw):
            tries.append(cmd)
            if '--cacert' not in cmd:
                return subprocess.CompletedProcess(cmd, 60, stdout='000', stderr='curl: (60) SSL certificate problem: unable to get local issuer certificate')
            open(cmd[cmd.index('-o') + 1], 'wb').write(b'%PDF-1.7'); return subprocess.CompletedProcess(cmd, 0, stdout='200', stderr='')
        with mock.patch.object(up.subprocess, 'run', side_effect=fake_run), mock.patch.object(up, 'kept_bundle', return_value=None), \
                mock.patch.object(up, 'chain_bundle', return_value='/x/ca.pem') as cb, mock.patch.object(up.time, 'sleep') as pause:
            self.assertEqual(up.fetch('https://publications.example.invalid/x.pdf', dest), dest + '.new')
        cb.assert_called_once(); pause.assert_not_called()
        self.assertEqual(len(tries), 2); self.assertIn('/x/ca.pem', tries[1])

    def _chain_fakes(self, verify_code):
        def fake_run(cmd, **kw):
            if cmd[:2] == ['openssl', 's_client']:
                return subprocess.CompletedProcess(cmd, 0, stdout='-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n', stderr='')
            if cmd[:2] == ['openssl', 'x509'] and '-text' in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout='Authority Information Access:\n    CA Issuers - URI:http://ca.example.invalid/issuer.crt\n', stderr='')
            if cmd[0] == 'curl':
                return subprocess.CompletedProcess(cmd, 0, stdout=b'\x30\x82der', stderr=b'')
            if cmd[:2] == ['openssl', 'x509']:
                return subprocess.CompletedProcess(cmd, 0, stdout=b'-----BEGIN CERTIFICATE-----\nISSUER\n-----END CERTIFICATE-----\n', stderr=b'')
            if cmd[:2] == ['openssl', 'verify']:
                return subprocess.CompletedProcess(cmd, verify_code, stdout=b'', stderr=b'')
            raise AssertionError(cmd)
        return fake_run

    def test_chain_bundle_adds_an_issuer_that_chains_to_a_trusted_root(self):
        up = load('update_provinces_t', os.path.join('provinces', 'update_provinces.py'))
        roots = os.path.join(self.tmp, 'roots.pem'); open(roots, 'wb').write(b'ROOTS\n')
        with mock.patch.object(up, 'SYSTEM_CA_FILES', (roots,)), mock.patch.object(up.subprocess, 'run', side_effect=self._chain_fakes(0)):
            bundle = up.chain_bundle('https://publications.example.invalid/x.pdf')
        self.assertIsNotNone(bundle); self.addCleanup(os.remove, bundle)
        data = open(bundle, 'rb').read()
        self.assertTrue(data.startswith(b'ROOTS')); self.assertIn(b'ISSUER', data)

    def test_chain_bundle_refuses_an_issuer_no_trusted_root_vouches_for(self):
        up = load('update_provinces_t', os.path.join('provinces', 'update_provinces.py'))
        roots = os.path.join(self.tmp, 'roots.pem'); open(roots, 'wb').write(b'ROOTS\n')
        with mock.patch.object(up, 'SYSTEM_CA_FILES', (roots,)), mock.patch.object(up.subprocess, 'run', side_effect=self._chain_fakes(2)):
            self.assertIsNone(up.chain_bundle('https://publications.example.invalid/x.pdf'))

    def test_spotcheck_page_text_does_not_glue_the_form_feed_to_the_last_value(self):
        sc = load('spotcheck_t', os.path.join('provinces', 'spotcheck.py'))
        out = '81006 - Operative delivery ...... 55.54 558.10 5\f'
        with mock.patch.object(sc.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, stdout=out, stderr='')):
            text = sc.page_text('x.pdf', 194)
        self.assertNotIn('\f', text)
        self.assertIn(' 5 ', ' ' + ' '.join(text.split('\n')) + ' ')

    def test_nwt_tariff_comes_from_gnwt(self):
        up = load('update_provinces_t', os.path.join('provinces', 'update_provinces.py'))
        self.assertTrue(up.SOURCES['NT']['url'].startswith('https://gnwt.ca/'))
        for f in ('update_provinces.py', 'build_prov.py'):
            src = open(os.path.join(ROOT, 'scripts', 'provinces', f), encoding='utf-8').read()
            self.assertNotIn("'https://www.hss.gov.nt.ca", src, f)


class AlbertaModifiers(unittest.TestCase):
    """The 16 Nov 2026 definitions print "E/M H1" and "E/M H2" with a space. The reader took them for wrapped text, so the update of
    25 Dec 2026 lost both modifiers and pasted their wording into the code above, DERMH2."""
    PAGE = '\n'.join([
        ' ' * 17 + 'LEVL    LEVEL - (Implicit) - Calculates the rate payable for consecutive hospital',
        ' ' * 25 + 'days. The Calls field and the HOSPITAL ADMISSION DATE must be entered.',
        ' ' * 25 + 'DERMH2     DERMATOLOGY HD2 - (Implicit) - Combination of LEVL HD2 (8 and subsequent',
        ' ' * 36 + 'days) and skill Dermatology.',
        ' ' * 25 + 'E/M   H1   ENDOCRINOLOGY/METABOLISM HD1 - (Implicit) - Combination of LEVL HD1',
        ' ' * 36 + '(1-7 days) and skill Endocrinology/Metabolism.',
        ' ' * 25 + 'E/M   H2   ENDOCRINOLOGY/METABOLISM HD2 - (Implicit) - Combination of LEVL HD2 (8 and',
        ' ' * 36 + 'subsequent days) and skill Endocrinology/Metabolism.']) + '\f' + '\n'.join([
        ' ' * 25 + 'HD1        1 - 7 days - (Implicit)',
        ' ' * 17 + 'SKLL    SKILL - (Implicit)',
        ' ' * 25 + 'E/M        ENDOCRINOLOGY/METABOLISM - (Implicit)'])

    def test_codes_printed_with_a_space_are_codes(self):
        ud = load('update_data', 'update-data.py'); levl, skll = ud.parse_modifiers(self.PAGE)
        self.assertEqual([c['code'] for c in levl['codes']], ['DERMH2', 'E/M H1', 'E/M H2', 'HD1'])
        self.assertEqual(levl['codes'][0]['text'], 'DERMATOLOGY HD2 - (Implicit) - Combination of LEVL HD2 (8 and subsequent days) and skill Dermatology.')
        self.assertTrue(levl['codes'][1]['text'].startswith('ENDOCRINOLOGY/METABOLISM HD1 - '))
        self.assertEqual([c['code'] for c in skll['codes']], ['E/M'])
        self.assertEqual([c.get('page', levl['page']) for c in levl['codes']], [1, 1, 1, 2])  # HD1 is on the page after its type

    def test_price_list_row_with_a_space_in_the_code(self):
        ud = load('update_data', 'update-data.py'); cur = {'mods': []}
        ud.add_mod(cur, 'LEVL E/M H1       Replace Base                  78.05')
        ud.add_mod(cur, 'SKLL E/M          Replace Base                 169.55')
        self.assertEqual([(m['type'], m['code'], m['action'], m['amount']) for m in cur['mods']],
                         [('LEVL', 'E/M H1', 'Replace Base', '78.05'), ('SKLL', 'E/M', 'Replace Base', '169.55')])

    def test_every_modifier_in_the_price_list_is_defined(self):
        data = lambda n: json.load(open(os.path.join(ROOT, 'site', 'data', n), encoding='utf-8'))
        used = {(m[0], m[1]) for c in data('codes.json') for m in c.get('mods') or []} | {('SKLL', s) for c in data('codes.json') for s in c.get('skill') or {}}
        self.assertEqual(sorted(used - {(c['t'], c['c']) for c in data('modifier-search.json')['codes']}), [])
        self.assertEqual(sorted(used - {(t['type'], c['code']) for t in data('modifiers.json') for c in t['codes']}), [])

    def test_no_definition_holds_a_second_one(self):
        for t in json.load(open(os.path.join(ROOT, 'site', 'data', 'modifiers.json'), encoding='utf-8')):
            for c in t['codes']: self.assertLessEqual(len(re.findall(r'\((?:Implicit|Explicit)\)', c['text'])), 1, f"{t['type']} {c['code']}")

class NewfoundlandTelemedicine(unittest.TestCase):
    """Telemedicine codes (501 and up) have a rate per specialty, printed on pages C-31 to C-48 of the MCP schedule. The app picks a
    code's row by the chosen specialty's section, so a telemedicine row outside its specialty's section shows another specialty's fee."""
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('nl', os.path.join(ROOT, 'scripts', 'provinces', 'nl.py')); cls.nl = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.nl)
        cls.D = json.load(open(os.path.join(dp.DATA, 'prov', 'NL.json'), encoding='utf-8'))
    def rate(self, code, specialty):
        """The row the app shows for a chosen specialty: the first one in that specialty's section (pickRow in site/js/app.js)."""
        D = self.D; return next((r['f'] for r in D['rows'] if r['c'] == code and D['secs'][r['s']] == self.nl.VISITS + specialty), None)
    @quoted.from_document(*quoted.NEWFOUNDLAND)
    def test_each_specialty_gets_its_own_rate(self):
        for sp, consult, reassess in (('Dermatology', 91.52, 41.70), ('Obstetrics and Gynecology and Gynecological Oncology', 87.50, 41.00),
                                      ('Internal Medicine', 150.82, 66.91), ('Urology', 84.86, 40.00), ('Psychiatry', 250.00, 67.45), ('Orthopaedic Surgery', 90.74, 40.11)):
            self.assertEqual((self.rate('501', sp), self.rate('502', sp)), (consult, reassess), sp)
        self.assertEqual(self.rate('502', 'Family Medicine'), 32.20); self.assertIsNone(self.rate('501', 'Family Medicine'))
    def test_no_telemedicine_row_is_left_in_a_shared_section(self):
        self.assertNotIn(self.nl.TELEMED, self.D['secs'])
        skills = {k['code'] for k in self.D['meta']['skills']}
        self.assertTrue(all(self.nl.VISITS + sp in skills for sp in self.nl.TELEMED_SPEC.values()))
    def test_no_code_has_two_amounts_in_one_section(self):
        # the app can only tell a code's rows apart by section: two amounts in one section would hide one of them
        seen = {}
        for r in self.D['rows']: seen.setdefault((r['c'], r['s']), set()).add(json.dumps([r.get(k) for k in ('f', 'fp', 'sp', 'as', 'an')]))
        self.assertEqual([k for k, v in seen.items() if len(v) > 1], [])
    def test_second_heading_keeps_the_specialty_and_an_unknown_one_stops_the_build(self):
        t, v = self.nl.TELEMED, self.nl.VISITS
        rows = [{'c': '101', 'd': 'Consultation', 's': v + 'Psychiatry', 'h': 'Office', 'p': 1}, {'c': '501', 'd': 'Consultation', 's': t, 'h': 'PSYCHIATRY', 'p': 2}, {'c': '505', 'd': 'Individual', 's': t, 'h': 'Psychotherapy', 'p': 2}]
        out = self.nl.telemedicine(rows)
        self.assertEqual([(r['s'], r['h']) for r in out[1:]], [(v + 'Psychiatry', 'Telemedicine – PSYCHIATRY'), (v + 'Psychiatry', 'Telemedicine – PSYCHIATRY – Psychotherapy')])
        self.assertEqual((out[1]['d'], out[1]['o']), ('Consultation (telemedicine)', 'Consultation'))
        with self.assertRaises(SystemExit): self.nl.telemedicine([{'c': '501', 'd': 'Consultation', 's': t, 'h': 'PODIATRY', 'p': 2}])

if __name__ == '__main__': unittest.main()
