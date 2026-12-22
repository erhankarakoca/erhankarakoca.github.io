import re
import subprocess

from tests.conftest import REPO, soup

EMAIL = re.compile(r"\b[\w.+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}\b")
SKIP_PREFIXES = ("tests/", "assets/vendor/", "assets/fonts/")


def test_about_text(site_empty):
    s = soup(site_empty, "/about/")
    assert s.h1.get_text(strip=True) == "Hi, I'm Erhan."
    assert s.select_one("p.lead").get_text(strip=True) == (
        "I work on machine learning for wireless: learning-based methods for the signal "
        "processing behind wireless links, from satellites to sensing and spectrum."
    )
    assert [b.get_text(strip=True) for b in s.select(".contact a b")] == [
        "Email", "GitHub", "Scholar", "LinkedIn", "ORCID",
    ]
    assert len(s.select(".edu .row")) == 2
    assert s.select(".ph")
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
    hits = [(rel, m) for rel, text in _tracked_text_files() for m in EMAIL.findall(text)]
    assert hits == []
    for path in site_empty.rglob("*.html"):
        assert EMAIL.findall(path.read_text(encoding="utf-8")) == [], path
