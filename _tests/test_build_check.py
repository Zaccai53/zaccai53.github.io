import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from check_build import check_build, main


class BuildCheckTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name); self.root = self.directory / 'build'; self.root.mkdir()
        self.write('assets/js/theme-init.js', 'window.theme=true;')
        self.write('assets/js/site.js', 'window.site=true;')

    def write(self, path, text):
        target = self.root / path; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8'); return target

    def page(self, path, body='', theme='<script src="/assets/js/theme-init.js"></script>'):
        return self.write(path, theme + body)

    def test_valid_directories_encoded_paths_queries_and_html_svg_anchors(self):
        self.page('index.html', '<a href="/notes/?x=1#heading">note</a><a href="%E4%B8%AD.txt">text</a><svg><use xlink:href="/icons.svg#mark"></use></svg>')
        self.page('notes/index.html', '<h2 id="heading">Title</h2><a href="../#legacy">back</a>')
        with (self.root / 'index.html').open('a', encoding='utf-8') as file: file.write('<a name="legacy"></a>')
        self.write('中.txt', 'content'); self.write('icons.svg', '<svg><symbol id="mark"></symbol></svg>')
        self.assertEqual(check_build(self.root)['issues'], [])

    def test_missing_files_are_rejected(self):
        self.page('index.html', '<img src="missing.png">')
        self.assertTrue(any(i['problem'] == 'missing file' for i in check_build(self.root)['issues']))

    def test_missing_html_and_svg_anchors_are_rejected(self):
        self.page('index.html', '<a href="#absent">bad</a><use xlink:href="icons.svg#absent"></use>')
        self.write('icons.svg', '<svg><symbol id="present"></symbol></svg>')
        self.assertEqual(sum(i['problem'] == 'missing anchor' for i in check_build(self.root)['issues']), 2)

    def test_references_cannot_escape_the_generated_directory(self):
        (self.directory / 'outside.txt').write_text('outside')
        self.page('index.html', '<a href="../outside.txt">bad</a>')
        self.assertTrue(any('leaves build' in i['problem'] for i in check_build(self.root)['issues']))

    def test_theme_script_must_be_local_single_and_blocking(self):
        for theme in ['<script type="module" src="/assets/js/theme-init.js"></script>', '', '<script async src="/assets/js/theme-init.js"></script>', '<script defer src="/assets/js/theme-init.js"></script>', '<script src="https://external.invalid/theme-init.js"></script>', '<script src="/assets/js/theme-init.js"></script>' * 2]:
            with self.subTest(theme=theme):
                self.page('index.html', theme=theme)
                self.assertFalse(check_build(self.root)['blockingThemeScriptPerPage'])

    def test_own_origin_is_checked_and_external_links_are_not_fetched(self):
        self.page('index.html', '<a href="https://site.invalid/missing/">own</a><a href="https://external.invalid/absent">external</a>')
        report = check_build(self.root, site_url='https://site.invalid')
        self.assertEqual(len(report['issues']), 1); self.assertEqual(report['issues'][0]['reference'], 'https://site.invalid/missing/')

    def test_malformed_urls_fail_and_an_empty_build_is_not_success(self):
        self.assertTrue(check_build(self.root)['issues'])
        self.page('index.html', '<a href="http://[">invalid</a>')
        self.assertTrue(check_build(self.root)['issues'])

    def test_generated_scripts_are_compared_with_the_source(self):
        self.page('index.html'); source = self.directory / 'source'
        for relative in ['assets/js/theme-init.js', 'assets/js/site.js']:
            target = source / relative; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes((self.root / relative).read_bytes())
        self.assertTrue(check_build(self.root, source)['scriptsMatchSource'])
        self.write('assets/js/site.js', 'different;')
        self.assertFalse(check_build(self.root, source)['scriptsMatchSource'])

    def test_cli_reports_failure_and_success_without_a_server(self):
        report = self.directory / 'report.json'
        with contextlib.redirect_stdout(io.StringIO()): code = main([str(self.root), '--report', str(report)])
        self.assertEqual(code, 1); self.assertTrue(json.loads(report.read_text())['issues'])
        self.page('index.html')
        with contextlib.redirect_stdout(io.StringIO()): code = main([str(self.root)])
        self.assertEqual(code, 0)

    def test_nonexecuting_script_types_and_legacy_filters_are_rejected(self):
        variants = ['type="application/json"', 'type="application/ld+json"', 'type="text/plain"',
                    'type="text/javascript; charset=utf-8"', 'nomodule', 'language="VBScript"',
                    'type=" \t"', 'for="document" event="onload"', 'for="window" event="onclick"',
                    'type="importmap"', 'type="speculationrules"', 'type="json"']
        for attributes in variants:
            with self.subTest(attributes=attributes):
                self.page('index.html', theme=f'<script src="/assets/js/theme-init.js" {attributes}></script>')
                self.assertFalse(check_build(self.root)['blockingThemeScriptPerPage'])

    def test_classic_script_types_keep_legacy_and_empty_type_compatibility(self):
        variants = ['', 'type=""', 'type="text/javascript"', 'type="application/javascript"',
                    'type=" \tTEXT/JAVASCRIPT \n"', 'type="" language="VBScript"',
                    'language="javascript1.5"', 'type="application/x-ecmascript"',
                    'type="text/livescript"', 'for=" WINDOW " event=" onload() "']
        for attributes in variants:
            with self.subTest(attributes=attributes):
                self.page('index.html', theme=f'<script src="/assets/js/theme-init.js" {attributes}></script>')
                self.assertEqual(check_build(self.root)['issues'], [])

    def test_duplicate_attributes_use_the_first_value_as_the_browser_does(self):
        variants = [
            ('src="/assets/js/theme-init.js" type="application/json" type="text/javascript"', False),
            ('src="/assets/js/theme-init.js" type="text/javascript" type="application/json"', True),
            ('src="/other.js" src="/assets/js/theme-init.js"', False),
        ]
        self.write('other.js', '// not the theme initializer')
        for attributes, expected in variants:
            with self.subTest(attributes=attributes):
                self.page('index.html', theme=f'<script {attributes}></script>')
                self.assertEqual(check_build(self.root)['blockingThemeScriptPerPage'], expected)
