/* Ad slots.

   Every placement on the site is a <div class="ad" data-ad-slot="..."> that
   the build writes only when that slot has an ID in data/site.json. This file
   fills each one with an AdSense unit just before it scrolls into view, so
   off-screen ads never slow the page down and every ad that loads gets seen.

   Rules this follows on purpose (they are AdSense policy, breaking them risks
   the account): ads are labelled, never overlap or sit right against a game,
   never refresh on a timer, and never load inside a hidden element. */
(function () {
  'use strict';
  var units = Array.prototype.slice.call(document.querySelectorAll('.ad[data-ad-slot]'));
  if (!units.length) return;

  function fill(el) {
    if (el.dataset.filled) return;
    el.dataset.filled = '1';
    var ins = document.createElement('ins');
    ins.className = 'adsbygoogle';
    ins.style.display = 'block';
    ins.setAttribute('data-ad-client', el.dataset.adClient);
    ins.setAttribute('data-ad-slot', el.dataset.adSlot);
    if (el.dataset.adLayoutKey) {
      ins.setAttribute('data-ad-format', 'fluid');
      ins.setAttribute('data-ad-layout-key', el.dataset.adLayoutKey);
    } else {
      ins.setAttribute('data-ad-format', el.dataset.adFormat || 'auto');
      ins.setAttribute('data-full-width-responsive', 'true');
    }
    el.appendChild(ins);
    try {
      (window.adsbygoogle = window.adsbygoogle || []).push({});
    } catch (e) { /* blocked or not loaded: leave the space empty */ }
  }

  if (!('IntersectionObserver' in window)) {
    units.forEach(fill);
    return;
  }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (entry.isIntersecting) {
        io.unobserve(entry.target);
        fill(entry.target);
      }
    });
  }, { rootMargin: '400px 0px' });
  units.forEach(function (u) { io.observe(u); });
})();
