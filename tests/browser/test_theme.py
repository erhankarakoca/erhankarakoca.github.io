import pytest

PAGES = ["/", "/research/", "/blog/", "/photos/", "/reading/", "/about/", "/404.html"]


def test_switch_toggles_and_remembers(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/", color_scheme="dark")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.click("#themeBtn")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    assert page.get_attribute("#themeBtn", "aria-label") == "Switch to dark theme"
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    assert page.errors == []


def test_themechange_event_detail(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/", color_scheme="dark")
    page.evaluate("window.__t=[];addEventListener('themechange',e=>__t.push(e.detail))")
    page.click("#themeBtn")
    page.click("#themeBtn")
    assert page.evaluate("__t") == ["light", "dark"]


def test_follows_system_until_chosen(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/", color_scheme="light")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"


BLOCK = "Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})"


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_storage_blocked(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/about/", color_scheme=scheme, init_script=BLOCK)
    assert page.evaluate("document.documentElement.dataset.theme") == scheme
    page.click("#themeBtn")
    other = "light" if scheme == "dark" else "dark"
    assert page.evaluate("document.documentElement.dataset.theme") == other
    assert page.errors == []


@pytest.mark.parametrize("width", [360, 375, 501, 1280])
def test_menu_one_row(base_url_empty, open_page, width):
    page = open_page(base_url_empty + "/about/", width=width)
    tops = page.evaluate("[...document.querySelectorAll('.links a')].map(a=>Math.round(a.getBoundingClientRect().top))")
    assert len(set(tops)) == 1, tops
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    sm = page.is_visible(".links .sm")
    lg = page.is_visible(".links .lg")
    if width < 500:
        assert sm and not lg
    else:
        assert lg and not sm
    if width <= 720:
        btn = page.evaluate("document.getElementById('themeBtn').getBoundingClientRect().top")
        links = page.evaluate("document.querySelector('.links').getBoundingClientRect().top")
        assert btn < links


@pytest.mark.parametrize("path", PAGES)
def test_no_dashed_borders(base_url_empty, open_page, path):
    page = open_page(base_url_empty + path)
    bad = page.evaluate("""[...document.querySelectorAll('*')].filter(e=>{const c=getComputedStyle(e);
      return ['Top','Right','Bottom','Left'].some(s=>['dashed','dotted'].includes(c['border'+s+'Style']))}).map(e=>e.tagName)""")
    assert bad == []


def test_switch_does_not_fade_colours(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/", color_scheme="dark")
    read = """() => ['.contact a', '#themeBtn'].filter(s => document.querySelector(s)).map(s => {
        const cs = getComputedStyle(document.querySelector(s));
        return [cs.backgroundColor, cs.borderTopColor];
    })"""
    right_after = page.evaluate(
        "(read) => { document.getElementById('themeBtn').click(); return eval(read)(); }", read)
    page.wait_for_timeout(500)
    later = page.evaluate(read)
    assert right_after == later
    assert page.evaluate("document.documentElement.classList.contains('theme-switching')") is False
    assert page.evaluate("getComputedStyle(document.querySelector('#themeBtn')).transitionDuration") != "0s"
