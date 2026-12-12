# Personal site

Jekyll site with local and GitHub Actions build checks. CI checks changes on push, pull request, or manual dispatch; it has read-only repository access and does not deploy GitHub Pages. Pages currently publishes the `main` branch separately.

## Run the checks

Use Ruby 3.3, Bundler 2.7.2, Node 24 and Python 3.9 or newer. The lockfile includes macOS and x86_64 Linux platforms. Install the exact locked dependencies, then build:

```sh
BUNDLE_FROZEN=true bundle _2.7.2_ install
node --check assets/js/theme-init.js
node --check assets/js/site.js
node --test _tests/theme_preferences.cjs
python3 -m unittest discover -s _tests -p 'test_*.py' -v
JEKYLL_ENV=production BUNDLE_FROZEN=true bundle _2.7.2_ exec jekyll build --destination _site --disable-disk-cache
python3 _tests/check_build.py _site --source . --site-url https://zaccai53.github.io
git diff --exit-code -- Gemfile.lock
```

The generated-site checker rejects missing local `href`, `src`, and SVG `xlink:href` targets, missing HTML/SVG anchors, paths outside the build directory, and empty builds. Absolute links to the supplied site origin are checked locally; external sites are not requested. Each page must include exactly one blocking local `theme-init.js` script: an executable classic script, with no async, defer, or nomodule attribute. The checker recognizes the standard JavaScript MIME aliases and legacy language/event filters, and retains the first duplicate attribute as HTML does. JSON/data blocks, unsupported types, and MIME parameters do not qualify. Both generated JavaScript assets must match their source bytes. Attribute classification follows [HTML script preparation](https://html.spec.whatwg.org/multipage/scripting.html#prepare-the-script-element) and [JavaScript MIME essence matching](https://mimesniff.spec.whatwg.org/#javascript-mime-type-essence-match). An optional `--report report.json` writes the same JSON printed to stdout; any issue exits with status 1.

This is a static build check, not a browser or external-link test. It does not inspect CSS `url()`, `srcset`, or network availability, execute JavaScript, or emulate the full HTML parser, CSP, or browser runtime. The existing theme tests cover stored preferences and browser API failure paths. README and the `_tests` directory are excluded from published resources.

GitHub Actions pins its official actions to complete commit SHAs. When changing Ruby or Node versions, refresh those pins and verify the full workflow. A green build does not publish or merge changes.
