"""Home: the globe and the dive to the I/Q helices in both themes, and the flat fallback.

Chromium draws WebGL in software here, so a live frame takes about a tenth of a second. The tests reach a moment of the
animation with the page's own hooks (__dive, __shot) and wait for conditions, not for fixed times.
"""
import re

import pytest

from tests.conftest import soup

READY = "() => window.__sim && window.__sim.gl && G3.land"
JOURNEY = "At the receiver the three satellites’ signals arrive at once"
GLOBE = "The user is in Istanbul."
SKY = "A satellite sends symbols down to a ground station."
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


def wait_caption(page, start, timeout=1000):
    page.wait_for_function("(s) => document.getElementById('cap').textContent.startsWith(s)", arg=start, timeout=timeout)


def test_no_errors_and_no_concept_buttons(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty)
    page.wait_for_timeout(3000)
    assert page.errors == []
    assert page.locator("#concepts").count() == 1
    assert page.locator("#concepts button").count() == 0
    assert page.evaluate(SHOWN, "gl") and not page.evaluate(SHOWN, "hero")
    assert page.evaluate(COLOURS, "gl") > 100
    wait_caption(page, GLOBE)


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
    wait_caption(page, JOURNEY)
    assert page.locator(".jback.on").count() == 1
    assert page.errors == []


def test_dive_and_back_up(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty)
    assert page.evaluate(DIVE, [12, 16.5]) == {"ok": True, "ok2": True, "stage": "globe"}
    wait_caption(page, GLOBE)
    assert page.locator(".jback.on").count() == 0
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


def test_reduced_motion_click_and_way_back(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, reduced_motion=True)
    stage = "() => window.__sim.dbg().stage"
    for leave in (lambda: page.keyboard.press("Escape"), lambda: page.click(".jback")):
        page.mouse.click(1280 * .75, 900 * .5)
        assert page.evaluate(stage) == "helix"   # straight there, no dive
        wait_caption(page, JOURNEY)
        page.wait_for_selector(".jback.on")
        leave()
        assert page.evaluate(stage) == "globe"
        wait_caption(page, GLOBE)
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
    caption = page.inner_text("#cap")
    assert caption.startswith(SKY)
    assert not re.search(r"click|tap|drag|swipe|globe", caption, re.I)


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
    page.wait_for_function("() => window.__sim", timeout=5000)
    assert_flat_scene(page)
    # Three.js reports the failure itself; nothing else may go wrong
    assert [e for e in page.errors if not e.startswith("THREE.WebGLRenderer")] == []


def test_library_missing_fallback(base_url_empty, open_page):
    page = open_page(base_url_empty + "/404.html", init_script=RECORD)
    page.clock.install()
    page.route("**/three.module.min.js", lambda r: r.abort())
    page.goto(base_url_empty + "/")
    assert page.evaluate("window.__sim") is None
    page.clock.fast_forward(8000)
    page.wait_for_function("() => window.__sim", timeout=5000)
    assert_flat_scene(page)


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


@pytest.mark.parametrize("width", [375, 360])
def test_phone(base_url_empty, open_page, width):
    page = open_home(open_page, base_url_empty, width=width, height=812)
    page.evaluate("document.fonts.ready.then(() => 1)")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    box = """() => { const r = (s) => document.querySelector(s).getBoundingClientRect(), top = r('#hero').top;
      return { scene: layout(document.getElementById('hero')).Z.y1, cap: r('#cap').top - top, capEnd: r('#cap').bottom - top,
        room: r('.capfit').bottom - top, hero: r('.hero').height, cta: r('.cta').bottom - top }; }"""
    first = page.evaluate(box)
    assert first["scene"] > 300
    assert first["cap"] >= first["cta"] > first["scene"]
    # hidden copies of the two captions of the 3D scene hold the room on phones: the same words as in home.js
    held = page.evaluate("[...document.querySelectorAll('.capfit > span')].map((s) => s.textContent)")
    assert held == page.evaluate("[CAPS.globe, CAPS.journey]")
    # every caption fits that room, so changing it never moves the scene
    for key in page.evaluate("Object.keys(CAPS)"):
        page.evaluate("(k) => { document.getElementById('cap').textContent = CAPS[k]; }", key)
        now = page.evaluate(box)
        assert now["hero"] == first["hero"] and now["capEnd"] <= now["room"], key
    # the way back sits inside the scene
    page.evaluate("""() => { const r = document.getElementById('hero').getBoundingClientRect(), z = layout(document.getElementById('hero')).Z;
      window.__dive(4, r.width * .5, (z.y0 + z.y1) / 2, 12); }""")
    page.wait_for_selector(".jback.on")
    back = page.evaluate("document.querySelector('.jback').getBoundingClientRect().toJSON()")
    assert 0 <= back["left"] and back["right"] <= width and back["bottom"] < first["scene"]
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
    for folder in ("assets/vendor/three-0.170.0", "assets/data/world-atlas-2.0.2"):
        assert (site_empty / folder / "LICENSE").exists()
