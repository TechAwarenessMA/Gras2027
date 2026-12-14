/* ROM player: the visitor starts one of the free homebrew games on the page, or picks
   (or drops) a game file from their own device. It runs in an emulator inside a frame.
   A file from the visitor's device is never uploaded. */
(function () {
  'use strict';
  var Site = window.Site;
  var SYSTEMS = window.ROM_SYSTEMS || [];
  var drop = document.getElementById('rom-drop');
  var input = document.getElementById('rom-file');
  var select = document.getElementById('rom-system');
  var note = document.getElementById('rom-note');
  var player = document.getElementById('rom-player');
  var stage = document.getElementById('rom-stage');
  var caption = document.getElementById('rom-caption');
  if (!drop || !input || !stage) return;
  var SHELF = window.ROM_SHELF || [];
  var about = document.getElementById('rom-about');

  var byCore = {};
  var byExt = {};
  SYSTEMS.forEach(function (s) {
    byCore[s.core] = s;
    s.ext.forEach(function (x) { byExt[x] = s; });
  });

  function say(text, isError) {
    note.textContent = text || '';
    note.classList.toggle('is-error', !!isError);
  }

  function close() {
    stage.innerHTML = '';          // removing the frame stops the emulator and frees the file
    player.hidden = true;
    caption.textContent = '';
    if (about) about.hidden = true;
    [].forEach.call(document.querySelectorAll('.rom-card.is-playing'), function (c) { c.classList.remove('is-playing'); });
  }

  var pending = null;
  window.addEventListener('message', function (e) {
    if (e.origin !== location.origin || !e.data) return;
    var frame = stage.querySelector('iframe');
    if (!frame || e.source !== frame.contentWindow) return;
    if (e.data.rom === 'ready' && pending) {
      frame.contentWindow.startRom(pending);
      pending = null;
      try { frame.focus(); } catch (err) {}
    } else if (e.data.rom === 'error') {
      close();
      say('The emulator could not be loaded. Check your connection and try again.', true);
    }
  });

  /* opts (only for a game from this page's own shelf): { core, title } */
  function open(file, opts) {
    if (!file) return;
    opts = opts || {};
    var name = file.name || 'game';
    var ext = (name.match(/\.([a-z0-9]+)$/i) || [])[1];
    ext = ext ? ext.toLowerCase() : '';
    var system = byCore[opts.core] || byCore[select.value] || byExt[ext];
    if (!system) {
      say('Pick the system for “' + name + '” in the System menu, then choose the file again.', true);
      select.focus();
      return;
    }
    close();
    say('');
    pending = { core: system.core, file: file, fileName: name, name: opts.title || name.replace(/\.[a-z0-9]+$/i, '') };
    var frame = document.createElement('iframe');
    frame.title = pending.name + ' (' + system.label + ')';
    frame.allow = 'fullscreen; gamepad; autoplay';
    frame.setAttribute('allowfullscreen', '');
    frame.src = '/rom-player.html';
    stage.appendChild(frame);
    player.hidden = false;
    caption.textContent = pending.name + ' — ' + system.label;
    player.scrollIntoView({ block: opts.core ? 'start' : 'nearest', behavior: 'smooth' });
    if (Site) Site.track('rom_start', { system: system.core, game: opts.slug || 'own file' });
  }

  /* ---- the free games on the page ------------------------------------------- */
  var loading = 0;
  function play(slug) {
    var rom = SHELF.filter(function (r) { return r.slug === slug; })[0];
    if (!rom) return;
    var turn = ++loading;
    say('Getting ' + rom.title + '…');
    fetch(rom.file).then(function (res) {
      if (!res.ok) throw new Error(res.status);
      return res.blob();
    }).then(function (blob) {
      if (turn !== loading) return;          // another game was picked while this one was on its way
      open(new File([blob], rom.file.split('/').pop()), { core: rom.core, title: rom.title, slug: rom.slug });
      [].forEach.call(document.querySelectorAll('.rom-card'), function (c) {
        c.classList.toggle('is-playing', c.getAttribute('data-rom') === rom.slug);
      });
      if (about) {
        document.getElementById('rom-about-title').textContent = rom.title;
        document.getElementById('rom-about-text').textContent = [rom.text, rom.controls].filter(Boolean).join(' ');
        var credit = document.getElementById('rom-about-credit');
        credit.textContent = [rom.author && 'By ' + rom.author, rom.license].filter(Boolean).join(' · ');
        if (/^https:\/\//.test(rom.source)) {
          var link = document.createElement('a');
          link.href = rom.source;
          link.target = '_blank';
          link.rel = 'noopener';
          link.textContent = 'Source code';
          credit.appendChild(document.createTextNode(' · '));
          credit.appendChild(link);
        }
        about.hidden = false;
      }
      if (history.replaceState) history.replaceState(null, '', '#play/' + rom.slug);
    }).catch(function () {
      if (turn === loading) say('That game could not be loaded. Check your connection and try again.', true);
    });
  }
  document.addEventListener('click', function (e) {
    var card = e.target.closest && e.target.closest('.rom-card');
    if (card) play(card.getAttribute('data-rom'));
  });
  var linked = (location.hash.match(/^#play\/([a-z0-9-]+)$/) || [])[1];
  if (linked) play(linked);

  input.addEventListener('change', function () {
    open(input.files && input.files[0]);
    input.value = '';              // so choosing the same file again still fires
  });

  ['dragenter', 'dragover'].forEach(function (type) {
    drop.addEventListener(type, function (e) {
      e.preventDefault();
      drop.classList.add('is-over');
    });
  });
  ['dragleave', 'drop'].forEach(function (type) {
    drop.addEventListener(type, function (e) {
      e.preventDefault();
      drop.classList.remove('is-over');
    });
  });
  drop.addEventListener('drop', function (e) {
    open(e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]);
  });
  // a file dropped anywhere else on the page should not navigate away from it
  window.addEventListener('dragover', function (e) { e.preventDefault(); });
  window.addEventListener('drop', function (e) { e.preventDefault(); });

  document.getElementById('rom-close').addEventListener('click', function () {
    loading++;
    close();
    if (history.replaceState) history.replaceState(null, '', location.pathname);
    say('Game closed.');
  });
  document.getElementById('rom-full').addEventListener('click', function () {
    var go = stage.requestFullscreen || stage.webkitRequestFullscreen;
    if (go) go.call(stage);
    var frame = stage.querySelector('iframe');
    try { frame.focus(); } catch (err) {}
  });

  window.Roms = { open: open, close: close, play: play };
})();
