/* Reading page: draws the book covers and spines from data-year, data-title and data-author.
   The same book always looks the same: everything comes from a hash of year, title and author. */
(function () {
  function hash(s) {
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }

  function coverLook(year, title, author) {
    var h = hash(year + '|' + title + '|' + author);
    var sh = (h >>> 3) % 3;
    function r(n, a, b) { return a + ((h >>> n) % (b - a + 1)); }
    var x = sh === 0 ? r(5, 18, 52) : 0;
    var y = sh === 0 ? r(11, 36, 60) : sh === 1 ? r(11, 44, 64) : r(11, 54, 68);
    return {
      cls: ((h & 1) ? ' k2' : '') + ' s' + sh,
      style: '--a:' + r(1, 58, 95) + '%;--b:' + r(7, 42, 78) + '%;--ang:' + r(13, 150, 200) + 'deg;--x:' + x + '%;--y:' + y + '%;--h:' + r(19, 30, 45) + 'px'
    };
  }
  window.coverLook = coverLook;

  document.querySelectorAll('.cover, .spines i').forEach(function (el) {
    var look = coverLook(el.dataset.year, el.dataset.title, el.dataset.author);
    if (el.classList.contains('cover')) {
      el.className = 'cover' + look.cls;
    } else if (look.cls.indexOf('k2') !== -1) {
      el.className = 'k2';
    }
    el.setAttribute('style', look.style);
  });
})();
