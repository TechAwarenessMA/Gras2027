/* ROM player: the visitor picks (or drops) a game file from their own device
   and it runs in an emulator inside a frame. The file is never uploaded. */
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

  function open(file) {
    if (!file) return;
    var name = file.name || 'game';
    var ext = (name.match(/\.([a-z0-9]+)$/i) || [])[1];
    ext = ext ? ext.toLowerCase() : '';
    var system = byCore[select.value] || byExt[ext];
    if (!system) {
      say('Pick the system for “' + name + '” in the System menu, then choose the file again.', true);
      select.focus();
      return;
    }
    close();
    say('');
    pending = { core: system.core, file: file, fileName: name, name: name.replace(/\.[a-z0-9]+$/i, '') };
    var frame = document.createElement('iframe');
    frame.title = pending.name + ' (' + system.label + ')';
    frame.allow = 'fullscreen; gamepad; autoplay';
    frame.setAttribute('allowfullscreen', '');
    frame.src = '/rom-player.html';
    stage.appendChild(frame);
    player.hidden = false;
    caption.textContent = pending.name + ' — ' + system.label;
    player.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    if (Site) Site.track('rom_start', { system: system.core });
  }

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
    close();
    say('Game closed.');
  });
  document.getElementById('rom-full').addEventListener('click', function () {
    var go = stage.requestFullscreen || stage.webkitRequestFullscreen;
    if (go) go.call(stage);
    var frame = stage.querySelector('iframe');
    try { frame.focus(); } catch (err) {}
  });

  window.Roms = { open: open, close: close };
})();
