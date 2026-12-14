/* Decoration and motion that the site works fine without: card tilt, the dice
   roll before a random game, confetti, the "you are here" token, the glow that
   follows the pointer. Everything here is skipped when the visitor has asked
   their device for reduced motion. */
(function () {
  'use strict';
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var finePointer = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  var COLORS = ['#f8b928', '#f47c9c', '#2fb457', '#3fa9f5', '#9b7be0', '#f47a20', '#f3ebd3'];
  var FX = window.FX = {};

  function make(tag, cls) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    return el;
  }

  /* run fn at most once per frame with the latest event */
  function framed(fn) {
    var pending = false, last;
    return function (e) {
      last = e;
      if (pending) return;
      pending = true;
      requestAnimationFrame(function () { pending = false; fn(last); });
    };
  }

  /* a page-to-page fade the browser has to abandon (tab in the background, say) is not an error */
  window.addEventListener('pagereveal', function (e) {
    if (!e.viewTransition) return;
    e.viewTransition.ready.catch(function () {});
    e.viewTransition.finished.catch(function () {});
  });

  /* ---- the game frame's loading card: never leave it up for ever -------------- */
  var stage = document.getElementById('player-stage');
  if (stage) setTimeout(function () { stage.classList.add('loaded'); }, 12000);

  /* ---- confetti ---------------------------------------------------------------- */
  function burst(x, y, count) {
    if (reduce || !document.body.animate) return;
    for (var i = 0; i < count; i++) {
      var bit = make('span', 'confetti');
      var size = 6 + Math.random() * 8;
      var angle = Math.random() * Math.PI * 2;
      var reach = 50 + Math.random() * 110;
      var dx = Math.cos(angle) * reach;
      var dy = Math.sin(angle) * reach - 40;
      bit.style.cssText = 'left:' + x + 'px;top:' + y + 'px;width:' + size + 'px;height:' + (size * (Math.random() < .5 ? 1 : .45)) +
        'px;background:' + COLORS[i % COLORS.length] + ';border-radius:' + (Math.random() < .35 ? '50%' : '2px');
      document.body.appendChild(bit);
      setTimeout((function (el) { return function () { el.remove(); }; })(bit), 2500);   // in case the animation never reports back
      bit.animate([
        { transform: 'translate(-50%,-50%) rotate(0deg)', opacity: 1 },
        { transform: 'translate(calc(-50% + ' + dx * .8 + 'px), calc(-50% + ' + dy + 'px)) rotate(' + (Math.random() * 360 - 180) + 'deg)', opacity: 1, offset: .55 },
        { transform: 'translate(calc(-50% + ' + dx + 'px), calc(-50% + ' + (dy + 90) + 'px)) rotate(' + (Math.random() * 720 - 360) + 'deg)', opacity: 0 }
      ], { duration: 750 + Math.random() * 450, easing: 'cubic-bezier(.2,.7,.4,1)' }).onfinish = (function (el) {
        return function () { el.remove(); };
      })(bit);
    }
  }
  FX.burst = burst;

  /* a star that has just been switched on throws confetti */
  document.addEventListener('click', function (e) {
    var star = e.target.closest && e.target.closest('.fav-star, #player-fav');
    if (!star) return;
    setTimeout(function () {
      if (!star.classList.contains('active')) return;
      var r = star.getBoundingClientRect();
      burst(r.left + r.width / 2, r.top + r.height / 2, 18);
    }, 30);
  });

  /* ---- the dice roll before a random game -------------------------------------- */
  var FACES = [[4], [0, 8], [0, 4, 8], [0, 2, 6, 8], [0, 2, 4, 6, 8], [0, 2, 3, 5, 6, 8]];
  FX.roll = function (done) {
    if (reduce) { done(); return; }
    var overlay = make('div', 'roll');
    var die = make('div', 'roll-die');
    for (var i = 0; i < 9; i++) die.appendChild(make('i'));
    var label = make('p');
    label.textContent = 'Rolling...';
    overlay.appendChild(die);
    overlay.appendChild(label);
    overlay.setAttribute('role', 'status');
    document.body.appendChild(overlay);
    function show(face) {
      Array.prototype.forEach.call(die.children, function (pip, n) { pip.className = FACES[face].indexOf(n) === -1 ? '' : 'on'; });
    }
    show(Math.floor(Math.random() * 6));
    var flips = setInterval(function () { show(Math.floor(Math.random() * 6)); }, 90);
    setTimeout(function () {
      clearInterval(flips);
      var r = die.getBoundingClientRect();
      burst(r.left + r.width / 2, r.top + r.height / 2, 24);
    }, 620);
    setTimeout(done, 820);
  };
  /* coming back with the Back button restores the page as it was left: clear the overlay */
  window.addEventListener('pageshow', function () {
    Array.prototype.forEach.call(document.querySelectorAll('.roll'), function (el) { el.remove(); });
  });

  /* ---- count the number of games up from zero ----------------------------------- */
  var counter = document.querySelector('[data-count]');
  if (counter && !reduce) {
    var target = parseInt(counter.dataset.count, 10) || 0;
    var began = null;
    counter.textContent = '0';
    requestAnimationFrame(function tick(now) {
      if (began === null) began = now;
      var t = Math.min(1, (now - began) / 900);
      counter.textContent = String(Math.round(target * (1 - Math.pow(1 - t, 3))));
      if (t < 1) requestAnimationFrame(tick);
    });
  }

  /* ---- "you are here": which stop of the path is on screen, and how far down ------ */
  var stops = Array.prototype.slice.call(document.querySelectorAll('.path .stop'));
  var home = document.getElementById('home');
  if (stops.length > 2 && home && 'IntersectionObserver' in window) {
    var token = make('button', 'here-token');
    token.type = 'button';
    token.setAttribute('aria-label', 'Back to the top');
    token.innerHTML = '<b></b><span></span>';
    document.body.appendChild(token);
    var num = token.firstChild, name = token.lastChild, current = null;
    token.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' }); });

    var onScroll = framed(function () {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      var listed = document.body.classList.contains('is-list');
      token.style.setProperty('--p', max > 0 ? (window.scrollY / max * 100).toFixed(1) : 0);
      token.classList.toggle('on', !listed && !!current && window.scrollY > 500);
    });

    var watcher = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        if (current) current.classList.remove('here');
        current = entry.target;
        current.classList.add('here');
        var n = stops.indexOf(current) + 1;
        var title = current.querySelector('h2');
        num.textContent = (n < 10 ? '0' : '') + n;
        name.textContent = title ? title.textContent.trim() : '';
      });
      onScroll();
    }, { rootMargin: '-45% 0px -54% 0px' });
    stops.forEach(function (s) { watcher.observe(s); });

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('hashchange', onScroll);

    /* the last stop throws confetti the first time its READY? marker is reached */
    var ready = document.querySelector('.ready');
    if (ready) {
      var finish = new IntersectionObserver(function (entries) {
        if (!entries[0].isIntersecting) return;
        finish.disconnect();
        var r = ready.getBoundingClientRect();
        burst(r.left + r.width / 2, r.top + r.height / 2, 40);
      }, { threshold: 1 });
      finish.observe(ready);
    }
  }

  /* ---- pointer effects: only with a mouse, and only with motion allowed ----------- */
  if (finePointer && !reduce) {
    /* cards lean toward the pointer */
    var tilted = null;
    function untilt() {
      if (!tilted) return;
      tilted.classList.remove('tilt');
      tilted = null;
    }
    document.addEventListener('pointermove', framed(function (e) {
      var card = e.target.closest ? e.target.closest('.card') : null;
      if (card !== tilted) untilt();
      if (!card) return;
      tilted = card;
      var r = card.getBoundingClientRect();
      var x = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
      var y = Math.min(1, Math.max(0, (e.clientY - r.top) / r.height));
      card.style.setProperty('--rx', ((0.5 - y) * 16).toFixed(1) + 'deg');
      card.style.setProperty('--ry', ((x - 0.5) * 18).toFixed(1) + 'deg');
      card.style.setProperty('--mx', (x * 100).toFixed(0) + '%');
      card.style.setProperty('--my', (y * 100).toFixed(0) + '%');
      card.classList.add('tilt');
    }), { passive: true });
    document.addEventListener('pointerleave', untilt);
    window.addEventListener('blur', untilt);

    /* a soft glow follows the pointer, and the hero's pieces drift away from it */
    var glow = make('div', 'glow');
    glow.setAttribute('aria-hidden', 'true');
    document.body.appendChild(glow);
    var hero = document.querySelector('.hero');
    document.addEventListener('pointermove', framed(function (e) {
      glow.style.transform = 'translate3d(' + (e.clientX - 260) + 'px,' + (e.clientY - 260) + 'px,0)';
      glow.classList.add('on');
      if (hero && window.scrollY < 700) {
        hero.style.setProperty('--px', (e.clientX / window.innerWidth - 0.5).toFixed(3));
        hero.style.setProperty('--py', (e.clientY / window.innerHeight - 0.5).toFixed(3));
      }
    }), { passive: true });
  }
})();
