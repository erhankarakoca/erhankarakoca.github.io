import re
import subprocess

from bs4 import BeautifulSoup

from tests.conftest import REPO, soup

EMAIL = re.compile(r"\b[\w.+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}\b")
SKIP_PREFIXES = ("tests/", "assets/vendor/", "assets/fonts/")
ABOUT_PAGES = ("about.html", "about/index.html")  # the source and the built page


def stray_emails(rel: str, text: str) -> list[str]:
    """Email addresses in TEXT, leaving out About's mailto contact links: the owner chose to publish those."""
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
    for row in s.select(".edu .row"):
        assert row.select_one(".yr") and row.select_one(".deg"), row
    assert s.select_one("#clock") is not None
    assert "your photo" not in s.get_text()
    assert "Mockup" not in s.get_text()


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
