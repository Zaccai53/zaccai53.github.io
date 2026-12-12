"""The exporter is deliberately limited to this site's trusted build."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('offline_export', ROOT / '_tools/export_offline.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class OfflineExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.build = self.root / 'build'
        self.build.mkdir()
        self.output = self.root / 'offline'
        for name in exporter.ASSETS:
            dest = self.build / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, dest)
        self.write('index.html', '''<!DOCTYPE html><html><head>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">
<link rel="stylesheet" href="/assets/css/main.css">
<link rel="icon" href="/favicon.svg">
<link rel="alternate" type="application/atom+xml" href="/feed.xml">
<script src="/assets/js/theme-init.js"></script></head><body>
<a href="/nested/">Read</a><a href="/feed.xml">Subscribe</a>
<a href="https://example.org/read?q=1&amp;x=2">External</a>
<script src="/assets/js/site.js" defer></script></body></html>''')
        self.write('nested/index.html', '<!DOCTYPE html><h1 id="中文">A &amp; B</h1><a href="/#home">Home</a>')
        self.write('index.html', self.read('index.html').replace('<body>', '<body id="home">'))
        self.write('feed.xml', '<feed/>')

    def write(self, name, text):
        path = self.build / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def read(self, name):
        return (self.build / name).read_text(encoding='utf-8')

    def add(self, html):
        self.write('index.html', self.read('index.html') + html)

    def rejected(self):
        with self.assertRaises((exporter.ExportError, UnicodeError)):
            exporter.export_offline(self.build, self.output)
        self.assertFalse(self.output.exists())

    def test_real_links_assets_fonts_feed_and_movable_manifest(self):
        original = {str(p.relative_to(self.build)): p.read_bytes() for p in self.build.rglob('*') if p.is_file()}
        manifest = exporter.export_offline(self.build, self.output)
        self.assertTrue(manifest['complete'])
        self.assertEqual(manifest['pages'], 2)
        index = (self.output / 'index.html').read_text()
        self.assertIn('href="nested/index.html"', index)
        self.assertIn('href="assets/css/main.css"', index)
        self.assertIn('src="assets/js/theme-init.js"', index)
        self.assertNotIn('fonts.google', index)
        self.assertIn('href="https://zaccai53.github.io/feed.xml"', index)
        self.assertIn('在线订阅文章，需要联网', index)
        self.assertIn('https://example.org/read?q=1&amp;x=2', index)
        self.assertFalse((self.output / 'feed.xml').exists())
        self.assertIn('href="../index.html#home"', (self.output / 'nested/index.html').read_text())
        moved = self.root / '搬移 # % folder'
        self.output.rename(moved)
        saved = json.loads((moved / 'OFFLINE.json').read_text())
        self.assertEqual(saved, manifest)
        for item in saved['files']:
            data = (moved / item['path']).read_bytes()
            self.assertEqual(item['size'], len(data))
            self.assertEqual(item['sha256'], hashlib.sha256(data).hexdigest())
        self.assertEqual(original, {str(p.relative_to(self.build)): p.read_bytes() for p in self.build.rglob('*') if p.is_file()})

    def test_unicode_reserved_filenames_queries_and_fragments(self):
        self.write('notes/中文 #?%.html', '<h1 id="题 #?%">Text</h1>')
        self.add('<a href="/notes/%E4%B8%AD%E6%96%87%20%23%3F%25.html?view=1&amp;x=2#%E9%A2%98%20%23%3F%25">Special</a>')
        exporter.export_offline(self.build, self.output)
        self.assertIn('notes/%E4%B8%AD%E6%96%87%20%23%3F%25.html?view=1&amp;x=2#%E9%A2%98%20%23%3F%25', (self.output / 'index.html').read_text())

    def test_same_origin_absolute_links_and_protocol_relative_external(self):
        self.add('<a href="https://zaccai53.github.io/nested/#%E4%B8%AD%E6%96%87">Local</a><a href="//example.org/path">Online</a><a href="mailto:a@example.org">Mail</a>')
        exporter.export_offline(self.build, self.output)
        text = (self.output / 'index.html').read_text()
        self.assertIn('href="nested/index.html#%E4%B8%AD%E6%96%87"', text)
        self.assertIn('href="https://example.org/path"', text)
        self.assertIn('href="mailto:a@example.org"', text)

    def test_known_unreferenced_theme_extras_are_not_copied(self):
        for name in exporter.IGNORED_THEME_ASSETS:
            self.write(name, 'Unused theme resource')
        exporter.export_offline(self.build, self.output)
        for name in exporter.IGNORED_THEME_ASSETS:
            self.assertFalse((self.output / name).exists())

    def test_referencing_ignored_theme_resource_is_rejected(self):
        self.write('assets/main.css', 'Ignored')
        self.add('<link rel="stylesheet" href="/assets/main.css">')
        self.rejected()

    def test_unknown_file_and_unknown_local_link(self):
        for name in ('extra.js', 'other/image.png'):
            with self.subTest(name=name):
                self.write(name, 'Unknown')
                self.rejected()
                (self.build / name).unlink()
        self.add('<a href="/not-present/">Missing</a>')
        self.rejected()

    def test_outside_paths_and_schemes(self):
        original = self.read('index.html')
        for link in ('../outside.html', '/%2e%2e/outside.html', '/bad%5cpath', 'javascript:alert(1)', 'data:text/html,hello', 'file:///tmp/elsewhere'):
            with self.subTest(link=link):
                self.write('index.html', original + '<a href="' + link + '">No</a>')
                self.rejected()

    def test_external_resources_and_unknown_resource_markup(self):
        original = self.read('index.html')
        for markup in ('<script src="https://example.org/a.js"></script>', '<link rel="stylesheet" href="https://example.org/a.css">', '<img src="https://example.org/a.png">', '<style>body{}</style>', '<iframe src="/nested/"></iframe>', '<a href="/" ping="https://example.org/p">x</a>', '<div style="background:url(https://example.org/x)">x</div>', '<svg><path fill="url(https://example.org/x)" /></svg>', '<svg><use href="/favicon.svg#x" /></svg>', '<meta http-equiv="refresh" content="0;url=https://example.org">'):
            with self.subTest(markup=markup):
                self.write('index.html', original + markup)
                self.rejected()

    def test_duplicate_attributes_inline_script_and_missing_anchor(self):
        original = self.read('index.html')
        for markup in ('<a href="/" HREF="/nested/">x</a>', '<script>alert(1)</script>', '<script src="/assets/js/site.js">alert(1)</script>', '<script src="/assets/js/site.js">', '<a href="/nested/#absent">x</a>'):
            with self.subTest(markup=markup):
                self.write('index.html', original + markup)
                self.rejected()

    def test_trusted_assets_must_match_source(self):
        for name in exporter.ASSETS:
            with self.subTest(name=name):
                original = (self.build / name).read_bytes()
                (self.build / name).write_bytes(original + b'\n')
                self.rejected()
                (self.build / name).write_bytes(original)

    def test_css_and_svg_resource_checks_fail_before_output(self):
        with patch.object(exporter, 'PROJECT', self.build):
            for content in ('body{background:url(x)}', '@import "x.css";', 'body{background:u\\72l(x)}'):
                self.write('assets/css/main.css', content)
                self.rejected()
            shutil.copyfile(ROOT / 'assets/css/main.css', self.build / 'assets/css/main.css')
            for svg in ('<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.org/x" /></svg>', '<svg><script/></svg>', '<svg><style>@import "https://example.org/x";</style></svg>', '<svg><path fill="url(x)"/></svg>', '<!DOCTYPE svg><svg/>'):
                self.write('favicon.svg', svg)
                self.rejected()

    def test_symlink_root_child_and_non_regular_entry_are_rejected(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.build, target_is_directory=True)
        with self.assertRaises(exporter.ExportError):
            exporter.export_offline(alias, self.output)
        (self.build / 'alias').symlink_to(self.root)
        self.rejected()
        (self.build / 'alias').unlink()
        import os
        if hasattr(os, 'mkfifo'):
            os.mkfifo(self.build / 'pipe')
            self.rejected()

    def test_existing_outputs_and_inside_build_never_changed(self):
        for directory in (self.output, self.build / 'offline'):
            directory.mkdir()
            sentinel = directory / 'keep.txt'
            sentinel.write_text('keep')
            with self.assertRaises(exporter.ExportError):
                exporter.export_offline(self.build, directory)
            self.assertEqual(sentinel.read_text(), 'keep')
        link = self.root / 'output-link'
        link.symlink_to(self.root / 'missing')
        with self.assertRaises(exporter.ExportError):
            exporter.export_offline(self.build, link)
        self.assertTrue(link.is_symlink())
        with self.assertRaises(exporter.ExportError):
            exporter.export_offline(self.build, self.build / 'new-output')
        self.assertFalse((self.build / 'new-output').exists())

    def test_write_failure_retains_partial_without_completion_manifest(self):
        original_open = Path.open
        def fail_on_html(path, *args, **kwargs):
            if args and args[0] == 'xb' and path.suffix == '.html':
                raise OSError('Synthetic disk failure')
            return original_open(path, *args, **kwargs)
        with patch.object(Path, 'open', fail_on_html):
            with self.assertRaisesRegex(exporter.ExportError, 'incomplete'):
                exporter.export_offline(self.build, self.output)
        self.assertTrue(self.output.is_dir())
        self.assertFalse((self.output / 'OFFLINE.json').exists())
        with self.assertRaises(exporter.ExportError):
            exporter.export_offline(self.build, self.output)

    def test_cli_success_and_failure_status(self):
        script = str(ROOT / '_tools/export_offline.py')
        result = subprocess.run([sys.executable, script, str(self.build), str(self.output)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['pages'], 2)
        self.assertEqual(result.stderr, '')
        again = subprocess.run([sys.executable, script, str(self.build), str(self.output)], capture_output=True, text=True)
        self.assertEqual(again.returncode, 1)
        self.assertEqual(again.stdout, '')
        self.assertIn('existing paths are never replaced', again.stderr)

    def test_search_controls_and_inert_text_are_preserved_without_new_resources(self):
        self.add('<label for="site-search-input">查找</label><input id="site-search-input" type="search" aria-describedby="hint" autocomplete="off" spellcheck="false"><p id="hint">提示</p><template data-search-body>&lt;/template&gt;&lt;img src=bad&gt; &#x1F600; &amp;amp;</template>')
        exporter.export_offline(self.build, self.output)
        value = (self.output / 'index.html').read_text()
        self.assertIn('<template data-search-body>&lt;/template&gt;&lt;img src=bad&gt; &#x1F600; &amp;amp;</template>', value)
        self.assertIn('type="search"', value)

    def test_search_support_does_not_allow_other_inputs_templates_or_events(self):
        original = self.read('index.html')
        for markup in ('<input type="image" src="https://example.org/x">', '<input id="other" type="search">', '<input id="site-search-input" type="search" formaction="https://example.org/">', '<input id="site-search-input" type="search" oninput="bad()">', '<template><p>not the index</p></template>', '<template data-search-body><img src="https://example.org/x"></template>'):
            with self.subTest(markup=markup):
                self.write('index.html', original + markup)
                self.rejected()


if __name__ == '__main__':
    unittest.main()
