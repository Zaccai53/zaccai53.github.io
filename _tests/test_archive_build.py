"""Real locked Jekyll builds: discovery, publishing boundaries and offline navigation."""
from html.parser import HTMLParser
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


class Archive(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.rows = []
        self.current = None
        self.title = False
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'archive-row' in attrs.get('class', '').split():
            self.current = {'href': attrs['href'], 'title': '', 'date': ''}
        if self.current is not None:
            if tag == 'span' and attrs.get('class') == 'note-title':
                self.title = True
            if tag == 'time':
                self.current['date'] = attrs['datetime']

    def handle_data(self, text):
        if self.current is not None and self.title:
            self.current['title'] += text

    def handle_endtag(self, tag):
        if tag == 'span':
            self.title = False
        if tag == 'a' and self.current is not None:
            self.rows.append(self.current)
            self.current = None


class ArchiveBuildTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.source = self.directory / 'source'
        self.build = self.directory / 'build'
        shutil.copytree(ROOT, self.source, ignore=shutil.ignore_patterns(
            '.git', '_site', '.jekyll-cache', '.sass-cache', '__pycache__'))

    def build_site(self):
        environment = dict(os.environ, BUNDLE_FROZEN='true', JEKYLL_ENV='production',
                           BUNDLE_GEMFILE=str(self.source / 'Gemfile'))
        result = subprocess.run(['bundle', '_2.7.2_', 'exec', 'jekyll', 'build',
                                 '--source', str(self.source), '--destination', str(self.build),
                                 '--disable-disk-cache'], cwd=self.source, env=environment,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.html = (self.build / 'archive/index.html').read_text(encoding='utf-8')
        return Archive(self.html).rows

    def clear_posts(self):
        shutil.rmtree(self.source / '_posts')
        (self.source / '_posts').mkdir()

    def post(self, path, title, extra=''):
        target = self.source / path
        target.parent.mkdir(exist_ok=True)
        target.write_text('---\nlayout: post\ntitle: ' + json.dumps(title, ensure_ascii=False)
                          + '\n' + extra + '---\n合成正文。\n', encoding='utf-8')

    def test_empty_archive_retains_home_navigation(self):
        self.clear_posts()
        self.assertEqual(self.build_site(), [])
        self.assertIn('共 0 篇文章', self.html)
        self.assertIn('暂时还没有已发布的博客文章。', self.html)
        self.assertIn('href="/#notes"', self.html)
        home = (self.build / 'index.html').read_text(encoding='utf-8')
        self.assertIn('href="/archive/"', home)
        self.assertIn('href="/notes/why-publish-online/"', home)

    def test_three_published_posts_full_titles_sorted_and_default_exclusions(self):
        self.clear_posts()
        long_title = '<完整标题> & ' + '这是一篇需要完整呈现且不能截断的文章标题' * 8
        self.post('_posts/2020-01-01-old.md', '相同标题')
        self.post('_posts/2021-02-03-middle.md', long_title, 'permalink: /writing/custom/\n')
        self.post('_posts/2022-03-04-new.md', '相同标题')
        self.post('_posts/2023-01-01-unpublished.md', '不发布', 'published: false\n')
        self.post('_posts/2999-01-01-future.md', '未来文章')
        self.post('_drafts/draft.md', '草稿')
        rows = self.build_site()
        self.assertEqual([row['title'] for row in rows], ['相同标题', long_title, '相同标题'])
        self.assertEqual([row['date'][:10] for row in rows], ['2022-03-04', '2021-02-03', '2020-01-01'])
        self.assertEqual(rows[1]['href'], '/writing/custom/')
        self.assertIn('&lt;完整标题&gt; &amp;', self.html)
        self.assertIn('共 3 篇文章', self.html)
        for excluded in ['不发布', '未来文章', '草稿']:
            self.assertNotIn(excluded, self.html)
        for row in rows:
            relative = unquote(urlsplit(row['href']).path).lstrip('/')
            if relative.endswith('/'):
                relative += 'index.html'
            self.assertTrue((self.build / relative).is_file(), relative)
        feed = ET.parse(self.build / 'feed.xml')
        self.assertEqual(len(feed.findall('{http://www.w3.org/2005/Atom}entry')), 3)

    def test_existing_posts_urls_and_offline_archive_remain_complete(self):
        rows = self.build_site()
        self.assertEqual(len(rows), 2)
        self.assertEqual({row['href'] for row in rows}, {
            '/jekyll/update/2025/11/16/welcome-to-jekyll.html',
            '/words/2025/11/16/why-pulish-online.html'})
        output = self.directory / '搬移 # % 离线'
        result = subprocess.run([os.sys.executable, str(ROOT / '_tools/export_offline.py'),
                                 str(self.build), str(output)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        offline = Archive((output / 'archive/index.html').read_text(encoding='utf-8')).rows
        self.assertEqual([row['title'] for row in offline], [row['title'] for row in rows])
        for row in offline:
            target = output / 'archive' / unquote(urlsplit(row['href']).path)
            self.assertTrue(target.is_file(), row['href'])
        self.assertIn('../index.html#notes', (output / 'archive/index.html').read_text(encoding='utf-8'))
        self.assertIn('archive/index.html', (output / 'index.html').read_text(encoding='utf-8'))
        self.assertTrue((output / 'OFFLINE.json').is_file())
