const root = document.documentElement;
const toggle = document.querySelector('.theme');
const system = matchMedia('(prefers-color-scheme: dark)');
function updateTheme() {
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : system.matches;
  toggle.setAttribute('aria-label', dark ? '切换到浅色' : '切换到深色');
  toggle.title = toggle.getAttribute('aria-label');
  toggle.dataset.dark = String(dark);
}
updateTheme();
toggle.hidden = false;
toggle.addEventListener('click', () => {
  root.dataset.theme = toggle.dataset.dark === 'true' ? 'light' : 'dark';
  try { localStorage.setItem('wes-theme', root.dataset.theme); } catch {}
  updateTheme();
});
system.addEventListener('change', updateTheme);
const printCV = document.querySelector('#print-cv');
if (printCV) {
  printCV.hidden = false;
  printCV.addEventListener('click', () => window.print());
}
