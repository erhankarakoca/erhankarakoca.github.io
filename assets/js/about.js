/* About page: local time in Istanbul, and sections that reveal as they scroll in. */
(function () {
  document.documentElement.classList.add('js');

  var clock = document.getElementById('clock');
  function tick() {
    try {
      clock.textContent = new Intl.DateTimeFormat('en-GB', {hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Istanbul'}).format(new Date()) + ' local time';
    } catch (e) {
      clock.textContent = '';
    }
  }
  if (clock) { tick(); setInterval(tick, 30000); }

  var io = 'IntersectionObserver' in window ? new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
    });
  }, {threshold: 0.08}) : null;
  document.querySelectorAll('section.area').forEach(function (s) {
    if (io) io.observe(s); else s.classList.add('in');
  });
})();
