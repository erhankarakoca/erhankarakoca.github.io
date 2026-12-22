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
