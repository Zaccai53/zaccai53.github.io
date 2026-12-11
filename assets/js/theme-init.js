// Set the saved or system theme before styles can paint the page.
(() => {
  let preference = null;
  try { preference = localStorage.getItem('theme'); } catch { /* Keep system fallback. */ }
  document.documentElement.dataset.theme = preference === 'dark' || preference === 'light'
    ? preference : window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';

  // The dock is parsed later. Expose its state as soon as it exists, even when
  // the deferred interaction script is still loading.
  const syncButton = () => {
    const button = document.querySelector('.theme-toggle');
    if (!button) return false;
    button.setAttribute('aria-pressed', String(document.documentElement.dataset.theme === 'dark'));
    return true;
  };
  if (!syncButton()) {
    const observer = new MutationObserver(() => { if (syncButton()) observer.disconnect(); });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    document.addEventListener('DOMContentLoaded', () => { syncButton(); observer.disconnect(); }, { once: true });
  }
})();
