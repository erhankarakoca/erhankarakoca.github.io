import shutil

from tests.conftest import FIXTURE_SITE, _clean_copy, build, soup

EMPTY_TEXT = "No books yet. The first one is on its way."
TITLES = [
    "Book title", "Another book title", "A third book",
    "Kürk Mantolu Madonna ve İnce Memed ile birlikte çok uzun bir başlık",
    "Old book A", "Old book B",
]


def squash(node):
    return " ".join(node.get_text().split())


def test_years_and_counts(site_full):
    s = soup(site_full, "/reading/")
    years = s.select("details.year")
    assert [y.select_one(".y").get_text() for y in years] == ["2026", "2025"]
    assert [y.has_attr("open") for y in years] == [True, False]
    assert [squash(y.select_one(".cnt")) for y in years] == ["1 reading · 3 read", "2 read"]
    read_2026 = [b.select_one(".bt").get_text() for b in years[0].select(".grid .book")]
    assert read_2026 == [
        "Another book title", "A third book",
        "Kürk Mantolu Madonna ve İnce Memed ile birlikte çok uzun bir başlık",
    ]
    assert squash(years[0].select_one(".lbl")) == "Read in 2026"
    assert squash(years[0].select_one(".nowcard h3")) == "Book title"
    assert squash(years[0].select_one(".nowcard .when")) == "Started in Dec"
    assert "since 2025" in squash(s.select_one("header.rhead"))
    assert not s.select_one(".empty")


def test_books_in_html_without_js(site_full):
    html = (site_full / "reading" / "index.html").read_text(encoding="utf-8")
    for title in TITLES:
        assert title in html
    assert "Sabahattin Ali" in html


def test_page_loads_its_own_css_and_js(site_full):
    s = soup(site_full, "/reading/")
    assert s.select_one('link[href="/assets/css/reading.css"]')
    assert s.select_one('script[src="/assets/js/covers.js"]')


def test_empty_state(site_empty):
    s = soup(site_empty, "/reading/")
    assert EMPTY_TEXT in squash(s.select_one(".empty"))
    assert "since" not in s.get_text()
    assert not s.select("details.year")


def test_no_month_order_and_escaping(tmp_path):
    """Months run Dec to Jan, books with no month (or an unknown one) come last, text is escaped."""
    src = _clean_copy(tmp_path / "src")
    shutil.copytree(FIXTURE_SITE, src, dirs_exist_ok=True)
    (src / "_data" / "books.yml").write_text(
        '- {year: 2024, title: "Mar book", author: "A", status: read, month: Mar}\n'
        '- {year: 2024, title: "No month book", author: "B", status: read}\n'
        '- {year: 2024, title: "Jul book", author: "C", status: read, month: Jul}\n'
        '- {year: 2024, title: "Typo month book", author: "D", status: read, month: Smarch}\n'
        '- {year: 2024, title: "Reading no month", author: "E", status: reading}\n'
        '- year: 2024\n  title: "Q & A: \\"Quotes\\" <b>şğüİ</b>"\n  author: "O\'Brien & Co"\n'
        '  status: read\n  month: Jan\n  note: "A <i>note</i> & more"\n',
        encoding="utf-8",
    )
    site = build(src, tmp_path / "site")
    s = soup(site, "/reading/")
    titles = [b.select_one(".bt").get_text() for b in s.select(".grid .book")]
    assert titles == [
        "Jul book", "Mar book", 'Q & A: "Quotes" <b>şğüİ</b>', "No month book", "Typo month book",
    ]
    assert [squash(n) for n in s.select(".nowcard h3")] == ["Reading no month"]
    assert not s.select_one(".nowcard .when")
    assert squash(s.select_one(".cnt")) == "1 reading · 5 read"
    # nothing injected: no <b> or <i> element came from the data
    assert not s.select(".book .bt b, .book .bn i")
    cover = next(c for c in s.select(".grid .cover") if "Quotes" in c["data-title"])
    assert cover["data-title"] == 'Q & A: "Quotes" <b>şğüİ</b>'
    assert cover["data-author"] == "O'Brien & Co"
    assert "<b>şğüİ</b>" not in (site / "reading" / "index.html").read_text(encoding="utf-8")
