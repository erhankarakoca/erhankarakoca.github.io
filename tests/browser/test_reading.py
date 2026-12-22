def test_cover_values(base_url_full, open_page):
    page = open_page(base_url_full + "/reading/")
    assert page.evaluate("coverLook(2026,'Book title','Author name')") == {
        "cls": " s1", "style": "--a:82%;--b:57%;--ang:187deg;--x:0%;--y:48%;--h:35px"}
    assert page.evaluate("coverLook(2026,'Kürk Mantolu Madonna','Sabahattin Ali')") == {
        "cls": " s0", "style": "--a:79%;--b:48%;--ang:163deg;--x:36%;--y:60%;--h:35px"}
    assert page.errors == []


def test_covers_and_spines_are_drawn(base_url_full, open_page):
    page = open_page(base_url_full + "/reading/")
    n = page.evaluate("document.querySelectorAll('.cover').length")
    assert n == 6  # 2026: 1 now card + 3 read; 2025: 2 read (folded, still in the page)
    drawn = page.evaluate("[...document.querySelectorAll('.cover')].every(c=>/ s[012]/.test(c.className)&&c.style.getPropertyValue('--ang'))")
    assert drawn
    spines = page.evaluate("[...document.querySelectorAll('.spines i')].every(i=>i.style.getPropertyValue('--h'))")
    assert spines
    expected = page.evaluate("coverLook(2026,'Book title','Author name').cls.trim().split(' ')")
    assert page.evaluate("document.querySelector('.nowcard .cover').className.trim().split(' ')") == ["cover"] + expected


def test_fold_and_phone(base_url_full, open_page):
    page = open_page(base_url_full + "/reading/", width=360)
    assert page.evaluate("document.querySelector('#y2025').open") is False
    page.click("#y2025 summary")
    assert page.evaluate("document.querySelector('#y2025').open") is True
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.errors == []


def test_long_turkish_title_fits_at_360(base_url_full, open_page):
    page = open_page(base_url_full + "/reading/", width=360)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate(
        "[...document.querySelectorAll('.grid .book')].every(b=>b.scrollWidth<=b.clientWidth+1)")


def test_covers_stable_across_loads(base_url_full, open_page):
    a = open_page(base_url_full + "/reading/").evaluate(
        "[...document.querySelectorAll('.cover')].map(c=>c.className+'|'+c.getAttribute('style'))")
    b = open_page(base_url_full + "/reading/").evaluate(
        "[...document.querySelectorAll('.cover')].map(c=>c.className+'|'+c.getAttribute('style'))")
    assert a == b and all('--ang' in x for x in a)


def test_no_js_covers_are_navy(base_url_full, _browser):
    context = _browser.new_context(java_script_enabled=False, viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.goto(base_url_full + "/reading/")
    assert page.locator(".grid .bt").count() == 5
    assert page.locator(".grid .bt").first.is_visible()
    assert page.evaluate("getComputedStyle(document.querySelector('.cover')).backgroundColor") == "rgb(18, 25, 61)"
    context.close()
