"""Check generated local references and the site's early theme initialization."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.refs, self.scripts = set(), [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get('id'): self.ids.add(values['id'])
        if tag == 'a' and values.get('name'): self.ids.add(values['name'])
        for key in ('href', 'src', 'xlink:href'):
            if values.get(key): self.refs.append(values[key])
        if tag == 'script': self.scripts.append(values)


def local_target(reference, page, root, origin):
    url = urlsplit(reference)
    if url.scheme or url.netloc:
        if url.scheme not in ('', 'http', 'https') or not origin or url.netloc.lower() != origin:
            return None
    target = page if not url.path else (root / unquote(url.path).lstrip('/') if url.path.startswith('/') else page.parent / unquote(url.path))
    if target.is_dir(): target /= 'index.html'
    target = target.resolve()
    if not target.is_relative_to(root): raise ValueError('reference leaves build directory')
    return url, target


def check_build(directory, source=None, site_url=''):
    root = Path(directory).resolve()
    pages, documents, issues = {}, {}, []
    def issue(page, reference, problem):
        issues.append({'page': str(page.relative_to(root)), 'reference': reference, 'problem': problem})
    for file in sorted(root.rglob('*.html')):
        if not file.resolve().is_relative_to(root):
            issue(file, '', 'HTML leaves build directory'); continue
        try: pages[file.resolve()] = Page(file.read_text(encoding='utf-8'))
        except (OSError, UnicodeError) as error: issue(file, '', 'HTML cannot be read: ' + type(error).__name__)
    documents.update(pages)
    if not pages: issues.append({'page': '', 'reference': '', 'problem': 'no generated HTML pages'})
    origin = urlsplit(site_url).netloc.lower()
    references, theme_ok = 0, bool(pages)
    for file, page in pages.items():
        resolved = {}
        for reference in page.refs:
            try: local = local_target(reference, file, root, origin)
            except ValueError as error: issue(file, reference, str(error)); continue
            if local is None: continue
            url, target = local
            resolved[reference] = target
            references += 1
            if not target.is_file(): issue(file, reference, 'missing file'); continue
            if url.fragment and target.suffix.lower() in ('.html', '.svg'):
                if target not in documents:
                    try: documents[target] = Page(target.read_text(encoding='utf-8'))
                    except (OSError, UnicodeError): issue(file, reference, 'anchor target cannot be read'); continue
                if unquote(url.fragment) not in documents[target].ids: issue(file, reference, 'missing anchor')
        scripts = [attrs for attrs in page.scripts if resolved.get(attrs.get('src')) == root / 'assets/js/theme-init.js']
        if len(scripts) != 1 or any('defer' in attrs or 'async' in attrs or attrs.get('type', '').lower() == 'module' for attrs in scripts):
            theme_ok = False
            issue(file, '', 'expected one blocking local theme-init.js script')
    copies_ok = None
    if source is not None:
        copies_ok = True
        for relative in ('assets/js/theme-init.js', 'assets/js/site.js'):
            try: same = (root / relative).read_bytes() == (Path(source) / relative).read_bytes()
            except OSError: same = False
            if not same:
                copies_ok = False
                issues.append({'page': relative, 'reference': '', 'problem': 'generated script differs from source'})
    return {'htmlPages': len(pages), 'localReferencesChecked': references,
            'blockingThemeScriptPerPage': theme_ok, 'scriptsMatchSource': copies_ok, 'issues': issues}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--site-url', default='')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    result = check_build(args.directory, args.source, args.site_url)
    text = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.report: args.report.write_text(text, encoding='utf-8')
    print(text, end='')
    return 1 if result['issues'] else 0


if __name__ == '__main__':
    sys.exit(main())
