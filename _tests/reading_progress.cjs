const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../assets/js/site.js'), 'utf8');
const script = source.slice(source.indexOf('// Reading position is a transient viewport aid'));
assert(script.startsWith('// Reading position'));
class Element {
  constructor() { this.attrs = {}; this.children = []; this.style = {}; this.rect = {top: 0, height: 2000}; this.parentElement = null; }
  setAttribute(key, value) { this.attrs[key] = value; }
  append(...children) { this.children.push(...children); }
  getBoundingClientRect() { this.measurements = (this.measurements || 0) + 1; return this.rect; }
}
function page({height = 2000, top = 0, viewport = 800, count = 1, observer = true} = {}) {
  const bodies = Array.from({length: count}, () => new Element());
  bodies.forEach(b => { b.rect = {height, top}; b.parentElement = {closest: () => null}; b.textContent = '正文不需要章节标题'; });
  const body = new Element(), listeners = {}, frames = [], classes = new Set(), observations = [];
  const document = {body, activeElement: {id:'unchanged-focus'}, querySelectorAll: () => bodies,
    documentElement: {classList: {toggle(name, on) { on ? classes.add(name) : classes.delete(name); }}}, createElement: () => new Element()};
  const context = {document, innerHeight: viewport, requestAnimationFrame: fn => frames.push(fn),
    addEventListener: (name, fn, options) => {listeners[name] = {fn, options};},
    fetch() {throw new Error('No network allowed');}, localStorage: new Proxy({}, {get() {throw new Error('No reading storage allowed');}})};
  context.window = context;
  if (observer) context.ResizeObserver = class {constructor(fn) {context.resizeObserved = fn;} observe(node) {observations.push(node);}};
  vm.runInNewContext(script, context);
  return {bodies, body, context, listeners, frames, classes, observations,
    flush() { const queued = frames.splice(0); queued.forEach(fn => fn()); },
    event(name) {listeners[name].fn();},
    indicator() {return body.children[0];},
    value() {return Number(body.children[0].attrs['aria-valuenow']);}};
}
test('no body and multiple independent articles add no progress or listeners', () => {
  for (const count of [0, 2]) { const p=page({count});p.flush();assert.equal(p.body.children.length,0);assert.deepEqual(Object.keys(p.listeners),[]); }
});
test('short, zero-height and single-screen bodies add no empty indicator', () => {
  for (const height of [0, 200, 800, 801]) {const p=page({height});p.flush();assert.equal(p.body.children.length,0);}
});
test('headingless long article gets a named determinate non-live progressbar', () => {
  const p=page();p.flush();const i=p.indicator();assert.equal(i.attrs.role,'progressbar');assert.equal(i.attrs['aria-label'],'正文阅读进度');assert.equal(i.attrs['aria-valuemin'],'0');assert.equal(i.attrs['aria-valuemax'],'100');assert.equal(i.attrs['aria-live'],undefined);assert.equal(i.attrs.tabindex,undefined);assert.equal(p.value(),0);assert.equal(i.hidden,false);assert(p.classes.has('has-reading-progress'));
});
test('actual body top and body height define zero middle and end inclusively', () => {
  const p=page();p.flush();for(const [top,expected] of [[100,0],[0,0],[-600,50],[-1200,100],[-99999,100]]) {p.bodies[0].rect.top=top;p.event('scroll');p.flush();assert.equal(p.value(),expected);assert.equal(p.indicator().children[1].style.width,expected+'%');}
});
test('footer length and scrollY are not inputs to the body progress estimate', () => {
  const p=page({top:-1200});p.context.scrollY=999999;p.context.document.documentElement.scrollHeight=99999999;p.flush();assert.equal(p.value(),100);
});
test('passive scroll events coalesce one measurement per animation frame', () => {
  const p=page();assert.equal(p.listeners.scroll.options.passive,true);p.flush();const n=p.bodies[0].measurements;for(let i=0;i<20;i++)p.event('scroll');assert.equal(p.frames.length,1);assert.equal(p.bodies[0].measurements,n);p.flush();assert.equal(p.bodies[0].measurements,n+1);
});
test('resize hides a formerly long body and restores it without duplicate DOM', () => {
  const p=page();p.flush();const i=p.indicator();p.context.innerHeight=2200;p.event('resize');p.flush();assert.equal(i.hidden,true);assert(!p.classes.has('has-reading-progress'));p.context.innerHeight=800;p.event('resize');p.flush();assert.equal(i.hidden,false);assert.equal(p.body.children.length,1);
});
test('short body growing on captured resource load creates the indicator', () => {
  const p=page({height:200,observer:false});p.flush();p.bodies[0].rect.height=2000;p.event('load');p.flush();assert.equal(p.listeners.load.options,true);assert.equal(p.value(),0);assert.equal(p.indicator().hidden,false);
});
test('body layout observation catches changes above article as well as its content', () => {
  const p=page();assert.deepEqual(p.observations,[p.bodies[0],p.body]);p.flush();p.bodies[0].rect.top=-300;p.context.resizeObserved();p.flush();assert.equal(p.value(),25);
});
test('pageshow restores actual current position without moving focus or article text', () => {
  const p=page();const focus=p.context.document.activeElement,text=p.bodies[0].textContent;p.flush();p.bodies[0].rect.top=-900;p.event('pageshow');p.flush();assert.equal(p.value(),75);assert.equal(p.context.document.activeElement,focus);assert.equal(p.bodies[0].textContent,text);
});
test('invalid or zero viewport measurements cannot produce NaN progress', () => {
  for(const viewport of [0,NaN,Infinity]) {const p=page({viewport});p.flush();assert.equal(p.body.children.length,0);}
  const p=page();p.flush();p.bodies[0].rect.top=NaN;p.event('resize');p.flush();assert.equal(p.indicator().hidden,true);
});
test('print hides progress and visual progress adds no transition or interaction', () => {
  const css=fs.readFileSync(path.join(__dirname,'../assets/css/main.css'),'utf8');assert.match(css,/@media print \{ \.article-reading-progress \{ display: none !important; \} \}/);assert.match(css,/\.article-reading-progress \{[^}]*pointer-events: none/);assert(!css.slice(css.indexOf('/* Fixed outside')).includes('transition:'));assert.match(css,/\.has-reading-progress \.article-toc \{ top: 2\.25rem; \}/);
});
