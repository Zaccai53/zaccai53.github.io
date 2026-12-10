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
