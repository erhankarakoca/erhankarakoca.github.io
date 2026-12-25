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


def test_back_brings_the_page_back_in_the_theme_chosen_since(base_url_empty, open_page):
    # Back can show a page as it was left (the browser kept it). It then says so in a pageshow event with persisted: true
    page = open_page(base_url_empty + "/about/", color_scheme="dark")
    page.evaluate("window.__t=[];addEventListener('themechange',e=>__t.push(e.detail))")
    kept = "(choice) => { if (choice) localStorage.setItem('theme', choice); dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); return document.documentElement.dataset.theme; }"
    assert page.evaluate(kept, None) == "dark"      # nothing was chosen
    assert page.evaluate(kept, "light") == "light"  # chosen on another page in the meantime
    assert page.get_attribute("#themeBtn", "aria-label") == "Switch to dark theme"
    assert page.evaluate(kept, "odd") == "light"
    assert page.evaluate(kept, "dark") == "dark"
    assert page.evaluate("__t") == ["light", "dark"]   # the scenes are told, and only when something changes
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


def test_no_switch_without_scripts(base_url_empty, _browser):
    context = _browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(base_url_empty + "/about/")
    assert page.locator("nav .links a").first.is_visible()
    assert not page.locator("#themeBtn").is_visible()   # it could not do anything
    context.close()


RING = """() => [...document.querySelectorAll('a[href],button,summary')].filter((e) => e.checkVisibility({ visibilityProperty: true })).map((e) => {
  e.focus(); const c = getComputedStyle(e); return [e.className || e.textContent.trim().slice(0, 20) || e.tagName, c.outlineStyle, c.outlineWidth, c.outlineColor]; })"""


@pytest.mark.parametrize("scheme,ink", [("dark", "rgb(255, 181, 71)"), ("light", "rgb(163, 96, 12)")])
@pytest.mark.parametrize("path", ["/", "/research/", "/blog/", "/blog/2026/long/", "/photos/", "/reading/", "/about/", "/404.html"])
def test_every_control_has_the_same_focus_ring(base_url_full, open_page, path, scheme, ink):
    page = open_page(base_url_full + path, color_scheme=scheme, reduced_motion=True)
    page.keyboard.press("Tab")   # from here on the keyboard is in use, so focus shows
    rings = page.evaluate(RING)
    assert len(rings) >= 8
    assert [r for r in rings if r[1:] != ["solid", "2px", ink]] == []


def test_404_looks_like_the_other_pages(base_url_empty, open_page):
    look = "(() => { const c = getComputedStyle(document.querySelector('header.page h1')); return [c.fontSize, c.fontWeight, c.letterSpacing, c.marginTop]; })()"
    page = open_page(base_url_empty + "/404.html")
    assert page.evaluate(look) == open_page(base_url_empty + "/research/").evaluate(look)
    # a short page fills the window, so the glow in the corner is not cut off
    assert page.evaluate("document.body.getBoundingClientRect().height") == 900
    assert page.evaluate("document.documentElement.scrollHeight") == 900


# --- printing and saving as PDF ---

LUMINANCE = """(c) => { const [r, g, b, a = 1] = c.match(/[\\d.]+/g).map(Number), f = (v) => { v = (v * a + 255 * (1 - a)) / 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
  return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); }"""   # of a colour on white paper


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("path", ["/", "/research/", "/blog/", "/blog/2026/long/", "/photos/", "/reading/", "/about/"])
def test_text_is_dark_on_paper(base_url_full, open_page, path, scheme):
    page = open_page(base_url_full + path, color_scheme=scheme)
    page.emulate_media(media="print")
    # every text on the page, apart from what is printed with its own dark background
    pale = page.evaluate("""(lum) => { const L = eval(lum), out = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (walk.nextNode()) { const e = walk.currentNode.parentElement; if (!walk.currentNode.data.trim() || !e.checkVisibility({ visibilityProperty: true }) || /SCRIPT|STYLE/.test(e.tagName)) continue;
        let own = false; for (let p = e; p; p = p.parentElement) own = own || getComputedStyle(p).printColorAdjust === 'exact';
        const ratio = 1.05 / (L(getComputedStyle(e).color) + .05); if (!own && ratio < 4.5) out.push([walk.currentNode.data.trim().slice(0, 30), +ratio.toFixed(2)]); }
      return out; }""", LUMINANCE)
    assert pale == []


def test_printing_leaves_no_section_out(base_url_empty, open_page):
    opacity = "[...document.querySelectorAll('section.area')].map((s) => getComputedStyle(s).opacity)"
    for path in ("/research/", "/about/"):
        page = open_page(base_url_empty + path, width=375, height=320)   # low, so that About's section starts below it
        page.wait_for_function(f"{opacity}.includes('0')")   # still below the window, so not shown on the screen yet
        page.emulate_media(media="print")
        assert set(page.evaluate(opacity)) == {"1"}, path


def test_printing_draws_the_scenes_that_were_never_on_the_screen(base_url_empty, open_page):
    page = open_page(base_url_empty + "/research/", height=700)
    colours = """(id) => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); x.drawImage(document.getElementById(id), 0, 0, 64, 64);
      const d = new Uint32Array(x.getImageData(0, 0, 64, 64).data.buffer); return new Set(d).size; }"""
    # blank, and at rest: far below the window (on a slow start it can draw once before it knows that)
    page.wait_for_function(f"""(async () => {{ const c = document.getElementById('sS'); c.getContext('2d').clearRect(0, 0, c.width, c.height);
      await new Promise((r) => setTimeout(r, 300)); return ({colours})('sS') === 1; }})()""")
    page.pdf()
    for scene in ("sL", "sN", "sP", "sI", "sS"):
        assert page.evaluate(colours, scene) > 100, scene
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_home_prints_its_text_without_the_scene(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/", color_scheme=scheme)
    page.emulate_media(media="print")
    assert page.locator("h1").is_visible() and page.locator(".cta a").first.is_visible()
    assert not page.locator("#gl").is_visible() and not page.locator("#hero").is_visible()
    assert page.evaluate("getComputedStyle(document.querySelector('.hero')).backgroundImage") == "none"


def test_long_lines_are_not_cut_off_on_paper(base_url_odd, open_page):
    page = open_page(base_url_odd + "/blog/2026/odd/", width=700)
    inside = "[...document.querySelectorAll('.prose pre, .prose table, .prose .katex-display')].every((e) => e.scrollWidth <= e.clientWidth + 1)"
    assert not page.evaluate(inside)
    page.emulate_media(media="print")
    assert page.evaluate(inside)
