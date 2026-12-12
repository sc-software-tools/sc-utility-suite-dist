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
