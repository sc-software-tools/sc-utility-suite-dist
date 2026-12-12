/* Phones and tablets: installer files (.exe, .zip, .deb, .tar.gz, .AppImage) cannot run there, so their buttons are
   swapped for a "send this to your computer" card (share, email or copy the link). Store web pages stay: they work on
   any phone. Desktop browsers are unchanged. */
(function () {
  var ua = navigator.userAgent || '';
  var phone = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) || (navigator.maxTouchPoints > 1 && /Macintosh/.test(ua));
  if (!phone) return;
  document.documentElement.classList.add('is-phone');
  var desktopFile = /\.(exe|zip|deb|gz|appimage|msi|msix|sha256)(\?|$)|get\.microsoft\.com\/installer/i;

  function card() {
    var url = location.href.split('#')[0];
    var title = document.title.replace(/\s*[|:-].*$/, '') || 'SC Software';
    var box = document.createElement('div');
    box.className = 'send-to-pc';
    box.innerHTML =
      '<p class="send-to-pc__title">On your phone?</p>' +
      '<p class="send-to-pc__text">These downloads are for Windows and Linux. Send yourself the link and install on your computer, or get the app from the Microsoft Store or Snap Store.</p>' +
      '<div class="send-to-pc__actions">' +
      (navigator.share ? '<button type="button" class="send-to-pc__btn send-to-pc__btn--main" data-act="share">Share link</button>' : '') +
      '<a class="send-to-pc__btn' + (navigator.share ? '' : ' send-to-pc__btn--main') + '" href="mailto:?subject=' + encodeURIComponent(title + ' download') +
      '&body=' + encodeURIComponent('Install this on my computer: ' + url) + '">Email me the link</a>' +
      '<button type="button" class="send-to-pc__btn" data-act="copy">Copy link</button></div>';
    box.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      if (b.dataset.act === 'share') navigator.share({ title: title, text: 'Install on my computer', url: url }).catch(function () {});
      if (b.dataset.act === 'copy' && navigator.clipboard) navigator.clipboard.writeText(url).then(function () { b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy link'; }, 1800); });
    });
    return box;
  }

  function run() {
    /* Product pages: the hero download buttons. */
    document.querySelectorAll('.hero-cta-group:not(.p-ctas)').forEach(function (g) {
      var files = [].filter.call(g.querySelectorAll('a[href]'), function (a) { return desktopFile.test(a.href); });
      if (!files.length) return;
      files.forEach(function (a) { a.classList.add('desktop-only'); });
      g.parentNode.insertBefore(card(), g.nextSibling);
    });
    /* Product pages (2026 design): the direct-download rows become the card. */
    document.querySelectorAll('.p-files').forEach(function (f) { f.classList.add('desktop-only'); f.parentNode.insertBefore(card(), f); });
    /* Home page: the download table becomes one card. */
    var matrix = document.querySelector('#download-matrix .matrix-container');
    if (matrix) matrix.parentNode.insertBefore(card(), matrix);
    /* Any other installer-file link on the page. */
    document.querySelectorAll('a[href]').forEach(function (a) { if (desktopFile.test(a.href)) a.classList.add('desktop-only'); });
    document.querySelectorAll('a[href^="#download-"]').forEach(function (a) { a.classList.add('desktop-only'); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
})();
