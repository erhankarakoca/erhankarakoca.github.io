"""Home: the globe and the dive to the I/Q helices in both themes, the light theme's Earth and sky, and the flat fallback.

Chromium draws WebGL in software here, so a live frame takes about a tenth of a second. The tests reach a moment of the
animation with the page's own hooks (__dive, __shot) and wait for conditions, not for fixed times.
"""
import io
import re

import pytest
from PIL import Image

from tests.conftest import GPU_MEMORY, WATCH_RESIZE, contrast, soup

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
# what the Earth shows by day, as shares of all its pixels (the sky is lighter than the Earth, but for snow and ice)
GROUND = """() => { const g = document.getElementById('gl'), c = document.createElement('canvas'); c.width = 320; c.height = 320 * g.height / g.width | 0; const x = c.getContext('2d');
  x.drawImage(g, 0, 0, c.width, c.height); const d = x.getImageData(0, 0, c.width, c.height).data, n = { sea: 0, sand: 0, green: 0, amber: 0 }; let all = 0;
  for (let i = 0; i < d.length; i += 4) { const [r, g, b] = [d[i], d[i + 1], d[i + 2]]; if (.2126 * r + .7152 * g + .0722 * b > 200) continue; all++;
    if (b > r + 30 && b > g + 15) n.sea++; else if (r > 225 && g > 100 && g < 190 && b < 110) n.amber++; else if (r > 190 && r > g + 20 && g > b + 20) n.sand++; else if (g > b + 25 && r < 190) n.green++; }
  for (const k in n) n[k] = +(n[k] / all).toFixed(3); return n; }"""
# the still picture by day, and the same with nothing but the Earth in it. In the Earth's radii (its area in squares of them): how far the middle of Türkiye's amber
# lies east (right) and south (down) of the point that the scene calls Istanbul, and how much of the Earth the satellites, links and signals make lighter or darker
MARKS = """() => { const gl = document.getElementById('gl'), W = gl.width, light = (d, i) => .2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2];
  const picture = () => { window.__sim.render(0); const c = document.createElement('canvas'); c.width = W; c.height = gl.height; const x = c.getContext('2d'); x.drawImage(gl, 0, 0); return x.getImageData(0, 0, W, gl.height).data; };
  const all = picture(), draw = G3.draw;
  G3.draw = function (scene, cam, E) { const off = []; scene.traverse((o) => { if (o.visible && (o.isPoints || o.isMesh) && o.parent !== E.spin) off.push(o); });
    for (const o of off) o.visible = false; draw.call(this, scene, cam, E); for (const o of off) o.visible = true; };
  const earth = picture(), [ix, iy] = window.__sim.dbg().g.ist; G3.draw = draw;
  let left = 1e9, right = 0, n = 0, x = 0, y = 0, lighter = 0, darker = 0;
  for (let i = 0; i < earth.length; i += 4) { const was = light(earth, i), by = light(all, i) - was, X = i / 4 % W, Y = i / 4 / W | 0; if (was > 200) continue;   // sky
    left = Math.min(left, X); right = Math.max(right, X); if (by > 40) lighter++; if (by < -25) darker++;
    if (earth[i] > 225 && earth[i + 1] > 100 && earth[i + 1] < 190 && earth[i + 2] < 110) { n++; x += X; y += Y; } }
  const R = (right - left) / 2; return { east: (x / n - ix) / R, south: (y / n - iy) / R, lighter: lighter / R / R, darker: darker / R / R }; }"""
# run 4 s, click right of the text, run to the first time given; with a second time, go back up then and run to that one
DIVE = """(times) => { const r = document.getElementById('hero').getBoundingClientRect();
  const o = window.__dive(4, r.width * .75, r.height * .5, ...times); return { ok: o.ok, ok2: o.ok2, stage: o.dbg.stage }; }"""


def open_home(open_page, base, **kw):
    page = open_page(base + "/", **kw)
    page.wait_for_function(READY, timeout=60000)
    return page


def wait_terrain(page):
    """The light theme's terrain is there, and has faded in."""
    page.wait_for_function("window.__sim.dbg().g.terrain === 1", timeout=60000)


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


def stop(page):
    """Stop the page's own loop, after the frame that it has asked for already: from then on the scene stays where a test leaves it."""
    page.evaluate("() => new Promise((done) => { const real = window.requestAnimationFrame; window.requestAnimationFrame = () => 0; real(() => real(done)); })")


def run(page, seconds, frames=1):
    """With the page's loop stopped: run the scene on, then draw that moment."""
    page.evaluate("([s, n]) => { for (let i = 0; i < Math.round(s * 60); i++) window.__sim.step(1 / 60); while (n--) window.__sim.render(0); }", [seconds, frames])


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
    page = open_home(open_page, base_url_empty, width=760, height=640, color_scheme=scheme, init_script=GPU_MEMORY)
    if scheme == "light":
        wait_terrain(page)
    advance(page, .1)
    before, canvas = page.evaluate("[window.__mb(), document.getElementById('gl').width * document.getElementById('gl').height * 4 / 2 ** 20]")
    for start, end in (("window.__sim.click(...[%f, %f])" % tuple(centre(page)), "helix"), ("window.__sim.back()", "globe")):
        assert page.evaluate(start)
        advance(page, 3.1 if end == "helix" else 1.5)
        # two plain copies of the canvas, not the large multisampled kind: those made each dissolve start with a pause
        assert page.evaluate("window.__mb()") == pytest.approx(before + 2 * canvas)
        advance(page, 2.6)
        assert stage(page) == end
        assert page.evaluate("window.__mb()") == before
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_first_click_prepares_the_dissolve_unseen(base_url_empty, open_page, scheme):
    # a frame of the dissolve is drawn at the click, so that its shaders are ready in time; it shows the globe alone, as the next frame does
    page = open_home(open_page, base_url_empty, width=760, height=640, color_scheme=scheme, init_script="""(() => { const P = WebGL2RenderingContext.prototype, f = P.linkProgram;
      window.__programs = 0; P.linkProgram = function (...a) { __programs++; return f.apply(this, a); }; })();""")
    if scheme == "light":
        wait_terrain(page)
    assert page.evaluate("""([x, y]) => { const shot = () => document.getElementById('gl').toDataURL(), had = __programs; __sim.click(x, y); const at = shot(); __sim.render(0); return [__programs > had, at === shot()]; }""", centre(page)) == [True, True]
    ready = page.evaluate("__programs")
    advance(page, 3.1)
    assert stage(page) == "in" and page.evaluate("__programs") == ready
    assert page.errors == []


@pytest.mark.parametrize("width,widest,size", [(1280, None, 4096), (402, None, 2048), (1280, 2048, 2048)])
def test_terrain_loads_only_by_day(base_url_empty, open_page, width, widest, size):
    page = open_page(base_url_empty + "/404.html", width=width, height=730, init_script=GPU_MEMORY + (f"""(() => {{ const P = WebGL2RenderingContext.prototype, f = P.getParameter;
      P.getParameter = function (k) {{ return k === 3379 ? {widest} : f.call(this, k); }}; }})();""" if widest else ""))   # MAX_TEXTURE_SIZE: what the graphics card takes
    asked = []
    page.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]) if "/img/earth/" in r.url else None)
    page.goto(base_url_empty + "/")
    page.wait_for_function(READY, timeout=60000)
    page.wait_for_timeout(500)
    assert asked == [] and page.evaluate("G3.day") is None   # nothing of the day at night
    night = page.evaluate("window.__mb()")
    page.click("#themeBtn")
    wait_terrain(page)
    assert sorted(asked) == [f"data-{size}.webp", f"land-{size}.webp"]
    day = page.evaluate("window.__mb()")
    # the two files with their smaller copies, and one copy of the canvas
    canvas = page.evaluate("document.getElementById('gl').width * document.getElementById('gl').height * 4 / 2 ** 20")
    assert day - night == pytest.approx(2 * size * size / 2 * 4 * 4 / 3 / 2 ** 20 + canvas, rel=.01)
    page.click("#themeBtn")   # away with all of it when the theme turns dark
    assert page.evaluate("[window.__mb(), window.__sim.dbg().g.terrain]") == [night, 0]
    page.click("#themeBtn")   # and back, without asking for the files again
    wait_terrain(page)
    assert len(asked) == 2 and page.evaluate("window.__mb()") == day
    assert page.errors == []


@pytest.mark.parametrize("case", ["opened at night", "switched twice", "files in the signal view", "files in the dive"])
def test_the_earth_comes_back_with_its_terrain(base_url_empty, open_page, case):
    """The signal view shows no Earth, but by day the terrain is asked for and put on the graphics card there: on the way back the Earth has it from its first frame.
    That takes several frames' time, so it never happens in the dissolve."""
    page = open_page(base_url_empty + "/404.html", width=402, height=730, color_scheme="dark" if case == "opened at night" else "light", init_script=GPU_MEMORY)
    held = []
    if case.startswith("files"):
        page.route("**/img/earth/*", held.append)
    page.goto(base_url_empty + "/", wait_until="commit")
    page.wait_for_function(READY, timeout=60000)
    if case == "switched twice":
        wait_terrain(page)
    stop(page)
    memory = lambda: page.evaluate("[window.__mb(), document.getElementById('gl').width * document.getElementById('gl').height * 4 / 2 ** 20]")

    def arrive():
        page.wait_for_function("!!EARTH.picsP", polling=50, timeout=5000)   # asked for
        while held:
            held.pop().continue_()
        page.wait_for_function("!!EARTH.pics", polling=50, timeout=WAIT)   # not in step with frames: there are none

    dive = lambda: page.evaluate("(at) => window.__sim.click(...at)", centre(page))
    if case == "files in the dive":   # in the second one of the visit: the first click also draws a frame of the dissolve
        assert dive()
        run(page, 5.2)
        assert page.evaluate("window.__sim.back()")
        run(page, 4.2)
        assert stage(page) == "globe"
    before, canvas = memory()
    assert dive()
    run(page, 1)
    if case == "files in the dive":
        arrive()
    # on the way down, in the middle of the dissolve, and while the signals swing into place: at most the dissolve's two pictures, nothing else
    for seconds in (.5, 1.6, .9):
        run(page, seconds, frames=3)
        assert stage(page) == "in" and memory()[0] <= before + 2 * canvas + .001
    run(page, 1.2)
    assert stage(page) == "helix"
    for _ in range({"opened at night": 1, "switched twice": 2}.get(case, 0)):
        page.click("#themeBtn")
        run(page, .1)
    arrive()
    run(page, .1, frames=3)
    before = memory()[0]
    assert before > 20   # both files, 2048 x 1024 with their smaller copies
    assert page.evaluate("window.__sim.back()")
    run(page, 1.02)   # the first moment that shows the Earth
    assert stage(page) == "out" and page.evaluate("window.__sim.dbg().g.terrain") == 1
    assert memory()[0] == pytest.approx(before + 2 * canvas)
    assert page.errors == []


@pytest.mark.parametrize("answer", ["right", "none", "broken"])
def test_the_earth_with_and_without_its_terrain(base_url_empty, open_page, answer):
    page = open_page(base_url_empty + "/404.html", color_scheme="light", reduced_motion=True)
    if answer != "right":
        page.route("**/img/earth/data-*", lambda r: r.abort() if answer == "none" else r.fulfill(body=b"not a picture", content_type="image/webp"))
    page.goto(base_url_empty + "/")
    page.wait_for_function(READY, timeout=60000)
    if answer == "right":
        wait_terrain(page)
    else:
        page.wait_for_timeout(1000)
        assert page.evaluate("window.__sim.dbg().g.terrain") == 0
    seen = page.evaluate(GROUND)
    # a deep sea and green land in any case, and Türkiye in amber; sand only on the terrain. One missing file is enough for the plain Earth
    assert seen["sea"] > .25 and seen["green"] > .15 and seen["amber"] > .001, seen
    assert (seen["sand"] > .05) == (answer == "right"), seen
    page.click(".jback")
    assert stage(page) == "helix" and page.evaluate(COLOURS, "gl") > 100
    assert [e for e in page.errors if "Failed to load resource" not in e] == []


def still_day(open_page, base, **kw):
    page = open_home(open_page, base, color_scheme="light", reduced_motion=True, **kw)
    wait_terrain(page)
    return page


def test_the_day_earth_lies_where_the_scene_has_it(base_url_empty, open_page):
    # the Earth by day is painted apart from its satellites. The middle of Türkiye is 6 degrees east and 2 degrees south of Istanbul: 0.08 and 0.04 of the
    # Earth's radius on this picture, where both are near the middle
    seen = still_day(open_page, base_url_empty).evaluate(MARKS)
    assert (seen["east"], seen["south"]) == pytest.approx((.08, .04), abs=.05)


def test_satellites_and_links_are_light_on_the_day_earth(base_url_empty, open_page):
    seen = still_day(open_page, base_url_empty, width=402, height=730).evaluate(MARKS)
    assert seen["lighter"] > .015 and seen["darker"] < .005, seen   # and they throw no shadow


def test_the_dissolve_glows_amber_and_rose_by_day(base_url_empty, open_page):
    # at night its edge is added light; on a light picture that would burn out to white. At this moment the edge has left the Earth and has not reached the
    # signals' own amber and rose: without it there is next to none of either
    page = open_home(open_page, base_url_empty, width=760, height=640, color_scheme="light")
    wait_terrain(page)
    stop(page)
    amber, rose, white = page.evaluate("""([x, y]) => { __dive(4, x, y, 7.2); const g = document.getElementById('gl'), c = document.createElement('canvas'); c.width = g.width; c.height = g.height; const o = c.getContext('2d');
      o.drawImage(g, 0, 0); const d = o.getImageData(0, 0, c.width, c.height).data, n = [0, 0, 0];
      for (let i = 0; i < d.length; i += 4) { const [r, g, b] = [d[i], d[i + 1], d[i + 2]]; if (r > 235 && g > 150 && g < 200 && b < 110) n[0]++; else if (r > 235 && g > 80 && g < 150 && b > 90 && b < 190) n[1]++; else if (Math.min(r, g, b) > 252) n[2]++; }
      return n.map((v) => v / d.length * 4); }""", centre(page))
    assert stage(page) == "in" and amber > .001 and rose > .003 and white < .025, (amber, rose, white)


@pytest.mark.parametrize("width,height", [(1280, 900), (402, 730)])
def test_text_reads_well_on_the_day_sky(base_url_empty, open_page, width, height):
    page = open_home(open_page, base_url_empty, width=width, height=height, color_scheme="light", reduced_motion=True)
    wait_terrain(page)
    page.evaluate("document.fonts.ready.then(() => 1)")
    texts = page.evaluate("""() => ['.intro h1', '.intro p', 'nav .links a:not(.on)', '.cta a:not(.main)'].map((s) => { const e = document.querySelector(s), g = document.createRange();
      g.selectNodeContents(e); const r = g.getBoundingClientRect(); return [s, getComputedStyle(e).color.match(/[\\d.]+/g).map(Number), [r.left, r.top, r.right, r.bottom]]; })""")
    page.add_style_tag(content=".hero .wrap *{visibility:hidden!important}")
    behind = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    for name, color, box in texts:
        pixels = behind.crop([round(v) for v in box])
        worst = min(contrast(color, under) for _n, under in pixels.getcolors(1 << 24))   # the satellites, the Earth and its fading edge count too
        assert worst >= 4.5, (name, worst)


@pytest.mark.parametrize("width,height", [(1280, 900), (402, 730)])
def test_the_menu_reads_well_while_the_earth_is_behind_it(base_url_empty, open_page, width, height):
    # in the middle of a dive by day: the Earth, as dark as the words, fills the scene up to the top of the window
    page = open_home(open_page, base_url_empty, width=width, height=height, color_scheme="light")
    wait_terrain(page)
    page.evaluate("document.fonts.ready.then(() => 1)")
    stop(page)
    page.evaluate("() => { const z = layout(document.getElementById('hero')).Z; __dive(4, z.x0 + (z.x1 - z.x0) * .62, z.y0 + (z.y1 - z.y0) * .55, 6.8); }")
    words = page.evaluate("""() => [...document.querySelectorAll('.brand,nav .links a')].filter((e) => e.offsetParent).map((e) => { const g = document.createRange(); g.selectNodeContents(e); const r = g.getBoundingClientRect();
      return [e.textContent, getComputedStyle(e).color.match(/[\\d.]+/g).map(Number), [r.left, r.top, r.right, r.bottom]]; })""")
    page.add_style_tag(content=".hero .wrap *{visibility:hidden!important}")
    behind = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    for name, color, box in words:
        pixels = behind.crop([round(v) for v in box])
        worst = min(contrast(color, under) for _n, under in pixels.getcolors(1 << 24))
        assert worst >= 4.5, name
    # below the menu it is the Earth in full: sea, mountains or sand, none of them near the pale sky it covers
    under = behind.getpixel((round(width * .8), 200))
    assert max(abs(a - b) for a, b in zip(under, (228, 236, 243))) > 60, under


def test_one_sky_for_the_page_and_the_scene(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, color_scheme="light", reduced_motion=True)
    wait_terrain(page)
    page.add_style_tag(content=".hero .wrap *{visibility:hidden!important}")
    shot = lambda: Image.open(io.BytesIO(page.screenshot(full_page=True))).convert("RGB")
    with_scene = shot()
    page.add_style_tag(content="#gl{visibility:hidden!important}")
    without = shot()
    # where the scene is fully there and shows only sky. The top is the lighter blue, the bottom the page's own colour
    for at in ((1270, 4), (1270, 300), (1270, 600), (900, 20), (1270, 890)):
        assert max(abs(a - b) for a, b in zip(with_scene.getpixel(at), without.getpixel(at))) <= 2, at
    # below the sky the page is paper, and so is its background colour (but on an iPhone: see test_phone_edges.py), which some browsers show beyond its ends
    assert without.getpixel((4, without.height - 4)) == (246, 243, 236)
    colour = "getComputedStyle(document.body).backgroundColor"
    assert page.evaluate(colour) == "rgb(246, 243, 236)"
    page.evaluate("document.getElementById('themeBtn').click()")
    assert page.evaluate(colour) == "rgb(7, 11, 26)"


def test_night_is_the_same_after_a_look_at_the_day(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, reduced_motion=True)
    frame = "document.getElementById('gl').toDataURL()"
    for go in (lambda: None, lambda: page.click(".jback")):   # the globe, then the signal view
        go()
        night = page.evaluate(frame)
        page.click("#themeBtn")
        day = page.evaluate(frame)
        assert day != night
        page.click("#themeBtn")
        assert page.evaluate(frame) == night
    assert page.errors == []


@pytest.mark.parametrize("still", [False, True])
@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_a_lost_graphics_context_comes_back(base_url_empty, open_page, scheme, still):
    # with reduced motion too, where no loop draws the next frame
    page = open_home(open_page, base_url_empty, width=760, height=640, color_scheme=scheme, reduced_motion=still)
    if scheme == "light":
        wait_terrain(page)
    page.evaluate("""() => { const x = window.__lose = document.getElementById('gl').getContext('webgl2').getExtension('WEBGL_lose_context'); x.loseContext(); }""")
    page.wait_for_timeout(300)
    page.evaluate("window.__lose.restoreContext()")
    page.wait_for_function(f"() => !document.getElementById('gl').getContext('webgl2').isContextLost() && ({COLOURS})('gl') > 100", timeout=WAIT)
    if scheme == "light":   # with its terrain
        page.wait_for_function(f"() => {{ const n = ({GROUND})(); return n.sea > .2 && n.sand > .05 && n.green > .1; }}", timeout=WAIT)
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_no_empty_frame_while_the_window_changes_its_size(base_url_empty, open_page, scheme):
    page = open_home(open_page, base_url_empty, width=760, height=640, color_scheme=scheme)
    page.wait_for_function("window.__sim.dbg().gT > .1", timeout=WAIT)
    page.evaluate(WATCH_RESIZE, "gl")
    for width in (780, 800, 820):
        page.set_viewport_size({"width": width, "height": 640})
        page.wait_for_function("(w) => document.getElementById('gl').width === w", arg=width, timeout=WAIT)
    page.wait_for_function("__painted.length >= 3", timeout=WAIT)   # once for every size
    assert min(page.evaluate("__painted")) > 30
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
    if scheme == "light":
        wait_terrain(page)   # it changes the still picture when it arrives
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
        # the sentence and the buttons, in one row, are on the first screen, below the scene
        title, line, links, button = (page.evaluate(box, s) for s in (".intro h1", ".intro p", ".cta", ".jback"))
        assert scene["y1"] < title["top"] and line["bottom"] < links["top"] and links["bottom"] <= height
        assert scene["y1"] - scene["y0"] > 200
        assert len(page.evaluate("[...new Set([...document.querySelectorAll('.cta a')].map((a) => a.getBoundingClientRect().top))]")) == 1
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
    assert s.select_one("h1").get_text() == "Hi, I'm Erhan."
    assert [(a.get_text(), a["href"]) for a in s.select(".cta a")] == [("Research →", "/research/"), ("About me", "/about/"), ("Blog", "/blog/")]
    assert len(s.select("nav.top")) == 1 and s.select_one(".hero nav.top") is not None
    assert "Mockup" not in s.get_text()
    # the scene speaks for itself: no text besides the menu, the title, the sentence and the three buttons
    s.select_one(".hero nav.top").decompose()
    intro = s.select_one("#intro")
    assert [(e.name, e.get("class")) for e in intro.find_all(recursive=False)] == [("h1", None), ("p", None), ("div", ["cta"])]
    assert list(s.select_one(".hero").stripped_strings) == list(intro.stripped_strings)
    for folder in ("assets/vendor/three-0.170.0", "assets/data/world-atlas-2.0.2"):
        assert (site_empty / folder / "LICENSE").exists()
