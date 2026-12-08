// Before anything is painted, so not a module: the theme chosen last time, under the same name as the other webs.
try {
  if (localStorage.getItem('tabler-theme') === 'dark') document.documentElement.dataset.bsTheme = 'dark';
} catch { /* light */ }
