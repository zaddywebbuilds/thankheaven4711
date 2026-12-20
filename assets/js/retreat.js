/* O thank Heaven 4 711 — interactions.
   Progressive: every section is readable and usable without this file. */
(function () {
  'use strict';

  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- sticky header shadow ---------- */
  var head = document.getElementById('masthead');
  if (head) {
    var onScroll = function () {
      head.classList.toggle('is-stuck', window.scrollY > 12);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  /* ---------- mobile nav ---------- */
  var toggle = document.getElementById('navtoggle');
  var nav = document.getElementById('mainnav');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = toggle.getAttribute('aria-expanded') === 'true';
      toggle.setAttribute('aria-expanded', String(!open));
      nav.classList.toggle('is-open', !open);
    });
    nav.addEventListener('click', function (e) {
      if (e.target.closest('a')) {
        toggle.setAttribute('aria-expanded', 'false');
        nav.classList.remove('is-open');
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.classList.contains('is-open')) {
        toggle.setAttribute('aria-expanded', 'false');
        nav.classList.remove('is-open');
        toggle.focus();
      }
    });
  }

  /* ---------- reservation bar ----------
     Keeps the two dates sensible. Submitting hands the dates and guest
     count to the real booking page; availability is never shown here. */
  var form = document.getElementById('reserveForm');
  if (form) {
    var ci = form.querySelector('#checkin');
    var co = form.querySelector('#checkout');
    var pad = function (n) { return String(n).padStart(2, '0'); };
    var iso = function (d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); };
    var today = new Date();
    ci.min = iso(today);

    var syncOut = function () {
      if (!ci.value) return;
      // five-night minimum, so check-out cannot be sooner than that
      var min = new Date(ci.value + 'T12:00:00');
      min.setDate(min.getDate() + 5);
      co.min = iso(min);
      if (co.value && co.value < co.min) co.value = co.min;
    };
    ci.addEventListener('change', syncOut);
    syncOut();
  }

  /* ---------- room explorer ---------- */
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.explorer__tab'));
  if (tabs.length) {
    var panelFor = function (tab) { return document.getElementById(tab.getAttribute('aria-controls')); };

    var select = function (tab, focus) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.setAttribute('aria-selected', String(on));
        t.tabIndex = on ? 0 : -1;
        var p = panelFor(t);
        if (p) p.hidden = !on;
      });
      // a lazy image that was inside a display:none panel never starts
      // loading on its own, so nudge the newly shown panel's images
      var shown = panelFor(tab);
      if (shown) {
        shown.querySelectorAll('img[loading="lazy"]').forEach(function (im) {
          if (!im.complete || im.naturalWidth === 0) {
            im.loading = 'eager';
            var src = im.getAttribute('src');
            if (src) im.setAttribute('src', src);
          }
        });
      }
      if (focus) tab.focus();
    };

    tabs.forEach(function (tab, i) {
      tab.addEventListener('click', function () { select(tab, false); });
      tab.addEventListener('keydown', function (e) {
        var next = null;
        if (e.key === 'ArrowRight') next = tabs[(i + 1) % tabs.length];
        if (e.key === 'ArrowLeft') next = tabs[(i - 1 + tabs.length) % tabs.length];
        if (e.key === 'Home') next = tabs[0];
        if (e.key === 'End') next = tabs[tabs.length - 1];
        if (next) { e.preventDefault(); select(next, true); }
      });
    });

    // build the thumbnail strip for each panel from its data-shots list
    document.querySelectorAll('.explorer__panel').forEach(function (panel) {
      var raw = panel.getAttribute('data-shots');
      if (!raw) return;
      var shots = raw.split(';').map(function (s) {
        var bits = s.split('|');
        return { id: bits[0].trim(), cap: (bits[1] || '').trim() };
      });
      var main = panel.querySelector('.explorer__figure img');
      var strip = panel.querySelector('.explorer__thumbs');
      if (!main || !strip) return;

      shots.forEach(function (shot, idx) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'explorer__thumb';
        b.setAttribute('aria-label', 'Show: ' + shot.cap);
        if (idx === 0) b.setAttribute('aria-current', 'true');
        b.innerHTML = '<img src="/assets/gallery/new/thumbs/' + shot.id + '.webp" alt="" loading="lazy">';
        b.addEventListener('click', function () {
          main.src = '/assets/gallery/new/' + shot.id + '.jpg';
          main.alt = shot.cap;
          strip.querySelectorAll('.explorer__thumb').forEach(function (o) { o.removeAttribute('aria-current'); });
          b.setAttribute('aria-current', 'true');
        });
        strip.appendChild(b);
      });
    });
  }


  /* ---------- hero video: hold on the poster if the visitor asks for less motion ---------- */
  (function () {
    var v = document.getElementById('heroVideo');
    if (!v) return;
    var quiet = window.matchMedia('(prefers-reduced-motion: reduce)');
    function apply() {
      if (quiet.matches) { v.removeAttribute('autoplay'); v.pause(); }
      else if (v.paused) { v.play().catch(function () {}); }
    }
    apply();
    if (quiet.addEventListener) quiet.addEventListener('change', apply);
  })();

  /* ---------- faq ---------- */
  document.querySelectorAll('.faq__q').forEach(function (btn) {
    var body = btn.nextElementSibling;
    btn.addEventListener('click', function () {
      var open = btn.getAttribute('aria-expanded') === 'true';
      btn.setAttribute('aria-expanded', String(!open));
      body.style.maxHeight = open ? '0px' : body.scrollHeight + 'px';
    });
  });
  window.addEventListener('resize', function () {
    document.querySelectorAll('.faq__q[aria-expanded="true"]').forEach(function (b) {
      b.nextElementSibling.style.maxHeight = b.nextElementSibling.scrollHeight + 'px';
    });
  });

  /* ---------- lightbox ---------- */
  var lb = document.getElementById('lightbox');
  if (lb) {
    var lbImg = document.getElementById('lbImg');
    var lbCap = document.getElementById('lbCap');
    var group = [];
    var at = 0;
    var opener = null;

    var show = function (i) {
      at = (i + group.length) % group.length;
      var f = group[at];
      lbImg.src = f.src;
      lbImg.alt = f.alt;
      lbCap.textContent = f.cap;
    };
    var open = function (figs, i, from) {
      group = figs; opener = from;
      lb.setAttribute('open', '');
      show(i);
      document.body.style.overflow = 'hidden';
      document.getElementById('lbClose').focus();
    };
    var close = function () {
      lb.removeAttribute('open');
      document.body.style.overflow = '';
      if (opener) opener.focus();
    };

    document.querySelectorAll('.nature, .rail').forEach(function (grid) {
      var figs = Array.prototype.slice.call(grid.querySelectorAll('figure'));
      var data = figs.map(function (f) {
        var im = f.querySelector('img');
        var cp = f.querySelector('figcaption');
        return { src: im.getAttribute('src'), alt: im.alt, cap: cp ? cp.textContent : im.alt };
      });
      figs.forEach(function (f, i) {
        var im = f.querySelector('img');
        im.style.cursor = 'zoom-in';
        im.setAttribute('role', 'button');
        im.setAttribute('tabindex', '0');
        var go = function () { open(data, i, im); };
        im.addEventListener('click', go);
        im.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); }
        });
      });
    });

    document.getElementById('lbClose').addEventListener('click', close);
    document.getElementById('lbPrev').addEventListener('click', function () { show(at - 1); });
    document.getElementById('lbNext').addEventListener('click', function () { show(at + 1); });
    lb.addEventListener('click', function (e) { if (e.target === lb) close(); });
    document.addEventListener('keydown', function (e) {
      if (!lb.hasAttribute('open')) return;
      if (e.key === 'Escape') close();
      if (e.key === 'ArrowLeft') show(at - 1);
      if (e.key === 'ArrowRight') show(at + 1);
    });
  }

  /* ---------- reveal on scroll ---------- */
  var reveals = document.querySelectorAll('.reveal');
  if (reduce || !('IntersectionObserver' in window)) {
    reveals.forEach(function (el) { el.classList.add('is-in'); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add('is-in'); io.unobserve(en.target); }
      });
    }, { rootMargin: '0px 0px 18% 0px', threshold: 0 });
    reveals.forEach(function (el) { io.observe(el); });
  }
})();
