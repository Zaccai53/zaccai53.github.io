const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname, '../assets/js/site.js'), 'utf8');

class Element {
  constructor(tag, text = '', attrs = {}) {
    this.tagName = tag.toUpperCase(); this.text = text; this.attrs = {...attrs};
    this.children = []; this.listeners = {}; this.open = false;
  }
  get id() { return this.attrs.id || ''; }
  set id(value) { this.attrs.id = value; }
  get className() { return this.attrs.class || ''; }
  set className(value) { this.attrs.class = value; }
  get textContent() { return this.text + this.children.map(child => child.textContent).join(''); }
  set textContent(value) { this.text = value; this.children = []; }
  append(...children) { for (const child of children) { child.parentElement = this; this.children.push(child); } }
  before(child) { child.parentElement = this.parentElement; const siblings = this.parentElement.children; siblings.splice(siblings.indexOf(this), 0, child); }
  hasAttribute(key) { return Object.hasOwn(this.attrs, key); }
  setAttribute(key, value) { this.attrs[key] = value; }
  addEventListener(kind, callback) { this.listeners[kind] = callback; }
  focus(options) { this.focusOptions = options; this.focused = true; }
  matches(selector) {
    return selector.split(',').some(part => {
      part = part.trim();
      if (part === '[id]') return this.hasAttribute('id');
      if (part === '[hidden]') return this.hasAttribute('hidden');
      if (part.startsWith('.')) return this.className.split(' ').includes(part.slice(1));
      return this.tagName.toLowerCase() === part;
    });
  }
  closest(selector) { for (let p = this; p; p = p.parentElement) if (p.matches(selector)) return p; return null; }
  querySelectorAll(selector) { return this.children.flatMap(child => [...(child.matches(selector) ? [child] : []), ...child.querySelectorAll(selector)]); }
}
function page(contents = [], others = []) {
  const body = new Element('body'); body.append(...others, ...contents);
  const document = {
    documentElement: {dataset: {}}, querySelector: () => null,
    querySelectorAll: selector => body.querySelectorAll(selector),
    createElement: tag => new Element(tag),
  };
  const context = vm.createContext({document, localStorage: {getItem: () => null},
    matchMedia: () => ({matches: false, addEventListener() {}}), addEventListener() {}});
  context.window = context;
  vm.runInContext(script, context);
  return {body, navigation: body.querySelectorAll('.article-toc')};
}
function article(headings, type = 'post-content') { const content = new Element('div', '', {class: type}); content.append(...headings); return content; }
function links(nav) { return nav.querySelectorAll('a'); }

test('no article creates no navigation', () => assert.equal(page().navigation.length, 0));
test('zero and single-heading articles retain their DOM without an empty shell', () => {
  for (const count of [0, 1]) {
    const headings = Array.from({length: count}, () => new Element('h2', 'Only heading'));
    const content = article(headings); const before = content.textContent;
    assert.equal(page([content]).navigation.length, 0);
    assert.equal(content.textContent, before);
    assert(headings.every(heading => !heading.hasAttribute('id')));
  }
});
test('both post and standalone article bodies support H3-first navigation', () => {
  for (const type of ['post-content', 'article-body']) {
    const headings = [new Element('h3', 'First subsection'), new Element('h2', 'Next section')];
    const nav = page([article(headings, type)]).navigation[0];
    assert.deepEqual(links(nav).map(link => link.textContent), ['First subsection', 'Next section']);
    assert(nav.querySelectorAll('li')[0].className.includes('subsection'));
    assert.equal(nav.querySelectorAll('summary')[0].textContent, '文章目录 · 2 节');
    assert.equal(nav.querySelectorAll('details')[0].open, false);
  }
});
test('repeated and NFKC-equivalent titles receive distinct DOM-order anchors', () => {
  const headings = ['Same', 'Same', 'Ａ', 'A'].map(title => new Element('h2', title));
  const nav = page([article(headings)]).navigation[0];
  assert.equal(new Set(headings.map(heading => heading.id)).size, 4);
  assert.deepEqual(links(nav).map(link => decodeURIComponent(link.href.slice(1))), headings.map(heading => heading.id));
  assert.deepEqual(links(nav).map(link => link.textContent), ['Same', 'Same', 'Ａ', 'A']);
});
test('custom fragment IDs are preserved and encoded without selector interpolation', () => {
  const headings = [new Element('h2', 'Special', {id: '中文 #?%[]:x'}), new Element('h3', 'Emoji', {id: '📄/section'})];
  const nav = page([article(headings)]).navigation[0];
  assert.deepEqual(links(nav).map(link => link.href), headings.map(heading => '#' + encodeURIComponent(heading.id)));
  assert.deepEqual(headings.map(heading => heading.id), ['中文 #?%[]:x', '📄/section']);
});
test('new anchors avoid unrelated IDs and existing ambiguous anchors are not rewritten', () => {
  const headings = [new Element('h2', 'Ambiguous', {id: 'duplicate'}), new Element('h2', 'One'), new Element('h2', 'Two')];
  const result = page([article(headings)], [new Element('div', '', {id: 'duplicate'}), new Element('div', '', {id: 'article-contents-1'}), new Element('div', '', {id: 'article-section-3'})]);
  assert.equal(headings[0].id, 'duplicate');
  assert.equal(links(result.navigation[0]).length, 2);
  const ids = result.body.querySelectorAll('[id]').filter(node => node.id !== 'duplicate').map(node => node.id);
  assert.equal(new Set(ids).size, ids.length);
});
test('hidden, empty and non-section headings do not create a misleading directory', () => {
  const headings = [new Element('h1', 'Title'), new Element('h4', 'Detail'), new Element('h2', '  '), new Element('h2', 'Hidden', {hidden: ''}), new Element('h3', 'Only visible')];
  assert.equal(page([article(headings)]).navigation.length, 0);
});
test('heading text and child markup are preserved; directory entries are plain text', () => {
  const heading = new Element('h2', 'Text <script> & '); const emphasis = new Element('em', 'emphasis'); heading.append(emphasis);
  const before = heading.textContent;
  const nav = page([article([heading, new Element('h2', 'End')])]).navigation[0];
  assert.equal(heading.textContent, before); assert.equal(heading.children[0], emphasis);
  assert.equal(links(nav)[0].textContent, before); assert.deepEqual(links(nav)[0].children, []);
});
test('activation folds the directory and moves focus while leaving native navigation intact', () => {
  const headings = [new Element('h2', 'One'), new Element('h2', 'Two', {tabindex: '0'})];
  const nav = page([article(headings)]).navigation[0]; const details = nav.querySelectorAll('details')[0];
  headings.forEach((heading, index) => {
    details.open = true; links(nav)[index].listeners.click();
    assert.equal(details.open, false); assert.equal(heading.focused, true);
    assert.equal(heading.focusOptions.preventScroll, true);
    assert.equal(heading.attrs.tabindex, index ? '0' : '-1');
  });
});
test('modified or secondary activation preserves current reading focus and open directory', () => {
  for (const event of [{metaKey: true}, {ctrlKey: true}, {shiftKey: true}, {altKey: true}, {button: 1}]) {
    const headings = [new Element('h2', 'One'), new Element('h2', 'Two')];
    const nav = page([article(headings)]).navigation[0]; const details = nav.querySelectorAll('details')[0];
    details.open = true; links(nav)[0].listeners.click(event);
    assert.equal(details.open, true); assert.equal(headings[0].focused, undefined);
    assert.equal(headings[0].hasAttribute('tabindex'), false);
  }
});
test('separate article blocks stay independent and nested content creates only one navigation', () => {
  const nested = article([new Element('h2', 'Nested one'), new Element('h3', 'Nested two')], 'article-body');
  const outer = article([]); outer.append(nested);
  const second = article([new Element('h2', 'Second one'), new Element('h2', 'Second two')]);
  const result = page([outer, second]);
  assert.equal(result.navigation.length, 2);
  assert.deepEqual(result.navigation.map(nav => links(nav).length), [2, 2]);
  const ids = result.body.querySelectorAll('[id]').map(node => node.id);
  assert.equal(new Set(ids).size, ids.length);
});
