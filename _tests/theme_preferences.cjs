const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
function page(options={}){
 const values=new Map(options.saved==null?[]:[['theme',options.saved]]),events=new Map(),mediaEvents=[];
 const controls={getterError:false,readError:false,writeError:false,...options};
 const root={dataset:{}};
 const button=options.noButton?null:{attrs:new Map([['aria-label','深色模式']]),listeners:new Map(),setAttribute(key,value){this.attrs.set(key,String(value));},getAttribute(key){return this.attrs.get(key)??null;},addEventListener(key,fn){this.listeners.set(key,fn);}};
 const storage={getItem(key){if(controls.readError)throw Error('synthetic read failure');return values.get(key)??null;},setItem(key,value){if(controls.writeError)throw Error('synthetic write failure');values.set(key,String(value));}};
 const media={matches:options.dark===true};
 if(options.legacy)media.addListener=fn=>mediaEvents.push(fn);else media.addEventListener=(name,fn)=>{assert.equal(name,'change');mediaEvents.push(fn);};
 const context=vm.createContext({console,document:{documentElement:root,querySelector:()=>button,querySelectorAll:()=>[]},matchMedia:()=>media,addEventListener(name,fn){events.set(name,fn);}});
 Object.defineProperty(context,'localStorage',{get(){if(controls.getterError)throw Error('synthetic getter failure');return storage;}});context.window=context;
 vm.runInContext(fs.readFileSync(process.env.SITE_THEME_TEST_SCRIPT||path.join(__dirname,'../assets/js/site.js'),'utf8'),context);
 return {values,controls,root,button,storage,media,
  theme:()=>root.dataset.theme||'light',
  click:()=>button.listeners.get('click')(),
  system(dark){media.matches=dark;for(const listener of mediaEvents)listener({matches:dark});},
  storageEvent(key='theme',newValue=values.get('theme')??null,area=storage){events.get('storage')?.({key,newValue,storageArea:area});}
 };
}
for(const [saved,dark,expected]of [[null,false,'light'],[null,true,'dark'],['light',true,'light'],['dark',false,'dark']])test(`initial preference ${saved}, system dark=${dark}`,()=>assert.equal(page({saved,dark}).theme(),expected));
for(const saved of ['auto','','unexpected'])test(`invalid saved preference ${JSON.stringify(saved)} follows system without rewriting storage`,()=>{
 const current=page({saved,dark:true});assert.equal(current.theme(),'dark');assert.equal(current.values.get('theme'),saved);
});
test('an unselected theme follows subsequent system changes without creating a saved override',()=>{
 const current=page();current.system(true);assert.equal(current.theme(),'dark');current.system(false);assert.equal(current.theme(),'light');assert.equal(current.values.has('theme'),false);
});
test('manual selection persists and system changes cannot replace it',()=>{
 const current=page();current.click();assert.equal(current.theme(),'dark');assert.equal(current.values.get('theme'),'dark');current.system(true);current.system(false);assert.equal(current.theme(),'dark');
});
test('explicit light remains light across system changes',()=>{
 const current=page({saved:'light',dark:true});current.system(false);current.system(true);assert.equal(current.theme(),'light');
});
test('failed persistence keeps the manual selection in this page across system changes',()=>{
 const current=page({writeError:true});current.click();current.system(true);current.system(false);assert.equal(current.theme(),'dark');assert.equal(current.values.has('theme'),false);
});
for(const failure of ['getterError','readError'])test(`initial ${failure} keeps theme controls usable`,()=>{
 const current=page({[failure]:true,dark:true});assert.equal(current.theme(),'dark');current.click();assert.equal(current.theme(),'light');
});
test('a temporarily blocked getter can recover on a later manual save',()=>{
 const current=page({getterError:true});current.click();assert.equal(current.theme(),'dark');current.controls.getterError=false;current.click();assert.equal(current.values.get('theme'),'light');
});
test('storage notifications use the current saved value rather than stale event payloads',()=>{
 const current=page();current.values.set('theme','dark');current.storageEvent('theme','light');assert.equal(current.theme(),'dark');current.values.set('theme','light');current.storageEvent('theme','dark');assert.equal(current.theme(),'light');
});
test('removing a saved preference resumes live system following',()=>{
 const current=page({saved:'dark'});current.values.delete('theme');current.storageEvent();assert.equal(current.theme(),'light');current.system(true);assert.equal(current.theme(),'dark');
});
test('storage clear notification re-reads current preference',()=>{
 const current=page({saved:'dark'});current.values.delete('theme');current.storageEvent(null);assert.equal(current.theme(),'light');
});
test('unrelated keys and session storage events do not replace this page preference',()=>{
 const current=page({writeError:true});current.click();current.storageEvent('unrelated');assert.equal(current.theme(),'dark');current.storageEvent('theme',null,{});assert.equal(current.theme(),'dark');
});
test('a failed cross-page read leaves the current manual choice intact',()=>{
 const current=page({writeError:true});current.click();current.values.set('theme','light');current.controls.readError=true;current.storageEvent();assert.equal(current.theme(),'dark');
});
test('legacy media listeners retain live theme following',()=>{
 const current=page({legacy:true});current.system(true);assert.equal(current.theme(),'dark');
});
test('the fixed-name toggle exposes the effective dark state',()=>{
 const current=page();assert.equal(current.button.getAttribute('aria-pressed'),'false');current.system(true);assert.equal(current.button.getAttribute('aria-pressed'),'true');current.click();assert.equal(current.button.getAttribute('aria-pressed'),'false');assert.equal(current.button.getAttribute('aria-label'),'深色模式');
});
test('pages without a toggle can still follow system and saved preferences',()=>{
 const current=page({noButton:true});current.system(true);assert.equal(current.theme(),'dark');current.values.set('theme','light');current.storageEvent();assert.equal(current.theme(),'light');
});
