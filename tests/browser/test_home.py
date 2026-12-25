"""Home: the globe and the dive to the I/Q helices in both themes, and the flat fallback.

Chromium draws WebGL in software here, so a live frame takes about a tenth of a second. The tests reach a moment of the
animation with the page's own hooks (__dive, __shot) and wait for conditions, not for fixed times.
"""
import re

import pytest

from tests.conftest import soup

READY = "() => window.__sim && window.__sim.gl && G3.land"
# frames are slow when the whole suite runs at once, so waits for something that should come soon are long
WAIT = 20000
# the round button on the globe and in the signal view
DOWN, UP = "Follow the signals down", "Back to the globe"
# the brightness of the pixel of #gl at (10, 10): sky in both themes
LUM = """() => { const c = document.createElement('canvas'); c.width = c.height = 1; const x = c.getContext('2d');
  x.drawImage(document.getElementById('gl'), 10, 10, 1, 1, 0, 0, 1, 1); const [r, g, b] = x.getImageData(0, 0, 1, 1).data;
  return (.2126 * r + .7152 * g + .0722 * b) / 255; }"""
# how many different colours a canvas shows in a 64 x 64 copy: 1 when blank, about 40 for an empty night sky, 300 and more for
# the globe or the helices
COLOURS = """(id) => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d');
  x.drawImage(document.getElementById(id), 0, 0, 64, 64); const d = x.getImageData(0, 0, 64, 64).data, s = new Set();
  for (let i = 0; i < d.length; i += 4) s.add(d[i] << 16 | d[i + 1] << 8 | d[i + 2]); return s.size; }"""
SHOWN = "(id) => getComputedStyle(document.getElementById(id)).visibility === 'visible'"
# run 4 s, click right of the text, run to the first time given; with a second time, go back up then and run to that one
DIVE = """(times) => { const r = document.getElementById('hero').getBoundingClientRect();
  const o = window.__dive(4, r.width * .75, r.height * .5, ...times); return { ok: o.ok, ok2: o.ok2, stage: o.dbg.stage }; }"""


def open_home(open_page, base, **kw):
    page = open_page(base + "/", **kw)
    page.wait_for_function(READY, timeout=60000)
    return page


def wait_button(page, label):
    """The round button is there and says LABEL. With None it is away: it cannot be seen, clicked or focused."""
    if label:
        page.wait_for_function("""(label) => { const b = document.querySelector('.jback'), c = getComputedStyle(b);
          return b.getAttribute('aria-label') === label && c.visibility === 'visible' && c.opacity === '1' && !b.inert; }""", arg=label, timeout=WAIT)
        assert page.locator(".jback svg[aria-hidden=true]").count() == 1
    else:
        page.wait_for_function("""() => { const b = document.querySelector('.jback'), had = document.activeElement; b.focus(); const got = document.activeElement === b;
          if (got) had.focus(); return b.inert && !got && getComputedStyle(b).visibility === 'hidden'; }""", timeout=WAIT)


def centre(page):
    """The middle of the scene, where the round button dives, in the window's coordinates."""
    return page.evaluate("""() => { const c = document.getElementById('hero'), z = layout(c).Z, r = c.getBoundingClientRect(); return [r.left + (z.x0 + z.x1) / 2, r.top + (z.y0 + z.y1) / 2]; }""")


def stage(page):
    return page.evaluate("window.__sim.dbg().stage")


def advance(page, seconds):
    """Run the scene on without drawing, then let the page itself draw a few frames of that moment."""
    page.evaluate("(s) => { for (let i = 0; i < s * 60; i++) window.__sim.step(1 / 60); }", seconds)
    page.evaluate("() => new Promise((r) => { let n = 3; (function f() { n-- ? requestAnimationFrame(f) : r(1); })(); })")


def test_no_errors_and_no_concept_buttons(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty)
    page.wait_for_timeout(3000)
    assert page.errors == []
    assert page.locator("#concepts").count() == 1
    assert page.locator("#concepts button").count() == 0
    assert page.evaluate(SHOWN, "gl") and not page.evaluate(SHOWN, "hero")
    assert page.evaluate(COLOURS, "gl") > 100
    # screen readers hear about the text and the round button, not about the pictures
    assert page.evaluate("[...document.querySelectorAll('.hero canvas')].map((c) => c.getAttribute('aria-hidden'))") == ["true", "true"]
    wait_button(page, DOWN)


def test_day_and_night(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, color_scheme="dark")
    page.wait_for_function("() => window.__sim.dbg().gT > .1", timeout=60000)
    assert page.evaluate(LUM) < 0.15
    # the first frame drawn after the click is already day, and the same story goes on
    page.evaluate("""(lum) => {
      const sim = window.__sim, render = sim.render, before = sim.dbg().gT;
      document.getElementById('themeBtn').click();
      sim.render = (t) => { render(t); sim.render = render;
        window.__after = { lum: eval(lum)(), same: window.__sim === sim, before, now: sim.dbg().gT }; };
    }""", LUM)
    after = page.wait_for_function("() => window.__after", timeout=20000).json_value()
    assert after["lum"] > 0.8
    assert after["same"]
    assert after["now"] >= after["before"] > 0
    assert page.errors == []


def test_dive(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty)
    assert page.evaluate(DIVE, [12]) == {"ok": True, "ok2": None, "stage": "helix"}
    wait_button(page, UP)
    assert page.errors == []


def test_dive_and_back_up(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty)
    assert page.evaluate(DIVE, [12, 16.5]) == {"ok": True, "ok2": True, "stage": "globe"}
    wait_button(page, DOWN)
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("by", ["mouse", "touch", "keyboard", "button"])
def test_down_and_back_as_a_visitor(base_url_empty, open_page, by, scheme):
    """The whole way with real input, drawn by the page's own loop: the globe, the dissolve, the signals, and back."""
    phone = by == "touch"
    page = open_home(open_page, base_url_empty, width=402 if phone else 760, height=730 if phone else 640, color_scheme=scheme, touch=phone)
    focused = "document.activeElement.classList.contains('jback')"
    wait_button(page, DOWN)
    if by == "mouse":
        page.mouse.click(*centre(page))
    elif by == "touch":
        page.touchscreen.tap(*centre(page))
    elif by == "button":
        page.click(".jback")
    else:
        for _ in range(12):
            page.keyboard.press("Tab")
            if page.evaluate(focused):
                break
        assert page.evaluate(focused)
        page.keyboard.press("Enter")
    page.wait_for_function("window.__sim.dbg().stage === 'in'", timeout=WAIT)
    wait_button(page, None)
    advance(page, 3.1 - page.evaluate("window.__sim.dbg().J.u"))   # in the middle of the dissolve
    assert stage(page) == "in" and page.evaluate(COLOURS, "gl") > 100
    advance(page, 2.2)
    assert stage(page) == "helix" and page.evaluate(COLOURS, "gl") > 100
    wait_button(page, UP)
    # the focus came back to the button if it was used, with a ring for the keyboard only
    assert page.evaluate(focused) == (by in ("keyboard", "button"))
    assert page.evaluate(f"{focused} && document.activeElement.matches(':focus-visible')") == (by == "keyboard")
    if by == "keyboard":
        page.keyboard.press("Enter")
    elif by == "mouse":
        page.keyboard.press("Escape")
    elif by == "touch":
        page.tap(".jback")
    else:
        page.click(".jback")
    page.wait_for_function("window.__sim.dbg().stage === 'out'", timeout=WAIT)
    wait_button(page, None)
    advance(page, 1.5 - page.evaluate("window.__sim.dbg().J.u"))
    assert stage(page) == "out" and page.evaluate(COLOURS, "gl") > 100
    advance(page, 2.5)
    assert stage(page) == "globe" and page.evaluate(COLOURS, "gl") > 100
    wait_button(page, DOWN)
    assert page.evaluate(focused) == (by != "mouse")
    # the globe goes on turning
    page.wait_for_function("(was) => window.__sim.dbg().gT > was + .2", arg=page.evaluate("window.__sim.dbg().gT"), timeout=20000)
    assert page.errors == []


def test_the_button_leaves_the_focus_where_the_visitor_took_it(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, width=760, height=640)
    wait_button(page, DOWN)
    page.focus(".jback")
    page.keyboard.press("Enter")
    page.wait_for_function("window.__sim.dbg().stage === 'in'", timeout=WAIT)
    page.focus(".cta a.main")   # the visitor moves on while the dive plays
    advance(page, 5.2)
    wait_button(page, UP)
    assert page.evaluate("document.activeElement.className") == "main"
    page.keyboard.press("Escape")   # works from anywhere
    page.wait_for_function("window.__sim.dbg().stage === 'out'", timeout=WAIT)
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_pictures_of_the_dissolve_are_let_go(base_url_empty, open_page, scheme):
    # they take 100 MB and more of graphics memory; how many buffers the page holds says whether they are still there
    page = open_home(open_page, base_url_empty, width=760, height=640, color_scheme=scheme, init_script="""(() => { const P = WebGL2RenderingContext.prototype;
      window.__held = 0; for (const [name, by] of [['createRenderbuffer', 1], ['deleteRenderbuffer', -1]]) { const f = P[name]; P[name] = function (...a) { window.__held += by; return f.apply(this, a); }; } })();""")
    advance(page, .1)
    before = page.evaluate("window.__held")
    for start, end in (("window.__sim.click(...[%f, %f])" % tuple(centre(page)), "helix"), ("window.__sim.back()", "globe")):
        assert page.evaluate(start)
        advance(page, 3.1 if end == "helix" else 1.5)
        assert page.evaluate("window.__held") > before
        advance(page, 2.6)
        assert stage(page) == end
        assert page.evaluate("window.__held") == before
    assert page.errors == []


def test_reduced_motion(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, reduced_motion=True)
    frame = "() => document.getElementById('gl').toDataURL()"
    first = page.evaluate(frame)
    page.wait_for_timeout(1000)
    assert page.evaluate(frame) == first
    assert page.evaluate(COLOURS, "gl") > 100
    # a still frame follows the theme too
    page.click("#themeBtn")
    assert page.evaluate(LUM) > 0.8
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_reduced_motion_click_and_way_back(base_url_empty, open_page, scheme):
    page = open_home(open_page, base_url_empty, reduced_motion=True, color_scheme=scheme)
    frame = "document.getElementById('gl').toDataURL()"
    globe = page.evaluate(frame)
    for go, leave in ((lambda: page.mouse.click(1280 * .75, 900 * .5), lambda: page.keyboard.press("Escape")),
                      (lambda: page.click(".jback"), lambda: page.click(".jback"))):
        go()
        assert stage(page) == "helix"   # straight there, no dive
        wait_button(page, UP)
        assert page.evaluate(frame) != globe and page.evaluate(COLOURS, "gl") > 100
        leave()
        assert stage(page) == "globe"
        wait_button(page, DOWN)
        assert page.evaluate(frame) == globe
    # by keyboard: the button never goes away here, so it keeps the focus all the time
    page.focus(".jback")
    for key, there, label in (("Enter", "helix", UP), ("Space", "globe", DOWN)):
        page.keyboard.press(key)
        assert stage(page) == there and page.evaluate("document.activeElement.getAttribute('aria-label')") == label
    assert page.errors == []


RECORD = """(() => { const P = CanvasRenderingContext2D.prototype, dash = P.setLineDash; window.__dash = []; window.__text = [];
  P.setLineDash = function (d) { if (d.length) window.__dash.push([...d]); return dash.call(this, d); };
  for (const k of ['fillText', 'strokeText']) { const f = P[k];
    P[k] = function (...a) { window.__text.push(String(a[0])); return f.apply(this, a); }; } })();"""
NO_WEBGL = RECORD + """(() => { const H = HTMLCanvasElement.prototype, get = H.getContext;
  H.getContext = function (type, ...a) { return /webgl/.test(type) ? null : get.call(this, type, ...a); }; })();"""


def assert_flat_scene(page):
    """The flat scene is on, draws something at every step of its story, and has no dashes and no text."""
    assert page.evaluate(SHOWN, "hero") and not page.evaluate(SHOWN, "gl")
    for t in (2, 4, 5.5, 7, 9, 10.5, 12, 14):
        assert page.evaluate("(t) => window.__shot(t).id", t) == "hero"
        assert page.evaluate(COLOURS, "hero") > 100
    assert page.evaluate("window.__dash") == []
    assert page.evaluate("window.__text") == []
    assert page.locator(".jback").count() == 0   # there is no dive here


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_no_webgl_fallback(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/", color_scheme=scheme, init_script=NO_WEBGL)
    page.wait_for_function("(shown) => window.__sim && eval(shown)('hero')", arg=SHOWN, timeout=2000)
    assert page.is_visible("#hero")
    assert_flat_scene(page)
    assert page.errors == []


def test_renderer_failure_fallback(base_url_empty, open_page):
    # WebGL is there when asked, but the scene's own canvas cannot get it
    page = open_page(base_url_empty + "/", init_script=RECORD + """(() => { const H = HTMLCanvasElement.prototype, get = H.getContext;
      H.getContext = function (type, ...a) { return this.id === 'gl' ? null : get.call(this, type, ...a); }; })();""")
    page.wait_for_function("() => window.__sim", timeout=WAIT)
    assert_flat_scene(page)
    # Three.js reports the failure itself; nothing else may go wrong
    assert [e for e in page.errors if not e.startswith("THREE.WebGLRenderer")] == []


def test_library_missing_fallback(base_url_empty, open_page):
    # a request for Three.js that fails: the flat scene is there at once
    page = open_page(base_url_empty + "/404.html", init_script=RECORD)
    page.route("**/three.module.min.js", lambda r: r.abort())
    page.goto(base_url_empty + "/")
    page.wait_for_function("() => window.__sim", timeout=6000)   # well before the 8 s for a request without an answer
    assert_flat_scene(page)
    assert [e for e in page.errors if "Failed to load resource" not in e] == []


def test_library_hanging_fallback(base_url_empty, open_page):
    # a request that gets no answer: the flat scene after 8 s, and it stays when the answer comes after all
    page = open_page(base_url_empty + "/404.html", init_script=RECORD)
    page.clock.install()
    held = []
    page.route("**/three.module.min.js", held.append)
    page.goto(base_url_empty + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => document.fonts.status === 'loaded'")
    page.clock.fast_forward(7000)
    assert page.evaluate("window.__sim") is None
    page.clock.fast_forward(1000)
    page.wait_for_function("() => window.__sim", timeout=WAIT)
    assert_flat_scene(page)
    assert len(held) == 1
    held[0].continue_()
    page.wait_for_function("() => window.THREE", timeout=20000)
    assert_flat_scene(page)
    assert page.errors == []


def test_coastlines_missing(base_url_empty, open_page):
    page = open_page(base_url_empty + "/404.html")
    page.route("**/world-atlas-2.0.2/*", lambda r: r.abort())
    page.goto(base_url_empty + "/")
    page.wait_for_function("() => window.__sim && window.__sim.gl", timeout=60000)
    assert page.evaluate("() => G3.loadLand()") is None
    assert page.evaluate("() => window.__shot(2).id") == "gl"
    assert page.evaluate(COLOURS, "gl") > 100
    assert page.evaluate(DIVE, [12])["ok"] is True
    assert [e for e in page.errors if "Failed to load resource" not in e] == []


@pytest.mark.parametrize("width,height", [(402, 730), (390, 664), (430, 780), (375, 812), (360, 640)])   # the first two: iPhones, with Safari's bars
def test_phone(base_url_empty, open_page, width, height):
    page = open_home(open_page, base_url_empty, width=width, height=height, reduced_motion=True)
    page.evaluate("document.fonts.ready.then(() => 1)")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    box = "(s) => document.querySelector(s).getBoundingClientRect().toJSON()"
    scene = page.evaluate("layout(document.getElementById('hero')).Z")
    for label, there in ((DOWN, "globe"), (UP, "helix")):
        wait_button(page, label)
        assert stage(page) == there
        # the sentence and both buttons are on the first screen, below the scene
        kicker, line, links, button = (page.evaluate(box, s) for s in (".kicker", ".intro p", ".cta", ".jback"))
        assert scene["y1"] < kicker["top"] and line["bottom"] < links["top"] and links["bottom"] <= height
        assert scene["y1"] - scene["y0"] > 200
        # the round button sits in the scene's top right corner, and the first clock of the signal view keeps clear of it
        assert scene["y0"] <= button["top"] and button["bottom"] < scene["y1"] and button["right"] == width - 16
        assert page.evaluate("window.__sim.dbg().gap") >= 6
        page.click(".jback")
    assert page.errors == []


def test_everything_is_self_hosted(base_url_empty, open_page):
    page = open_page(base_url_empty + "/404.html")
    urls = []
    page.on("request", lambda r: urls.append(r.url))
    page.goto(base_url_empty + "/")
    page.wait_for_function(READY, timeout=60000)
    assert [u for u in urls if not u.startswith((base_url_empty + "/", "data:", "blob:"))] == []
    for part in ("three-0.170.0/three.module.min.js", "world-atlas-2.0.2/land-110m.json", "world-atlas-2.0.2/countries-110m.json"):
        assert any(u.endswith(part) for u in urls), part


def test_page_address_is_left_alone(site_empty, base_url_empty, open_page):
    script = (site_empty / "assets/js/home.js").read_text()
    assert not re.search(r"\blocation\b|\bhistory\b|hashchange", script)
    page = open_page(base_url_empty + "/#sky")
    page.wait_for_function(READY, timeout=60000)
    page.keyboard.press("ArrowRight")
    assert page.evaluate("window.__sim.dbg().stage") == "globe"
    assert page.url == base_url_empty + "/#sky"


def test_page_text_and_licences(site_empty):
    s = soup(site_empty, "/")
    assert s.select_one("h1").get_text() == "Machine learning for wireless"
    assert [(a.get_text(), a["href"]) for a in s.select(".cta a")] == [("Research interests →", "/research/"), ("Blog", "/blog/")]
    assert len(s.select("nav.top")) == 1 and s.select_one(".hero nav.top") is not None
    assert "Mockup" not in s.get_text()
    # the scene speaks for itself: no text besides the menu, the title, the sentence and the two buttons
    s.select_one(".hero nav.top").decompose()
    intro = s.select_one("#intro")
    assert [(e.name, e.get("class")) for e in intro.find_all(recursive=False)] == [("div", ["kicker"]), ("h1", None), ("p", None), ("div", ["cta"])]
    assert list(s.select_one(".hero").stripped_strings) == list(intro.stripped_strings)
    for folder in ("assets/vendor/three-0.170.0", "assets/data/world-atlas-2.0.2"):
        assert (site_empty / folder / "LICENSE").exists()
