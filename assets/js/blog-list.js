/* Blog list: the topic buttons filter the rows, and hide a year label when none of its rows are left.
   Without this script every post stays listed and the buttons do nothing. */
(function () {
  var box = document.getElementById('topics');
  var list = document.getElementById('list');
  if (!box || !list) return;
  var buttons = [].slice.call(box.querySelectorAll('button'));

  function show(topic) {
    buttons.forEach(function (b) {
      var on = b.dataset.t === topic;
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on);
    });
    var year = null;
    var yearHas = false;
    function closeYear() { if (year) year.hidden = !yearHas; }
    [].slice.call(list.children).forEach(function (el) {
      if (el.classList.contains('yr')) {
        closeYear(); year = el; yearHas = false;
      } else if (el.classList.contains('post')) {
        var ok = topic === 'All' || el.dataset.topics.split('|').indexOf(topic) !== -1;
        el.hidden = !ok;
        if (ok) yearHas = true;
      }
    });
    closeYear();
  }

  box.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (b && box.contains(b)) show(b.dataset.t);
  });
})();
