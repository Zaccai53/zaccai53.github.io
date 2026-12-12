"""Actual locked builds test the published search index and inert text boundary."""
from html.parser import HTMLParser
from pathlib import Path
import json,os,re,shutil,subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
class Node:
 def __init__(self,tag='',attrs=()):self.tag=tag;self.attrs=dict(attrs);self.children=[]
 def all(self,tag=None,attr=None):
  return [x for c in self.children if isinstance(c,Node) for x in ([c] if(tag is None or c.tag==tag)and(attr is None or attr in c.attrs)else[])+c.all(tag,attr)]
 def text(self):return ''.join(x if isinstance(x,str)else('' if x.tag in('script','style')else x.text())for x in self.children)
class Page(HTMLParser):
 def __init__(self,data):super().__init__(convert_charrefs=True);self.root=Node();self.stack=[self.root];self.feed(data)
 def handle_starttag(self,t,a):
  n=Node(t,a);self.stack[-1].children.append(n)
  if t not in('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):self.stack.append(n)
 def handle_endtag(self,t):
  for i in range(len(self.stack)-1,0,-1):
   if self.stack[i].tag==t:self.stack=self.stack[:i];break
 def handle_data(self,s):self.stack[-1].children.append(s)
def words(s):return re.sub(r'\s+',' ',s).strip()
class SearchBuildTests(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory(prefix='site-search-');self.addCleanup(tmp.cleanup);self.root=Path(tmp.name);self.source=self.root/'source';self.build=self.root/'build'
  shutil.copytree(ROOT,self.source,ignore=shutil.ignore_patterns('.git','_site','.jekyll-cache','.sass-cache','__pycache__'))
 def clear(self):shutil.rmtree(self.source/'_posts');(self.source/'_posts').mkdir()
 def post(self,name,title,body,extra=''):
  p=self.source/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('---\nlayout: post\ntitle: '+json.dumps(title,ensure_ascii=False)+'\n'+extra+'---\n'+body)
 def run_build(self):
  env=dict(os.environ,BUNDLE_FROZEN='true',JEKYLL_ENV='production',BUNDLE_GEMFILE=str(self.source/'Gemfile'))
  result=subprocess.run(['bundle','_2.7.2_','exec','jekyll','build','--source',str(self.source),'--destination',str(self.build),'--disable-disk-cache'],env=env,cwd=self.source,capture_output=True,text=True,timeout=60);self.assertEqual(result.returncode,0,result.stdout+result.stderr)
  self.html=(self.build/'search/index.html').read_text();self.page=Page(self.html).root;return self.page.all('li','data-search-entry')
 def test_default_published_set_full_native_fallback_and_archive_entry(self):
  rows=self.run_build();self.assertEqual(len(rows),2);self.assertEqual(len(self.page.all('template','data-search-body')),2)
  controls=[n for n in self.page.all()if n.attrs.get('class')=='search-controls'][0];self.assertIn('hidden',controls.attrs)
  self.assertTrue(all('hidden'not in n.attrs for n in rows));self.assertIn('href="/search/"',(self.build/'archive/index.html').read_text())
  self.assertEqual(len(self.page.all('input')),1);self.assertEqual(self.page.all('input')[0].attrs['type'],'search')
 def test_empty_published_set_has_native_empty_message(self):
  self.clear();rows=self.run_build();self.assertEqual(rows,[]);self.assertIn('共 0 篇已发布文章',self.html)
  empty=[n for n in self.page.all('p')if n.attrs.get('id')=='site-search-empty'][0];self.assertNotIn('hidden',empty.attrs)
 def test_full_bodies_entities_code_and_template_terminators_remain_only_text(self):
  self.clear();body='''正文独有词海风航线。ＡＢＣ Café 😀。

<div>数字实体 &#x1F600; 命名实体 &eacute; &amp;</div>

`&amp;` `&#x1F600;`

```html
</template><img src="https://invalid.example/never" onerror="window.__searchBad=1"><script>window.__searchBad=2</script>
```
''';self.post('_posts/2020-01-01-text.md','<完整标题> & ＡＢＣ [x].*',body,'permalink: /writing/search-text/\n');rows=self.run_build();self.assertEqual(len(rows),1)
  t=rows[0].all('template')[0];self.assertEqual(t.all(),[]);self.assertEqual(len(self.page.all('template')),1);self.assertEqual(self.page.all('img'),[])
  target=Page((self.build/'writing/search-text/index.html').read_text()).root;actual=[n for n in target.all()if 'post-content'in n.attrs.get('class','').split()][0]
  self.assertEqual(words(t.text()),words(actual.text()));self.assertIn('数字实体 😀 命名实体 é &',t.text());self.assertIn('&amp; &#x1F600;',t.text());self.assertIn('</template><img',t.text());self.assertIn('<script>window.__searchBad=2</script>',t.text());self.assertIn('正文独有词海风航线',t.text())
  title=rows[0].all('span','data-search-title')[0];self.assertEqual(title.text(),'<完整标题> & ＡＢＣ [x].*');self.assertEqual(title.all(),[])
 def test_order_custom_urls_duplicates_and_default_publish_exclusions(self):
  self.clear();self.post('_posts/2020-01-01-one.md','Same','first body');self.post('_posts/2021-01-01-two.md','Same','second body','permalink: /writing/custom/\n');self.post('_posts/2022-01-01-three.md','third','third body')
  self.post('_posts/2023-01-01-hidden.md','UNPUBLISHED','SECRETUNPUBLISHED','published: false\n');self.post('_posts/2999-01-01-future.md','FUTURE','SECRETFUTURE');self.post('_drafts/hidden.md','DRAFT','SECRETDRAFT')
  rows=self.run_build();self.assertEqual([n.all('span','data-search-title')[0].text()for n in rows],['third','Same','Same']);self.assertEqual(rows[1].all('a')[0].attrs['href'],'/writing/custom/')
  for s in ['UNPUBLISHED','SECRETFUTURE','SECRETDRAFT']:self.assertNotIn(s,self.html)
 def test_offline_search_input_templates_links_and_manifest_move_intact(self):
  rows=self.run_build();output=self.root/'离线 # %';result=subprocess.run([os.sys.executable,str(ROOT/'_tools/export_offline.py'),str(self.build),str(output)],capture_output=True,text=True,timeout=30);self.assertEqual(result.returncode,0,result.stdout+result.stderr)
  page=Page((output/'search/index.html').read_text()).root;self.assertEqual(len(page.all('template')),len(rows));self.assertEqual(page.all('input')[0].attrs['id'],'site-search-input')
  for n in page.all('li','data-search-entry'):
   href=n.all('a')[0].attrs['href'];self.assertTrue((output/'search'/href).is_file(),href)
  self.assertIn('../search/index.html',(output/'archive/index.html').read_text());self.assertEqual(json.loads((output/'OFFLINE.json').read_text())['pages'],8)
if __name__=='__main__':unittest.main()
