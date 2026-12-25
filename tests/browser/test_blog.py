import pytest

LONG = "/blog/2026/long/"
TURKISH = "/blog/2026/turkish/"
NO_OVERFLOW = "document.documentElement.scrollWidth <= innerWidth"


def visible_titles(page):
    return page.evaluate("[...document.querySelectorAll('a.post')].filter(r=>!r.hidden).map(r=>r.querySelector('h2').textContent)")


def test_list_has_no_errors(base_url_full, open_page):
    page = open_page(base_url_full + "/blog/")
    assert page.errors == []
    assert page.locator("a.post").count() == 4


def test_filter(base_url_full, open_page):
    page = open_page(base_url_full + "/blog/")
    page.click("button:has-text('Notes')")
    assert visible_titles(page) == ["A short note"]
    assert page.locator("a.post:visible").count() == 1
    assert [y.inner_text() for y in page.locator(".yr:visible").all()] == ["2026"]
    assert page.get_attribute("button[data-t='Notes']", "aria-pressed") == "true"
    assert page.get_attribute("button[data-t='All']", "aria-pressed") == "false"
    page.click("button[data-t='Machine learning']")
    assert page.locator("a.post:visible").count() == 2
    assert [y.inner_text() for y in page.locator(".yr:visible").all()] == ["2026", "2025"]
    page.click("button[data-t='All']")
    assert page.locator("a.post:visible").count() == 4
    assert page.locator(".yr:visible").count() == 2
    assert page.errors == []


CONTRAST = """() => { const parse = (c) => { const [r, g, b, a = 1] = c.match(/[\\d.]+/g).map(Number); return [r, g, b, a]; };
  const over = (f, a, b) => [0, 1, 2].map((i) => f[i] * a + b[i] * (1 - a)), lin = (v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
  const lum = (c) => .2126 * lin(c[0]) + .7152 * lin(c[1]) + .0722 * lin(c[2]);
  const page = parse(getComputedStyle(document.body).backgroundColor), glow = document.documentElement.dataset.theme === 'dark' ? [14, 22, 51] : [255, 250, 240];
  return [...document.querySelectorAll('.chip span')].flatMap((s) => [page, glow].map((under) => { const chip = parse(getComputedStyle(s.parentElement).backgroundColor), c = getComputedStyle(s), text = parse(c.color);
    const back = over(chip, chip[3], under), x = lum(over(text, text[3] * c.opacity, back)), y = lum(back); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); })); }"""


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_counts_in_the_filter_buttons_can_be_read(base_url_full, open_page, scheme):
    for path in ("/blog/", "/photos/"):
        ratios = open_page(base_url_full + path, color_scheme=scheme).evaluate(CONTRAST)
        assert len(ratios) >= 6 and min(ratios) >= 4.5, ratios


def test_toc(base_url_full, open_page):
    narrow = open_page(base_url_full + LONG, width=900)
    assert not narrow.locator("aside.toc").is_visible()
    page = open_page(base_url_full + LONG, width=1280)
    assert page.locator("aside.toc").is_visible()
    assert page.locator("#toc a").all_inner_texts() == ["A first section", "A second section"]
    assert page.locator("#toc a.on").count() == 1
    page.evaluate("document.querySelectorAll('.prose h2')[1].scrollIntoView()")
    page.wait_for_function("document.querySelectorAll('#toc a.on').length===1 && document.querySelector('#toc a.on').textContent==='A second section'")
    assert page.errors == []


def test_copy(base_url_full, open_page):
    page = open_page(base_url_full + LONG)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    buttons = page.locator(".highlight button")
    assert buttons.count() == 2
    assert buttons.first.inner_text() == "Copy"
    buttons.first.click()
    page.wait_for_function("document.querySelector('.highlight button').textContent==='Copied'")
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied.startswith("import numpy as np") and "np.sqrt(2)" in copied
    assert page.errors == []


def test_language_label_comes_from_the_fence(base_url_full, open_page):
    page = open_page(base_url_full + LONG)
    labels = page.evaluate("[...document.querySelectorAll('div.highlight')].map(h=>{const l=h.querySelector('.lang');return l?l.textContent:null})")
    assert labels == ["PYTHON", None]


def test_math_renders(base_url_full, open_page):
    page = open_page(base_url_full + LONG)
    assert page.locator(".katex-display").count() >= 1
    assert page.locator(".prose .katex").count() >= 2  # the display equation and the inline one
    leftovers = page.evaluate("""(()=>{const c=document.querySelector('.prose').cloneNode(true);
      c.querySelectorAll('code,pre,.katex').forEach(e=>e.remove());return c.textContent})()""")
    assert "$$" not in leftovers and "\\[" not in leftovers and "\\(" not in leftovers
    # code is left alone
    assert page.locator("code .katex").count() == 0
    assert "\\(x\\)" in page.inner_text(".prose p:first-of-type code:nth-of-type(2)")
    assert page.errors == []


def test_no_math_script_on_plain_posts(base_url_full, open_page):
    page = open_page(base_url_full + "/blog/2026/note/")
    assert page.evaluate("typeof renderMathInElement") == "undefined"
    assert page.errors == []


def test_phone(base_url_full, open_page):
    for path in ("/blog/", TURKISH, LONG):
        page = open_page(base_url_full + path, width=360)
        assert page.evaluate(NO_OVERFLOW), path
        assert page.errors == []
    page = open_page(base_url_full + LONG, width=360)
    # a long code line scrolls inside its block
    assert page.evaluate("(()=>{const p=document.querySelector('.highlight pre');return p.scrollWidth>p.clientWidth && getComputedStyle(p).overflowX==='auto'})()")
    # a wide equation scrolls inside its own line, not the page
    assert page.evaluate("[...document.querySelectorAll('.katex-display')].every(e=>e.scrollWidth<=e.clientWidth+1||getComputedStyle(e).overflowX==='auto')")
    list_page = open_page(base_url_full + "/blog/", width=360)
    assert list_page.evaluate("[...document.querySelectorAll('a.post')].every(r=>r.scrollWidth<=r.clientWidth+1)")


def test_themes_switch_on_post(base_url_full, open_page):
    page = open_page(base_url_full + LONG, color_scheme="light")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    bg = page.evaluate("getComputedStyle(document.querySelector('.highlight pre')).backgroundColor")
    page.click("#themeBtn")
    assert page.evaluate("getComputedStyle(document.querySelector('.highlight pre')).backgroundColor") != bg


ODD = "/blog/2026/odd/"
CARDS = "[...document.querySelectorAll('nav.pn a')].map(a=>{const r=a.getBoundingClientRect();return [a.querySelector('small').textContent, Math.round(r.left), Math.round(r.top), Math.round(r.width)]})"


def test_odd_post_fits_a_phone_and_scrolls_inside_its_boxes(base_url_odd, open_page):
    page = open_page(base_url_odd + ODD, width=360)
    assert page.evaluate(NO_OVERFLOW)
    assert page.evaluate("(()=>{const e=document.querySelector('.prose table');return e.scrollWidth>e.clientWidth && getComputedStyle(e).overflowX==='auto'})()")
    assert page.evaluate("document.querySelectorAll('.prose pre').length") == 2  # indented (Rouge) and raw HTML
    assert page.evaluate("[...document.querySelectorAll('.prose pre')].every(e=>e.scrollWidth>e.clientWidth && getComputedStyle(e).overflowX==='auto')")
    assert page.evaluate("(()=>{const e=document.querySelector('.katex-display');return e.scrollWidth>e.clientWidth && getComputedStyle(e).overflowX==='auto'})()")
    assert page.errors == []


def test_indented_code_looks_like_fenced_code(base_url_odd, open_page):
    page = open_page(base_url_odd + ODD)
    styles = page.evaluate("[...document.querySelectorAll('.prose pre')].map(p=>{const s=getComputedStyle(p);return [s.backgroundColor,s.borderRadius,s.fontFamily]})")
    assert len(styles) == 2
    for bg, radius, font in styles:
        assert bg == "rgb(12, 18, 48)" and radius == "14px" and "JetBrains Mono" in font


def test_table_cells_have_padding_and_header_is_stronger(base_url_odd, open_page):
    page = open_page(base_url_odd + ODD)
    pad = page.evaluate("[...document.querySelectorAll('.prose td, .prose th')].map(c=>parseFloat(getComputedStyle(c).paddingLeft))")
    assert pad and all(p > 0 for p in pad)
    assert page.evaluate("getComputedStyle(document.querySelector('.prose th')).fontWeight") >= "700"
    assert page.evaluate("getComputedStyle(document.querySelector('.prose td')).fontWeight") < "700"
    assert page.evaluate("getComputedStyle(document.querySelector('.prose th')).textAlign") == "left"
    assert page.evaluate("getComputedStyle(document.querySelectorAll('.prose th')[1]).textAlign") == "right"
    assert page.evaluate("getComputedStyle(document.querySelector('.prose td')).borderBottomStyle") == "solid"


def test_the_sites_own_classes_leave_equations_alone(base_url_odd, open_page):
    # KaTeX names parts of an equation "tag" (its number) and "rule", as the post page does with its topics and its line
    page = open_page(base_url_odd + ODD)
    number = page.evaluate("""(() => { const t = document.querySelector('.katex .tag'), c = getComputedStyle(t), m = (e) => { const r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2; };
      return { text: t.textContent, background: c.backgroundColor, padding: c.padding, weight: c.fontWeight,
        sameSize: c.fontSize === getComputedStyle(t.parentElement).fontSize, off: Math.abs(m(t) - m(t.closest('.katex-html').querySelector('.base'))) }; })()""")
    assert number.pop("off") < 3   # on the equation's line
    assert number == {"text": "(1)", "background": "rgba(0, 0, 0, 0)", "padding": "0px", "weight": "400", "sameSize": True}
    assert page.evaluate("getComputedStyle(document.querySelector('.katex .rule')).margin") == "0px"
    # the topics and the line keep their look
    assert page.evaluate("getComputedStyle(document.querySelector('.tags .tag')).fontWeight") == "700"
    assert page.evaluate("getComputedStyle(document.querySelector('.tags .tag')).padding") == "3px 11px"
    assert page.evaluate("document.querySelector('article > .rule').getBoundingClientRect().height") == 1


def test_toc_renders_maths_and_anchors_work(base_url_odd, open_page):
    page = open_page(base_url_odd + ODD)
    toc = page.locator("#toc")
    assert toc.locator(".katex").count() == 1
    assert "\\(" not in toc.inner_text() and "\\)" not in toc.inner_text()
    hrefs = page.evaluate("[...document.querySelectorAll('#toc a')].map(a=>a.getAttribute('href'))")
    assert len(set(hrefs)) == 3
    for h in hrefs:
        assert page.evaluate(f"document.querySelectorAll('[id=\"{h[1:]}\"]').length") == 1
    page.click("#toc li:nth-child(2) a")
    assert page.evaluate("location.hash") == hrefs[1]
    assert page.evaluate("document.querySelectorAll('.prose h2')[1].getBoundingClientRect().top") < 200
    assert page.errors == []


def test_neighbour_cards_are_tidy(base_url_odd, base_url_one, open_page):
    def cards(base, path):
        return {c[0]: c for c in open_page(base + path).evaluate(CARDS)}

    # [label, left, top, width]
    oldest = cards(base_url_odd, "/blog/2026/first/")
    assert sorted(oldest) == ["Blog", "Newer post →"]
    assert oldest["Blog"][2] == oldest["Newer post →"][2]  # one row
    assert oldest["Blog"][1] < oldest["Newer post →"][1]  # All posts on the free left side
    assert oldest["Blog"][3] == oldest["Newer post →"][3] < 400

    newest = cards(base_url_odd, "/blog/2026/last/")
    assert sorted(newest) == ["Blog", "← Older post"]
    assert newest["Blog"][2] == newest["← Older post"][2]
    assert newest["← Older post"][1] < newest["Blog"][1]
    assert newest["Blog"][3] == newest["← Older post"][3] < 400

    mid = cards(base_url_odd, "/blog/2026/odd/")
    assert mid["← Older post"][2] == mid["Newer post →"][2]
    assert mid["← Older post"][1] < mid["Newer post →"][1]
    assert mid["Blog"][2] > mid["Newer post →"][2]  # full-width row below
    assert mid["Blog"][1] == mid["← Older post"][1]
    assert mid["Blog"][3] > 600

    only = cards(base_url_one, "/blog/2026/only/")
    assert list(only) == ["Blog"] and only["Blog"][3] > 600
