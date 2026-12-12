"""Export this site's trusted Jekyll build for movable file:// reading."""
import argparse
import hashlib
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import sys
from urllib.parse import quote, unquote, urlsplit, urlunsplit
import xml.etree.ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
ORIGIN = 'https://zaccai53.github.io'
ASSETS = ('assets/css/main.css', 'assets/js/theme-init.js', 'assets/js/site.js', 'favicon.svg')
# Minima emits these unused theme assets; none are copied or accepted as link targets.
IGNORED_THEME_ASSETS = ('assets/main.css', 'assets/main.css.map', 'assets/minima-social-icons.svg')
IGNORED_CRAWLER_FILES = ('sitemap.xml', 'robots.txt')
GOOGLE_FONTS = ('fonts.googleapis.com', 'fonts.gstatic.com')
# Plain article markup and the inline shapes already used by this site.
TAGS = set('html head meta title link script body a div header span p main section h1 h2 h3 h4 h5 h6 br em strong b i s small sub sup footer nav svg path rect circle line polyline polygon ellipse g defs desc button article time code figure figcaption pre ul ol li blockquote hr table thead tbody tfoot tr th td dl dt dd details summary label input template'.split())


class ExportError(ValueError):
    pass


def css_without_resources(text):
    # This small site's CSS has no resource expressions or escaped tokens.
    # Reject unsupported syntax rather than pretending to rewrite a stylesheet.
    if '\\' in text or re.search(r'url\s*\(|@import\b', text, re.I):
        raise ExportError('Unsupported CSS resource expression; no export was created.')


def snapshot_build(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ExportError('Build input must be an existing directory, not a symbolic link.')
    files = {}
    for parent, directories, names in os.walk(directory, followlinks=False):
        for name in directories + names:
            p = Path(parent) / name
            mode = p.lstat().st_mode
            if stat.S_ISLNK(mode) or not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise ExportError('Build contains a symbolic link or unsupported filesystem entry.')
        for name in names:
            p = Path(parent) / name
            key = p.relative_to(directory).as_posix()
            if key in IGNORED_THEME_ASSETS or key in IGNORED_CRAWLER_FILES:
                continue
            if not (key.endswith('.html') or key in ASSETS or key == 'feed.xml'):
                raise ExportError('Build contains an unsupported file; this exporter is only for this site.')
            files[key] = p.read_bytes()
    if 'index.html' not in files:
        raise ExportError('Build has no index.html.')
    for key in ASSETS:
        if key not in files or files[key] != (PROJECT / key).read_bytes():
            raise ExportError('Build assets must match the current project source.')
    css_without_resources(files['assets/css/main.css'].decode('utf-8'))
    svg = files['favicon.svg']
    if b'<!doctype' in svg.lower() or b'<!entity' in svg.lower():
        raise ExportError('Unsupported SVG declarations.')
    for node in ET.fromstring(svg).iter():
        if node.tag.split('}')[-1].lower() not in ('svg', 'g', 'path', 'rect', 'circle', 'line', 'polyline', 'polygon', 'ellipse', 'defs', 'title', 'desc'):
            raise ExportError('Unsupported SVG active content.')
        for key, value in node.attrib.items():
            if key.split('}')[-1].lower() in ('href', 'src') and not value.startswith('#'):
                raise ExportError('Unsupported SVG resource reference.')
            if key.lower().startswith('on'):
                raise ExportError('Unsupported SVG event handler.')
            css_without_resources(value)
    return files


class Page(HTMLParser):
    def __init__(self, name, files):
        super().__init__(convert_charrefs=False)
        self.name, self.files, self.parts = name, files, []
        self.ids, self.references = set(), []
        self.in_script = False
        self.svg_depth = 0

    def reference(self, value, resource=False):
        url = urlsplit(value)
        if url.scheme or url.netloc:
            absolute = urlsplit('https:' + value if not url.scheme else value)
            if absolute.scheme in ('http', 'https') and absolute.netloc == urlsplit(ORIGIN).netloc:
                url = absolute
            elif not resource and absolute.scheme in ('http', 'https', 'mailto', 'tel'):
                return urlunsplit(absolute)
            else:
                raise ExportError('Unsupported external resource or link scheme.')
        raw_path = unquote(url.path, encoding='utf-8', errors='strict')
        if '\\' in raw_path or '\0' in raw_path:
            raise ExportError('Unsupported local path.')
        joined = raw_path.lstrip('/') if raw_path.startswith('/') else posixpath.join(posixpath.dirname(self.name), raw_path)
        if not raw_path:
            joined = self.name
        target = posixpath.normpath(joined)
        if target == '..' or target.startswith('../'):
            raise ExportError('Local reference leaves the build directory.')
        if target in ('.', ''):
            target = 'index.html'
        elif target not in self.files and target.rstrip('/') + '/index.html' in self.files:
            target = target.rstrip('/') + '/index.html'
        if target == 'feed.xml' and not resource:
            return urlunsplit(('https', urlsplit(ORIGIN).netloc, '/feed.xml', url.query, url.fragment))
        if target not in self.files or target == 'feed.xml':
            raise ExportError('Unknown local resource or page reference.')
        if resource and target not in ASSETS:
            raise ExportError('Unsupported local resource; only current project assets are supported.')
        if url.fragment:
            self.references.append((target, unquote(url.fragment, encoding='utf-8', errors='strict')))
        relative = posixpath.relpath(target, posixpath.dirname(self.name) or '.')
        return urlunsplit(('', '', quote(relative, safe='/'), url.query, url.fragment))

    def start(self, tag, attrs, closing=False):
        if len({key for key, _ in attrs}) != len(attrs):
            raise ExportError('Duplicate HTML attributes are unsupported.')
        a = dict(attrs)
        if tag not in TAGS or any(key.startswith('on') or key in ('srcset', 'srcdoc', 'ping', 'background', 'poster', 'manifest', 'attributionsrc') for key in a):
            raise ExportError('Unsupported HTML resource or active content.')
        if tag == 'input' and (a.get('type') != 'search' or a.get('id') != 'site-search-input'
                or set(a) - {'id', 'type', 'aria-describedby', 'autocomplete', 'spellcheck', 'placeholder'}):
            raise ExportError('Only the project search input is supported.')
        if tag == 'template' and set(a) != {'data-search-body'}:
            raise ExportError('Only inert project search text templates are supported.')
        if tag == 'meta' and a.get('http-equiv', '').lower() == 'refresh':
            raise ExportError('HTML refresh is unsupported.')
        if ('src' in a and tag != 'script') or ('href' in a and tag not in ('a', 'link')) or 'xlink:href' in a:
            raise ExportError('Unsupported HTML resource attribute.')
        if tag == 'svg' and not closing:
            self.svg_depth += 1
        if self.svg_depth:
            for value in a.values():
                if value is not None:
                    css_without_resources(value)
        if 'style' in a:
            css_without_resources(a['style'])
        if 'id' in a:
            self.ids.add(a['id'])
        if tag == 'a' and a.get('name'):
            self.ids.add(a['name'])
        if tag == 'link' and 'href' in a:
            u = urlsplit('https:' + a['href'] if a['href'].startswith('//') else a['href'])
            if u.scheme == 'https' and u.netloc in GOOGLE_FONTS and a.get('rel', '').lower() in ('preconnect', 'stylesheet'):
                return
        changed = False
        for key in ('href', 'src', 'xlink:href'):
            if key in a:
                navigation = tag == 'a' and key == 'href'
                feed = tag == 'link' and key == 'href' and a.get('rel', '').lower() == 'alternate' and a.get('type') == 'application/atom+xml'
                rewritten = self.reference(a[key], resource=not (navigation or feed))
                changed |= rewritten != a[key]
                a[key] = rewritten
                if navigation and rewritten.startswith(ORIGIN + '/feed.xml'):
                    a['title'] = '在线订阅文章，需要联网'
                    a['aria-label'] = '在线订阅文章，需要联网'
                    changed = True
        if tag == 'script':
            if closing or 'src' not in a or not a['src'].split('?', 1)[0].split('#', 1)[0].endswith(('.js',)):
                raise ExportError('Only current external local project scripts are supported.')
            self.in_script = True
        if changed:
            self.parts.append('<' + tag + ''.join(' ' + key if value is None else ' ' + key + '="' + html.escape(value, quote=True) + '"' for key, value in a.items()) + (' />' if closing else '>'))
        else:
            self.parts.append(self.get_starttag_text())

    def handle_starttag(self, tag, attrs):
        self.start(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self.start(tag, attrs, True)

    def handle_endtag(self, tag):
        if tag == 'svg':
            self.svg_depth = max(0, self.svg_depth - 1)
        if tag == 'script':
            self.in_script = False
        self.parts.append('</' + tag + '>')

    def handle_data(self, text):
        if self.in_script and text.strip():
            raise ExportError('Inline script content is unsupported.')
        self.parts.append(text)

    def handle_entityref(self, name):
        self.parts.append('&' + name + ';')

    def handle_charref(self, name):
        self.parts.append('&#' + name + ';')

    def handle_comment(self, text):
        self.parts.append('<!--' + text + '-->')

    def handle_decl(self, decl):
        if decl.lower() != 'doctype html':
            raise ExportError('Unsupported HTML declaration.')
        self.parts.append('<!' + decl + '>')

    def handle_pi(self, data):
        raise ExportError('HTML processing instructions are unsupported.')

    def unknown_decl(self, data):
        raise ExportError('Unsupported HTML declaration.')


def export_offline(build, output):
    build, output = Path(build).absolute(), Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise ExportError('Output must be a new directory; existing paths are never replaced.')
    parent = output.parent.resolve(strict=True)
    output = parent / output.name
    if build.resolve() == output or build.resolve() in output.parents:
        raise ExportError('Output must be outside the build directory.')
    files = snapshot_build(build)
    pages, exported = {}, {key: files[key] for key in ASSETS}
    for name in sorted(key for key in files if key.endswith('.html')):
        page = Page(name, files)
        page.feed(files[name].decode('utf-8'))
        page.close()
        if page.in_script:
            raise ExportError('Unclosed script element.')
        pages[name] = page
        exported[name] = ''.join(page.parts).encode('utf-8')
    for page in pages.values():
        for target, anchor in page.references:
            if target not in pages or anchor not in pages[target].ids:
                raise ExportError('Unknown local HTML anchor.')
    guide = '# 网站离线分享包\n\n在 Mac mini 的浏览器中打开 index.html 即可阅读；若已搬到 MacBook，则在 MacBook 的浏览器中打开。移动整个目录仍可使用站内导航、主题和本地资源，不需要启动服务。字体使用系统回退方案。\n\n普通外部链接、邮箱和在线文章订阅需要联网；它们不是离线内容。包中不提供可离线订阅的 RSS。\n\n此导出器仅支持本项目已知页面与资源，不抓取网页，不支持 CSS url()/@import、额外脚本、内联脚本、嵌入页面或其它未支持资源。原 HTTP 构建和公开站点未修改。\n\nOFFLINE.json 仅在全部文件写入完成后生成，记录完整清单和 SHA-256；它不证明公开发布或远端内容可用。\n'
    exported['OFFLINE_README.md'] = guide.encode('utf-8')
    manifest = {'format': 'ziqi-site-offline', 'version': 1, 'complete': True, 'entry': 'index.html', 'pages': len(pages), 'onlineFeed': ORIGIN + '/feed.xml', 'files': [{'path': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()} for name, data in sorted(exported.items())]}
    output.mkdir(mode=0o700)  # Exclusive reservation: never replace even an empty directory.
    try:
        for name, data in exported.items():
            destination = output.joinpath(*PurePosixPath(name).parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as target:
                target.write(data)
        with (output / 'OFFLINE.json').open('x', encoding='utf-8') as target:
            json.dump(manifest, target, ensure_ascii=False, indent=2)
            target.write('\n')
    except OSError:
        raise ExportError('Offline export is incomplete; the newly reserved output was retained for review.') from None
    return manifest


def main():
    parser = argparse.ArgumentParser(description='Export this project build for movable offline file reading; no network or deployment.')
    parser.add_argument('build', type=Path, help='Existing Jekyll build directory')
    parser.add_argument('output', type=Path, help='New output directory outside the build')
    args = parser.parse_args()
    try:
        manifest = export_offline(args.build, args.output)
    except (ExportError, OSError, UnicodeError, ET.ParseError, ValueError) as error:
        print('Offline export failed: ' + str(error), file=sys.stderr)
        return 1
    print(json.dumps({'complete': True, 'pages': manifest['pages'], 'files': len(manifest['files']), 'entry': 'index.html'}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
