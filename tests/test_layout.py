import pytest

from tests.conftest import soup

PAGES = ["/", "/research/", "/blog/", "/photos/", "/reading/", "/about/"]
HREFS = ["/", "/research/", "/blog/", "/photos/", "/reading/", "/about/"]
NAVS = ["home", "research", "blog", "photos", "reading", "about"]
LABELS = ["Home", "Research", "Blog", "Photos", "What I’m Reading", "About"]


def _label(a):
    lg = a.select_one(".lg")
    return (lg or a).get_text(strip=True)


@pytest.mark.parametrize("index,path", list(enumerate(PAGES)))
def test_every_page_has_the_menu(site_empty, index, path):
    s = soup(site_empty, path)
    links = s.select("nav.top .links a")
    assert [a["href"] for a in links] == HREFS
    assert [_label(a) for a in links] == LABELS
    assert links[4].select_one(".sm").get_text() == "Reading"
    assert s.select("nav.top .links a.on") == [links[index]]
    assert s.select_one("button#themeBtn.theme") is not None
    assert s.body["class"] == ["page-" + NAVS[index]]


def _current(site, path):
    return {a["href"]: a["aria-current"] for a in soup(site, path).select("[aria-current]")}


def test_the_current_menu_item_is_marked_for_screen_readers(site_empty, site_full):
    for path in PAGES:
        assert _current(site_empty, path) == {path: "page"}
    assert _current(site_empty, "/404.html") == {}
    # a post belongs to the Blog, but is not the Blog page
    assert _current(site_full, "/blog/2026/long/") == {"/blog/": "true"}


def test_every_page_has_one_main_part(site_empty, site_full):
    pages = [soup(site_empty, path) for path in PAGES + ["/404.html"]] + [soup(site_full, "/blog/2026/long/")]
    for s in pages:
        main, = s.select("main")
        assert main.select_one("h1") and len(s.select("h1")) == 1
        # the menu and the footer are on every page, so they stay out of it; HTML allows only plain containers around it
        assert not main.select("nav.top, footer")
        assert {e.name for e in main.parents} <= {"div", "body", "html", "[document]"}


def test_theme_script_runs_before_styles(site_empty):
    head = soup(site_empty, "/about/").head
    first = head.find("script")
    assert "localStorage.getItem('theme')" in first.get_text()
    sheets = head.find_all("link", rel="stylesheet")
    assert sheets
    nodes = list(head.descendants)
    assert all(nodes.index(first) < nodes.index(l) for l in sheets)


def test_seo_tags_and_fonts(site_empty):
    head = soup(site_empty, "/about/").head
    assert head.find("meta", property="og:title")
    assert head.find("meta", attrs={"name": "description"})
    preloads = [l["href"] for l in head.find_all("link", rel="preload")]
    assert preloads == ["/assets/fonts/manrope-latin-400.woff2", "/assets/fonts/manrope-latin-800.woff2"]
    assert all(l.get("crossorigin") is not None for l in head.find_all("link", rel="preload"))


def test_404_uses_layout(site_empty):
    s = soup(site_empty, "/404.html")
    assert len(s.select("nav.top .links a")) == 6
    assert s.select("nav.top .links a.on") == []


@pytest.mark.parametrize("path", PAGES + ["/404.html"])
def test_favicon(site_empty, path):
    icons = soup(site_empty, path).find_all("link", rel="icon")
    assert [i["href"] for i in icons] == ["/assets/favicon.svg"]


def test_footer(site_empty):
    f = soup(site_empty, "/about/").select_one("footer")
    assert "Erhan Karakoca" in f.get_text() and "©" in f.get_text()
    assert f.find("a", string="RSS")["href"] == "/feed.xml"
    assert "Mockup" not in f.get_text()


def test_font_files_and_licence(site_empty):
    for w in (400, 500, 700, 800):
        for sub in ("latin", "latin-ext"):
            assert (site_empty / "assets/fonts" / f"manrope-{sub}-{w}.woff2").exists()
    assert (site_empty / "assets/fonts/manrope-LICENSE.txt").exists()
    css = (site_empty / "assets/css/site.css").read_text()
    assert "font-display:swap" in css.replace(" ", "")
    assert "unicode-range" in css


def test_page_css_and_js_front_matter_are_rendered(site_empty):
    # no page uses them yet; the layout must at least not emit empty tags
    s = soup(site_empty, "/about/")
    assert not [x for x in s.find_all("script") if x.get("src") == ""]


@pytest.fixture(scope="module")
def site_extra(tmp_path_factory):
    from tests.conftest import _clean_copy, build

    root = tmp_path_factory.mktemp("extra")
    src = _clean_copy(root / "src")
    (src / "scripts-test.html").write_text(
        "---\nlayout: default\npermalink: /scripts-test/\nnav: about\ntitle: S\n"
        "js:\n  - {src: x.js}\n  - {src: /assets/vendor/y.js, module: true}\n---\n<p id=\"c\">content</p>\n")
    (src / "own-nav-test.html").write_text(
        "---\nlayout: default\npermalink: /own-nav-test/\nnav: home\ntitle: O\nown_nav: true\n---\n"
        "<section id=\"hero\"><div class=\"wrap\">hero</div></section>\n")
    return build(src, root / "site")


def test_js_src_resolution(site_extra):
    scripts = [s for s in soup(site_extra, "/scripts-test/").body.find_all("script") if s.get("src")]
    assert [s["src"] for s in scripts] == ["/assets/js/theme.js", "/assets/js/x.js", "/assets/vendor/y.js"]
    assert [s.get("type") for s in scripts] == [None, None, "module"]


def test_own_nav_page_is_full_bleed(site_extra):
    s = soup(site_extra, "/own-nav-test/")
    assert s.select("nav.top") == []
    hero = s.select_one("#hero")
    assert hero.find_parent(class_="wrap") is None
    assert s.select_one("footer").find_parent(class_="wrap") is not None


def test_normal_page_content_and_footer_in_wrap(site_extra):
    s = soup(site_extra, "/scripts-test/")
    assert s.select_one("#c").find_parent(class_="wrap") is not None
    assert s.select_one("footer").find_parent(class_="wrap") is not None
    assert len(s.select("nav.top")) == 1


@pytest.mark.parametrize("path", PAGES)
def test_every_page_links_the_feed(site_empty, path):
    links = soup(site_empty, path).select('link[type="application/atom+xml"]')
    assert len(links) == 1
    assert links[0]["href"] == "https://erhankarakoca.github.io/feed.xml"
