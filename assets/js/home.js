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

  var stops = Array.from(document.querySelectorAll('.path .cat-section.stop'));
  var searchBox = document.querySelector('.hero .searchbox');
  if (!stops.length || !searchBox || !GAMES.length) return;

  function element(tag, className, text) {
    var node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function button(className, label, action) {
    var control = element('button', className, label);
    control.type = 'button';
    control.addEventListener('click', action);
    return control;
  }

  var shortcuts = element('div', 'quick-play');
  searchBox.after(shortcuts);
  var dialog = element('dialog', 'game-picker');
  dialog.setAttribute('aria-labelledby', 'picker-title');
  var heading = element('h2', '', 'Board map');
  heading.id = 'picker-title';
  var close = button('picker-close', '×', function () { dialog.close(); });
  close.setAttribute('aria-label', 'Close');
  var header = element('div', 'picker-head');
  header.append(heading, close);
  var content = element('div', 'picker-content');
  dialog.append(header, content);
  document.body.appendChild(dialog);
  dialog.addEventListener('keydown', function (event) { event.stopPropagation(); });
  dialog.addEventListener('click', function (event) {
    if (event.target === dialog) dialog.close();
  });
  window.addEventListener('hashchange', function () { dialog.close(); });

  function openPicker(title) {
    heading.textContent = title;
    content.replaceChildren();
    dialog.showModal();
    dialog.scrollTop = 0;
  }

  var pieces = ['♟', '★', '♜', '♞'];
  var labels = ['Pawn', 'Star', 'Rook', 'Knight'];
  var pieceKey = 'g27:piece';
  var piece = Site.store.get(pieceKey, pieces[0]);
  if (pieces.indexOf(piece) === -1) piece = pieces[0];
  var marker = element('span', 'board-piece', piece);
  marker.setAttribute('aria-hidden', 'true');
  var token = button('here-token', '', openMap);
  var tokenPiece = element('b', '', piece);
  var tokenName = element('span', '');
  token.append(tokenPiece, tokenName);
  document.body.appendChild(token);
  var currentStop = -1;
  var categories = stops.map(function (stop) {
    return { id: stop.id.replace(/^row-/, ''), title: stop.querySelector('h2').textContent.trim() };
  });

  function jumpTo(target) {
    dialog.close();
    target.tabIndex = -1;
    target.focus({ preventScroll: true });
    target.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
  }

  function openMap() {
    openPicker('Board map');
    var choices = element('div', 'piece-options');
    choices.appendChild(element('strong', '', 'Your piece'));
    pieces.forEach(function (symbol, index) {
      var choice = button('piece-choice', symbol, function () {
        piece = symbol;
        marker.textContent = tokenPiece.textContent = symbol;
        Site.store.set(pieceKey, symbol);
        choices.querySelector('[aria-pressed="true"]').setAttribute('aria-pressed', 'false');
        choice.setAttribute('aria-pressed', 'true');
      });
      choice.setAttribute('aria-label', labels[index]);
      choice.setAttribute('aria-pressed', piece === symbol);
      choices.appendChild(choice);
    });
    var stamps = new Set();
    var history = fromIds(Site.played());
    history.forEach(function (game) {
      game.cats.forEach(function (category) { stamps.add(category); });
    });
    var count = categories.filter(function (category) { return stamps.has(category.id); }).length;
    var progress = element('p', 'passport-count', count + ' / ' + stops.length + ' stamps · ' + history.length + ' games tried');
    var map = element('div', 'stop-map');
    categories.forEach(function (category, index) {
      var spot = button('map-stop', '', function () { jumpTo(stops[index]); });
      var number = element('b', '', String(index + 1).padStart(2, '0'));
      spot.append(number, element('span', '', category.title));
      if (stamps.has(category.id)) {
        var stamp = element('span', 'map-stamp', '✓');
        stamp.setAttribute('aria-label', 'Stamp earned');
        spot.appendChild(stamp);
      }
      if (index === currentStop) spot.setAttribute('aria-current', 'location');
      map.appendChild(spot);
    });
    content.append(choices, progress, element('p', 'picker-hint', 'Play a game to stamp its categories. Pick a stop to jump there.'), map,
      button('back-to-start', '↑ Back to start', function () { jumpTo(document.querySelector('.hero')); }));
  }

  function rollThree() {
    openPicker('Roll three');
    var results = element('div', 'roll-results');
    results.setAttribute('aria-live', 'polite');
    var history = new Set(Site.played());
    var fresh = GAMES.filter(function (game) { return !history.has(game.id); });
    var pool = fresh.length >= 3 ? fresh : GAMES;
    function deal() {
      var cards = pool.slice();
      results.replaceChildren();
      for (var index = 0; index < 3 && cards.length; index++) {
        var game = cards.splice(Math.floor(Math.random() * cards.length), 1)[0];
        results.appendChild(Site.makeCard(game));
      }
    }
    content.append(element('p', 'picker-hint', pool === fresh ? 'Three games you haven’t tried yet. Pick one to play.' : 'Pick a game to play.'), results,
      button('roll-again', '⚄ Roll again', deal));
    deal();
  }

  function gameLink(label, game) {
    var link = element('a', 'quick-game');
    link.href = '/g/' + game.id + '/';
    var thumb = element('img', '');
    thumb.src = '/assets/thumbs/' + game.id + '.jpg';
    thumb.alt = '';
    link.append(thumb, element('span', '', label), element('strong', '', game.name));
    return link;
  }

  var today = new Date();
  var day = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()) / 86400000;
  var daily = GAMES[day % GAMES.length];
  shortcuts.append(button('open-board', '⚑ Board map', openMap), button('roll-three', '⚄ Roll three', rollThree), gameLink('Daily pick', daily));
  var lastGame = fromIds(Site.recent())[0];
  if (lastGame && lastGame !== daily) shortcuts.appendChild(gameLink('Play again', lastGame));

  var pending = false;
  function updateLocation() {
    pending = false;
    var listed = document.body.classList.contains('is-list');
    var next = -1;
    var line = window.innerHeight * 0.42;
    if (!listed) {
      for (var index = 0; index < stops.length; index++) {
        if (stops[index].getBoundingClientRect().top > line) break;
        next = index;
      }
    }
    if (next === currentStop) return;
    if (currentStop >= 0) stops[currentStop].classList.remove('here');
    currentStop = next;
    token.classList.toggle('on', next >= 0);
    token.hidden = next < 0;
    if (next < 0) return;
    stops[next].classList.add('here');
    stops[next].appendChild(marker);
    tokenName.textContent = (next + 1) + ' · ' + categories[next].title;
    token.setAttribute('aria-label', 'Open board map, stop ' + tokenName.textContent);
    token.style.setProperty('--p', (next + 1) / stops.length * 100);
  }
  function scheduleLocation() {
    if (pending) return;
    pending = true;
    window.requestAnimationFrame(updateLocation);
  }
  token.hidden = true;
  window.addEventListener('scroll', scheduleLocation, { passive: true });
  window.addEventListener('resize', scheduleLocation);
  window.addEventListener('pageshow', scheduleLocation);
  new MutationObserver(scheduleLocation).observe(document.body, { attributes: true, attributeFilter: ['class'] });
  updateLocation();
})();
