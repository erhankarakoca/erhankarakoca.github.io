/* Blog post: builds "On this page" from the h2s and marks the section being read, adds a language label and
   a Copy button to code blocks, and renders equations when KaTeX was loaded (posts with math: true).
   Without this script the post reads the same; it only lacks these extras. */
(function () {
  var prose = document.getElementById('prose');
  if (!prose) return;

  /* contents list: built first, so the headings still hold plain text */
  var heads = [].slice.call(prose.querySelectorAll('h2'));
  var aside = document.querySelector('aside.toc');
  var tocEl = document.getElementById('toc');
  if (heads.length && aside && tocEl) {
    var links = heads.map(function (h, i) {
      if (!h.id) h.id = 'section-' + (i + 1);
      var a = document.createElement('a');
      a.href = '#' + h.id;
      a.textContent = h.textContent;
      var li = document.createElement('li');
      li.appendChild(a);
      tocEl.appendChild(li);
      return a;
    });
    aside.hidden = false;
    var onScroll = function () {
      var cur = 0;
      heads.forEach(function (h, i) { if (h.getBoundingClientRect().top < innerHeight * 0.3) cur = i; });
      links.forEach(function (a, i) { a.classList.toggle('on', i === cur); });
    };
    addEventListener('scroll', onScroll, { passive: true });
    addEventListener('resize', onScroll);
    onScroll();
  }

  /* code blocks: the label comes from the fence's language; a fence without one has none */
  [].forEach.call(prose.querySelectorAll('div.highlight'), function (box) {
    var holder = box.parentElement;
    var m = holder && /(?:^|\s)language-(\S+)/.exec(holder.className);
    if (m && m[1] !== 'plaintext') {
      var lang = document.createElement('span');
      lang.className = 'lang';
      lang.textContent = m[1].toUpperCase();
      box.appendChild(lang);
    }
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = 'Copy';
    btn.addEventListener('click', function () {
      var code = box.querySelector('code');
      var text = (code || box).textContent;
      var done = function (label) {
        btn.textContent = label;
        setTimeout(function () { btn.textContent = 'Copy'; }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done('Copied'); }, function () { done('Select and copy'); });
      } else {
        done('Select and copy');
      }
    });
    box.appendChild(btn);
  });

  /* equations: kramdown writes \( ... \) inline and \[ ... \] for display; code is skipped by KaTeX */
  if (window.renderMathInElement) {
    var opts = {
      delimiters: [
        { left: '\\[', right: '\\]', display: true },
        { left: '\\(', right: '\\)', display: false }
      ],
      throwOnError: false
    };
    window.renderMathInElement(prose, opts);
    if (tocEl) window.renderMathInElement(tocEl, opts);  /* headings with maths show it rendered in the contents list too */
  }
})();
