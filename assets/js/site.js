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

const observer = new IntersectionObserver((entries) => {
  const visible = entries
    .filter((entry) => entry.isIntersecting)
    .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];

  if (!visible) return;
  links.forEach((link) => {
    link.classList.toggle('is-active', link.dataset.section === visible.target.id);
  });
}, { rootMargin: '-20% 0px -62% 0px', threshold: [0, .25, .6] });

sections.forEach((section) => observer.observe(section));
