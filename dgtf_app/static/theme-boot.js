try {
  var _tm = localStorage.getItem('dgtf_theme') || 'native';
  var _ths = 'dark';
  if (_tm === 'light') _ths = 'light';
  else if (_tm === 'dark') _ths = 'dark';
  else if (_tm === 'system') _ths = (window.matchMedia &&
    window.matchMedia('(prefers-color-scheme: light)').matches) ? 'light' : 'native';
  else _ths = 'native';
  document.documentElement.dataset.theme = _ths;
} catch (e) {}
