"""Published URLs from actual locked Jekyll output; no crawler submission."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NS = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
spec = importlib.util.spec_from_file_location('sitemap_exporter', ROOT / '_tools/export_offline.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class SitemapBuildTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'source'
        self.build = self.root / 'build'
        shutil.copytree(ROOT, self.source, ignore=shutil.ignore_patterns('.git', '_site', '.jekyll-cache', '.sass-cache', '__pycache__'))
        with (self.source/'_config.yml').open('a', encoding='utf-8') as stream:
            stream.write('\ntime: 2026-12-12 12:00:00 +0000\n')

    def build_site(self, *, prefix='', origin='https://zaccai53.github.io'):
        command = ['bundle', '_2.7.2_', 'exec', 'jekyll', 'build', '--source', str(self.source), '--destination', str(self.build), '--disable-disk-cache']
        if prefix or origin != 'https://zaccai53.github.io':
            override = self.root / 'config.yml'
            override.write_text('url: ' + json.dumps(origin) + '\nbaseurl: ' + json.dumps(prefix) + '\n', encoding='utf-8')
            command += ['--config', str(self.source / '_config.yml') + ',' + str(override)]
        result = subprocess.run(command, cwd=self.source, env=dict(os.environ, BUNDLE_FROZEN='true', JEKYLL_ENV='production', BUNDLE_GEMFILE=str(self.source/'Gemfile')), capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        raw = (self.build/'sitemap.xml').read_bytes()
        tree = ET.fromstring(raw)
        self.assertEqual(tree.tag, '{'+NS['s']+'}urlset')
        self.assertEqual(tree.findall('.//s:lastmod', NS), [])
        urls = [item.text for item in tree.findall('s:url/s:loc', NS)]
        self.assertEqual(len(urls), len(set(urls)))
        for url in urls:
            parsed = urlsplit(url)
            self.assertEqual(parsed.scheme, 'https')
            self.assertEqual(parsed.netloc, urlsplit(origin).netloc)
            self.assertEqual(parsed.query, '')
            self.assertEqual(parsed.fragment, '')
            self.assertTrue(parsed.path.startswith(prefix+'/'))
            relative = unquote(parsed.path[len(prefix):]).lstrip('/')
            file = self.build / (relative+'index.html' if not relative or relative.endswith('/') else relative)
            self.assertTrue(file.is_file(), (url, file))
        robots = (self.build/'robots.txt').read_text()
        self.assertEqual(robots, 'User-agent: *\nAllow: /\nSitemap: '+origin+prefix+'/sitemap.xml\n')
        return urls, raw

    def clear_posts(self):
        shutil.rmtree(self.source/'_posts')
        (self.source/'_posts').mkdir()

    def post(self, name, extra=''):
        p=self.source/name;p.parent.mkdir(exist_ok=True)
        p.write_text('---\nlayout: post\ntitle: 合成文章\n'+extra+'---\n合成正文。\n', encoding='utf-8')

    def test_real_site_all_public_html_with_canonical_directory_urls(self):
        urls,raw=self.build_site()
        paths=[urlsplit(url).path for url in urls]
        self.assertIn('/',paths)
        self.assertIn('/notes/why-publish-online/',paths)
        self.assertIn('/about/',paths)
        self.assertIn('/archive/',paths)
        self.assertIn('/search/',paths)
        self.assertEqual(len(paths),7)
        self.assertFalse(any(p.endswith('/index.html') for p in paths))
        self.assertNotIn('/404.html',paths)
        self.assertFalse(any(p.startswith('/assets/') or p in ['/feed.xml','/sitemap.xml','/robots.txt'] for p in paths))

    def test_zero_posts_still_includes_static_and_navigation_pages(self):
        self.clear_posts();urls,_=self.build_site()
        self.assertEqual(len(urls),5)
        self.assertIn('https://zaccai53.github.io/',urls)
        self.assertIn('https://zaccai53.github.io/notes/why-publish-online/',urls)

    def test_multiple_posts_default_publish_boundaries_and_explicit_opt_out(self):
        self.clear_posts()
        for name in ['_posts/2020-01-01-first.md','_posts/2021-01-01-second.md','_posts/2022-01-01-third.md']:self.post(name)
        self.post('_posts/2023-01-01-hidden.md','sitemap: false\n')
        self.post('_posts/2024-01-01-unpublished.md','published: false\n')
        self.post('_posts/2999-01-01-future.md')
        self.post('_drafts/draft.md')
        (self.source/'private.html').write_text('---\nlayout: default\nsitemap: false\n---\nExcluded from sitemap.\n')
        (self.source/'metadata.html').write_text('---\nlayout: null\npermalink: /metadata.json\n---\n{}\n')
        self.post('_posts/2020-01-02-machine.md','permalink: /machine.xml\n')
        (self.source/'assets'/'resource.html').write_text('<!doctype html><p>Not a public page</p>')
        urls,_=self.build_site()
        self.assertEqual(len(urls),8)
        text='\n'.join(urls)
        for name in ['first','second','third']:self.assertIn(name,text)
        for name in ['hidden','unpublished','future','draft','private','metadata','machine','resource']:self.assertNotIn(name,text)
        self.assertTrue((self.build/'private.html').exists()) # opt-out is not access control

    def test_unicode_ampersand_paths_xml_escaping_and_real_subpath(self):
        self.clear_posts()
        self.post('_posts/2020-01-01-unicode.md','permalink: "/阅读/中文 & café/"\n')
        urls,raw=self.build_site(prefix='/blog',origin='https://example.org')
        expected='https://example.org/blog/%E9%98%85%E8%AF%BB/%E4%B8%AD%E6%96%87%20&%20caf%C3%A9/'
        self.assertIn(expected,urls)
        self.assertIn(b'&amp;',raw)
        self.assertNotIn('中文'.encode(),raw)
        self.assertTrue(all('/blog/' in url for url in urls))

    def test_static_html_and_duplicate_directory_addresses_are_deduplicated(self):
        page=self.source/'public'/'index.html';page.parent.mkdir();page.write_text('<!doctype html><p>Static page</p>')
        allowed=self.source/'assets-notes'/'index.html';allowed.parent.mkdir();allowed.write_text('<!doctype html><p>Public article</p>')
        error=self.source/'404.html';error.write_text(error.read_text().replace('permalink: /404.html','permalink: /moved-error/'))
        self.post('_posts/2020-01-01-alias.md','permalink: /public/\n')
        self.post('_posts/2020-01-02-阅读.md')
        alias=self.source/'2020'/'01'/'02'/'阅读.html';alias.parent.mkdir(parents=True);alias.write_text('<!doctype html><p>Unicode alias</p>')
        urls,_=self.build_site()
        self.assertEqual(urls.count('https://zaccai53.github.io/public/'),1)
        self.assertIn('https://zaccai53.github.io/assets-notes/',urls)
        self.assertNotIn('https://zaccai53.github.io/moved-error/',urls)
        self.assertEqual(urls.count('https://zaccai53.github.io/2020/01/02/%E9%98%85%E8%AF%BB.html'),1)

    def test_existing_generated_html_and_atom_bytes_are_unchanged(self):
        self.build_site()
        expected={p.relative_to(self.build).as_posix():p.read_bytes() for p in self.build.rglob('*') if p.is_file() and (p.suffix=='.html' or p.name=='feed.xml')}
        (self.source/'sitemap.xml').unlink();(self.source/'robots.txt').unlink()
        self.build_site_without_sitemap()
        actual={p.relative_to(self.build).as_posix():p.read_bytes() for p in self.build.rglob('*') if p.is_file() and (p.suffix=='.html' or p.name=='feed.xml')}
        self.assertEqual(actual,expected)

    def build_site_without_sitemap(self):
        result=subprocess.run(['bundle','_2.7.2_','exec','jekyll','build','--source',str(self.source),'--destination',str(self.build),'--disable-disk-cache'],cwd=self.source,env=dict(os.environ,BUNDLE_FROZEN='true',JEKYLL_ENV='production',BUNDLE_GEMFILE=str(self.source/'Gemfile')),capture_output=True,text=True,timeout=60)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertFalse((self.build/'sitemap.xml').exists());self.assertFalse((self.build/'robots.txt').exists())

    def test_offline_export_ignores_only_crawler_files_and_keeps_security_checks(self):
        self.build_site()
        with_crawler=exporter.export_offline(self.build,self.root/'with-crawler')
        (self.build/'sitemap.xml').unlink();(self.build/'robots.txt').unlink()
        without=exporter.export_offline(self.build,self.root/'without-crawler')
        def files(folder):return {p.relative_to(folder).as_posix():p.read_bytes() for p in folder.rglob('*') if p.is_file()}
        self.assertEqual(files(self.root/'with-crawler'),files(self.root/'without-crawler'))
        self.assertNotIn('sitemap.xml',files(self.root/'with-crawler'))
        (self.build/'robots-other.txt').write_text('not supported')
        with self.assertRaises(exporter.ExportError):exporter.snapshot_build(self.build)
        (self.build/'robots-other.txt').unlink()
        (self.build/'sitemap.xml').symlink_to(self.build/'feed.xml')
        with self.assertRaises(exporter.ExportError):exporter.snapshot_build(self.build)

if __name__=='__main__':unittest.main()
