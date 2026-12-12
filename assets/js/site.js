const root = document.documentElement;
const themeButton = document.querySelector('.theme-toggle');
const systemTheme = window.matchMedia('(prefers-color-scheme: dark)');
const readThemePreference = () => {
  const saved = localStorage.getItem('theme');
  return saved === 'dark' || saved === 'light' ? saved : null;
};
let themePreference = null;
try {
  themePreference = readThemePreference();
} catch {
  // Storage can be unavailable in embedded pages or under privacy settings.
}

const applyTheme = () => {
  const theme = themePreference || (systemTheme.matches ? 'dark' : 'light');
  root.dataset.theme = theme;
  themeButton?.setAttribute('aria-pressed', String(theme === 'dark'));
};
applyTheme();

themeButton?.addEventListener('click', () => {
  // Keep the choice in memory even if saving it is blocked.
  themePreference = root.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme();
  try {
    localStorage.setItem('theme', themePreference);
  } catch {
    // The current page can still change theme when persistence is unavailable.
  }
});

const onSystemThemeChange = () => {
  if (themePreference === null) applyTheme();
};
if (typeof systemTheme.addEventListener === 'function') {
  systemTheme.addEventListener('change', onSystemThemeChange);
} else {
  systemTheme.addListener?.(onSystemThemeChange);
}
window.addEventListener('storage', (event) => {
  if (event.key !== 'theme' && event.key !== null) return;
  try {
    if (event.storageArea !== localStorage) return;
    // Another write may already have overtaken this queued event.
    themePreference = readThemePreference();
  } catch {
    return;
  }
  applyTheme();
});

const links = [...document.querySelectorAll('.dock-link[data-section]')];
const sections = links
  .map((link) => document.getElementById(link.dataset.section))
  .filter(Boolean);

if (sections.length) {
  let updatePending = false;
  const updateNavigation = () => {
    updatePending = false;
    const readingLine = Math.min(window.innerHeight * .3, 200);
    let current = sections[0];
    sections.forEach((section) => {
      if (section.getBoundingClientRect().top <= readingLine) current = section;
    });
    if (window.scrollY > 0 && window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) {
      current = sections[sections.length - 1];
    }
    links.forEach((link) => {
      const active = link.dataset.section === current.id;
      link.classList.toggle('is-active', active);
      if (active) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  };
  const scheduleUpdate = () => {
    if (updatePending) return;
    updatePending = true;
    window.requestAnimationFrame(updateNavigation);
  };
  window.addEventListener('scroll', scheduleUpdate, { passive: true });
  window.addEventListener('resize', scheduleUpdate);
  window.addEventListener('hashchange', scheduleUpdate);
  window.addEventListener('load', scheduleUpdate);
  document.fonts?.ready.then(scheduleUpdate);
  scheduleUpdate();
}

// Progressive reading navigation: short articles retain their original DOM.
// Keep author-provided fragment identifiers intact, including unusual IDs.
const articleIdCounts = new Map();
document.querySelectorAll('[id]').forEach((element) => {
  articleIdCounts.set(element.id, (articleIdCounts.get(element.id) || 0) + 1);
});
let articleAnchorNumber = 0;
const unusedArticleId = (prefix) => {
  let id;
  do { id = `${prefix}-${++articleAnchorNumber}`; } while (articleIdCounts.has(id));
  articleIdCounts.set(id, 1);
  return id;
};
document.querySelectorAll('.article-body, .post-content').forEach((content) => {
  if (content.parentElement?.closest('.article-body, .post-content')) return;
  const headings = [...content.querySelectorAll('h2, h3')].filter((heading) =>
    heading.textContent.trim() && !heading.closest('[hidden]')
    && (!heading.id || articleIdCounts.get(heading.id) === 1));
  if (headings.length < 2) return;
  content.setAttribute('data-article-toc', '');
  const navigation = document.createElement('nav');
  navigation.className = 'article-toc';
  navigation.setAttribute('aria-label', '文章目录');
  navigation.id = unusedArticleId('article-contents');
  const details = document.createElement('details');
  const summary = document.createElement('summary');
  summary.textContent = `文章目录 · ${headings.length} 节`;
  const list = document.createElement('ol');
  headings.forEach((heading) => {
    if (!heading.id) heading.id = unusedArticleId('article-section');
    const item = document.createElement('li');
    if (heading.tagName === 'H3') item.className = 'article-toc-subsection';
    const link = document.createElement('a');
    link.href = `#${encodeURIComponent(heading.id)}`;
    link.textContent = heading.textContent.trim();
    link.addEventListener('click', (event) => {
      if (event && (event.button > 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) return;
      details.open = false;
      if (!heading.hasAttribute('tabindex')) heading.setAttribute('tabindex', '-1');
      // Native fragment navigation handles scrolling and history. Move focus
      // without introducing a second scroll animation for keyboard readers.
      heading.focus({ preventScroll: true });
    });
    item.append(link);
    list.append(item);
  });
  details.append(summary, list);
  navigation.append(details);
  content.before(navigation);
});

// Reading position is a transient viewport aid, not a saved reading history.
(() => {
  const articles = [...document.querySelectorAll('.article-body, .post-content')]
    .filter(content => !content.parentElement?.closest('.article-body, .post-content'));
  // This site's article pages have one body. Do not combine unrelated bodies.
  if (articles.length !== 1 || !document.body) return;
  const content = articles[0];
  if (typeof content.getBoundingClientRect !== 'function') return;
  let indicator = null;
  let fill = null;
  let label = null;
  let pending = false;
  const updateReadingProgress = () => {
    pending = false;
    const rect = content.getBoundingClientRect();
    const viewport = window.innerHeight;
    const available = rect.height - viewport;
    const visible = Number.isFinite(available) && Number.isFinite(rect.top)
      && viewport > 0 && available > 1;
    if (!visible && !indicator) return;
    if (!indicator) {
      indicator = document.createElement('div');
      indicator.className = 'article-reading-progress';
      indicator.setAttribute('role', 'progressbar');
      indicator.setAttribute('aria-label', '正文阅读进度');
      indicator.setAttribute('aria-valuemin', '0');
      indicator.setAttribute('aria-valuemax', '100');
      label = document.createElement('span');
      label.className = 'article-reading-progress-label';
      label.setAttribute('aria-hidden', 'true');
      fill = document.createElement('span');
      fill.className = 'article-reading-progress-fill';
      fill.setAttribute('aria-hidden', 'true');
      indicator.append(label, fill);
      document.body.append(indicator);
    }
    indicator.hidden = !visible;
    document.documentElement.classList.toggle('has-reading-progress', visible);
    if (!visible) return;
    const value = Math.round(Math.max(0, Math.min(1, -rect.top / available)) * 100);
    indicator.setAttribute('aria-valuenow', String(value));
    indicator.setAttribute('aria-valuetext', `正文阅读进度 ${value}%`);
    label.textContent = `正文阅读进度 ${value}%`;
    fill.style.width = `${value}%`;
  };
  const scheduleReadingProgress = () => {
    if (pending) return;
    pending = true;
    window.requestAnimationFrame(updateReadingProgress);
  };
  window.addEventListener('scroll', scheduleReadingProgress, { passive: true });
  window.addEventListener('resize', scheduleReadingProgress);
  window.addEventListener('pageshow', scheduleReadingProgress);
  window.addEventListener('load', scheduleReadingProgress, true);
  document.fonts?.ready.then(scheduleReadingProgress);
  if (typeof ResizeObserver === 'function') {
    const observer = new ResizeObserver(scheduleReadingProgress);
    observer.observe(content);
    observer.observe(document.body);
  }
  scheduleReadingProgress();
})();

// Published-post search uses only inert, build-rendered text already in the page.
(() => {
  const search = document.querySelector?.('[data-site-search]');
  if (!search || typeof search.querySelector !== 'function') return;
  const input = search.querySelector('#site-search-input');
  const clear = search.querySelector('#site-search-clear');
  const count = search.querySelector('#site-search-count');
  const empty = search.querySelector('#site-search-empty');
  const controls = search.querySelector('.search-controls');
  const fallback = search.querySelector('.search-fallback');
  if (!input || !clear || !count || !empty || !controls || !fallback) return;
  const key = value => String(value).normalize('NFKC').toLowerCase().replace(/\s+/gu, ' ').trim();
  const entries = [...search.querySelectorAll('[data-search-entry]')].map(row => {
    const title = row.querySelector('[data-search-title]');
    const body = row.querySelector('template[data-search-body]');
    if (!title || !body?.content) return null;
    return { row, title: key(title.textContent), body: key(body.content.textContent) };
  });
  // An incomplete index must keep the complete native link list as a fallback.
  if (entries.some(entry => !entry)) return;
  const renderSearch = () => {
    const query = key(input.value);
    let matches = 0;
    entries.forEach(entry => {
      const match = !query || entry.title.includes(query) || entry.body.includes(query);
      entry.row.hidden = !match;
      if (match) matches += 1;
    });
    count.textContent = `显示 ${matches} / ${entries.length} 篇文章`;
    empty.hidden = matches > 0;
    empty.textContent = entries.length ? '没有匹配文章。请更换文字或清空查找。' : '暂时还没有已发布的博客文章。';
    clear.disabled = !input.value;
    input.disabled = entries.length === 0;
  };
  input.addEventListener('input', renderSearch);
  clear.addEventListener('click', () => {
    input.value = '';
    renderSearch();
    input.focus({ preventScroll: true });
  });
  window.addEventListener('pageshow', renderSearch);
  renderSearch();
  controls.hidden = false;
  fallback.hidden = true;
})();
