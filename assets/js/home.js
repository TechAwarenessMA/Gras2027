/* Home page: search, category chips, favourites, "jump back in". */
(function () {
  'use strict';
  var Site = window.Site;
  var all = document.getElementById('all-games');
  if (!all) return;

  var cards = Array.prototype.slice.call(all.querySelectorAll('.card'));
  var bySlug = {};
  cards.forEach(function (c) {
    bySlug[c.dataset.slug] = c;
    c.dataset.search = (c.dataset.title + ' ' + c.dataset.cat + ' ' + (c.dataset.tags || '')).toLowerCase();
  });

  var input = document.getElementById('search');
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip[data-cat]'));
  var rails = Array.prototype.slice.call(document.querySelectorAll('[data-rail]'));
  var heading = document.getElementById('all-title');
  var count = document.getElementById('all-count');
  var empty = document.getElementById('all-empty');
  var infeed = Array.prototype.slice.call(all.querySelectorAll('.ad-infeed'));
  var state = { q: '', cat: 'all' };

  function favs() { return Site.store.get('g27:favs', []); }

  function apply(push) {
    var q = state.q.trim().toLowerCase();
    var words = q.split(/\s+/).filter(Boolean);
    var fav = state.cat === 'favorites' ? favs() : null;
    var shown = 0;
    cards.forEach(function (c) {
      var ok = words.every(function (w) { return c.dataset.search.indexOf(w) !== -1; });
      if (ok && fav) ok = fav.indexOf(c.dataset.slug) !== -1;
      else if (ok && state.cat !== 'all') ok = c.dataset.cat === state.cat;
      c.hidden = !ok;
      if (ok) shown++;
    });
    var filtering = !!q || state.cat !== 'all';
    rails.forEach(function (r) { r.hidden = filtering || r.dataset.empty === '1'; });
    infeed.forEach(function (a) { a.hidden = filtering; });
    chips.forEach(function (ch) { ch.setAttribute('aria-pressed', String(ch.dataset.cat === state.cat)); });
    var label = 'All games';
    if (state.cat === 'favorites') label = 'Your favorites';
    else if (state.cat !== 'all') {
      var active = chips.filter(function (ch) { return ch.dataset.cat === state.cat; })[0];
      if (active) label = active.dataset.label;
    }
    if (q) label = 'Results for “' + state.q.trim() + '”' + (state.cat !== 'all' ? ' in ' + label : '');
    heading.textContent = label;
    count.textContent = shown + (shown === 1 ? ' game' : ' games');
    empty.hidden = shown !== 0;
    if (state.cat === 'favorites' && !q && shown === 0) {
      empty.textContent = 'No favorites yet. Open a game and press the heart to save it here.';
    } else {
      empty.textContent = 'No games match that. Try a different word or category.';
    }
    if (push) {
      var p = new URLSearchParams();
      if (q) p.set('q', state.q.trim());
      if (state.cat !== 'all') p.set('c', state.cat);
      var qs = p.toString();
      history.replaceState(null, '', qs ? '?' + qs : location.pathname);
    }
  }

  var timer;
  input.addEventListener('input', function () {
    state.q = input.value;
    apply(true);
    clearTimeout(timer);
    timer = setTimeout(function () {
      if (state.q.trim().length > 1) Site.track('search', { search_term: state.q.trim().toLowerCase() });
    }, 1200);
  });

  chips.forEach(function (ch) {
    ch.addEventListener('click', function () {
      state.cat = ch.dataset.cat === state.cat ? 'all' : ch.dataset.cat;
      apply(true);
      if (state.cat !== 'all') {
        document.getElementById('all').scrollIntoView({ block: 'start' });
      }
    });
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === '/' && document.activeElement !== input && !e.metaKey && !e.ctrlKey) {
      e.preventDefault();
      input.focus();
      input.select();
    } else if (e.key === 'Escape' && document.activeElement === input) {
      input.value = '';
      state.q = '';
      apply(true);
      input.blur();
    }
  });

  /* "Jump back in": games this browser played most recently */
  var recentRail = document.getElementById('recent');
  if (recentRail) {
    var grid = recentRail.querySelector('.grid');
    var recent = Site.store.get('g27:recent', []).filter(function (s) { return bySlug[s]; }).slice(0, 10);
    recent.forEach(function (slug) {
      var copy = bySlug[slug].cloneNode(true);
      copy.hidden = false;
      grid.appendChild(copy);
    });
    recentRail.dataset.empty = recent.length ? '0' : '1';
  }

  var surprise = document.getElementById('surprise');
  if (surprise) {
    surprise.addEventListener('click', function () {
      var pool = cards.filter(function (c) { return !c.hidden; });
      if (!pool.length) pool = cards;
      var pick = pool[Math.floor(Math.random() * pool.length)];
      Site.track('surprise_me', { item_id: pick.dataset.slug });
      location.href = pick.href;
    });
  }

  var params = new URLSearchParams(location.search);
  state.q = params.get('q') || '';
  state.cat = params.get('c') || 'all';
  if (state.cat !== 'all' && state.cat !== 'favorites' &&
      !chips.some(function (ch) { return ch.dataset.cat === state.cat; })) state.cat = 'all';
  input.value = state.q;
  apply(false);
})();
