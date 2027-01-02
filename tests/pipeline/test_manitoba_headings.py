"""Manitoba: the heading a tariff stands below. The manual shows the rank of a heading by its size and weight of type, which `pdftotext` does not say, so 1,251 of 4,680
lines stood below no heading, 1,821 only below the last of two or three (2785, "Resection", did not say of what) and 56 below one that had ended before them (6268, two
coronary arteries, and 2536, removal of an embolus from the lungs). mb_heads.py reads the type. Codes and amounts are not touched, and 28 names say now what they are about."""
import collections, importlib.util, json, os, re, sys, types, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quoted   # noqa: E402
spec = importlib.util.spec_from_file_location('mb', os.path.join(ROOT, 'scripts', 'provinces', 'mb.py')); mb = importlib.util.module_from_spec(spec); spec.loader.exec_module(mb)
heads = mb.mb_heads
with open(os.path.join(ROOT, 'site', 'data', 'prov', 'MB.json'), encoding='utf-8') as f: MB = json.load(f)
ROWS = [r for r in MB['rows'] if not MB['subs'][r['h']].startswith('Section C')]              # Section C, Anesthesia, has names of its own: mb.section_c()
BY = collections.defaultdict(list)
for r in ROWS: BY[r['c']].append(r)

class TheApp(unittest.TestCase):
    @quoted.from_document(*quoted.MANITOBA)
    def test_headings_as_read_on_the_pages(self):
        for code, place in {
            '2785': 'Tongue › Resection', '3300': 'Rectum › Resection › Local Removal', '4907': 'Thyroid › Investigation', '0171': 'Cutaneous Procedures › Investigation', '0441': 'Investigation',
            '1118': 'Spine › Fusion-Cervical › Posterior Fusion', '0645': 'Spine › Anterior Instrumentation › Dorsal', '1182': 'Joints › Arthroplasty › Elbow Arthroplasty', '1033': 'Arthroscopic Procedures › Shoulder',
            '5352': 'Peripheral Nerves, Other Extracranial Nerves And Ganglia › Brachial Plexus', '4844': 'Obstetrical Benefits › Management Of Complications Of Third And Fourth Stages Of Labor',
            '7126': 'Special Procedures—Angiography › Supervision & Interpretation › Aortograms', '7525': 'Magnetic Resonance Imaging Services › Complex Spine (2 Or More Non-Adjoining Segments)',
            '9915': 'Diagnostic Isotope Procedures › Positron Emission Tomography (PET)', '7213': 'Therapeutic Isotope Procedures', '8879': 'Pediatric Oximetry Studies', '9743': 'Echocardiography',
            '2387': 'Extra Corporeal Membrane Oxygenation (ECMO)', '8904': 'Active Immunizing Agents', '5329': 'Nerve Blocks › Epidural Blocks', '5307': 'Nerve Blocks'}.items():
            self.assertEqual({MB['subs'][r['h']] for r in BY[code]}, {place}, code)

    @quoted.from_document(*quoted.MANITOBA)
    def test_a_heading_ends_where_other_tariffs_begin(self):
        # the tariff below the heading, then one that is printed after it without a heading of its own and is about something else
        for within, heading, after, place in (
            ('3940', 'Bladder › Cystoscopy Therapeutic', '3952', 'Bladder'), ('4006', 'Urethra › Urethroscopy Therapeutic', '3971', 'Urethra'), ('4125', 'Penis › Hypospadias', '4133', 'Penis'),
            ('6260', 'Angiography › Angiocardiograms', '6267', 'Angiography'), ('6150', 'Interventional Radiology › Percutaneous Transrenal Operative Procedures For Drainage In Non-Stone Cases', '6173', 'Interventional Radiology'),
            ('1505', 'Joints › Arthroplasty › Foot and Ankle Arthroplasty', '1163', 'Joints › Arthroplasty'), ('2387', 'Extra Corporeal Membrane Oxygenation (ECMO)', '2302', ''), ('7525', MB['subs'][BY['7525'][0]['h']], '7528', 'Magnetic Resonance Imaging Services')):
            self.assertEqual([{MB['subs'][r['h']] for r in BY[c]} for c in (within, after)], [{heading}, {place}], after)

    def test_nearly_every_tariff_has_a_heading(self):
        self.assertLess(sum(not MB['subs'][r['h']] for r in ROWS), 100)

    def test_no_name_carries_a_heading_that_has_ended(self):
        capitals = {heads.letters(h) for s in MB['subs'] for h in s.split(' › ')}
        self.assertEqual([(r['c'], u) for r in ROWS for u in r.get('u', '').split(' › ') if heads.letters(u) in capitals and heads.letters(u) not in heads.letters(MB['subs'][r['h']])], [])

    def test_no_name_begins_in_the_middle(self):
        self.assertEqual([(r['c'], r['d']) for r in ROWS if re.match(r'(?:More|Greater) than|On (?:two|three)\b|For each additional|For (?:two|three) \(\d\) examinations|With\b|This tariff', r['d'])], [])

    @quoted.from_document(*quoted.MANITOBA)
    def test_names_that_said_too_little_or_carried_the_name_of_the_group_above(self):
        for code, name in {'2565': 'Cardio-respiratory resuscitation including cardiac arrest, for each additional fifteen (15) minute period or portion thereof', '0642': 'Spine, more than five (5) vertebrae',
                           '1143': 'Hand and Wrist Arthroplasty — Wrist', '1144': 'Hand and Wrist Arthroplasty — Finger, one (1) joint', '1153': 'Foot and Ankle Arthroplasty — Toe, one (1) joint (50% for each additional)',
                           '1046': 'Injection Tendon Sheath, Ligaments — Single injections', '4006': 'Urethroscopy therapeutic — With fulguration of posterior urethra', '7528': '3D Workstation review (applies to MRI schedule)',
                           '7148': 'Selective angiograms — For two (2) examinations done on same patient, on same day', '2611': 'Chemical/Biological Intravenous Cancer Therapy — This tariff applies to either of the following clinical circumstances:'}.items():
            self.assertEqual({r['d'] for r in BY[code]}, {name}, code)
        self.assertEqual(BY['5640'][0]['d'], 'Removal of vitreous body by posterior or anterior approach, with preretinal membrane peeling, add to 5624')
        self.assertRegex(BY['1131'][0]['d'], r'^Anterior Release—includes discectomy .+ — greater than six \(6\) intervertebral disc spaces'); self.assertTrue(BY['1131'][0]['o'].startswith('Greater than six'))
        self.assertRegex(BY['1145'][0]['d'], r'^Hand and Wrist Arthroplasty — Finger, four \(4\) fingers'); self.assertRegex(BY['5483'][0]['d'], r'^Anterior Open Globe .+ sclera, complex, stellate laceration')
        self.assertEqual({r['d'].split(' (i.e.')[0] for r in BY['6268']}, {'Percutaneous transluminal balloon coronary angioplasty including angiography with or without pressure measurements, on two (2) coronary arteries'})

def page(*lines):
    """A printed page made by hand: '14 PENIS' (capitals of 14 points, bold), '11 Knee' (bold), '11i Knee' (bold italics), 'i a note', '. ordinary words', '1234 a tariff'. The first line names the section."""
    out = []
    for y, l in enumerate(lines):
        kind, text = l.split(' ', 1) if y else ('9', l)
        size = int(re.sub(r'\D', '', kind) or 10) if len(kind) < 4 else 10
        out.append({'y': y * 20, 'x': 54, 'size': size, 'bold': kind not in ('i', '.') and len(kind) < 4 and y > 0, 'italic': kind.endswith('i'), 'text': l if len(kind) > 3 else text})
    return out

class TheReader(unittest.TestCase):
    """mb_heads.place() with pages made by hand and a table of its own."""
    def places(self, table, *pages, **names):
        rows = [{'c': l['text'][:4], 'd': names.get('t' + l['text'][:4], l['text'][5:]), 'p': n, **({'u': names['u' + l['text'][:4]]} if 'u' + l['text'][:4] in names else {})}
                for n, p in enumerate(pages, 1) for l in p if re.match(r'\d{4} ', l['text']) and not l['italic']]
        with mock.patch.object(heads, 'PLACES', '\n'.join(table)): lost = heads.place(rows, list(pages))
        return {r['c']: r['h'] for r in rows}, lost

    def test_a_heading_holds_until_one_of_its_size_or_larger_also_over_the_page(self):
        got, lost = self.places([], page('Digestive System', '16 DIGESTIVE SYSTEM', '1000 a', '14 LIPS', '12 INCISION', '1001 b', '12 RESECTION', '1002 c'), page('Digestive System', '1003 d', '14 TONGUE', '1004 e', '12 INCISION', '1005 f'))
        self.assertEqual(got, {'1000': '', '1001': 'Lips › Incision', '1002': 'Lips › Resection', '1003': 'Lips › Resection', '1004': 'Tongue', '1005': 'Tongue › Incision'}); self.assertEqual(lost, [])

    def test_a_new_section_begins_without_a_heading(self):
        got, _ = self.places([], page('Breast', '14 RESECTION', '1000 a'), page('Urinary System', '1001 b')); self.assertEqual(got, {'1000': 'Resection', '1001': ''})

    def test_a_reference_is_no_heading_but_ends_the_one_above(self):
        got, _ = self.places([], page('Cardiovascular System', '14 VEINS', '1000 a', '14 ANGIOGRAPHY—SEE ANGIOGRAPHY', '1001 b', '14 SPINE', '1002 c', '11 Excision of joint – See Arthroplasty', '1003 d',
                                      '14 CHEMOTHERAPY (COMMUNITY NETWORK—SEE TARIFF 8409)', '1004 e'))
        self.assertEqual(got, {'1000': 'Veins', '1001': '', '1002': 'Spine', '1003': 'Spine', '1004': 'Chemotherapy (Community Network—See Tariff 8409)'})

    def test_a_heading_of_two_lines(self):
        got, _ = self.places([], page('X', '12 PROCEDURES FOR DRAINAGE', '1000 a')); self.assertEqual(got['1000'], 'Procedures For Drainage')
        two = page('X', '12 PROCEDURES FOR DRAINAGE', '12 IN NON-STONE CASES', '1000 a'); two[2]['y'] = two[1]['y'] + 14; two[3]['y'] = two[2]['y'] + 14
        self.assertEqual(self.places([], two)[0], {'1000': 'Procedures For Drainage In Non-Stone Cases'})

    def test_the_smallest_headings(self):
        got, _ = self.places([], page('X', '12 ARTHROPLASTY', '11 Elbow Arthroplasty', '1000 a', '11 Knee Arthroplasty', 'i Note: for one knee', '1001 b', '1002 Unlisted or Unusually Complicated', '1003 c', '11 By Report', '1004 d'))
        self.assertEqual(got, {'1000': 'Arthroplasty › Elbow Arthroplasty', '1001': 'Arthroplasty › Knee Arthroplasty', '1002': 'Arthroplasty', '1003': 'Arthroplasty', '1004': 'Arthroplasty'})
        # bold words with a paragraph after them, and a heading that is a part of the name already
        got, _ = self.places([], page('X', '12 ARTHROPLASTY', '11 General rules', '. one line of text', '. and another one', '1000 a', '11 Hand Arthroplasty', '1001 wrist'), u1001='Hand Arthroplasty'); self.assertEqual(got, {'1000': 'Arthroplasty', '1001': 'Arthroplasty'})
        # ... unless the table wants it, for a tariff further down that does not say it
        got, _ = self.places(['# X', 'Epidural Blocks = ^ › *!'], page('X', '12 NERVE BLOCKS', '11 Epidural Blocks', '1000 lumbar', '1001 Multiple site injections', '11 Facet Blocks', '1002 cervical'), u1000='Epidural Blocks', u1002='Facet Blocks')
        self.assertEqual(got, {'1000': 'Nerve Blocks › Epidural Blocks', '1001': 'Nerve Blocks › Epidural Blocks', '1002': 'Nerve Blocks'})

    def test_a_number_in_a_note_is_no_tariff(self):
        got, lost = self.places([], page('X', '14 VEINS', '1000 a', 'i 1001 or 1002 may not be claimed', '14 ARTERIES', '1001 b')); self.assertEqual((got, lost), ({'1000': 'Veins', '1001': 'Arteries'}, []))

    def test_the_table_puts_a_heading_in_its_place(self):
        table = ['# X', 'Posterior Fusion = Spine › Fusion-Cervical › *', 'Nerve Blocks = *', 'Hand = Nerve Blocks', 'Graft = ^ › Revisions › *', 'Procedures$ = Radiology › *']
        got, lost = self.places(table, page('X', '14 SPINE', '12 POSTERIOR FUSION', '1000 a', '12 NERVE BLOCKS', '1001 b', '11 Hand Surgery', '1002 c', '14 FISTULA', '12 GRAFT FISTULA', '1003 d', '14 PROCEDURES', '1004 e', '14 PROCEDURES TWO', '1005 f'))
        self.assertEqual(got, {'1000': 'Spine › Fusion-Cervical › Posterior Fusion', '1001': 'Nerve Blocks', '1002': 'Nerve Blocks', '1003': 'Fistula › Revisions › Graft Fistula', '1004': 'Radiology › Procedures', '1005': 'Procedures Two'})
        self.assertEqual(lost, [])

    def test_the_table_ends_a_heading_before_a_tariff(self):
        got, lost = self.places(['# X', 'Hypospadias < 1002'], page('X', '14 PENIS', '12 HYPOSPADIAS', '1001 a', '1002 b', '1003 c')); self.assertEqual((got, lost), ({'1001': 'Penis › Hypospadias', '1002': 'Penis', '1003': 'Penis'}, []))

    def test_what_is_not_found_is_reported_and_stops_nothing(self):
        _, lost = self.places(['# X', 'Tongue = *', 'Lips < 1000', '# Y', 'Lips = *'], page('X', '14 LIP', '1000 a'))
        self.assertEqual(lost, ['MB: mb_heads.py: nothing found in X for "Tongue = *"', 'MB: mb_heads.py: nothing found in X for "Lips < 1000"', 'MB: mb_heads.py: nothing found in Y for "Lips = *"'])
        p = page('X', '14 LIP', '1000 a', '14 TONGUE', '1001 b'); rows = [{'c': c, 'd': '', 'p': 1} for c in ('0999', '1000', '1001', '1002')]
        with mock.patch.object(heads, 'PLACES', '# X'): lost = heads.place(rows, [p])
        self.assertEqual([r['h'] for r in rows], ['Lip', 'Lip', 'Tongue', 'Tongue'])
        self.assertEqual(lost, ['MB: mb_heads.py: 0999 was not found in its place on page 1: is "Lip" its heading?', 'MB: mb_heads.py: 1002 was not found in its place on page 1: is "Tongue" its heading?'])

    def test_lines_are_put_together_from_their_pieces(self):
        xml = ('<page number="1"><fontspec id="0" size="14" family="x"/><fontspec id="1" size="11" family="x"/><fontspec id="2" size="10" family="x"/>'
               '<text top="40" left="54" width="9" height="16" font="0"><b>P</b></text><text top="43" left="63" width="40" height="13" font="1"><b>ENIS &amp; URETHRA</b></text>'
               '<text top="70" left="90" width="99" height="12" font="2">Biopsy</text><text top="70" left="54" width="30" height="12" font="2">4111* </text><text top="90" left="54" width="99" height="12" font="2"><i>Note: once</i></text></page>')
        with mock.patch.object(heads.subprocess, 'run', return_value=types.SimpleNamespace(stdout=xml.encode())): pages = heads.lines('x.pdf')
        self.assertEqual([(l['text'], l['size'], l['bold'], l['italic'], l['x']) for l in pages[0]], [('PENIS & URETHRA', 14, True, False, 54), ('4111* Biopsy', 10, False, False, 54), ('Note: once', 10, False, True, 54)])
        self.assertEqual(heads.types(pages), [({'PENISURETHRA'}, {'NOTEONCE'})])

    def test_raised_letters_belong_to_the_number_in_front_of_them(self):      # "1st" in a note of January 2027: its "st" is printed one point higher than the "1", not on one edge with it
        for top in (238, 239, 240):
            xml = ('<page number="1"><fontspec id="0" size="10" family="x"/><fontspec id="1" size="6" family="x"/><text top="226" left="90" width="99" height="11" font="0">Add-on procedures:</text>'
                   f'<text top="239" left="90" width="20" height="11" font="0">a. 1</text><text top="{top}" left="110" width="5" height="7" font="1">st</text><text top="239" left="115" width="99" height="11" font="0"> 2571 paid at 100%</text></page>')
            with mock.patch.object(heads.subprocess, 'run', return_value=types.SimpleNamespace(stdout=xml.encode())): self.assertEqual([l['text'] for l in heads.lines('x.pdf')[0]], ['Add-on procedures:', 'a. 1st 2571 paid at 100%'], top)

    def test_a_heading_as_the_app_shows_it(self):
        for printed, shown in (('TRUNK, ARMS, LEGS UNIT VALUE', 'Trunk, Arms, Legs'), ('ALIF OR PLIF', 'ALIF Or PLIF'), ('Alif-(anteriorlumbar interbody fusion)', 'Alif-(anteriorlumbar interbody fusion)'), ('NOSE:', 'Nose')):
            self.assertEqual(heads.shown(printed), shown)

class TheNames(unittest.TestCase):
    """mb.parse() with a page made by hand: lines at the margin, or further right for a tariff that goes on from the one above."""
    def names(self, text, bold=(), italic=()):
        text = '\f'.join(['x'] * 41 + ['Visits/Examinations—Paediatrics (02)\n' + text + '\nA-1     April 1, 2026'])
        codes = [(m[2], 90 if m[4][0].islower() else 60) for m in map(mb.CODE.match, text.split('\n')) if m]
        types = [(set(), set())] * 41 + [({heads.letters(b) for b in bold}, {heads.letters(i) for i in italic})]
        return [(r['c'], r['d'], r.get('o')) for r in mb.parse(text, [[]] * 41 + [[{'c': c, 'x': x, 'cols': {'f': '1.00'}} for c, x in codes]], types)]
    def line(self, code, words, dots=' ........... 1.00'): return f'    {code}    {words}{dots}'

    def test_a_tariff_that_goes_on_from_the_one_above(self):
        got = self.names('\n'.join([self.line('1000', 'Spine, two (2) vertebrae'), self.line('1001', 'three (3) to five (5) vertebrae'), self.line('1002', 'More than five (5) vertebrae'), self.line('1003', 'More than 19 sq. cm')]))
        self.assertEqual(got, [('1000', 'Spine, two (2) vertebrae', None), ('1001', 'Spine, three (3) to five (5) vertebrae', 'three (3) to five (5) vertebrae'), ('1002', 'Spine, more than five (5) vertebrae', 'More than five (5) vertebrae'), ('1003', 'More than 19 sq. cm', None)])

    def test_a_heading_in_bold_ends_the_note_above_it(self):
        page = '\n'.join(['    Knee Arthroplasty', self.line('1000', 'Hip'), '             Note: 1) once a day', '                    and never at night', '                              Hand Arthroplasty', self.line('1001', 'Wrist')])
        self.assertEqual(self.names(page)[1][1], 'Knee Arthroplasty — Wrist'); self.assertEqual(self.names(page, bold=['Hand Arthroplasty'])[1][1], 'Hand Arthroplasty — Wrist')

    def test_a_line_in_italics_is_no_heading(self):
        page = '\n'.join(['    Cancer Therapy', self.line('1000', 'This tariff applies to:'), '                1) a single agent', '                Other agents', self.line('1001', 'This tariff applies to:')])
        self.assertEqual([d for _, d, _ in self.names(page, bold=['Cancer Therapy'], italic=['1) a single agent', 'Other agents'])], ['Cancer Therapy — This tariff applies to:'] * 2)

if __name__ == '__main__': unittest.main()
