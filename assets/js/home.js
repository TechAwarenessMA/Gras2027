/* Home page: category pages (#c/<id>), favourites and recently played pages,
   search, and the arrows on each carousel. The rows themselves are already in
   the page; this only swaps between them and a grid of results. */
(function () {
  'use strict';
  var Site = window.Site;
  var home = document.getElementById('home');
  var view = document.getElementById('view');
  if (!Site || !home || !view) return;

  var GAMES = Site.games;
  var CATS = window.GAME_CATEGORIES || [];
  var icon = window.iconSVG;
  var catById = {};
  CATS.forEach(function (c) { catById[c.id] = c; });
  GAMES.forEach(function (g) {
    g.search = (g.name + ' ' + g.cats.map(function (c) { return catById[c] ? catById[c].name : c; }).join(' ') +
      ' ' + (g.tags || []).join(' ')).toLowerCase();
  });

  var searchInput = document.getElementById('game-search');

  function gamesInCat(id) {
    var list = GAMES.filter(function (g) { return g.cats.indexOf(id) !== -1; });
    // the catalogue is in the order games were added, so "New" reads from the end
    return id === 'new' ? list.reverse() : list;
  }

  function count(n) { return n + (n === 1 ? ' game' : ' games'); }

  function showList(iconName, title, games, emptyText) {
    view.innerHTML = '';
    var h1 = document.createElement('h2');
    h1.className = 'page-title';
    h1.innerHTML = icon(iconName);
    h1.appendChild(document.createTextNode(' ' + title));
    view.appendChild(h1);
    if (games.length) {
      var sub = document.createElement('p');
      sub.className = 'page-sub';
      sub.textContent = count(games.length);
      view.appendChild(sub);
      var grid = document.createElement('div');
      grid.className = 'games-grid';
      games.forEach(function (g, i) {
        // one labelled ad after the first dozen games, when a slot is set in data/site.json
        if (i === AD_AFTER && view.dataset.adSlot && games.length > AD_AFTER + 4) grid.appendChild(listAd());
        grid.appendChild(Site.makeCard(g));
      });
      view.appendChild(grid);
      if (window.Ads) window.Ads.scan(view);
    } else {
      var none = document.createElement('p');
      none.className = 'no-results';
      none.textContent = emptyText;
      view.appendChild(none);
    }
    home.hidden = true;
    view.hidden = false;
    document.body.classList.add('is-list');
  }

  var AD_AFTER = 12;
  function listAd() {
    var ad = document.createElement('div');
    ad.className = 'ad ad-banner ad-infeed';
    ad.dataset.adClient = view.dataset.adClient;
    ad.dataset.adSlot = view.dataset.adSlot;
    return ad;
  }

  function showHome() {
    view.hidden = true;
    view.innerHTML = '';
    home.hidden = false;
    document.body.classList.remove('is-list');
  }

  function fromIds(ids) {
    return ids.map(function (id) { return Site.byId[id]; }).filter(Boolean);
  }

  function render(keepScroll) {
    var q = searchInput ? searchInput.value.trim() : '';
    var hash = decodeURIComponent(location.hash.replace(/^#/, ''));
    var title = document.querySelector('h1.sr-only');
    if (q) {
      var words = q.toLowerCase().split(/\s+/);
      showList('search', 'Results for “' + q + '”', GAMES.filter(function (g) {
        return words.every(function (w) { return g.search.indexOf(w) !== -1; });
      }), 'No games match your search.');
      Site.setActiveRoute('');
    } else if (hash.indexOf('c/') === 0 && catById[hash.slice(2)]) {
      var cat = catById[hash.slice(2)];
      showList(cat.icon, cat.name + ' Games', gamesInCat(cat.id), 'No games here yet.');
      Site.setActiveRoute(hash);
    } else if (hash === 'favorites') {
      showList('star', 'Favorites', fromIds(Site.favorites()), 'No favorites yet. Hover a game and hit the star.');
      Site.setActiveRoute('favorites');
    } else if (hash === 'recent') {
      showList('clock', 'Recently Played', fromIds(Site.recent()), 'Games you play show up here.');
      Site.setActiveRoute('recent');
    } else {
      showHome();
      Site.setActiveRoute('home');
    }
    if (title) title.textContent = view.hidden ? 'Open Source Games' : view.querySelector('.page-title').textContent.trim();
    if (!keepScroll) window.scrollTo(0, 0);
  }

  window.addEventListener('hashchange', function () {
    if (searchInput && searchInput.value) searchInput.value = '';
    render();
  });

  // The favourites page updates as stars are toggled.
  Site.onChange(function () {
    if (!view.hidden && location.hash === '#favorites' && !(searchInput && searchInput.value.trim())) render(true);
  });

  // "Home" in the sidebar clears a search as well as the hash.
  var homeLink = document.querySelector('.side-link[data-route="home"]');
  if (homeLink) {
    homeLink.addEventListener('click', function (e) {
      e.preventDefault();
      if (searchInput) searchInput.value = '';
      if (location.hash) history.pushState(null, '', location.pathname);
      render();
    });
  }

  if (searchInput) {
    var timer;
    searchInput.addEventListener('input', function () {
      render();
      clearTimeout(timer);
      timer = setTimeout(function () {
        var q = searchInput.value.trim().toLowerCase();
        if (q.length > 1) Site.track('search', { search_term: q });
      }, 1200);
    });
    document.addEventListener('keydown', function (e) {
      var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
      if (e.key === '/' && !typing && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        searchInput.focus();
        searchInput.select();
      } else if (e.key === 'Escape' && document.activeElement === searchInput) {
        searchInput.value = '';
        searchInput.blur();
        render();
      }
    });
  }

  /* ---- carousel arrows ------------------------------------------------------ */
  Array.prototype.forEach.call(document.querySelectorAll('.hrow-wrap'), function (wrap) {
    var row = wrap.querySelector('.hrow');
    function button(dir) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'hrow-btn ' + dir;
      b.setAttribute('aria-label', dir === 'prev' ? 'Scroll back' : 'Scroll forward');
      b.innerHTML = icon(dir);
      b.addEventListener('click', function () {
        row.scrollBy({ left: (dir === 'prev' ? -1 : 1) * Math.max(200, row.clientWidth * 0.8) });
      });
      wrap.appendChild(b);
      return b;
    }
    var prev = button('prev');
    var next = button('next');
    function update() {
      prev.disabled = row.scrollLeft < 8;
      next.disabled = row.scrollLeft + row.clientWidth > row.scrollWidth - 8;
    }
    row.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    update();
  });

  /* ---- start: older links used ?c=<category> and ?q=<search> ---------------- */
  var params = new URLSearchParams(location.search);
  if (params.get('c') && !location.hash) {
    history.replaceState(null, '', location.pathname + '#c/' + params.get('c'));
  }
  if (params.get('q') && searchInput) searchInput.value = params.get('q');
  render(true);
})();
