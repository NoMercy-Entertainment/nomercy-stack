// Pin the language shown now: load the current language's own kc_locale link once, so the
// session keeps it (the saved account locale would otherwise win after sign-in).
(function () {
  var menu = document.getElementById('kc-locale-dropdown');
  var url = menu && menu.getAttribute('data-nm-locale-pin');
  if (!url) return;
  if (new URLSearchParams(window.location.search).has('kc_locale')) return;
  window.location.replace(url);
})();
