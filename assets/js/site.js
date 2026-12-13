/* Shared behaviour for every page: saved lists, toast, share dialog. */
(function () {
  'use strict';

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

  /* ---- share with classmates -------------------------------------------- */
  var dialog;
  function buildDialog() {
    dialog = document.createElement('dialog');
    dialog.className = 'share';
    dialog.innerHTML =
      '<button class="close" type="button" aria-label="Close">&times;</button>' +
      '<h2>Share with your classmates</h2>' +
      '<p data-share-what></p>' +
      '<div class="share-link"><input type="text" readonly aria-label="Link to share">' +
      '<button class="btn" type="button" data-share="copy">Copy</button></div>' +
      '<div class="share-options">' +
      '<a class="btn primary" data-share="mailto">' +
      '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>' +
      'Email this link</a>' +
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

    dialog.querySelectorAll('a[data-share]').forEach(function (a) {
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

  window.Site = { store: store, toast: toast, share: openShare, track: track, copy: copy };
})();
