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

The generated-site checker rejects missing local `href`, `src`, and SVG `xlink:href` targets, missing HTML/SVG anchors, paths outside the build directory, and empty builds. Absolute links to the supplied site origin are checked locally; external sites are not requested. Each page must include exactly one blocking local `theme-init.js` script (no async, defer, or module). Both generated JavaScript assets must match their source bytes. An optional `--report report.json` writes the same JSON printed to stdout; any issue exits with status 1.

This is a static build check, not a browser or external-link test. It does not inspect CSS `url()`, `srcset`, or network availability. The existing theme tests cover stored preferences and browser API failure paths. README and the `_tests` directory are excluded from published resources.

GitHub Actions pins its official actions to complete commit SHAs. When changing Ruby or Node versions, refresh those pins and verify the full workflow. A green build does not publish or merge changes.
