/* Shared behaviour for every page: saved lists, menu drawer, favourite stars,
   random game, toast and the share dialog. The catalogue (window.GAMES)
   comes from games-data.js, which scripts/build.py generates. */
(function () {
  'use strict';

  var GAMES = window.GAMES || [];
  var byId = {};
  GAMES.forEach(function (g) { byId[g.id] = g; });
  var icon = window.iconSVG || function () { return ''; };

  var FAV_KEY = 'g27:favs';
  var RECENT_KEY = 'g27:recent';
  var PLAYED_KEY = 'g27:played';

  var store = {
    get: function (key, fallback) {
      try {
        var v = JSON.parse(localStorage.getItem(key));
        return v == null ? fallback : v;
      } catch (e) {
        return fallback;
      }
    },
    set: function (key, value) {
      try {
        localStorage.setItem(key, JSON.stringify(value));
      } catch (e) { /* private mode: just don't remember */ }
    }
  };

  function track(name, params) {
    if (typeof window.gtag === 'function') window.gtag('event', name, params || {});
  }

  function gameHref(id) { return '/g/' + id + '/'; }
  function gameImg(id) { return '/assets/thumbs/' + id + '.jpg'; }

  function saved(key) {
    var list = store.get(key, []);
    return Array.isArray(list) ? list.filter(function (id) { return byId[id]; }) : [];
  }
  function favorites() { return saved(FAV_KEY); }
  function recent() { return saved(RECENT_KEY); }
  function isFavorite(id) { return favorites().indexOf(id) !== -1; }

  /* ---- toast ------------------------------------------------------------- */
  var toastEl, toastTimer;
  function toast(message) {
    if (!toastEl) {
      toastEl = document.createElement('div');
      toastEl.className = 'toast';
      toastEl.setAttribute('role', 'status');
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = message;
    toastEl.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('is-on'); }, 2200);
  }

  function copy(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy') ? resolve() : reject(); } catch (e) { reject(e); }
      ta.remove();
    });
  }

  /* ---- favourites and recently played ------------------------------------ */
  var listeners = [];
  function changed() {
    renderSidebarLists();
    paintStars(document);
    listeners.forEach(function (fn) { fn(); });
  }

  function toggleFavorite(id) {
    var list = favorites();
    var i = list.indexOf(id);
    if (i === -1) list.unshift(id);
    else list.splice(i, 1);
    store.set(FAV_KEY, list);
    track('favorite', { item_id: id, value: i === -1 ? 1 : 0 });
    changed();
    return i === -1;
  }

  function recordPlay(id) {
    var visits = played();
    if (visits.indexOf(id) === -1) store.set(PLAYED_KEY, visits.concat(id));
    var list = recent().filter(function (x) { return x !== id; });
    list.unshift(id);
    store.set(RECENT_KEY, list.slice(0, 24));
    renderSidebarLists();
  }
  function played() { return saved(PLAYED_KEY).length ? saved(PLAYED_KEY) : recent(); }

  function randomGame(exceptId) {
    var pool = GAMES.filter(function (g) { return g.id !== exceptId; });
    if (!pool.length) return;
    var pick = pool[Math.floor(Math.random() * pool.length)];
    track('random_game', { item_id: pick.id });
    location.href = gameHref(pick.id);
  }

  /* ---- cards --------------------------------------------------------------- */
  function makeCard(game) {
    var a = document.createElement('a');
    a.className = 'card';
    a.href = gameHref(game.id);
    a.dataset.game = game.id;
    var img = document.createElement('img');
    img.src = gameImg(game.id);
    img.alt = game.name;
    img.loading = 'lazy';
    img.decoding = 'async';
    a.appendChild(img);
    var title = document.createElement('span');
    title.className = 'card-title';
    title.textContent = game.name;
    a.appendChild(title);
    addStar(a);
    return a;
  }

  function addStar(card) {
    if (card.querySelector('.fav-star')) return;
    var id = card.dataset.game;
    var game = byId[id];
    if (game) {
      card.title = game.name;
      var preview = document.createElement('span');
      preview.className = 'card-preview';
      preview.setAttribute('aria-hidden', 'true');
      preview.textContent = '▶  Play';
      card.appendChild(preview);
    }
    var star = document.createElement('button');
    star.type = 'button';
    star.className = 'fav-star';
    star.dataset.game = id;
    star.innerHTML = icon('star');
    paintStar(star);
    card.appendChild(star);
  }

  function paintStar(star) {
    var on = isFavorite(star.dataset.game);
    star.classList.toggle('active', on);
    star.title = on ? 'Remove from favorites' : 'Add to favorites';
    star.setAttribute('aria-label', star.title);
    star.setAttribute('aria-pressed', String(on));
  }

  function paintStars(root) {
    Array.prototype.forEach.call(root.querySelectorAll('.fav-star'), paintStar);
  }

  function decorate(root) {
    Array.prototype.forEach.call(root.querySelectorAll('.card[data-game]'), addStar);
  }

  document.addEventListener('click', function (e) {
    var star = e.target.closest('.fav-star');
    if (star) {
      e.preventDefault();
      e.stopPropagation();
      toggleFavorite(star.dataset.game);
      return;
    }
    var random = e.target.closest('[data-random]');
    if (random) {
      e.preventDefault();
      var go = function () { randomGame(random.dataset.random || ''); };
      // fx.js rolls a die first when it is loaded and motion is allowed
      if (window.FX && window.FX.roll) window.FX.roll(go); else go();
    }
  });

  /* ---- sidebar ------------------------------------------------------------- */
  var sidebar = document.getElementById('sidebar');

  function fillSideList(elId, ids, emptyHint, moreHref) {
    var el = document.getElementById(elId);
    if (!el) return;
    el.innerHTML = '';
    if (!ids.length) {
      var hint = document.createElement('p');
      hint.className = 'side-hint';
      hint.textContent = emptyHint;
      el.appendChild(hint);
      return;
    }
    ids.slice(0, 6).forEach(function (id) {
      var game = byId[id];
      var a = document.createElement('a');
      a.className = 'side-game';
      a.href = gameHref(id);
      var img = document.createElement('img');
      img.src = gameImg(id);
      img.alt = '';
      img.loading = 'lazy';
      var span = document.createElement('span');
      span.textContent = game.name;
      a.appendChild(img);
      a.appendChild(span);
      el.appendChild(a);
    });
    if (ids.length > 6) {
      var more = document.createElement('a');
      more.className = 'side-more';
      more.href = moreHref;
      more.textContent = 'View all (' + ids.length + ') →';
      el.appendChild(more);
    }
  }

  function renderSidebarLists() {
    fillSideList('side-favs', favorites(), 'Hover a game and hit the star', '/#favorites');
    fillSideList('side-recent', recent(), 'Games you play show up here', '/#recent');
  }

  function setActiveRoute(route) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-route]'), function (a) {
      var on = a.dataset.route === route;
      a.classList.toggle('active', on);
      if (on) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
  }

  /* mobile: the menu button slides the sidebar in */
  var menuBtn = document.getElementById('menu-toggle');
  var scrim = document.getElementById('side-scrim');
  function setMenu(open) {
    if (!sidebar) return;
    sidebar.classList.toggle('open', open);
    if (menuBtn) menuBtn.setAttribute('aria-expanded', String(open));
  }
  if (menuBtn && sidebar) {
    menuBtn.addEventListener('click', function () { setMenu(!sidebar.classList.contains('open')); });
    sidebar.addEventListener('click', function (e) {
      if (e.target.closest('a, button')) setMenu(false);
    });
    if (scrim) scrim.addEventListener('click', function () { setMenu(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
  }

  /* ---- share with classmates ------------------------------------------------ */
  var dialog;
  function buildDialog() {
    dialog = document.createElement('dialog');
    dialog.className = 'share';
    dialog.innerHTML =
      '<button class="close" type="button" aria-label="Close">' + icon('close') + '</button>' +
      '<h2>Share with your classmates</h2>' +
      '<p data-share-what></p>' +
      '<div class="share-link"><input type="text" readonly aria-label="Link to share">' +
      '<button class="btn" type="button" data-share="copy">Copy</button></div>' +
      '<div class="share-options">' +
      '<a class="btn primary" data-share="mailto">' + icon('mail') + ' Email this link</a>' +
      '<a class="btn" data-share="gmail" target="_blank" rel="noopener">Gmail</a>' +
      '<a class="btn" data-share="outlook" target="_blank" rel="noopener">Outlook</a>' +
      '<button class="btn" type="button" data-share="native" hidden>More ways to share&hellip;</button>' +
      '</div>';
    document.body.appendChild(dialog);
    dialog.querySelector('.close').addEventListener('click', function () { dialog.close(); });
    dialog.addEventListener('click', function (e) { if (e.target === dialog) dialog.close(); });
  }

  function openShare(opts) {
    opts = opts || {};
    var url = opts.url || location.origin + '/';
    var title = opts.title || document.title;
    var subject = opts.subject || 'Check this out: ' + title;
    var body = (opts.text || 'Thought you would like this:') + '\n\n' + title + '\n' + url + '\n';
    var q = encodeURIComponent;

    if (!dialog) buildDialog();
    dialog.querySelector('[data-share-what]').textContent = opts.what || 'Send the link by email, or copy it.';
    var input = dialog.querySelector('input');
    input.value = url;

    dialog.querySelector('[data-share="mailto"]').href = 'mailto:?subject=' + q(subject) + '&body=' + q(body);
    dialog.querySelector('[data-share="gmail"]').href =
      'https://mail.google.com/mail/?view=cm&fs=1&su=' + q(subject) + '&body=' + q(body);
    dialog.querySelector('[data-share="outlook"]').href =
      'https://outlook.office.com/mail/deeplink/compose?subject=' + q(subject) + '&body=' + q(body);

    Array.prototype.forEach.call(dialog.querySelectorAll('a[data-share]'), function (a) {
      a.onclick = function () { track('share', { method: a.dataset.share, item_id: opts.id || 'site' }); };
    });
    dialog.querySelector('[data-share="copy"]').onclick = function () {
      copy(url).then(function () { toast('Link copied'); }, function () { input.select(); });
      track('share', { method: 'copy', item_id: opts.id || 'site' });
    };
    var native = dialog.querySelector('[data-share="native"]');
    native.hidden = !navigator.share;
    native.onclick = function () {
      navigator.share({ title: title, text: opts.text || '', url: url }).catch(function () {});
    };

    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
  }

  document.addEventListener('click', function (e) {
    var el = e.target.closest('[data-open-share]');
    if (!el) return;
    e.preventDefault();
    openShare({
      url: el.dataset.shareUrl || undefined,
      title: el.dataset.shareTitle || undefined,
      what: el.dataset.shareWhat || undefined,
      id: el.dataset.shareId || undefined
    });
  });

  /* ---- stops on the path animate in the first time they are scrolled to -------- */
  var reveals = Array.prototype.slice.call(document.querySelectorAll('.reveal'));
  if ('IntersectionObserver' in window) {
    var revealer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('in');
        revealer.unobserve(entry.target);
      });
    }, { rootMargin: '0px 0px -12% 0px' });
    reveals.forEach(function (el) { revealer.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add('in'); });
  }

  /* ---- start ------------------------------------------------------------------ */
  renderSidebarLists();
  decorate(document);
  var path = location.pathname;
  if (path.indexOf('/watch') === 0) setActiveRoute('watch');
  else if (path.indexOf('/about') === 0) setActiveRoute('about');
  else if (path.indexOf('/credits') === 0) setActiveRoute('credits');

  window.Site = {
    played: played,
    store: store, toast: toast, share: openShare, track: track, copy: copy,
    games: GAMES, byId: byId, makeCard: makeCard, decorate: decorate,
    favorites: favorites, recent: recent, isFavorite: isFavorite, toggleFavorite: toggleFavorite,
    recordPlay: recordPlay, randomGame: randomGame, setActiveRoute: setActiveRoute,
    onChange: function (fn) { listeners.push(fn); }
  };
})();
