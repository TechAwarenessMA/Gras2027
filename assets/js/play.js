/* Game page: click-to-play, fullscreen, favourites, recently played. */
(function () {
  'use strict';
  var Site = window.Site;
  var stage = document.getElementById('stage');
  if (!stage) return;

  var slug = stage.dataset.slug;
  var src = stage.dataset.src;
  var cover = document.getElementById('cover');
  var frame = null;

  function start() {
    if (frame) return;
    frame = document.createElement('iframe');
    frame.title = stage.dataset.title;
    frame.allow = 'fullscreen; gamepad; autoplay; clipboard-write; accelerometer; gyroscope; pointer-lock';
    frame.setAttribute('allowfullscreen', '');
    // No allow-top-navigation: a game can never redirect the whole page.
    frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-forms allow-pointer-lock ' +
      'allow-popups allow-popups-to-escape-sandbox allow-modals allow-orientation-lock allow-downloads');
    frame.src = src;
    stage.appendChild(frame);
    if (cover) cover.remove();
    frame.addEventListener('load', function () { try { frame.focus(); } catch (e) {} });

    var recent = Site.store.get('g27:recent', []).filter(function (s) { return s !== slug; });
    recent.unshift(slug);
    Site.store.set('g27:recent', recent.slice(0, 24));
    Site.track('game_start', { item_id: slug, item_name: stage.dataset.title, item_category: stage.dataset.cat });
  }

  if (cover) cover.addEventListener('click', start);

  // Keep arrow keys and space from scrolling the page while a game is open.
  window.addEventListener('keydown', function (e) {
    if (!frame) return;
    var keys = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', ' ', 'PageUp', 'PageDown'];
    if (keys.indexOf(e.key) !== -1 && (e.target === document.body || e.target === document.documentElement)) {
      e.preventDefault();
      try { frame.focus(); } catch (err) {}
    }
  });

  var fs = document.getElementById('fullscreen');
  if (fs) {
    fs.addEventListener('click', function () {
      start();
      var el = stage;
      var go = el.requestFullscreen || el.webkitRequestFullscreen;
      if (go) go.call(el);
      Site.track('game_fullscreen', { item_id: slug });
    });
  }

  var fav = document.getElementById('favorite');
  if (fav) {
    var paint = function () {
      var on = Site.store.get('g27:favs', []).indexOf(slug) !== -1;
      fav.setAttribute('aria-pressed', String(on));
      fav.querySelector('span').textContent = on ? 'Saved' : 'Save';
    };
    fav.addEventListener('click', function () {
      var list = Site.store.get('g27:favs', []);
      var i = list.indexOf(slug);
      if (i === -1) { list.unshift(slug); Site.toast('Saved to your favorites'); }
      else { list.splice(i, 1); Site.toast('Removed from favorites'); }
      Site.store.set('g27:favs', list);
      Site.track('favorite', { item_id: slug, value: i === -1 ? 1 : 0 });
      paint();
    });
    paint();
  }
})();
