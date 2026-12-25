import re
from xml.etree import ElementTree

import pytest

from tests.conftest import REPO, _clean_copy, build, soup

EMPTY_TEXT = "No posts yet. The first one is on its way."
TITLES = [
    "A sample post: how a long post reads",
    "A short note",
    "Uzun başlıklı bir yazı: İstanbul’da kanal kestirimi üzerine notlar ve deneyler",
    "Another post title",
]


def squash(node):
    return " ".join(node.get_text(" ").split())


def test_list(site_full):
    s = soup(site_full, "/blog/")
    rows = s.select("#list a.post")
    assert [r.select_one("h2").get_text() for r in rows] == TITLES
    assert [y.get_text() for y in s.select("#list .yr")] == ["2026", "2025"]
    assert [squash(b) for b in s.select(".topics button")] == [
        "All 4", "Machine learning 2", "Notes 1", "Signal processing 1", "Wireless 1"]
    assert squash(rows[0].select_one(".meta")).endswith("8 min read")
    assert squash(rows[1].select_one(".meta")).endswith("1 min read")
    assert squash(rows[0].select_one(".date")) == "Dec 12"
    assert rows[0]["href"] == "/blog/2026/long/"
    assert [t.get_text() for t in rows[0].select(".tag")] == ["Wireless", "Machine learning"]
    assert rows[0]["data-topics"] == "Wireless|Machine learning"
    assert rows[1]["data-topics"] == "Notes"
    assert squash(rows[1].select_one("p")) == "Short posts work too: a few paragraphs, a couple of minutes to read."
    assert not s.select_one(".empty")
    assert s.select_one('a[href="/feed.xml"]')


def test_page_loads_its_own_css_and_js(site_full):
    s = soup(site_full, "/blog/")
    assert s.select_one('link[href="/assets/css/blog.css"]')
    assert s.select_one('script[src="/assets/js/blog-list.js"]')


def test_posts_in_html_without_js(site_full):
    html = (site_full / "blog" / "index.html").read_text(encoding="utf-8")
    for title in TITLES:
        assert title in html


def test_feed(site_full):
    feed = (site_full / "feed.xml").read_text(encoding="utf-8")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    entries = ElementTree.fromstring(feed).findall("a:entry", ns)
    assert len(entries) == 4
    titles = [e.find("a:title", ns).text for e in entries]
    assert sorted(titles) == sorted(TITLES)
    assert "erhankarakoca.github.io/blog/2026/long/" in feed


LINES = {  # address of a post -> its description
    "/blog/2026/long/": "Opens the sample post page: headings, an equation, code and a figure.",
    "/blog/2026/note/": "Short posts work too: a few paragraphs, a couple of minutes to read.",
    "/blog/2026/turkish/": "Türkçe karakterler: İ, ı, ş, ğ, ü, ö, ç.",
    "/blog/2025/old/": "One line on what the post is about.",
}


def test_link_previews_and_feed_use_the_description(site_full):
    """One field does it all: the line in the list and under the title, link previews, search results and the feed."""
    for path, line in LINES.items():
        head = soup(site_full, path).head
        assert head.find("meta", attrs={"name": "description"})["content"] == line
        assert head.find("meta", property="og:description")["content"] == line
        assert head.find("meta", attrs={"name": "author"})["content"] == "Erhan Karakoca"
    ns = {"a": "http://www.w3.org/2005/Atom"}
    feed = ElementTree.parse(site_full / "feed.xml").getroot()
    entries = {e.find("a:link", ns).get("href").removeprefix("https://erhankarakoca.github.io"): e
               for e in feed.findall("a:entry", ns)}
    assert {path: e.find("a:summary", ns).text for path, e in entries.items()} == LINES
    assert {e.find("a:author/a:name", ns).text for e in entries.values()} == {"Erhan Karakoca"}


def test_the_example_post_in_the_readme_works(tmp_path):
    text = (REPO / "README.md").read_text(encoding="utf-8").split("## Add a post", 1)[1]
    example = re.search(r"```markdown\n(---\n.*?)\n```\n", text, re.S)[1]
    src = _clean_copy(tmp_path / "src")
    (src / "_posts" / "2026-12-20-my-first-post.md").write_text(example, encoding="utf-8")
    site = build(src, tmp_path / "site")
    row = soup(site, "/blog/").select_one("a.post")
    assert row["href"] == "/blog/2026/my-first-post/"
    assert row.h2.get_text() == "Channel estimation: a first note"
    assert row.p.get_text() == "One line on what the post is about."
    assert [t.get_text() for t in row.select(".tag")] == ["Wireless", "Machine learning"]
    post = soup(site, row["href"])
    assert post.head.find("meta", property="og:description")["content"] == row.p.get_text()
    assert post.select_one('script[src*="katex"]') and post.select_one(".prose h2").get_text() == "A section"


def test_math_only_where_asked(site_full):
    long = soup(site_full, "/blog/2026/long/")
    note = soup(site_full, "/blog/2026/note/")
    assert long.select_one('link[href="/assets/vendor/katex-0.16.11/katex.min.css"]')
    assert long.select_one('script[src="/assets/vendor/katex-0.16.11/katex.min.js"]')
    assert long.select_one('script[src="/assets/vendor/katex-0.16.11/auto-render.min.js"]')
    assert not note.select_one('link[href*="katex"]')
    assert not note.select_one('script[src*="katex"]')
    assert long.select_one("div.highlight")
    # kramdown's output is what post.js's delimiters expect
    html = (site_full / "blog" / "2026" / "long" / "index.html").read_text(encoding="utf-8")
    assert "\\[y = Hx + n\\]" in html and "\\(\\mathbf{H}\\)" in html


def test_post_page(site_full):
    s = soup(site_full, "/blog/2026/long/")
    assert s.select_one('link[href="/assets/css/post.css"]')
    assert s.select_one('script[src="/assets/js/post.js"]')
    assert s.select_one("article h1").get_text() == TITLES[0]
    assert squash(s.select_one(".pmeta")) == "Dec 12, 2026 · 8 min read"
    assert s.select_one(".pmeta time")["datetime"] == "2026-12-12"
    assert squash(s.select_one(".lead")) == "Opens the sample post page: headings, an equation, code and a figure."
    assert [t.get_text() for t in s.select(".tags .tag")] == ["Wireless", "Machine learning"]
    assert s.select_one("a.back")["href"] == "/blog/"
    assert [a.get_text() for a in s.select(".prose h2")] == ["A first section", "A second section"]
    assert squash(s.select_one("nav .links a.on")) == "Blog"
    assert s.select_one("aside.toc[hidden]")  # shown by post.js


def test_older_and_newer_links(site_full):
    def links(path):
        s = soup(site_full, path)
        return [(a["href"], squash(a)) for a in s.select("nav.pn a")]

    assert links("/blog/2026/long/") == [
        ("/blog/2026/note/", "← Older post A short note"), ("/blog/", "Blog All posts →")]
    middle = links("/blog/2026/note/")
    assert [h for h, _ in middle] == ["/blog/2026/turkish/", "/blog/2026/long/", "/blog/"]
    assert middle[1][1].startswith("Newer post →")
    assert links("/blog/2025/old/") == [
        ("/blog/2026/turkish/", "Newer post → Uzun başlıklı bir yazı: İstanbul’da kanal kestirimi üzerine notlar ve deneyler"),
        ("/blog/", "Blog All posts →")]


def test_empty_state(site_empty):
    s = soup(site_empty, "/blog/")
    assert squash(s.select_one(".empty")) == EMPTY_TEXT
    assert len(s.select(".topics button")) == 0
    assert len(s.select("a.post")) == 0
    assert not s.select_one("button.mock")


# --- front matter typed by hand: missing or odd fields must not break anything ---

HAND_POSTS = {
    "2026-01-04-blanks.md": '---\ntitle: "Blank things"\ndescription: ""\ntopics: ["", "Wireless", "  "]\n---\nSome words here.\n',
    "2026-01-03-esc.md": ("---\ntitle: \"Q&A: \\\"quotes\\\" <b>bold</b> & 'single'\"\n"
                          "description: \"He said \\\"hi\\\" & <i>left</i>\"\n"
                          "topics: [\"R&D\", 'He said \"hi\"']\n---\nSome words here.\n"),
    "2026-01-02-str.md": "---\ntitle: \"Plain topic\"\ntopics: Wireless\n---\nSome words here.\n",
    "2026-01-01-bare.md": "---\ntitle: \"Bare post\"\n---\nSome words here.\n",
}


@pytest.fixture(scope="module")
def site_hand(tmp_path_factory):
    root = tmp_path_factory.mktemp("hand")
    src = _clean_copy(root / "src")
    for name, text in HAND_POSTS.items():
        (src / "_posts" / name).write_text(text, encoding="utf-8")
    return build(src, root / "site")


def test_hand_typed_front_matter_lists(site_hand):
    s = soup(site_hand, "/blog/")
    rows = {r.select_one("h2").get_text(): r for r in s.select("a.post")}
    assert list(rows) == ['Blank things', 'Q&A: "quotes" <b>bold</b> & \'single\'', "Plain topic", "Bare post"]
    bare = rows["Bare post"]
    assert bare["data-topics"] == ""
    assert not bare.select(".tag") and not bare.select("p")
    assert squash(bare.select_one(".meta")) == "1 min read"
    blank = rows["Blank things"]
    assert blank["data-topics"] == "Wireless" and not blank.select("p")
    assert [t.get_text() for t in blank.select(".tag")] == ["Wireless"]
    assert rows["Plain topic"]["data-topics"] == "Wireless"
    assert [t.get_text() for t in rows["Plain topic"].select(".tag")] == ["Wireless"]
    esc = rows['Q&A: "quotes" <b>bold</b> & \'single\'']
    assert esc["data-topics"] == 'R&D|He said "hi"'
    assert squash(esc.select_one("p")) == 'He said "hi" & <i>left</i>'
    assert [squash(b) for b in s.select(".topics button")] == [
        "All 4", "Wireless 2", 'He said "hi" 1', "R&D 1"]
    assert [b["data-t"] for b in s.select(".topics button")] == ["All", "Wireless", 'He said "hi"', "R&D"]
    for row in s.select("a.post .meta"):
        assert "|" not in row.get_text()


def test_hand_typed_text_is_escaped_in_html(site_hand):
    html = (site_hand / "blog" / "index.html").read_text(encoding="utf-8")
    assert "<b>bold</b>" not in html and "<i>left</i>" not in html
    page = (site_hand / "blog" / "2026" / "esc" / "index.html").read_text(encoding="utf-8")
    assert "<b>bold</b>" not in page and "<i>left</i>" not in page
    s = soup(site_hand, "/blog/2026/esc/")
    assert s.select_one("article h1").get_text() == 'Q&A: "quotes" <b>bold</b> & \'single\''
    assert squash(s.select_one(".lead")) == 'He said "hi" & <i>left</i>'
    assert [t.get_text() for t in s.select(".tags .tag")] == ["R&D", 'He said "hi"']


def test_hand_typed_post_pages_read_well(site_hand):
    for slug in ("bare", "str", "blanks"):
        s = soup(site_hand, f"/blog/2026/{slug}/")
        assert not s.select_one("p.lead")
        assert not s.select_one(".tags") or all(t.get_text().strip() for t in s.select(".tags .tag"))
        assert squash(s.select_one(".pmeta")).endswith("1 min read")
    assert not soup(site_hand, "/blog/2026/bare/").select_one(".tags")
    assert [t.get_text() for t in soup(site_hand, "/blog/2026/str/").select(".tags .tag")] == ["Wireless"]
    assert not soup(site_hand, "/blog/2026/blanks/").select_one("p.lead")


# --- odd posts: wide tables, indented code, maths in headings, repeated headings, neighbours ---

def test_odd_post_builds_with_table_and_indented_code(site_odd):
    s = soup(site_odd, "/blog/2026/odd/")
    assert s.select_one(".prose table")
    assert s.select_one(".prose pre code")
    assert len(s.select(".prose h2")) == 3
    ids = [h["id"] for h in s.select(".prose h2")]
    assert len(set(ids)) == 3


def test_every_page_links_the_feed(site_full):
    for path in ("/", "/blog/", "/blog/2026/long/", "/blog/2025/old/", "/reading/"):
        s = soup(site_full, path)
        links = s.select('link[type="application/atom+xml"]')
        assert len(links) == 1, path
        assert links[0]["href"].endswith("/feed.xml")
