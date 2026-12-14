/* Game page: remember the play, favourite star, random game, fullscreen. */
(function () {
  'use strict';
  var Site = window.Site;
  var stage = document.getElementById('player-stage');
  if (!Site || !stage) return;

  var id = stage.dataset.game;
  var frame = document.getElementById('player-frame');

  Site.recordPlay(id);
  Site.track('game_start', { item_id: id, item_name: stage.dataset.title, item_category: stage.dataset.cat });

  if (frame) {
    frame.addEventListener('load', function () { try { frame.focus(); } catch (e) {} });
    // Keep arrow keys and space from scrolling the page instead of reaching the game.
    window.addEventListener('keydown', function (e) {
      var keys = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', ' ', 'PageUp', 'PageDown'];
      if (keys.indexOf(e.key) !== -1 && (e.target === document.body || e.target === document.documentElement)) {
        e.preventDefault();
        try { frame.focus(); } catch (err) {}
      }
    });
  }

  var favBtn = document.getElementById('player-fav');
  if (favBtn) {
    var paint = function () {
      var on = Site.isFavorite(id);
      favBtn.classList.toggle('active', on);
      favBtn.title = on ? 'Remove from favorites' : 'Add to favorites';
      favBtn.setAttribute('aria-pressed', String(on));
      var label = favBtn.querySelector('span');
      if (label) label.textContent = on ? 'In favorites' : 'Add to favorites';
    };
    favBtn.addEventListener('click', function () {
      Site.toast(Site.toggleFavorite(id) ? 'Added to favorites' : 'Removed from favorites');
    });
    Site.onChange(paint);
    paint();
  }

  var randomBtn = document.getElementById('player-random');
  if (randomBtn) randomBtn.addEventListener('click', function () { Site.randomGame(id); });

  var fsBtn = document.getElementById('player-fullscreen');
  if (fsBtn) {
    var theater = document.createElement('button');
    theater.type = 'button';
    theater.className = 'pill theater-toggle';
    theater.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 15h12"/></svg><span>Theater</span>';
    theater.setAttribute('aria-pressed', 'false');
    theater.setAttribute('aria-label', 'Theater mode');
    theater.title = 'Theater mode';
    fsBtn.before(theater);
    function setTheater(enabled) {
      document.body.classList.toggle('theater', enabled);
      theater.setAttribute('aria-pressed', String(enabled));
      theater.querySelector('span').textContent = enabled ? 'Exit theater' : 'Theater';
      theater.title = enabled ? 'Exit theater' : 'Theater mode';
      theater.closest('.player-bar').scrollIntoView({ block: 'start' });
    }
    theater.addEventListener('click', function () {
      setTheater(!document.body.classList.contains('theater'));
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && document.body.classList.contains('theater') && !document.fullscreenElement && !document.querySelector('dialog[open]')) setTheater(false);
    });
    fsBtn.addEventListener('click', function () {
      var go = stage.requestFullscreen || stage.webkitRequestFullscreen;
      if (go) go.call(stage);
      try { frame.focus(); } catch (e) {}
      Site.track('game_fullscreen', { item_id: id });
    });
  }
})();
