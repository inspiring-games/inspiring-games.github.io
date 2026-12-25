(function () {
  'use strict';
  var LANG_KEY = 'biblegems-lang', POS_KEY = 'biblegems-index-pos';
  var EN_WOL = 'https://wol.jw.org/en/wol/l/r1/lp-e', PC = 'https://wol.jw.org/en/wol/pc/r1/lp-e/';
  var DOC = { 1: 1200270000, 2: 1200020000 };      // volume -> document id of "book 0"
  var MAXQ = 6000;                                    // longest encoded search text per link
  var bible, ui, refsUi = {}, lang = 'en', pos = { b: 1, c: 1, v: 1 }, books = {}, token = 0;

  function $(id) { return document.getElementById(id); }
  function T(k) { var u = ui[lang] || ui.en; return u[k] !== undefined ? u[k] : ui.en[k]; }
  function L() { return bible.langs[lang]; }
  function pad(n) { return (n < 10 ? '0' : '') + n; }

  function refText(b, c, v) { return L().books[b - 1] + ' ' + c + ':' + v; }
  function wolUrl(base, text) { var u = new URL(base); u.searchParams.set('q', text); return u.toString(); }
  function pcUrl(ref, b) {
    var p = ref.split('.'), doc = (+p[0] < 10) ? DOC[p[0]] + b : +p[0];
    return PC + doc + '/' + p[1] + '/' + p[2];
  }

  function fill(sel, n, value, labelFn) {
    sel.textContent = '';
    for (var i = 1; i <= n; i++) { var o = document.createElement('option'); o.value = i; o.textContent = labelFn ? labelFn(i) : i; sel.appendChild(o); }
    sel.value = value;
  }
  function clampPos() {
    var ch = bible.counts[pos.b - 1];
    pos.c = Math.min(Math.max(pos.c, 1), ch.length);
    pos.v = Math.min(Math.max(pos.v, 1), ch[pos.c - 1]);
  }
  function fillAll() {
    clampPos();
    var ch = bible.counts[pos.b - 1];
    fill($('book-select'), 66, pos.b, function (i) { return L().books[i - 1]; });
    fill($('chapter-select'), ch.length, pos.c);
    fill($('verse-select'), ch[pos.c - 1], pos.v);
  }
  function loadBook(b) {
    if (books[b]) return Promise.resolve(books[b]);
    return fetch('data/scripture-index/' + pad(b) + '.json').then(function (r) { return r.ok ? r.json() : { v: {} }; })
      .catch(function () { return { v: {} }; }).then(function (j) { books[b] = j; return j; });
  }

  // "ijwbq articles 82, 125, 173" for one group
  function groupText(g) {
    var locs = g[1].map(function (it) { return it[0]; }).filter(Boolean);
    return g[0] + (locs.length ? ' ' + locs.join(', ') : '');
  }
  // cut the groups into search texts that are not too long for a URL
  function chunks(groups) {
    var out = [], cur = [];
    groups.forEach(function (g) {
      var t = groupText(g), next = cur.concat([t]).join('; ');
      if (cur.length && encodeURIComponent(next).length > MAXQ) { out.push(cur.join('; ')); cur = [t]; } else cur.push(t);
    });
    if (cur.length) out.push(cur.join('; '));
    return out;
  }
  function link(href, text) {
    var a = document.createElement('a'); a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = text; return a;
  }

  function render(data) {
    var b = pos.b, groups = (data.v && data.v[pos.c + ':' + pos.v]) || [];
    var ref = refText(b, pos.c, pos.v);
    var bl = $('bible-link');
    bl.textContent = T('openBible').replace('{ref}', ref); bl.href = wolUrl(L().wol, ref); bl.hidden = false;

    var all = $('all-links'); all.textContent = '';
    var list = $('index-list'); list.textContent = '';
    var none = $('index-none');
    if (!groups.length) {
      none.hidden = false; none.textContent = T('none'); $('entry-count').textContent = '';
    } else {
      none.hidden = true;
      var cs = chunks(groups);
      cs.forEach(function (c, i) {
        var label = cs.length === 1 ? T('openAll') : T('openPart').replace('{i}', i + 1).replace('{n}', cs.length);
        var a = link(wolUrl(EN_WOL, c), label); a.className = 'refs-link'; all.appendChild(a);
      });
      var total = 0;
      groups.forEach(function (g, gi) {
        g[1].forEach(function (it, i) {
          total++;
          var loc = it[0], delim = i < g[1].length - 1 ? ',' : (gi < groups.length - 1 ? ';' : '');
          var label = (i === 0 ? g[0] + (loc ? ' ' : '') : '') + loc + delim;
          if (it[1]) list.appendChild(link(pcUrl(it[1], b), label));
          else { var s = document.createElement('span'); s.className = 'plain'; s.textContent = label; list.appendChild(s); }
          list.appendChild(document.createTextNode(' '));
        });
      });
      $('entry-count').textContent = T('count').replace('{n}', total);
    }
    try { localStorage.setItem(POS_KEY, JSON.stringify([pos.b, pos.c, pos.v])); } catch (e) {}
  }
  function show() {
    var my = ++token;
    loadBook(pos.b).then(function (d) { if (my === token) render(d); });
  }
  function applyLang() {
    document.documentElement.lang = lang;
    document.title = T('title'); $('page-title').textContent = T('title');
    $('lang-label').textContent = L().ui.language;
    $('book-label').textContent = T('book'); $('chapter-label').textContent = T('chapter'); $('verse-label').textContent = T('verse');
    $('error').textContent = T('error'); $('index-note').textContent = T('note'); $('index-source').textContent = T('source');
    document.querySelectorAll('#plan-nav a').forEach(function (a) {
      var k = a.getAttribute('data-plan');
      a.textContent = k === 'index' ? T('nav') : k === 'refs' ? (L().ui.planrefs || (refsUi[lang] || refsUi.en || {}).nav || 'Cross references') : L().ui['plan' + k];
      if (k === 'index') a.setAttribute('aria-current', 'page');
    });
    fillAll(); show();
  }
  function initialLang() {
    var q = new URLSearchParams(location.search).get('lang');
    if (q && bible.langs[q]) return q;
    try { var s = localStorage.getItem(LANG_KEY); if (s && bible.langs[s]) return s; } catch (e) {}
    return 'en';
  }
  function json(url, optional) {
    return fetch(url).then(function (r) { if (!r.ok) { if (optional) return {}; throw new Error(r.status); } return r.json(); })
      .catch(function (e) { if (optional) return {}; throw e; });
  }

  Promise.all([json('data/bible.json'), json('data/index-ui.json'), json('data/refs-ui.json', true)]).then(function (res) {
    bible = res[0]; ui = res[1]; refsUi = res[2];
    lang = initialLang();
    try {
      var p = JSON.parse(localStorage.getItem(POS_KEY) || 'null');
      if (Array.isArray(p) && p.length === 3 && p[0] >= 1 && p[0] <= 66) pos = { b: +p[0], c: +p[1], v: +p[2] };
    } catch (e) {}
    var sel = $('lang-select');
    Object.keys(bible.langs).forEach(function (code) {
      var o = document.createElement('option'); o.value = code; o.textContent = bible.langs[code].label; sel.appendChild(o);
    });
    sel.value = lang;
    sel.addEventListener('change', function () { lang = sel.value; try { localStorage.setItem(LANG_KEY, lang); } catch (e) {} applyLang(); });
    $('book-select').addEventListener('change', function () { pos = { b: +this.value, c: 1, v: 1 }; fillAll(); show(); });
    $('chapter-select').addEventListener('change', function () { pos.c = +this.value; pos.v = 1; fillAll(); show(); });
    $('verse-select').addEventListener('change', function () { pos.v = +this.value; show(); });
    applyLang();
  }).catch(function () { $('error').hidden = false; });
})();
