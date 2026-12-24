/* SC Software apps: home page behaviour. Filter chips, the rotating hero preview, and videos that play in the page. */
(function () {
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* Filter chips */
  var chips = document.querySelectorAll('.chip[data-filter]');
  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      var f = c.dataset.filter;
      chips.forEach(function (x) { x.setAttribute('aria-pressed', x === c ? 'true' : 'false'); });
      document.querySelectorAll('.app-card').forEach(function (card) { card.hidden = f !== 'all' && card.dataset.group !== f; });
    });
  });

  /* Hero preview: cycle through app screenshots */
  var shots = document.querySelectorAll('.stage-shot > img');
  var cap = document.querySelector('.stage-cap');
  if (shots.length > 1 && !reduce) {
    var i = 0;
    setInterval(function () {
      if (document.hidden) return;
      shots[i].classList.remove('on');
      i = (i + 1) % shots.length;
      var s = shots[i];
      if (s.loading === 'lazy') s.loading = 'eager';
      s.classList.add('on');
      if (cap) { cap.querySelector('img').src = s.dataset.icon; cap.querySelector('span').textContent = s.dataset.name; }
    }, 3600);
  }

  /* Videos: play in the page (privacy-enhanced YouTube), with a link out to YouTube beside each */
  document.querySelectorAll('.video-frame[data-vid]').forEach(function (b) {
    b.addEventListener('click', function () {
      if (b.classList.contains('playing')) return;
      var f = document.createElement('iframe');
      f.src = 'https://www.youtube-nocookie.com/embed/' + b.dataset.vid + '?autoplay=1&rel=0&playsinline=1';
      f.title = b.getAttribute('aria-label') || 'Video';
      f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      f.allowFullscreen = true;
      b.classList.add('playing');
      b.appendChild(f);
    });
  });

  /* Close the phone menu after choosing a link */
  document.querySelectorAll('.menu-panel a').forEach(function (a) {
    a.addEventListener('click', function () { var d = a.closest('details'); if (d) d.open = false; });
  });
})();

/* Product pages: screenshot gallery, demo video, video tabs, copy buttons and the phone "Get it" bar. */
(function () {
  var shot = document.getElementById('p-shot'), demo = document.getElementById('p-demo');
  document.querySelectorAll('.p-thumb').forEach(function (t) {
    t.addEventListener('click', function () {
      document.querySelectorAll('.p-thumb').forEach(function (x) { x.classList.toggle('on', x === t); });
      if (t.dataset.video) {
        if (!demo.src) demo.src = t.dataset.video;
        demo.hidden = false; shot.hidden = true; demo.play().catch(function () {});
      } else {
        if (demo) { demo.pause(); demo.hidden = true; }
        shot.hidden = false; shot.src = t.dataset.src; shot.alt = t.dataset.alt || '';
      }
    });
  });
  var player = document.getElementById('p-player');
  document.querySelectorAll('.p-vtabs .chip').forEach(function (c, i, all) {
    c.addEventListener('click', function () {
      all.forEach(function (x) { x.setAttribute('aria-pressed', x === c ? 'true' : 'false'); });
      player.src = c.dataset.src; player.play().catch(function () {});
    });
  });
  document.querySelectorAll('.p-copy').forEach(function (b) {
    b.addEventListener('click', function () {
      if (!navigator.clipboard) return;
      navigator.clipboard.writeText(b.dataset.copy).then(function () { b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy'; }, 1600); });
    });
  });
  var bar = document.querySelector('.p-sticky'), ctas = document.getElementById('download');
  if (bar && ctas && 'IntersectionObserver' in window) {
    new IntersectionObserver(function (e) {
      var show = !e[0].isIntersecting && e[0].boundingClientRect.top < 0;
      bar.classList.toggle('show', show); bar.setAttribute('aria-hidden', show ? 'false' : 'true');
      bar.querySelectorAll('a').forEach(function (a) { a.tabIndex = show ? 0 : -1; });
    }).observe(ctas);
  }
})();

/* Privacy and long pages: build the "on this page" list from the headings and highlight the current section. */
(function () {
  var toc = document.querySelector('.doc-toc'); if (!toc) return;
  var hs = [].slice.call(document.querySelectorAll('.doc h2'));
  hs.forEach(function (h, i) {
    if (!h.id) h.id = 's-' + (i + 1);
    var a = document.createElement('a'); a.href = '#' + h.id; a.textContent = h.textContent.replace(/^\d+\.\s*/, ''); toc.appendChild(a);
  });
  if (!('IntersectionObserver' in window)) return;
  var links = [].slice.call(toc.querySelectorAll('a'));
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      links.forEach(function (l) {
        var on = l.getAttribute('href') === '#' + e.target.id;
        l.classList.toggle('on', on);
        if (on && toc.scrollWidth > toc.clientWidth) toc.scrollTo({ left: l.offsetLeft - 8, behavior: 'smooth' });
      });
    });
  }, { rootMargin: '-20% 0px -70% 0px' });
  hs.forEach(function (h) { io.observe(h); });
})();

/* Prices come from the stores, never typed into the site: the store sync writes assets/prices.json and this fills
   each <span class="price" data-price-gumroad|itch="key">. If the file or a price is missing the span stays empty,
   so a button reads "Buy PRO" rather than showing an old number. */
(function () {
  var spans = document.querySelectorAll('.price[data-price-gumroad], .price[data-price-itch]');
  if (!spans.length || !window.fetch) return;
  var root = (document.querySelector('script[src*="assets/sc.js"]') || {}).src || '';
  var url = root.replace(/assets\/sc\.js.*$/, 'assets/prices.json') + '?h=' + Math.floor(Date.now() / 3600000);
  fetch(url, { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
    if (!d) return;
    spans.forEach(function (s) {
      var store = s.hasAttribute('data-price-gumroad') ? 'gumroad' : 'itch';
      var e = (d[store] || {})[s.getAttribute('data-price-' + store)];
      if (!e || !e.price) return;
      /* Exactly what the store charges, with its currency spelled out ("$3.99 USD"); never converted or estimated. */
      var label = e.price + (e.currency ? ' ' + String(e.currency).toUpperCase() : '');
      s.textContent = (s.getAttribute('data-price-format') || ' {p}').replace('{p}', label);
      s.classList.add('price--on');
    });
  }).catch(function () {});
})();

/* Living background on every page: three soft colour blobs drifting behind everything, and an "anti-gravity field"
   of small dashes in the apps' colours that scatter away from the pointer or finger and ease back home. With no input
   for a few seconds an invisible point wanders through the field, so phones and idle screens still ripple.
   One canvas, one requestAnimationFrame loop, stopped while the tab is hidden. Reduced motion: one still frame. */
(function () {
  var b = document.body; if (!b || document.querySelector('.field')) return;
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var au = document.createElement('div'); au.className = 'aurora'; au.setAttribute('aria-hidden', 'true');
  au.innerHTML = '<span></span><span></span><span></span>';
  var cv = document.createElement('canvas'); cv.className = 'field'; cv.setAttribute('aria-hidden', 'true');
  b.insertBefore(cv, b.firstChild); b.insertBefore(au, cv);
  document.documentElement.classList.add('has-field');
  var cx = cv.getContext('2d'); if (!cx) return;
  /* Emerald and teal lead (the apps site's own colours), with the app icon colours mixed in. A product page adds
     its own app colour too. */
  var cols = ['#10b981', '#14b8a6', '#34d399', '#22d3ee', '#10b981', '#38bdf8', '#14b8a6', '#8b5cf6', '#f59e0b', '#f43f5e', '#fb923c', '#06b6d4'];
  var app = (getComputedStyle(b).getPropertyValue('--app') || '').trim();
  if (b.classList.contains('product') && /^\d+\s*,\s*\d+\s*,\s*\d+$/.test(app)) { var ac = 'rgb(' + app + ')'; cols.push(ac, ac, ac, ac); }
  var dpr = Math.min(window.devicePixelRatio || 1, 2), W = 0, H = 0, pts = [], groups = [], mx = -9999, my = -9999, t = 0, last = -1e9, raf = 0;
  var darkQ = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;
  function build() {
    W = innerWidth; H = innerHeight; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    cx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var n = Math.min(260, Math.max(40, Math.round(W * H / 7000))); pts = []; groups = cols.map(function () { return []; });
    for (var i = 0; i < n; i++) {
      var hx = Math.random() * W, hy = Math.random() * H, p = { hx: hx, hy: hy, x: hx, y: hy, vx: 0, vy: 0, ph: Math.random() * 6.28, len: 3 + Math.random() * 4, a: Math.random() * 6.28 };
      pts.push(p); groups[i % cols.length].push(p);
    }
  }
  function frame() {
    raf = 0; t += 0.004;
    if (!still && performance.now() - last > 3000) {
      var k = performance.now() / 9000;
      mx = W * (0.5 + 0.42 * Math.sin(k * 1.3)); my = H * (0.5 + 0.4 * Math.sin(k * 0.9 + 1.1));
    }
    cx.clearRect(0, 0, W, H);
    cx.globalAlpha = darkQ && darkQ.matches ? 0.7 : 0.5; cx.lineCap = 'round'; cx.lineWidth = 2;
    var R = 150, R2 = R * R;
    for (var g = 0; g < groups.length; g++) {
      var list = groups[g]; if (!list.length) continue;
      cx.strokeStyle = cols[g]; cx.beginPath();
      for (var i = 0; i < list.length; i++) {
        var p = list[i];
        var hx = p.hx + Math.sin(t + p.ph) * 14, hy = p.hy + Math.cos(t * 0.8 + p.ph) * 14;
        var dx = p.x - mx, dy = p.y - my, d2 = dx * dx + dy * dy;
        if (d2 < R2) { var d = Math.sqrt(d2) || 1, f = (1 - d / R) * 2.4; p.vx += dx / d * f; p.vy += dy / d * f; }
        p.vx += (hx - p.x) * 0.012; p.vy += (hy - p.y) * 0.012;
        p.vx *= 0.88; p.vy *= 0.88; p.x += p.vx; p.y += p.vy;
        var sp = Math.sqrt(p.vx * p.vx + p.vy * p.vy); if (sp > 0.05) p.a += (Math.atan2(p.vy, p.vx) - p.a) * 0.15;
        var L = p.len + Math.min(sp * 2, 8), ca = Math.cos(p.a) * L / 2, sa = Math.sin(p.a) * L / 2;
        cx.moveTo(p.x - ca, p.y - sa); cx.lineTo(p.x + ca, p.y + sa);
      }
      cx.stroke();
    }
    if (!still && !document.hidden) raf = requestAnimationFrame(frame);
  }
  function at(x, y) { mx = x; my = y; last = performance.now(); }
  var rt; addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { build(); if (still) frame(); }, 120); });
  if (!still) {
    addEventListener('pointermove', function (e) { at(e.clientX, e.clientY); }, { passive: true });
    addEventListener('pointerdown', function (e) { at(e.clientX, e.clientY); }, { passive: true });
    addEventListener('touchmove', function (e) { var q = e.touches[0]; if (q) at(q.clientX, q.clientY); }, { passive: true });
    document.addEventListener('pointerleave', function () { last = -1e9; });
    document.addEventListener('visibilitychange', function () { if (!document.hidden && !raf) raf = requestAnimationFrame(frame); });
  }
  build(); frame();
})();

/* Pop: cards and tiles spring in as they come into view (staggered), lean towards the pointer, catch a sweep of light
   on hover, and the app icons hop. Nothing is hidden unless this script runs, and reduced motion skips it all. */
(function () {
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (still || !('IntersectionObserver' in window)) return;
  var SEL = '.app-card, .values .value, .p-feature, .p-steps li, .p-plan, .p-pay, .p-other, .help-card, .help-block, .dl-row, .suite, .dl, .faq details, .video, .p-watch, .p-theater, .doc-cta';
  var els = [].slice.call(document.querySelectorAll(SEL));
  if (!els.length) return;
  document.documentElement.classList.add('pop', 'pop-on');
  els.forEach(function (el) { el.classList.add('pop-item'); });
  var io = new IntersectionObserver(function (es) {
    var n = 0;
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      e.target.style.setProperty('--d', Math.min(n++, 8));
      e.target.classList.add('is-in'); io.unobserve(e.target);
    });
  }, { rootMargin: '0px 0px -6% 0px', threshold: 0.08 });
  els.forEach(function (el) { io.observe(el); });

  /* Filter chips: the cards that stay pop in again, in order */
  document.querySelectorAll('.chip[data-filter]').forEach(function (c) {
    c.addEventListener('click', function () {
      var n = 0;
      document.querySelectorAll('.app-card').forEach(function (card) {
        if (card.hidden) return;
        card.classList.remove('is-in'); void card.offsetWidth;
        card.style.setProperty('--d', Math.min(n++, 8)); card.classList.add('is-in');
      });
    });
  });

  /* Tilt towards the pointer (mouse and trackpad only) */
  if (!(window.matchMedia && matchMedia('(hover: hover) and (pointer: fine)').matches)) return;
  document.querySelectorAll('.app-card, .p-feature, .p-plan, .help-card, .values .value, .p-stage').forEach(function (c) {
    c.classList.add('tilt');
    var big = c.classList.contains('app-card--wide') || c.classList.contains('p-stage') ? 6 : 10;
    c.addEventListener('pointermove', function (e) {
      var r = c.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      c.style.setProperty('--ry', (x * big).toFixed(2) + 'deg'); c.style.setProperty('--rx', (-y * big).toFixed(2) + 'deg');
    });
    c.addEventListener('pointerleave', function () { c.style.setProperty('--ry', '0deg'); c.style.setProperty('--rx', '0deg'); });
  });
})();
