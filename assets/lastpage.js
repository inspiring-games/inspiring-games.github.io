/* Remembers which of the four pages was visited last, and opens it when the site is entered
   fresh at the front page (for example by typing biblegems.online or using a bookmark). */
(function () {
  'use strict';
  var KEY = 'biblegems-last-page';
  var PAGES = { '': 'index.html', 'index': 'index.html', 'two-years': 'two-years.html',
                'three-years': 'three-years.html', 'cross-references': 'cross-references.html' };
  var page = PAGES[location.pathname.split('/').pop().replace(/\.html$/, '')];
  if (!page) return;
  try {
    if (page === 'index.html') {
      var last = localStorage.getItem(KEY);
      var valid = last && Object.keys(PAGES).some(function (k) { return PAGES[k] === last; });
      var nav = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || {};
      var internal = false;
      try { internal = !!document.referrer && new URL(document.referrer).origin === location.origin; } catch (e) {}
      // only a fresh visit is redirected: not a click on "1 year", a reload, or back/forward
      if (valid && last !== 'index.html' && (nav.type || 'navigate') === 'navigate' && !internal) {
        location.replace(last + location.search + location.hash);
        return;
      }
    }
    localStorage.setItem(KEY, page);
  } catch (e) { /* storage unavailable: just show the page */ }
})();
