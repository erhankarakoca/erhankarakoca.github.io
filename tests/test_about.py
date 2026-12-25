import re
import subprocess
from html.parser import HTMLParser

from bs4 import BeautifulSoup

from tests.conftest import REPO, soup

EMAIL = re.compile(r"\b[\w.+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}\b")
SKIP_PREFIXES = ("tests/", "assets/vendor/", "assets/fonts/")
ABOUT_PAGES = ("about.html", "about/index.html")  # the source and the built page


def without_code(markdown: str) -> str:
    """MARKDOWN without its code: fenced and indented blocks, Liquid highlight blocks, <pre>, <code> and inline code.
    There `git@github.com` is a command and `W@h.conj()` a product, not an address."""
    kept, fence, after_blank = [], "", True
    for line in markdown.split("\n"):
        mark = re.match(r"\s*(`{3,}|~{3,})(.*)", line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = ""
        elif mark:
            fence = mark[1]
        elif not (after_blank and re.match(r"(?: {4}|\t)\s*\S", line)):  # an indented block starts after an empty line
            kept.append(line)
            after_blank = not line.strip()
    text = "\n".join(kept)
    text = re.sub(r"{%-?\s*highlight\b.*?endhighlight\s*-?%}|<(pre|code)\b.*?</\1>", " ", text, flags=re.S)
    return re.sub(r"(?<!`)(`+)(?!`)(?:(?!\n\s*\n).)+?(?<!`)\1(?!`)", " ", text, flags=re.S)


def stray_emails(rel: str, text: str) -> list[str]:
    """Email addresses in TEXT, leaving out About's mailto contact links (the owner chose to publish those) and the code
    in posts."""
    if rel.startswith("_posts/"):
        text = without_code(text)
    if rel in ABOUT_PAGES:
        page = BeautifulSoup(text, "html.parser")
        for link in page.select('.contact a[href^="mailto:"]'):
            link.decompose()
        text = str(page)
    return EMAIL.findall(text)


def test_about_text(site_empty):
    s = soup(site_empty, "/about/")
    assert s.h1.get_text(strip=True) == "Hi, I'm Erhan."
    assert s.select_one("p.lead").get_text(strip=True) == (
        "I work on machine learning for wireless: learning-based methods for the signal "
        "processing behind wireless links, from satellites to sensing and spectrum."
    )
    for link in s.select(".contact a"):
        assert link.b.get_text(strip=True), link
    for row in s.select(".edu .row"):   # any line of it may have been deleted, but not all
        assert row.select_one(".what").get_text(strip=True), row
    assert s.select_one("#clock") is not None
    assert "your photo" not in s.get_text()
    assert "Mockup" not in s.get_text()


class _Nesting(HTMLParser):
    """Whether the elements of a piece of HTML open and close within it."""
    VOID = {"img", "br", "hr", "input", "meta", "link", "wbr"}

    def __init__(self, html: str):
        super().__init__()
        self.open, self.ok = [], True
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass   # <br/>, <img ... />

    def handle_endtag(self, tag):
        self.ok = self.ok and bool(self.open) and self.open.pop() == tag

    def whole(self) -> bool:
        return self.ok and not self.open


def test_whole_elements_are_told_apart_from_halves():
    for html in ("<p>a<br/>b<br>c</p>", '<img src="x" alt=""/>', "<b>x</b> and <i>y</i>", "words"):
        assert _Nesting(html).whole(), html
    for html in ("<div>", "</div>", "<p><b>x</p></b>", "<div><p>x</p>"):
        assert not _Nesting(html).whole(), html


def test_any_line_of_about_that_is_to_be_filled_in_can_be_deleted_instead():
    """The README tells the owner so: every such line is one or more whole elements."""
    source = (REPO / "about.html").read_text(encoding="utf-8").split("---", 2)[2]
    assert _Nesting(source).whole(), "about.html has an element that is not closed, or closed twice"
    to_fill = [line for line in source.split("\n") if re.search(r'class="ph"|href="#"|Photo placeholder', line)]
    assert [line for line in to_fill if not _Nesting(line).whole()] == []


def test_about_loads_its_own_css_and_js(site_empty):
    s = soup(site_empty, "/about/")
    assert s.select_one('link[href="/assets/css/about.css"]')
    assert s.select_one('script[src="/assets/js/about.js"]')


def _tracked_text_files():
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout.split("\n")
    for rel in filter(None, out):
        if rel.startswith(SKIP_PREFIXES) or not (REPO / rel).is_file():
            continue
        data = (REPO / rel).read_bytes()
        if b"\0" in data:
            continue
        yield rel, data.decode("utf-8", errors="replace")


def test_no_email_anywhere(site_empty):
    hits = [(rel, m) for rel, text in _tracked_text_files() for m in stray_emails(rel, text)]
    assert hits == []
    for path in site_empty.rglob("*.html"):
        rel = path.relative_to(site_empty).as_posix()
        assert stray_emails(rel, path.read_text(encoding="utf-8")) == [], path


def test_only_abouts_mailto_contact_links_may_hold_an_email():
    page = ('<div class="contact"><a href="mailto:me@example.org"><b>Email</b><span>me@example.org</span></a>'
            '<a href="https://example.org/">other@example.org</a></div><a href="mailto:loose@example.org">x</a>')
    for rel in ABOUT_PAGES:
        assert stray_emails(rel, page) == ["other@example.org", "loose@example.org"]
    assert stray_emails("README.md", page) == ["me@example.org", "me@example.org", "other@example.org",
                                              "loose@example.org"]


def test_code_in_a_post_holds_no_email_but_its_text_may():
    post = """---
title: "Notes"
contact: front@example.org
---
Clone `git@github.com:me/notes.git`, then ``W@h.conj()`` and <code>a@b.conj</code>. Write to one@example.org.

```python
x = W@h.conj()  # fenced@example.org
```

- a list with code inside

  ~~~
  git@github.com
  ~~~

    y = W@h.conj()

    z = W@g.conj()

{% highlight python %}
W@h.conj()
{% endhighlight %}

<pre>git@github.com</pre>

The last line: two@example.org, and `one more
W@h.conj()` across a line.
"""
    assert stray_emails("_posts/2026-01-01-notes.md", post) == ["front@example.org", "one@example.org", "two@example.org"]
    # an odd backtick does not hide what follows
    assert stray_emails("_posts/a.md", "A ` alone.\n\nMail me@example.org.\n\nAnother ` here.") == ["me@example.org"]
    # only posts are treated this way
    assert stray_emails("README.md", "`git@github.com`") == ["git@github.com"]
