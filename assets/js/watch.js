/* Watch page: paste a video link, play it in the service's own official
   embedded player. Nothing is proxied or downloaded: the video comes straight
   from YouTube, TikTok, Vimeo, etc., exactly like an embed on any other site. */
(function () {
  'use strict';
  var Site = window.Site;
  var form = document.getElementById('watch-form');
  if (!form) return;

  var input = document.getElementById('watch-url');
  var note = document.getElementById('watch-note');
  var player = document.getElementById('player');
  var stage = document.getElementById('watch-stage');
  var caption = document.getElementById('watch-caption');
  var openLink = document.getElementById('watch-open');
  var shareBtn = document.getElementById('watch-share');
  var historyRail = document.getElementById('watch-history');
  var historyGrid = historyRail.querySelector('.history');
  var current = null;

  function seconds(t) {
    if (!t) return 0;
    if (/^\d+$/.test(t)) return +t;
    var m = /(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?/.exec(t);
    return m ? (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0) : 0;
  }

  /* Turn whatever was pasted into {service, id, embed, tall, link, thumb}. */
  function parse(raw) {
    var s = (raw || '').trim();
    if (!s) return null;
    if (/^[\w-]{11}$/.test(s)) s = 'https://youtu.be/' + s;
    if (!/^https?:\/\//i.test(s)) s = 'https://' + s;
    var u;
    try { u = new URL(s); } catch (e) { return null; }
    var host = u.hostname.toLowerCase().replace(/^(www|m|mobile|music|vm|vt)\./, function (x) {
      return x === 'vm.' || x === 'vt.' ? x : '';
    });
    var p = u.pathname.split('/').filter(Boolean);
    var q = u.searchParams;

    // ---- YouTube
    if (host === 'youtu.be' || /(^|\.)youtube(-nocookie)?\.com$/.test(host)) {
      var id = null;
      if (host === 'youtu.be') id = p[0];
      else if (q.get('v')) id = q.get('v');
      else if (['shorts', 'embed', 'live', 'v'].indexOf(p[0]) !== -1) id = p[1];
      var list = q.get('list');
      var start = seconds(q.get('t') || q.get('start'));
      if (id && /^[\w-]{11}$/.test(id)) {
        var params = ['autoplay=1', 'rel=0'];
        if (start) params.push('start=' + start);
        if (list) params.push('list=' + encodeURIComponent(list));
        return {
          service: 'YouTube', id: id, tall: p[0] === 'shorts',
          embed: 'https://www.youtube-nocookie.com/embed/' + id + '?' + params.join('&'),
          link: 'https://www.youtube.com/watch?v=' + id + (list ? '&list=' + encodeURIComponent(list) : ''),
          thumb: 'https://i.ytimg.com/vi/' + id + '/mqdefault.jpg',
          oembed: 'https://www.youtube.com/oembed?format=json&url=' + encodeURIComponent('https://www.youtube.com/watch?v=' + id)
        };
      }
      if (list) {
        return {
          service: 'YouTube', id: 'list-' + list, label: 'YouTube playlist',
          embed: 'https://www.youtube-nocookie.com/embed/videoseries?autoplay=1&list=' + encodeURIComponent(list),
          link: 'https://www.youtube.com/playlist?list=' + encodeURIComponent(list)
        };
      }
      return null;
    }

    // ---- TikTok
    if (/(^|\.)tiktok\.com$/.test(host)) {
      var i = p.indexOf('video');
      var tid = i !== -1 ? p[i + 1] : (p[0] === 'player' || p[0] === 'embed' ? p[p.length - 1] : null);
      if (tid && /^\d{8,}$/.test(tid)) return tiktok(tid, u.href);
      // short links (vm.tiktok.com/…, tiktok.com/t/…) have to be looked up
      return { service: 'TikTok', lookup: 'https://www.tiktok.com/oembed?url=' + encodeURIComponent(u.href), link: u.href };
    }

    // ---- Vimeo
    if (/(^|\.)vimeo\.com$/.test(host)) {
      var vid = p.filter(function (x) { return /^\d{6,}$/.test(x); })[0];
      if (!vid) return null;
      var hash = p[p.indexOf(vid) + 1];
      return {
        service: 'Vimeo', id: vid,
        embed: 'https://player.vimeo.com/video/' + vid + '?autoplay=1' + (hash && /^[0-9a-f]{6,}$/.test(hash) ? '&h=' + hash : ''),
        link: 'https://vimeo.com/' + vid,
        oembed: 'https://vimeo.com/api/oembed.json?url=' + encodeURIComponent('https://vimeo.com/' + vid)
      };
    }

    // ---- Twitch
    if (/(^|\.)twitch\.tv$/.test(host)) {
      var parent = '&parent=' + encodeURIComponent(location.hostname);
      if (host === 'clips.twitch.tv' && p[0]) {
        return { service: 'Twitch', id: 'clip-' + p[0], label: 'Twitch clip', link: u.href,
                 embed: 'https://clips.twitch.tv/embed?clip=' + encodeURIComponent(p[0]) + parent + '&autoplay=true' };
      }
      if (p[1] === 'clip' && p[2]) {
        return { service: 'Twitch', id: 'clip-' + p[2], label: 'Twitch clip', link: u.href,
                 embed: 'https://clips.twitch.tv/embed?clip=' + encodeURIComponent(p[2]) + parent + '&autoplay=true' };
      }
      if (p[0] === 'videos' && /^\d+$/.test(p[1] || '')) {
        return { service: 'Twitch', id: 'v' + p[1], label: 'Twitch video', link: u.href,
                 embed: 'https://player.twitch.tv/?video=' + p[1] + parent };
      }
      if (p[0] && /^\w{3,25}$/.test(p[0])) {
        return { service: 'Twitch', id: p[0].toLowerCase(), label: p[0] + ' on Twitch', link: 'https://www.twitch.tv/' + p[0],
                 embed: 'https://player.twitch.tv/?channel=' + encodeURIComponent(p[0]) + parent };
      }
      return null;
    }

    // ---- Dailymotion
    if (host === 'dai.ly' && p[0]) return daily(p[0]);
    if (/(^|\.)dailymotion\.com$/.test(host)) {
      var di = p.indexOf('video');
      if (di !== -1 && p[di + 1]) return daily(p[di + 1].split('_')[0]);
      return null;
    }

    // ---- Instagram
    if (/(^|\.)instagram\.com$/.test(host)) {
      var kinds = ['p', 'reel', 'reels', 'tv'];
      var ki = -1;
      p.forEach(function (x, n) { if (ki === -1 && kinds.indexOf(x) !== -1) ki = n; });
      if (ki === -1 || !p[ki + 1]) return null;
      var kind = p[ki] === 'reels' ? 'reel' : p[ki];
      return {
        service: 'Instagram', id: p[ki + 1], tall: true, label: 'Instagram ' + (kind === 'p' ? 'post' : 'reel'),
        embed: 'https://www.instagram.com/' + kind + '/' + p[ki + 1] + '/embed/',
        link: 'https://www.instagram.com/' + kind + '/' + p[ki + 1] + '/'
      };
    }

    // ---- Streamable
    if (/(^|\.)streamable\.com$/.test(host) && p.length) {
      var sid = p[p.length - 1];
      return { service: 'Streamable', id: sid, label: 'Streamable video', link: 'https://streamable.com/' + sid,
               embed: 'https://streamable.com/e/' + sid + '?autoplay=1' };
    }
    return null;
  }

  function tiktok(id, link) {
    return {
      service: 'TikTok', id: id, tall: true, link: link,
      embed: 'https://www.tiktok.com/player/v1/' + id + '?autoplay=1&music_info=1&description=1&rel=0',
      oembed: 'https://www.tiktok.com/oembed?url=' + encodeURIComponent(link)
    };
  }

  function daily(id) {
    return { service: 'Dailymotion', id: id, label: 'Dailymotion video', link: 'https://www.dailymotion.com/video/' + id,
             embed: 'https://geo.dailymotion.com/player.html?video=' + encodeURIComponent(id) + '&autoplay=1' };
  }

  function say(text, isError) {
    note.textContent = text || '';
    note.classList.toggle('is-error', !!isError);
  }

  function show(v, remember) {
    current = v;
    stage.innerHTML = '';
    stage.classList.toggle('is-tall', !!v.tall);
    var f = document.createElement('iframe');
    f.title = v.label || v.service + ' video';
    f.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share; fullscreen';
    f.setAttribute('allowfullscreen', '');
    f.referrerPolicy = 'strict-origin-when-cross-origin';
    f.src = v.embed;
    stage.appendChild(f);
    player.hidden = false;
    caption.textContent = v.label || v.service + ' video';
    openLink.href = v.link;
    openLink.querySelector('span').textContent = 'Open on ' + v.service;
    say('');
    history.replaceState(null, '', '?v=' + encodeURIComponent(v.link));
    player.scrollIntoView({ block: 'nearest' });
    Site.track('video_play', { video_provider: v.service });
    if (remember !== false) save(v);

    if (v.oembed) {
      fetch(v.oembed).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
        if (!d || current !== v) return;
        if (d.title) {
          v.label = d.title + (d.author_name ? ' — ' + d.author_name : '');
          caption.textContent = v.label;
          f.title = d.title;
        }
        if (!v.thumb && d.thumbnail_url) v.thumb = d.thumbnail_url;
        save(v);
      }).catch(function () {});
    }
  }

  function play(raw) {
    var v = parse(raw);
    if (!v) {
      say('That link can\'t be played here. Paste a video link from YouTube, TikTok, Vimeo, Twitch, Dailymotion, Instagram or Streamable.', true);
      return;
    }
    if (v.lookup) {
      say('Looking up that TikTok link…');
      fetch(v.lookup).then(function (r) { return r.ok ? r.json() : Promise.reject(); }).then(function (d) {
        var id = d.embed_product_id || (/\/video\/(\d+)/.exec(d.html || '') || [])[1] || (/player\/v1\/(\d+)/.exec(d.html || '') || [])[1];
        if (!id) return Promise.reject();
        var t = tiktok(id, v.link);
        if (d.title) t.label = d.title + (d.author_name ? ' — ' + d.author_name : '');
        if (d.thumbnail_url) t.thumb = d.thumbnail_url;
        t.oembed = null;
        show(t);
      }).catch(function () {
        say('Could not look up that short link. Open the TikTok, copy the full link from the address bar (it has /video/ in it) and paste that.', true);
      });
      return;
    }
    show(v);
  }

  /* ---- recently watched (kept only in this browser) ---------------------- */
  function save(v) {
    var list = Site.store.get('g27:watched', []).filter(function (x) { return x.link !== v.link; });
    list.unshift({ link: v.link, service: v.service, label: v.label || v.service + ' video', thumb: v.thumb || '' });
    Site.store.set('g27:watched', list.slice(0, 12));
    renderHistory();
  }

  function renderHistory() {
    var list = Site.store.get('g27:watched', []);
    historyRail.hidden = !list.length;
    historyGrid.innerHTML = '';
    list.forEach(function (item) {
      var b = document.createElement('button');
      b.type = 'button';
      var art;
      if (item.thumb) {
        art = document.createElement('img');
        art.loading = 'lazy';
        art.alt = '';
        art.referrerPolicy = 'no-referrer';
        art.src = item.thumb;
      } else {
        art = document.createElement('div');
        art.textContent = item.service;
      }
      art.className = 'thumb';
      var label = document.createElement('div');
      label.className = 'label';
      label.textContent = item.label;
      b.appendChild(art);
      b.appendChild(label);
      b.addEventListener('click', function () {
        input.value = item.link;
        play(item.link);
        window.scrollTo({ top: 0 });
      });
      historyGrid.appendChild(b);
    });
  }

  document.getElementById('watch-clear').addEventListener('click', function () {
    Site.store.set('g27:watched', []);
    renderHistory();
  });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    play(input.value);
  });

  input.addEventListener('paste', function () {
    setTimeout(function () { if (parse(input.value)) play(input.value); }, 0);
  });

  shareBtn.addEventListener('click', function () {
    if (!current) return;
    Site.share({
      url: location.origin + location.pathname + '?v=' + encodeURIComponent(current.link),
      title: current.label || current.service + ' video',
      what: 'Send this video to your classmates by email, or copy the link.',
      id: 'video'
    });
  });

  renderHistory();
  var first = new URLSearchParams(location.search).get('v');
  if (first) {
    input.value = first;
    play(first);
  }
})();
