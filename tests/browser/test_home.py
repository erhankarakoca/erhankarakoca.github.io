"""Home: the globe and the dive to the I/Q helices in both themes, the Earth from NASA's pictures, its satellites, the light theme's sky, and the flat fallback.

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
# the Earth alone: a still picture without satellites, links and signals. Gives the average colour (r, g, b) of the 5 x 5 pixels at every place [latitude, longitude], or
# null if it is behind the globe or close to its edge (__edge: how close, 1 in the middle, 0 at the edge)
EARTH_AT = """(places) => { const gl = document.getElementById('gl'), W = gl.width, draw = G3.draw; let ats;
  G3.draw = function (scene, cam, E) { const off = []; scene.traverse((o) => { if (o.visible && (o.isPoints || o.isMesh) && o.parent !== E.spin) off.push(o); });
    for (const o of off) o.visible = false; draw.call(this, scene, cam, E); for (const o of off) o.visible = true;
    const eye = cam.getWorldPosition(new THREE.Vector3()).normalize();
    ats = places.map(([la, lo]) => { const p = new THREE.Vector3(...G3.ll(la, lo)).applyMatrix4(E.spin.matrixWorld); if (p.dot(eye) < (window.__edge || .35)) return null;
      p.project(cam); return [Math.round((p.x + 1) / 2 * W), Math.round((1 - p.y) / 2 * gl.height)]; }); };
  window.__sim.render(0); const c = document.createElement('canvas'); c.width = W; c.height = gl.height; const x = c.getContext('2d'); x.drawImage(gl, 0, 0); G3.draw = draw; window.__sim.render(0);
  return ats.map((a) => { if (!a) return null; const d = x.getImageData(a[0] - 2, a[1] - 2, 5, 5).data, s = [0, 0, 0]; for (let i = 0; i < d.length; i++) if (i % 4 < 3) s[i % 4] += d[i] / 25; return s.map(Math.round); }); }"""
# how much the border of Türkiye changes the picture at every place [latitude, longitude], 0 to 255: the largest change within a pixel of it. Now, without moving on.
# outline: 0 or 1 draws only the one from afar, or only the one for close up, whatever the distance
BORDER = """([places, outline]) => { const gl = document.getElementById('gl'), W = gl.width, H = gl.height, draw = G3.draw, u = G3.earth(), border = u.uBorder.value; let ats;
  const picture = () => { window.__sim.render(0); const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d'); x.drawImage(gl, 0, 0); return x.getImageData(0, 0, W, H).data; };
  G3.draw = function (scene, cam, E) { draw.call(this, scene, cam, E); if (E) ats = places.map(([la, lo]) => { const p = new THREE.Vector3(...G3.ll(la, lo)).applyMatrix4(E.spin.matrixWorld).project(cam); return [Math.round((p.x + 1) / 2 * W), Math.round((1 - p.y) / 2 * H)]; }); };
  const use = (data, w, h) => { const t = u.uBorder.value = new THREE.DataTexture(data, w, h, THREE.RGFormat); t.generateMipmaps = true; t.minFilter = border ? border.minFilter : THREE.LinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = border ? border.anisotropy : 1; t.unpackAlignment = 1; t.needsUpdate = true; };
  if (outline !== null) { const im = border.image, c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const x = c.getContext('2d'); x.drawImage(im, 0, 0); const d = x.getImageData(0, 0, c.width, c.height).data, one = new Uint8Array(c.width * c.height * 2);
    for (let i = 0; i < one.length; i++) one[i] = d[(i >> 1) * 4 + outline]; use(one, c.width, c.height); }
  const on = picture(); use(new Uint8Array([0, 0]), 1, 1); const off = picture(); u.uBorder.value = border; G3.draw = draw; window.__sim.render(0);
  return ats.map(([X, Y]) => { let m = 0; for (let y = Y - 1; y < Y + 2; y++) for (let x = X - 1; x < X + 2; x++) for (let k = 0; k < 3; k++) { const i = (y * W + x) * 4 + k; m = Math.max(m, Math.abs(on[i] - off[i])); } return m; }); }"""
# the satellites by day, over the sky, over the Earth and behind it (away from those in front): how many there are, and at how many the picture shows both the blue of the wings
# and the silver of the body
SATELLITES = """() => { const gl = document.getElementById('gl'), W = gl.width, H = gl.height, draw = G3.draw, at = [];
  G3.draw = function (scene, cam, E) { draw.call(this, scene, cam, E); const eye = cam.getWorldPosition(new THREE.Vector3()), c = new THREE.Vector3().project(cam);
    const edge = Math.hypot(...eye.toArray()), R = 1 / Math.sqrt(edge * edge - 1) / Math.tan(cam.fov * Math.PI / 360) * H / 2;
    for (const o of scene.children) if (o.name === 'satellite') { const p = o.position.clone(), front = p.dot(eye) > 0, q = p.project(cam), x = (q.x + 1) / 2 * W, y = (1 - q.y) / 2 * H, d = Math.hypot(x - (c.x + 1) / 2 * W, y - (1 - c.y) / 2 * H);
      if (d < R - 16) at.push([front ? 'earth' : 'behind', x, y]); else if (d > R + 16) at.push(['sky', x, y]); } };
  window.__sim.render(0); G3.draw = draw; const k = document.createElement('canvas'); k.width = W; k.height = H; const g = k.getContext('2d'); g.drawImage(gl, 0, 0);
  const n = { earth: [0, 0], sky: [0, 0], behind: [0, 0] }, clear = (x, y) => !at.some(([w, a, b]) => w === 'earth' && Math.hypot(a - x, b - y) < 32);
  for (const [where, x, y] of at) { if (x < 15 || y < 8 || x > W - 15 || y > H - 8 || where === 'behind' && !clear(x, y)) continue; const d = g.getImageData(Math.round(x) - 14, Math.round(y) - 7, 28, 14).data; let wing = 0, body = 0;
    for (let i = 0; i < d.length; i += 4) { if (Math.hypot(d[i] - 55, d[i + 1] - 75, d[i + 2] - 128) < 26) wing++; if (d[i] > 205 && d[i + 1] > 210 && d[i + 2] > 212) body++; }
    n[where][0]++; if (wing >= 6 && body >= 2) n[where][1]++; }
  return n; }"""
# the still picture by day, without the satellites, and the same with nothing but the Earth in it: how much of the Earth the links and signals make lighter or darker, in squares of
# its radius
MARKS = """() => { const gl = document.getElementById('gl'), W = gl.width, light = (d, i) => .2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2];
  const picture = () => { window.__sim.render(0); const c = document.createElement('canvas'); c.width = W; c.height = gl.height; const x = c.getContext('2d'); x.drawImage(gl, 0, 0); return x.getImageData(0, 0, W, gl.height).data; };
  const draw = G3.draw, without = (which) => { G3.draw = function (scene, cam, E) { const off = []; scene.traverse((o) => { if (o.visible && which(o, E)) off.push(o); });
    for (const o of off) o.visible = false; draw.call(this, scene, cam, E); for (const o of off) o.visible = true; }; return picture(); };
  const all = without((o) => o.name === 'satellite'), earth = without((o, E) => (o.isPoints || o.isMesh) && o.parent !== E.spin); G3.draw = draw;
  let left = 1e9, right = 0, lighter = 0, darker = 0;
  for (let i = 0; i < earth.length; i += 4) { const was = light(earth, i), by = light(all, i) - was, X = i / 4 % W; if (was > 200) continue;   // sky
    left = Math.min(left, X); right = Math.max(right, X); if (by > 40) lighter++; if (by < -25) darker++; }
  const R = (right - left) / 2; return { lighter: lighter / R / R, darker: darker / R / R }; }"""
# run 4 s, click right of the text, run to the first time given; with a second time, go back up then and run to that one
DIVE = """(times) => { const r = document.getElementById('hero').getBoundingClientRect();
  const o = window.__dive(4, r.width * .75, r.height * .5, ...times); return { ok: o.ok, ok2: o.ok2, stage: o.dbg.stage }; }"""


def open_home(open_page, base, **kw):
    """Home with its globe, and with the theme's pictures of the Earth: what a test compares must not change because they arrive."""
    page = open_page(base + "/", **kw)
    page.wait_for_function(READY, timeout=60000)
    wait_pictures(page)
    return page


def wait_pictures(page):
    """The theme's pictures of the Earth are there, and have faded in."""
    page.wait_for_function("window.__sim.dbg().g.pictures === 1", timeout=60000)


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
    assert page.evaluate("""([x, y]) => { const shot = () => document.getElementById('gl').toDataURL(), had = __programs; __sim.click(x, y); const at = shot(); __sim.render(0); return [__programs > had, at === shot()]; }""", centre(page)) == [True, True]
    ready = page.evaluate("__programs")
    advance(page, 3.1)
    assert stage(page) == "in" and page.evaluate("__programs") == ready
    assert page.errors == []


@pytest.mark.parametrize("width,widest,size", [(1280, None, 4096), (402, None, 2048), (1280, 2048, 2048)])
def test_each_theme_loads_its_own_pictures(base_url_empty, open_page, width, widest, size):
    page = open_page(base_url_empty + "/404.html", width=width, height=730, init_script=GPU_MEMORY + (f"""(() => {{ const P = WebGL2RenderingContext.prototype, f = P.getParameter;
      P.getParameter = function (k) {{ return k === 3379 ? {widest} : f.call(this, k); }}; }})();""" if widest else ""))   # MAX_TEXTURE_SIZE: what the graphics card takes
    asked = []
    page.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]) if "/img/earth/" in r.url else None)
    page.goto(base_url_empty + "/")
    page.wait_for_function(READY, timeout=60000)
    wait_pictures(page)
    # at night the ground is dark, so its small picture will do
    assert sorted(asked) == ["border.webp", "ground-2048.webp", f"lights-{size}.webp"] and page.evaluate("G3.day") is None
    night, canvas = page.evaluate("[window.__mb(), document.getElementById('gl').width * document.getElementById('gl').height * 4 / 2 ** 20]")
    page.click("#themeBtn")
    wait_pictures(page)
    assert sorted(set(asked)) == sorted({"border.webp", "ground-2048.webp", f"lights-{size}.webp", f"ground-{size}.webp"}) and len(asked) == len(set(asked))
    day = page.evaluate("window.__mb()")
    # with their smaller copies. Night: the small ground in colour and the lights in grey; day: the ground in colour, and one copy of the canvas
    picture = lambda w, bytes: w * w / 2 * bytes * 4 / 3 / 2 ** 20
    assert day - night == pytest.approx(picture(size, 4) + canvas - picture(2048, 4) - picture(size, 1), abs=.05)
    page.click("#themeBtn")   # the day's are given back when the theme turns dark, and the night's are there at once
    page.wait_for_function("(mb) => window.__mb() === mb && window.__sim.dbg().g.pictures === 1", arg=night, timeout=WAIT)
    page.click("#themeBtn")   # and back
    wait_pictures(page)
    assert len(asked) == len(set(asked)) and page.evaluate("window.__mb()") == day
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("case", ["other theme first", "switched twice", "files in the signal view", "files in the dive"])
def test_the_earth_comes_back_with_its_pictures(base_url_empty, open_page, case, scheme):
    """The signal view shows no Earth, but its pictures are asked for and put on the graphics card there too: on the way back the Earth has them from its first frame.
    That takes several frames' time, so it never happens in the dissolve."""
    first = {"dark": "light", "light": "dark"}[scheme] if case == "other theme first" else scheme
    page = open_page(base_url_empty + "/404.html", width=402, height=730, color_scheme=first, init_script=GPU_MEMORY)
    held = []
    if case.startswith("files"):
        page.route("**/img/earth/*", held.append)
    page.goto(base_url_empty + "/", wait_until="commit")
    page.wait_for_function(READY, timeout=60000)
    if not case.startswith("files"):
        wait_pictures(page)
    stop(page)
    memory = lambda: page.evaluate("[window.__mb(), document.getElementById('gl').width * document.getElementById('gl').height * 4 / 2 ** 20]")

    def arrive():
        page.wait_for_function("Object.values(EARTH.sets).every((s) => s.p)", polling=50, timeout=5000)   # asked for
        while held:
            held.pop().continue_()
        page.wait_for_function("Object.values(EARTH.sets).every((s) => s.pics)", polling=50, timeout=WAIT)   # not in step with frames: there are none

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
    for _ in range({"other theme first": 1, "switched twice": 2}.get(case, 0)):
        page.click("#themeBtn")
        run(page, .1)
    arrive()
    run(page, .1, frames=4)
    before = memory()[0]
    assert before > 14   # the ground, 2048 x 1024 with its smaller copies, and the map of land
    assert page.evaluate("window.__sim.back()")
    run(page, 1.02)   # the first moment that shows the Earth
    assert stage(page) == "out" and page.evaluate("window.__sim.dbg().g.pictures") == 1
    assert memory()[0] == pytest.approx(before + 2 * canvas)
    assert page.errors == []


# places in view in the still picture: cities, and places without any light near by. By day: sand, forest and sea
CITIES = {"Istanbul": (41.05, 28.95), "Cairo": (30.05, 31.24), "Delhi": (28.6, 77.2), "Riyadh": (24.7, 46.7), "Moscow": (55.75, 37.6)}
DARK = {"Sahara": (24, 12), "Tibet": (33, 86), "Arabian Sea": (14, 63), "Rub al Khali": (19.5, 51), "Kara Kum": (39.6, 59.5)}
light = lambda c: .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
# from the sea to the land at five longitudes: the border is somewhere on each of these lines
BLACK_SEA_COAST = [(43 - i / 10, lon) for lon in (31.5, 33, 35, 37, 39) for i in range(27)]
MARMARA = [(40.35 + i / 12, 27.7 + j / 6) for i in range(9) for j in range(8)]
INLAND = [(38.6 + i / 5, 32 + j) for i in range(4) for j in range(8)]


def test_city_lights_are_where_the_cities_are(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, reduced_motion=True)
    city, dark = page.evaluate(EARTH_AT, list(CITIES.values())), page.evaluate(EARTH_AT, list(DARK.values()))
    assert None not in city + dark
    assert min(map(light, city)) > 110 and max(map(light, dark)) < 90, (dict(zip(CITIES, city)), dict(zip(DARK, dark)))
    assert all(r > b + 15 for r, g, b in city), city   # warm
    assert light(dark[0]) > light(dark[2]) + 12, dark   # in moonlight, sand is lighter than the sea


def test_the_ground_by_day_is_where_it_should_be(base_url_empty, open_page):
    page = still_day(open_page, base_url_empty)
    sand, congo, sea, snow = page.evaluate(EARTH_AT, [(24, 12), (1, 24), (14, 63), (72, -38)])
    assert sand[0] > 190 and sand[0] > sand[2] + 60, sand
    assert congo[1] > congo[0] and congo[1] > congo[2] + 30, congo
    assert sea[2] > sea[0] + 70, sea
    assert snow is None or min(snow) > 170, snow


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("answer", ["none", "broken"])
def test_the_plain_earth_when_a_picture_is_missing(base_url_empty, open_page, answer, scheme):
    # one missing picture is enough: land and sea from the coastlines, each in one colour, without the border of Türkiye
    page = open_page(base_url_empty + "/404.html", color_scheme=scheme, reduced_motion=True)
    page.route("**/img/earth/ground-*", lambda r: r.abort() if answer == "none" else r.fulfill(body=b"not a picture", content_type="image/webp"))
    page.goto(base_url_empty + "/")
    page.wait_for_function(READY, timeout=60000)
    page.wait_for_timeout(1000)
    assert page.evaluate("window.__sim.dbg().g.pictures") == 0
    sand, congo, sea = page.evaluate(EARTH_AT, [(24, 12), (1, 24), (14, 63)])
    assert max(abs(a - b) for a, b in zip(sand, congo)) < 45, (sand, congo)
    assert light(sand) > light(sea) + (30 if scheme == "light" else 8) and sea[2] > sea[0] + 20, (sand, sea)
    assert max(page.evaluate(BORDER, [BLACK_SEA_COAST, None])) == 0
    page.click(".jback")
    assert stage(page) == "helix" and page.evaluate(COLOURS, "gl") > 100
    assert [e for e in page.errors if "Failed to load resource" not in e] == []


def still_day(open_page, base, **kw):
    return open_home(open_page, base, color_scheme="light", reduced_motion=True, **kw)


def test_the_day_earth_lies_where_the_scene_has_it(base_url_empty, open_page):
    # the Earth by day is painted apart from its satellites. Narrow seas with land on both sides: 2 degrees off, and one of these would be wrong
    places = {"Red Sea": (22.5, 37.4), "west of it": (22.5, 34), "east of it": (22.5, 41.5), "Persian Gulf": (27.3, 51.2), "Arabia": (25.5, 47), "Iran": (30, 54.5), "Black Sea": (43.3, 34), "Anatolia": (39, 34), "Ukraine": (48, 34)}
    seen = dict(zip(places, still_day(open_page, base_url_empty).evaluate(EARTH_AT, list(places.values()))))
    for name, (r, g, b) in seen.items():
        assert (b > r + 40) == (name in ("Red Sea", "Persian Gulf", "Black Sea")), (name, seen)


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("width,height", [(1280, 900), (402, 730)])
def test_a_bright_line_marks_tuerkiye_and_nothing_else(base_url_empty, open_page, scheme, width, height):
    page = open_home(open_page, base_url_empty, color_scheme=scheme, width=width, height=height)
    stop(page)
    run(page, 4)
    coast = page.evaluate(BORDER, [BLACK_SEA_COAST, None])
    assert min(max(coast[i:i + 27]) for i in range(0, len(coast), 27)) > 110, coast   # met at every longitude
    assert max(page.evaluate(BORDER, [INLAND, None])) < 25   # the country itself is not painted
    # from afar one line goes round the Sea of Marmara: its two shores are so close that their lines would melt into a bright spot. In a dive there is room for them
    drawn, afar, close = (page.evaluate(BORDER, [MARMARA, outline]) for outline in (None, 0, 1))
    assert drawn == afar and sum(afar) < sum(close) / 2, (drawn, afar, close)
    assert page.evaluate("(([x, y]) => window.__sim.click(x, y - 40))(window.__sim.dbg().g.ist)")
    run(page, 2.9)
    drawn, afar, close = (page.evaluate(BORDER, [MARMARA, outline]) for outline in (None, 0, 1))
    assert stage(page) == "in" and drawn == close and sum(close) > 1.3 * sum(afar), (sum(drawn), sum(afar), sum(close))


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_border_of_tuerkiye_stays_a_line_at_the_edge_of_the_globe(base_url_empty, open_page, scheme):
    # there a pixel covers several degrees of ground, more than the border's picture knows distances for: the Black Sea and Syria must not turn into border
    page = open_home(open_page, base_url_empty, color_scheme=scheme, reduced_motion=True)
    page.evaluate("window.__edge = .1")
    seen = []
    for _ in range(80):
        page.evaluate("() => { __sim.drag('start', 0, 0); __sim.drag('move', 8, 0); __sim.drag('end', 0, 0); }")
        near, sea, inland, desert = page.evaluate(EARTH_AT, [(43.6, 33), (33.2, 29), (34.8, 38.6), (32.8, 38.6)])
        if near and sea and inland and desert:
            seen.append([max(abs(a - b) for a, b in zip(near, sea)), max(abs(a - b) for a, b in zip(inland, desert))])
        elif seen:
            break   # turned away
    assert 8 < len(seen) < 80
    assert max(max(d) for d in seen[-8:]) < 70, seen   # close to the edge: like the sea and the desert next to it


def test_links_are_light_on_the_day_earth(base_url_empty, open_page):
    seen = still_day(open_page, base_url_empty, width=402, height=730).evaluate(MARKS)
    assert seen["lighter"] > .010 and seen["darker"] < .01, seen


@pytest.mark.parametrize("width,height", [(1280, 900), (402, 730)])
def test_satellites_keep_their_colours_by_day(base_url_empty, open_page, width, height):
    # over the sky and over the Earth alike: blue wings and a silver body. (The Earth covers the ones behind it, and a beam or a ring may cross one or two)
    seen = still_day(open_page, base_url_empty, width=width, height=height).evaluate(SATELLITES)
    for where, least in (("earth", 5), ("sky", 15)):
        there, right = seen[where]
        assert there >= least and right >= there * .8, seen
    assert seen["behind"][0] >= 5 and seen["behind"][1] == 0, seen   # and none shines through


def test_the_dissolve_glows_amber_and_rose_by_day(base_url_empty, open_page):
    # at night its edge is added light; on a light picture that would burn out to white. At this moment the edge has left the Earth and has not reached the
    # signals' own amber and rose: without it there is next to none of either
    page = open_home(open_page, base_url_empty, width=760, height=640, color_scheme="light")
    stop(page)
    amber, rose, white = page.evaluate("""([x, y]) => { __dive(4, x, y, 7.2); const g = document.getElementById('gl'), c = document.createElement('canvas'); c.width = g.width; c.height = g.height; const o = c.getContext('2d');
      o.drawImage(g, 0, 0); const d = o.getImageData(0, 0, c.width, c.height).data, n = [0, 0, 0];
      for (let i = 0; i < d.length; i += 4) { const [r, g, b] = [d[i], d[i + 1], d[i + 2]]; if (r > 235 && g > 150 && g < 200 && b < 110) n[0]++; else if (r > 235 && g > 80 && g < 150 && b > 90 && b < 190) n[1]++; else if (Math.min(r, g, b) > 252) n[2]++; }
      return n.map((v) => v / d.length * 4); }""", centre(page))
    assert stage(page) == "in" and amber > .001 and rose > .003 and white < .025, (amber, rose, white)


@pytest.mark.parametrize("width,height", [(1280, 900), (402, 730)])
def test_text_reads_well_on_the_day_sky(base_url_empty, open_page, width, height):
    page = open_home(open_page, base_url_empty, width=width, height=height, color_scheme="light", reduced_motion=True)
    page.evaluate("document.fonts.ready.then(() => 1)")
    texts = page.evaluate("""() => ['.intro h1', '.intro p', 'nav .links a:not(.on)', '.cta a:not(.main)'].map((s) => { const e = document.querySelector(s), g = document.createRange();
      g.selectNodeContents(e); const r = g.getBoundingClientRect(); return [s, getComputedStyle(e).color.match(/[\\d.]+/g).map(Number), [r.left, r.top, r.right, r.bottom]]; })""")
    page.add_style_tag(content=".hero .wrap *{visibility:hidden!important}")
    behind = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    for name, color, box in texts:
        pixels = behind.crop([round(v) for v in box])
        worst = min(contrast(color, under) for _n, under in pixels.getcolors(1 << 24))   # the satellites, the Earth and its fading edge count too
        assert worst >= 4.5, (name, worst)


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("width,height", [(1280, 900), (402, 730)])
def test_the_menu_reads_well_while_the_earth_is_behind_it(base_url_empty, open_page, width, height, scheme):
    # in the middle of a dive to Istanbul the Earth fills the scene up to the top of the window: by day as dark as the words, at night with Europe's lights, as light as they are
    page = open_home(open_page, base_url_empty, width=width, height=height, color_scheme=scheme)
    page.evaluate("document.fonts.ready.then(() => 1)")
    stop(page)
    run(page, 4)
    assert page.evaluate("window.__sim.click(...window.__sim.dbg().g.ist)")
    run(page, 2.8)
    words = page.evaluate("""() => [...document.querySelectorAll('.brand,nav .links a')].filter((e) => e.offsetParent).map((e) => { const g = document.createRange(); g.selectNodeContents(e); const r = g.getBoundingClientRect();
      return [e.textContent, getComputedStyle(e).color.match(/[\\d.]+/g).map(Number), [r.left, r.top, r.right, r.bottom]]; })""")
    page.add_style_tag(content=".hero .wrap *{visibility:hidden!important}")
    behind = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    for name, color, box in words:
        pixels = behind.crop([round(v) for v in box])
        worst = min(contrast(color, under) for _n, under in pixels.getcolors(1 << 24))
        assert worst >= 4.5, name
    # below the menu it is the Earth in full: by day sea, mountains or sand, none of them near the pale sky it covers; at night there are lights
    strip = behind.crop((round(width * .5), 190, round(width * .95), 230))
    if scheme == "light":
        under = strip.resize((1, 1), Image.BOX).getpixel((0, 0))
        assert max(abs(a - b) for a, b in zip(under, (228, 236, 243))) > 60, under
    else:
        assert max(light(under) for _n, under in strip.getcolors(1 << 24)) > 90


def test_one_sky_for_the_page_and_the_scene(base_url_empty, open_page):
    page = open_home(open_page, base_url_empty, color_scheme="light", reduced_motion=True)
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
    page.evaluate("""() => { const x = window.__lose = document.getElementById('gl').getContext('webgl2').getExtension('WEBGL_lose_context'); x.loseContext(); }""")
    page.wait_for_timeout(300)
    page.evaluate("window.__lose.restoreContext()")
    page.wait_for_function(f"() => !document.getElementById('gl').getContext('webgl2').isContextLost() && ({COLOURS})('gl') > 100", timeout=WAIT)
    [sand, city] = page.evaluate(EARTH_AT, [(24, 12), CITIES["Delhi"]])   # with its pictures
    assert (sand is None or sand[0] > 170) if scheme == "light" else (city is None or light(city) > 90), (sand, city)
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
    for part in ("three-0.170.0/three.module.min.js", "world-atlas-2.0.2/land-110m.json", "img/earth/border.webp"):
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
