// Lightbox for photo album pages (layouts/albums/single.html). No dependencies.
(function () {
  var grid = document.getElementById('album-grid');
  var box = document.getElementById('lightbox');
  if (!grid || !box) return;

  var items = Array.prototype.slice.call(grid.querySelectorAll('.album-item'));
  var img = box.querySelector('.lightbox-img');
  var count = box.querySelector('.lightbox-count');
  var caption = box.querySelector('.lightbox-caption');
  var download = box.querySelector('.lightbox-download');
  var current = -1;
  var lastFocus = null;

  function mb(bytes) { return (bytes / 1048576).toFixed(1) + ' MB'; }

  function preload(i) {
    var it = items[i];
    if (!it) return;
    var p = new Image();
    p.sizes = '100vw';
    p.srcset = it.dataset.srcset;
    p.src = it.dataset.src;
  }

  function show(i) {
    if (i < 0) i = items.length - 1;
    if (i >= items.length) i = 0;
    current = i;
    var it = items[i];
    img.removeAttribute('src');
    img.srcset = it.dataset.srcset;
    img.src = it.dataset.src;
    img.alt = it.querySelector('img').alt;
    count.textContent = (i + 1) + ' / ' + items.length;
    caption.textContent = it.dataset.caption || '';
    if (it.dataset.original) {
      download.href = it.dataset.original;
      download.textContent = 'Download original' + (it.dataset.bytes ? ' (' + mb(+it.dataset.bytes) + ')' : '');
      download.hidden = false;
    } else {
      download.hidden = true;
    }
    history.replaceState(null, '', '#' + (i + 1));
    preload(i + 1);
    preload(i - 1);
  }

  function open(i) {
    lastFocus = document.activeElement;
    box.hidden = false;
    document.body.classList.add('lightbox-open');
    show(i);
    box.querySelector('.lightbox-close').focus();
  }

  function close() {
    box.hidden = true;
    document.body.classList.remove('lightbox-open');
    history.replaceState(null, '', location.pathname + location.search);
    if (lastFocus) lastFocus.focus();
    current = -1;
  }

  grid.addEventListener('click', function (e) {
    var a = e.target.closest('.album-item');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    open(+a.dataset.index);
  });

  box.querySelector('.lightbox-close').addEventListener('click', close);
  box.querySelector('.lightbox-prev').addEventListener('click', function () { show(current - 1); });
  box.querySelector('.lightbox-next').addEventListener('click', function () { show(current + 1); });
  box.querySelector('.lightbox-stage').addEventListener('click', function (e) { if (e.target !== img) close(); });

  document.addEventListener('keydown', function (e) {
    if (box.hidden) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowLeft') show(current - 1);
    else if (e.key === 'ArrowRight') show(current + 1);
  });

  // Swipe left/right on touch screens.
  var x0 = null, y0 = null;
  box.addEventListener('touchstart', function (e) {
    if (e.touches.length !== 1) { x0 = null; return; }
    x0 = e.touches[0].clientX; y0 = e.touches[0].clientY;
  }, { passive: true });
  box.addEventListener('touchend', function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0;
    x0 = null;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) show(current + (dx < 0 ? 1 : -1));
  });

  // A link like /albums/name/#12 opens straight at photo 12.
  var n = parseInt(location.hash.slice(1), 10);
  if (n >= 1 && n <= items.length) open(n - 1);
})();
