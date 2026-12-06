/* Remembers how far down the reading list you were, and scrolls back there next time.
   It stores the number of the first visible reading (not a pixel position), so it still
   works after changing language, rotating the phone or using another screen size. */
(function () {
  'use strict';
  var page = location.pathname.split('/').pop().replace(/\.html$/, '') || 'index';
  var KEY = 'biblegems-scroll-' + page;
  var list = document.getElementById('readings');
  if (!list) return;

  function store(v) { try { localStorage.setItem(KEY, String(v)); } catch (e) {} }
  function saved() { try { var n = parseInt(localStorage.getItem(KEY), 10); return n > 0 ? n : 0; } catch (e) { return 0; } }

  // index of the first reading whose bottom edge is below the top of the window
  function firstVisible() {
    var items = list.children, lo = 0, hi = items.length - 1;
    if (!items.length) return 0;
    while (lo < hi) {
      var mid = (lo + hi) >> 1;
      if (items[mid].getBoundingClientRect().bottom > 1) hi = mid; else lo = mid + 1;
    }
    return lo;
  }
  // Near the top of the page nothing is saved: scrolling up to reach the menu must not
  // erase the place you were reading.
  function save() { if (window.scrollY > 300) store(firstVisible()); }

  function track() {
    var timer = null;
    window.addEventListener('scroll', function () { clearTimeout(timer); timer = setTimeout(save, 200); }, { passive: true });
    document.addEventListener('visibilitychange', function () { if (document.hidden) save(); });
    window.addEventListener('pagehide', save);
  }
  function restore() {
    var n = saved(), el = list.children[n];
    if (!location.hash && n && el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY);
    track();
  }

  if (list.children.length) { requestAnimationFrame(restore); return; }
  var obs = new MutationObserver(function () {
    if (!list.children.length) return;
    obs.disconnect();
    requestAnimationFrame(restore);       // after the page has put the text into the items
  });
  obs.observe(list, { childList: true });
})();
