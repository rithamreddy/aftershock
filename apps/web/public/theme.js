// Light/dark choice, saved per browser. Loaded in <head> so the page never flashes the wrong theme.
(() => {
  const root = document.documentElement, KEY = 'aftershock-theme';
  let saved = null;
  try { saved = localStorage.getItem(KEY); } catch {}
  const label = () => document.querySelectorAll('.theme-btn').forEach((b) =>
    b.setAttribute('aria-label', root.dataset.theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'));
  const set = (t) => { root.dataset.theme = t; label(); document.dispatchEvent(new CustomEvent('themechange', { detail: t })); };
  document.addEventListener('DOMContentLoaded', label);
  set(saved || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  document.addEventListener('click', (e) => {
    const b = e.target.closest('.theme-btn');
    if (!b) return;
    const t = root.dataset.theme === 'dark' ? 'light' : 'dark';
    set(t);
    try { localStorage.setItem(KEY, t); } catch {}
  });
})();
