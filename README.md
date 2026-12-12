# Personal site

Jekyll site with local and GitHub Actions build checks. CI checks changes on push, pull request, or manual dispatch; it has read-only repository access and does not deploy GitHub Pages. Pages currently publishes the `main` branch separately.

## Run the checks

Use Ruby 3.3, Bundler 2.7.2, Node 24 and Python 3.9 or newer. The lockfile includes macOS and x86_64 Linux platforms. Install the exact locked dependencies, then build:

```sh
BUNDLE_FROZEN=true bundle _2.7.2_ install
node --check assets/js/theme-init.js
node --check assets/js/site.js
node --test _tests/theme_preferences.cjs _tests/article_toc.cjs _tests/reading_progress.cjs _tests/site_search.cjs
python3 -m unittest discover -s _tests -p 'test_*.py' -v
JEKYLL_ENV=production BUNDLE_FROZEN=true bundle _2.7.2_ exec jekyll build --destination _site --disable-disk-cache
python3 _tests/check_build.py _site --source . --site-url https://zaccai53.github.io
git diff --exit-code -- Gemfile.lock
```

The generated-site checker rejects missing local `href`, `src`, and SVG `xlink:href` targets, missing HTML/SVG anchors, paths outside the build directory, and empty builds. Absolute links to the supplied site origin are checked locally; external sites are not requested. Each page must include exactly one blocking local `theme-init.js` script: an executable classic script, with no async, defer, or nomodule attribute. The checker recognizes the standard JavaScript MIME aliases and legacy language/event filters, and retains the first duplicate attribute as HTML does. JSON/data blocks, unsupported types, and MIME parameters do not qualify. Both generated JavaScript assets must match their source bytes. Attribute classification follows [HTML script preparation](https://html.spec.whatwg.org/multipage/scripting.html#prepare-the-script-element) and [JavaScript MIME essence matching](https://mimesniff.spec.whatwg.org/#javascript-mime-type-essence-match). An optional `--report report.json` writes the same JSON printed to stdout; any issue exits with status 1.

This is a static build check, not a browser or external-link test. It does not inspect CSS `url()`, `srcset`, or network availability, execute JavaScript, or emulate the full HTML parser, CSP, or browser runtime. The existing theme tests cover stored preferences and browser API failure paths. README and the `_tests` directory are excluded from published resources.

GitHub Actions pins its official actions to complete commit SHAs. When changing Ruby or Node versions, refresh those pins and verify the full workflow. A green build does not publish or merge changes.

## 屏幕阅读长内容

文章正文中的连续长地址和标识符可在屏幕上换行。代码块保留原始空白和行结构，宽表格保留各列内容；超出正文宽度时仅在代码块或表格内横向滚动，不再撑宽整页。支持将原生滚动区域纳入键盘导航的浏览器中，可用Tab进入后用方向键查看右侧内容，焦点处显示轮廓。这些规则仅用于屏幕，不改变文章源码或打印排版。

## 打印与保存PDF

浏览器打印时采用独立的浅色排版，不受当前深浅主题影响。文章标题、日期、正文和页脚保留；浮动导航、跳转按钮和底部模糊层隐藏，文章不再保留屏幕用的最小高度和大段留白。主页作品展示改为紧凑文字列表，保留项目说明并在外部链接后打印完整地址；正文外部链接也显示地址，代码行可换行。

在 **Mac mini** 的浏览器中打开页面，再使用浏览器“打印／存储为PDF”即可；无需切换屏幕主题。打印不会改写主题偏好，关闭打印后沿用原来的屏幕排版。实际分页由纸张、边距、缩放和可用字体决定，长文章仍可自然分页。


## 博客归档

首页“浏览博客归档”进入 `/archive/`，按发布时间倒序列出全部已发布博客文章，显示总数、完整标题和日期；没有文章时显示空态。首页的手选笔记保持独立，旧文章地址和 Atom 订阅不变。

归档直接使用 Jekyll 的 [`site.posts`](https://jekyllrb.com/docs/variables/#site-variables)，不维护第二份文章清单。向 `_posts/` 添加符合 Jekyll 命名与 front matter 的文章后，重新构建即可自动纳入。默认构建不包括 `_drafts/`、未来日期或 `published: false` 的文章；本功能不改变这些发布规则。`notes/` 等普通静态页不计入博客文章数。离线导出同样包含归档及其中的文章链接。

本地检查会实际冻结构建空归档、三篇文章及默认草稿/未来文章排除场景；合成文章只存在于临时测试目录。检查和构建成功不表示已发布到公开网站。

## 文章订阅

页脚的“订阅文章”打开`/feed.xml`，可将地址加入支持Atom的RSS阅读器。所有静态页与Jekyll布局均提供`rel=alternate`发现标记；布局使用现有jekyll-feed的[官方feed_meta标签](https://github.com/jekyll/jekyll-feed#meta-tags)，无新增依赖或订阅服务。订阅内容仍由既有`_posts`与插件生成，不改变文章、发布时间或已有订阅地址；`notes/`中的静态页面不会自动成为新订阅条目。

在 **Mac mini** 本地完成构建后，可点击页脚入口核对XML；本分支的构建成功不表示已发布到公开网站。网站目前按根路径部署，手写静态页面仍使用根相对路径。


## 离线分享包

已有 HTTP 站点保持原设计。若要在无服务、无账号、无网络环境下分享本项目的文章，先按上述命令构建，再使用 Python 3.9 或更新版本导出到**不存在的新目录**：

```sh
python3 _tools/export_offline.py _site ../personal-site-offline
```

在 **Mac mini** 的浏览器中打开导出目录的 `index.html`；将整个目录复制到 **MacBook** 后，可在 **MacBook** 的浏览器中打开同一入口。站内页面、跨页锚点、主题按钮和本地样式脚本均采用相对路径，移动目录不需要启动服务。Google 字体链接会移除，使用现有系统字体回退。普通外部链接、邮箱和文章订阅仍需要联网；订阅保留为公开站点的在线 Atom 地址，不提供离线 RSS。导出不会发布 Pages。

这是本项目构建的专用导出器，不抓取外部网站。它用 HTMLParser 处理页面引用，只接受与当前源码逐字节一致的两个 JavaScript、主样式和 favicon；主题生成但页面未引用的三个 Minima 资源不导出。未知本地文件、未支持的资源标签、外部资源、符号链接、越界路径、内联脚本、CSS `url()`/`@import` 和 SVG 外部资源会使导出失败。增加页面资源时，需审查导出器的范围与对应测试，不应简单放宽白名单。默认构建、文章源码和公开 HTTP 资源不被改写。

所有输入与引用先检查，随后排他创建输出目录；任何已有路径都拒绝覆盖。写入故障时保留新建的部分目录，返回失败，需人工检查或换一个新目录重试。`OFFLINE.json` 在全部文件写入后最后生成，包含文件大小和 SHA-256；只有有效的完整清单且文件摘要一致才代表导出完成。它不证明外部链接可用或内容已经发布。
# 文章阅读目录

文章的 `.post-content` 或 `.article-body` 中有至少两个具备可导航文字的 H2／H3 时，页面脚本会加入默认折叠的“文章目录”。三级标题可以先出现；重复或全角／半角同名标题仍按实际节点分别定位。现有唯一锚点保持，缺少ID的标题按文档顺序生成不冲突的锚点，不依赖标题转成slug。已有重复ID的标题不列入，以免跳到错误节点，也不改写原锚点。

目录保留完整纯文本，支持原生详情展开、键盘链接与浏览器历史；普通点击后收起目录并将焦点移至对应标题，修饰键／新页点击保持原生行为。只有带目录的文章设置标题滚动间距，避开顶部折叠导航；不增加动画，既有减弱动画偏好保持。长标题在窄屏换行，打印隐藏目录。

零／单节短文不会增加空壳目录；JavaScript不可用时仍保留完整文章与原锚点。目录是阅读辅助，不改Markdown、生成的文章HTML或Atom正文，不提供搜索或编辑。离线导出沿用既有4资产白名单，整个目录搬移后也可使用，不新增联网资源或本地存储。

在 **Mac mini** 上打开构建页面或完整离线目录；若已复制到 **MacBook**，在 **MacBook** 打开对应目录。源码交付不会发布GitHub Pages，也不代表线上已生效。


## 正文阅读进度

单篇文章的正文高于当前可视区域时，页面顶部渐进显示“正文阅读进度 N%”及细进度条。它按正文实际位置计算：正文起点到达窗口顶部为0%，正文末尾进入窗口底部为100%；文章前后的标题、页脚不会放大比例，滚出正文后仍限制在0—100%。这是当前窗口的阅读位置估计，不是已读字数、阅读时间或理解程度。

没有章节标题的长文同样支持；短文能在一屏容纳时不增加进度控件。窗口改变、字体与图片等布局变化会重新测量；不要求浏览器支持 ResizeObserver，原生加载和窗口事件仍可更新。页面中有多个独立正文区域时不合并它们的比例。目录、作者锚点、正文、浏览器历史与焦点保持原行为。

进度有可访问名称和0—100数值，但不以 live region 每次播报，也不增加键盘停靠点或动画；打印隐藏。JavaScript不可用仍可阅读完整正文，原目录的无脚本回退不变。功能不联网、不读取或写入阅读历史，主题原有存储合同保持。HTTP构建和完整搬移的离线包均可用，源码交付不代表GitHub Pages已经发布。

可在 **Mac mini** 的构建页面或离线目录验证滚动与窗口缩放；把完整目录复制到 **MacBook** 后，在 **MacBook** 打开对应页面也沿用同一静态脚本。专项与原回归：`node --test _tests/theme_preferences.cjs _tests/article_toc.cjs _tests/reading_progress.cjs _tests/site_search.cjs`。


## 离线文章全文搜索

从博客归档进入“搜索文章全文”（`/search/`），输入文字可在全部已发布博客的标题与正文中匹配。完整输入按字面查找，不作为正则表达式；忽略大小写、Unicode NFKC差异及连续空白差异，保留原发布时间顺序、完整标题和链接。可只匹配正文中的词；清空后恢复全部并把焦点留在输入框。页面显示结果数与无结果提示，不改变文章、锚点、目录或阅读进度。

检索材料由构建时的 `site.posts` 生成，与归档相同，不含默认构建排除的草稿、未来或 `published: false` 文章；普通 `notes/` 静态笔记不计入。正文先渲染Markdown、移除标签与非正文脚本样式，再保留纯文本；字面标签界定符转义放入惰性template，HTML字符引用仅由浏览器解析一次。编码后的标签、双重实体和代码文字作为文本检索，不作为HTML执行。

无需服务器、账号、fetch、额外资源或检索历史存储；现有主题偏好仍沿原存储语义。仅过滤当前页现有列表，不拼接结果HTML或请求新页面。无JavaScript时仍列出所有已发布文章的标题、日期和链接，完整正文与原站点独立可读；脚本初始化失败也保留列表。离线导出包含同一搜索页，搬移整个目录后仍可查询，但搜索反映生成此包时的文章快照。

在 **Mac mini** 打开完整离线目录的 `search/index.html`；若复制到 **MacBook**，在 **MacBook** 打开同一路径。源码交付与安全采用不代表GitHub Pages已发布。离线导出器仅新增本项目搜索输入与惰性文本模板所需标记，不放宽脚本、网络资源或事件属性规则。

## 搜索引擎发现入口

正常 Jekyll 构建现在生成 `/sitemap.xml` 和 `/robots.txt`，不增加插件或依赖。地图列出默认已发布的文章，以及普通HTML页面和无 front matter 的静态HTML（包括首页和精选笔记）；排除 `/404.html` 及名为 `404.html` 的错误页面、精确 `/assets/` 路径前缀、非HTML输出、feed和机器文件自身。`/assets-notes/` 等正常页面不会因名称相近被误排。目录的 `/index.html` 地址统一为尾斜线地址，再去重、排序；不伪造 `lastmod`。

文章和有 front matter 的页面可显式设置 `sitemap: false`，只是不列入地图，不会停止构建、阻止访问、撤销公开或阻止其他链接发现。默认构建继续排除草稿、未来日期和 `published: false`，不改变既有发布设置；手动使用预览构建选项不属于生产发布集合保证。

公开地址由现有 `_config.yml` 的 `url` 和 `baseurl` 经 Jekyll [absolute_url](https://jekyllrb.com/docs/liquid/filters/) 生成；XML采用 [Sitemaps协议](https://www.sitemaps.org/protocol.html) 的UTF-8、绝对URL与实体转义，Unicode路径按实际URL编码。当前根站点为 `https://zaccai53.github.io`，`baseurl` 为空；实际带 `/blog` 子路径的构建也会生成带该前缀的地图地址。地图列出的目录地址是此入口的首选URL，不新增或假称页面已有 `rel=canonical` 标签。

robots仅允许原有公共资源并声明地图，没有新建抓取屏蔽。依据[Google官方robots说明](https://developers.google.com/crawling/docs/robots-txt/create-robots-txt)，robots必须部署在对应host的根 `/robots.txt`；若将来改成项目子路径托管，子路径下的robots不会成为host根规则，须由根站点单独提供发现声明。地图也可由站点维护者另行提交，但本次没有部署、登录或提交。依据[Google地图说明](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)，提供地图不保证抓取、收录或排名。这个小型个人站点使用单文件地图；达到协议的50,000 URL或50MB上限时应再规划拆分，不宣称无限规模支持。

在 **Mac mini** 或 **MacBook** 的源码目录可本地构建后检查 `_site/sitemap.xml` 和 `_site/robots.txt`。真实构建回归覆盖公开集合、0/多文章、草稿／未来／不发布、显式排除、Unicode／XML转义、非空baseurl、目录合并、assets／404、原HTML和Atom字节保持。首次夹具因两次Atom构建时间相差一秒出现对照失败，已只在合成构建中固定时间；生产配置未改。

这两个在线crawler文件不属于离线阅读包；离线导出器只精确忽略根 `sitemap.xml` 与 `robots.txt`，仍先拒绝符号链接，其他未知文件仍拒绝，不放宽资源安全合同。正式离线包继续包含已完成的文章全文搜索和全部已发布阅读页，不声称file地址是可提交给搜索引擎的公开URL。
