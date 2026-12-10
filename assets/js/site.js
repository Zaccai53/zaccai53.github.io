const root = document.documentElement;
const themeButton = document.querySelector('.theme-toggle');
let savedTheme;
try {
  savedTheme = localStorage.getItem('theme');
} catch {
  // Storage can be unavailable in embedded pages or under privacy settings.
}
const systemDark = window.matchMedia('(prefers-color-scheme: dark)').matches;

if (savedTheme === 'dark' || (!savedTheme && systemDark)) {
  root.dataset.theme = 'dark';
}

themeButton?.addEventListener('click', () => {
  const nextTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  root.dataset.theme = nextTheme;
  try {
    localStorage.setItem('theme', nextTheme);
  } catch {
    // The current page can still change theme when persistence is unavailable.
  }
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
