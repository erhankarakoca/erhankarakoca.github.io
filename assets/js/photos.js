/* Photos page: even rows, the album filter and the full-screen viewer.
   The albums are already in the HTML; without this script the photos are listed and the buttons do nothing.
   Titles, places and captions are always set as text, never as HTML. */
(function () {
  var gallery = document.getElementById('gallery');
  var chips = document.getElementById('albums');
  var dlg = document.getElementById('viewer');
  if (!gallery) return;

  /* ---------- justified rows ----------
     Add photos to a row until it would get shorter than the target height, then end the row with or
     without that photo, whichever height is closer to the target. A last row keeps the target height
     unless it is at least 85% full at that height. */
  function layoutRow(row) {
    var cs = getComputedStyle(row);
    var width = row.clientWidth;
    if (!width) return; // hidden
    var gap = parseFloat(cs.columnGap) || 0;
    var target = parseFloat(cs.getPropertyValue('--rh')) || 240;
    var line = [];
    var sum = 0;

    function flush(last) {
      if (!line.length) return;
      var h = (width - gap * (line.length - 1)) / sum;
      var fill = true;
      if (last && target * sum + gap * (line.length - 1) < width * 0.85) { h = target; fill = false; }
      line.forEach(function (t, k) {
        t.style.height = h.toFixed(2) + 'px';
        t.style.width = (Math.floor(h * t._r * 100) / 100) + 'px';
        t.style.flexGrow = fill && k === line.length - 1 ? 1 : 0;
      });
      line = [];
      sum = 0;
    }

    [].forEach.call(row.children, function (t) {
      t._r = parseFloat(t.style.getPropertyValue('--r')) || 1;
      if (line.length) {
        var hWith = (width - gap * line.length) / (sum + t._r);
        if (hWith < target) {
          var hWithout = (width - gap * (line.length - 1)) / sum;
          if (Math.abs(hWithout - target) <= Math.abs(hWith - target)) {
            flush(false);
          } else {
            line.push(t);
            sum += t._r;
            flush(false);
            return;
          }
        }
      }
      line.push(t);
      sum += t._r;
    });
    flush(true);
  }

  function layout() {
    [].forEach.call(gallery.querySelectorAll('.rows'), layoutRow);
  }

  var lastWidth = 0;
  var frame = 0;
  function onResize() {
    var w = gallery.clientWidth;
    if (w === lastWidth) return;
    lastWidth = w;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(layout);
  }
  layout();
  lastWidth = gallery.clientWidth;
  if (window.ResizeObserver) new ResizeObserver(onResize).observe(gallery);
  else window.addEventListener('resize', onResize);

  /* ---------- album filter ---------- */
  var sections = [].slice.call(gallery.querySelectorAll('section.album'));
  if (chips) {
    chips.addEventListener('click', function (e) {
      var b = e.target.closest('button');
      if (!b || !chips.contains(b)) return;
      var which = b.dataset.a;
      [].forEach.call(chips.querySelectorAll('button'), function (c) {
        var on = c === b;
        c.classList.toggle('on', on);
        c.setAttribute('aria-pressed', on);
      });
      sections.forEach(function (s) { s.hidden = which !== 'all' && s.dataset.a !== which; });
      layout(); // a section that was hidden has no width until now
    });
  }

  /* ---------- viewer ---------- */
  if (!dlg || typeof dlg.showModal !== 'function') return;
  var vimg = document.getElementById('vimg');
  var vcount = document.getElementById('vcount');
  var vtitle = document.querySelector('#vcap b');
  var vwhere = document.querySelector('#vcap span');
  var stage = document.getElementById('stage');
  var tiles = [];
  var idx = 0;
  var opener = null;
  var token = 0;
  var loader = null; // the one full-size load in flight
  var pending = 0; // timer that starts it after paging
  var PAGING_DELAY = 150;

  // Where the script puts the focus, the ring shows only if a key was used last. Most browsers see to that themselves. In Safari showModal() and close() move the
  // focus with the ring on, after a touch too, and what has the focus already keeps it as it is: so it is taken away first.
  // Giving it back must not move the page when the window's edge only cuts the photo off, so the focus does not scroll. But a photo that is no longer in the window at
  // all, because the phone was turned while the viewer was open, must come back. An iPhone did not scroll for the focus of a button (iOS 27.3), so that is done here.
  // The window's height is the larger of two: on an iPhone clientHeight leaves out the room that Safari's bars give free when they go, and innerHeight shrinks while
  // someone has zoomed in
  var keys = false;
  addEventListener('keydown', function () { keys = true; }, true);
  addEventListener('pointerdown', function () { keys = false; }, true);
  function focusOn(el) {
    var box = el.getBoundingClientRect();
    if (document.activeElement === el) el.blur();
    el.focus({ focusVisible: keys, preventScroll: true });
    if (box.bottom <= 0 || box.top >= Math.max(document.documentElement.clientHeight, innerHeight)) el.scrollIntoView({ block: 'center' });
  }

  /* The counter and caption change at once. The picture area shows this photo's thumbnail, scaled to the
     full size, until the full version has loaded; a late answer for an earlier photo is ignored, and if
     the full version fails the thumbnail stays. */
  function cancelFull() {
    clearTimeout(pending);
    pending = 0;
    if (loader) { loader.onload = loader.onerror = null; loader.src = ''; loader = null; }
  }

  function loadFull(url, mine) {
    var full = new Image();
    loader = full;
    full.onload = function () { if (mine === token) vimg.src = full.src; if (loader === full) loader = null; };
    full.onerror = function () { if (loader === full) loader = null; };
    full.src = url;
  }

  function show(i, immediate) {
    idx = (i + tiles.length) % tiles.length;
    var tile = tiles[idx];
    var img = tile.querySelector('img');
    var sec = tile.closest('section.album');
    var mine = ++token;
    vcount.textContent = (idx + 1) + ' / ' + tiles.length;
    vtitle.textContent = tile.dataset.caption || sec.dataset.title;
    vwhere.textContent = [sec.dataset.place, sec.dataset.when].filter(Boolean).join(' · ');
    vimg.style.setProperty('--r', (img.getAttribute('width') / img.getAttribute('height')).toFixed(4));
    vimg.style.setProperty('--w', img.getAttribute('width'));
    vimg.width = +img.getAttribute('width');
    vimg.height = +img.getAttribute('height');
    vimg.alt = img.alt;
    vimg.src = img.getAttribute('src');
    cancelFull();
    // opening starts the full load at once; paging waits until the viewer has stayed on this photo
    if (immediate) loadFull(img.dataset.full, mine);
    else pending = setTimeout(function () { pending = 0; loadFull(img.dataset.full, mine); }, PAGING_DELAY);
  }

  gallery.addEventListener('click', function (e) {
    var tile = e.target.closest('.tile');
    if (!tile) return;
    tiles = [].slice.call(gallery.querySelectorAll('section.album:not([hidden]) .tile'));
    opener = tile;
    show(tiles.indexOf(tile), true);
    dlg.showModal();
    focusOn(document.getElementById('vclose'));
  });
  document.getElementById('vprev').addEventListener('click', function () { show(idx - 1); });
  document.getElementById('vnext').addEventListener('click', function () { show(idx + 1); });
  document.getElementById('vclose').addEventListener('click', function () { dlg.close(); });
  dlg.addEventListener('keydown', function (e) {
    if (e.key === 'Tab') { // keep focus inside the viewer: wrap between its first and last button
      var btns = [].slice.call(dlg.querySelectorAll('button'));
      var first = btns[0];
      var last = btns[btns.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    } else if (e.key === 'ArrowLeft') { e.preventDefault(); show(idx - 1); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); show(idx + 1); }
  });
  dlg.addEventListener('close', function () {
    token++;
    cancelFull();
    if (opener) focusOn(opener);
  });
  // a click on the dark area around the photo closes it, also beside an iPhone's notch, where the viewer is wider than its stage
  dlg.addEventListener('click', function (e) { if (e.target === stage || e.target === dlg) dlg.close(); });

  // zoomed in with two fingers, one finger moves the picture about, in every direction; it no longer swipes to the next photo
  var vv = window.visualViewport;
  function zoomed() { return !!vv && vv.scale > 1.01; }
  if (vv) vv.addEventListener('resize', function () { stage.style.touchAction = zoomed() ? 'auto' : ''; });

  // swipe: more than 50 px sideways, and clearly more sideways than up or down
  var sx = null;
  var sy = null;
  stage.addEventListener('pointerdown', function (e) {
    if (e.pointerType === 'mouse') return;
    sx = e.clientX;
    sy = e.clientY;
  });
  stage.addEventListener('pointerup', function (e) {
    if (sx === null) return;
    var dx = e.clientX - sx;
    var dy = e.clientY - sy;
    sx = null;
    if (!zoomed() && Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.4) show(idx + (dx < 0 ? 1 : -1));
  });
  stage.addEventListener('pointercancel', function () { sx = null; });
})();
