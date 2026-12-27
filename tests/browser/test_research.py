"""Research: five canvas scenes in both themes, the globe's Earth from NASA's pictures, the PHY tabs, still scenes with reduced motion.

The scenes are 2D canvas and run at normal speed here; only the globe's Earth is drawn with WebGL, on a small canvas of its own. The tests wait for conditions; a fixed wait is used only where the point
is that something runs, or stays still, for that long.
"""
import io
import math
import re

import pytest
from PIL import Image

from tests.conftest import GPU_MEMORY, WATCH_RESIZE, soup

SCENES = ["sL", "sN", "sP", "sI", "sS"]
TABS = ["A · Channel estimation", "B · Constellation recovery", "C · Neural receiver", "D · Constellation shaping"]
# a label that only that PHY scene draws
PHY = ["frequency · subcarriers", "after recovery", "neural receiver", "learned constellation"]
# the one line under each scene
LINES = ["The method behind all the other areas.", "Satellites that carry data and locate users on the ground.",
         "Learned channel estimation, receivers and constellations.", "One base station that senses and communicates at once.",
         "Finding and classifying signals and jammers in a busy band."]
COASTLINES = "**/world-atlas-2.0.2/*"
PICTURES = "**/assets/img/earth/*"
TALL = 3600   # a window this tall shows all five scenes at once

# how many different colours a canvas shows in a 64 x 64 copy: 1 when blank, 100 and more for every scene
COLOURS = """(id) => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d');
  x.drawImage(document.getElementById(id), 0, 0, 64, 64); const d = x.getImageData(0, 0, 64, 64).data, s = new Set();
  for (let i = 0; i < d.length; i += 4) s.add(d[i] << 24 | d[i + 1] << 16 | d[i + 2] << 8 | d[i + 3]); return s.size; }"""
PICTURE = "(id) => document.getElementById(id).toDataURL()"
# the median brightness of the 21 x 21 pixels at the centre of the globe scene: a point on the globe, left of its middle.
# The median, because a satellite, a link or a city can cross any single pixel. At night it is .1, on the day Earth's sea .35, on its land more.
LUM = """() => { const c = document.getElementById('sN'), n = 21,
    d = c.getContext('2d').getImageData((c.width - n) >> 1, (c.height - n) >> 1, n, n).data, l = [];
  for (let i = 0; i < d.length; i += 4) l.push((.2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2]) / 255);
  return l.sort((a, b) => a - b)[l.length >> 1]; }"""
# what the page does: draws per canvas, the texts to be seen in each canvas's last draw, dashed lines, animation frames, and
# whether the coastlines are in (they are read back from a flat map, 1440 px wide, and drawn in the same go)
RECORD = """(() => { const P = CanvasRenderingContext2D.prototype, raf = window.requestAnimationFrame;
  window.__draws = {}; window.__text = {}; window.__dash = []; window.__frames = 0; window.__coast = false;
  const wrap = window.__on = (k, f) => { const g = P[k]; P[k] = function (...a) { f.call(this, this.canvas.id, ...a); return g.apply(this, a); }; };
  wrap('clearRect', (id) => { __draws[id] = (__draws[id] || 0) + 1; __text[id] = []; });
  wrap('fillText', function (id, s) { const a = /^rgba.*, ([\\d.e-]+)\\)$/.exec(this.fillStyle); if (!a || a[1] > .1) (__text[id] = __text[id] || []).push(s); });
  wrap('setLineDash', (id, d) => { if (d.length) __dash.push([id, ...d]); });
  wrap('getImageData', (id, x, y, w) => { if (w === 1440) __coast = true; });
  window.requestAnimationFrame = (f) => { __frames++; return raf(f); }; })();"""
# the same random numbers every time
SEEDED = "(() => { let n = 1; Math.random = () => (n = n * 16807 % 2147483647) / 2147483647; })();"
# a clock moved by hand: __step(n) runs n frames of 1/60 s, so a long run takes little time and goes the same way every time.
# Playwright waits by animation frame unless it is told how often to look (polling).
STEPPED = SEEDED + """(() => { let now = 0, q = []; performance.now = () => now; window.requestAnimationFrame = (f) => q.push(f);
  window.__step = (n) => { while (n--) { now += 1000 / 60; const c = q; q = []; for (const f of c) f(now); } }; })();"""
# after RECORD: every text ever drawn, by colour (without its opacity)
COLOURED = """(() => { window.__said = {}; __on('fillText', function (id, s) { const m = this.fillStyle.match(/^rgba\\((\\d+), (\\d+), (\\d+)/),
    c = m ? '#' + m.slice(1).map((v) => (+v).toString(16).padStart(2, '0')).join('') : this.fillStyle; (__said[c] = __said[c] || {})[s] = 1; }); })();"""
# after RECORD: what the globe scene's last draw put where: [kind, x, y], for a text also the text and its opacity. The small dots
# (radius 1.8) mark all the cities in view, route or not. Only what is drawn on the finished globe counts: big circles are the globe
# itself, and the land comes before the last of them.
PLACED = """(() => { window.__at = []; const put = (kind) => (id, x, y) => { if (id === 'sN') __at.push([kind, x, y]); };
  __on('clearRect', (id) => { if (id === 'sN') __at = []; }); __on('moveTo', put('line')); __on('lineTo', put('line'));
  __on('arc', (id, x, y, r) => { if (id === 'sN' && r > 50) __at = []; else put(r === 1.8 ? 'dot' : 'circle')(id, x, y); });
  __on('fillText', function (id, s, x, y) { const m = /^rgba.*, ([\\d.e-]+)\\)$/.exec(this.fillStyle);
    if (id === 'sN') __at.push(['text', x, y, s, m ? +m[1] : 1]); }); })();"""


def show(page, scene):
    """Scroll to a scene and wait until it has drawn something."""
    page.locator("#" + scene).scroll_into_view_if_needed()
    page.wait_for_function(f"(id) => ({COLOURS})(id) > 100", arg=scene, timeout=10000)


def pick_tab(page, i, **wait):
    """Click PHY tab I and wait until its scene is there: the old one fades out (0), then the new one in (1)."""
    page.click(f"#phyTabs button >> nth={i}")
    page.wait_for_function("document.getElementById('sP').style.opacity === '1'", timeout=5000, **wait)


def wait_drawn_text(page, text):
    page.wait_for_function("(s) => __text.sP.some((x) => x.includes(s))", arg=text, timeout=10000)


def open_still(open_page, base, more_script="", **kw):
    """The page with reduced motion, once the fonts and the coastlines are in (a still scene is drawn again when they arrive)."""
    page = open_page(base + "/research/", reduced_motion=True, init_script=RECORD + more_script, **kw)
    page.wait_for_function("window.__coast")
    page.evaluate("document.fonts.ready.then(() => 1)")
    return page


def drag(page, scene, dx, dy):
    box = page.locator("#" + scene).bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=4)
    page.mouse.up()


def spot(lat, lon):
    """A place on Earth as a point on the globe, in the scene's own axes."""
    la, lo = math.radians(lat), math.radians(lon)
    return math.cos(la) * math.sin(lo), math.sin(la), -math.cos(la) * math.cos(lo)


CITIES = {n: spot(*at) for n, at in {
    "Istanbul": (41, 29), "London": (51.5, -.1), "New York": (40.7, -74), "São Paulo": (-23.5, -46.6), "Nairobi": (-1.3, 36.8),
    "Singapore": (1.35, 103.8), "Tokyo": (35.7, 139.7), "Sydney": (-33.9, 151.2), "Los Angeles": (34, -118.2),
    "Cape Town": (-33.9, 18.4)}.items()}


class Globe:
    """The globe scene, turned and run by hand, with the test's own copy of its camera (cam, resize() and turn() in globeSim, and P())."""
    F, TILT = 7, .42

    def __init__(self, page, t=0):
        self.page, self.t, self.turned = page, t, 0
        page.wait_for_function("window.__coast", polling=50)
        page.locator("#sN").scroll_into_view_if_needed()
        self.w, self.h = page.evaluate("(() => { const r = document.getElementById('sN').getBoundingClientRect(); return [r.width, r.height]; })()")
        self.at = page.evaluate("__at")

    def run(self, frames, turn=0):
        """Drag the globe round by an angle, run some frames, and keep what the last one drew."""
        # the mouse leaves at once: its position turns the globe a little too
        self.at = self.page.evaluate("""([dx, n]) => { const c = document.getElementById('sN'), send = (type, x) => c.dispatchEvent(
          new PointerEvent(type, { bubbles: true, clientX: x })); send('pointermove', 0); send('pointerdown', 0); send('pointermove', dx);
          send('pointerup', dx); c.parentElement.dispatchEvent(new PointerEvent('pointerleave')); __step(n); return __at; }""", [turn / .008, frames])
        self.t += frames / 60
        self.turned += turn

    def where(self, v):
        """Where a place is on the canvas, and whether it can be seen: from F radii away, the horizon is at depth -1/F."""
        yaw, (x, y, z) = -.35 + self.t * .05 + self.turned, v
        X, Z0, cp, sp = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw), math.cos(self.TILT), math.sin(self.TILT)
        Y, Z, r = y * cp + Z0 * sp, -y * sp + Z0 * cp, min(self.h * .36, self.w * .25)
        k = self.F / (self.F + Z) * r
        return self.w * .6 + X * k, self.h * .47 - Y * k, Z < -1 / self.F

    def place_at(self, px, py):
        """The place in view at a point of the canvas."""
        r = min(self.h * .36, self.w * .25)
        u, v, yaw = (px - self.w * .6) / r, (self.h * .47 - py) / r, -.35 + self.t * .05 + self.turned
        q, F = (u * u + v * v) / self.F ** 2, self.F
        Z = (-q * F - math.sqrt(q * q * F * F - (q + 1) * (q * F * F - 1))) / (q + 1)
        X, Y, cp, sp = u * (F + Z) / F, v * (F + Z) / F, math.cos(self.TILT), math.sin(self.TILT)
        y, z = Y * cp - Z * sp, Y * sp + Z * cp
        return X * math.cos(yaw) - z * math.sin(yaw), y, X * math.sin(yaw) + z * math.cos(yaw)

    def drawn(self, v):
        """What the last draw put at a place: 'dot' (a city's), 'mark' (a job's dot and rings, or the end of a line), 'cone' (its foot), 'label'."""
        x, y, _ = self.where(v)

        def has(dx, dy, *kinds):
            return any(p[0] in kinds and abs(p[1] - x - dx) < .001 and abs(p[2] - y - dy) < .001 for p in self.at)
        return {k for k, there in {"dot": has(0, 0, "dot"), "mark": has(0, 0, "circle", "line"),
                                   "cone": has(-8, 3, "line") and has(8, 3, "line"),
                                   "label": has(8, -8, "text") or has(10, -10, "text")}.items() if there}

    def texts(self):
        """The texts of the last draw, with their opacity."""
        return {p[3]: p[4] for p in self.at if p[0] == "text"}

    def terminal(self):
        """Where the user terminal is on the canvas, or None."""
        return next(((p[1] - 10, p[2] + 10) for p in self.at if p[3:4] in (["user terminal"], ["terminal located"])), None)

    def route(self):
        """The two cities that the caption tells about, or None."""
        said = next((s for s in self.texts() if " → " in s), None)
        return said and tuple(said.split("   ·   ")[0].split(" → "))

    def check_cities(self):
        """Nothing is drawn at a city behind the globe, not even its dot, and the caption tells about two cities in view."""
        for name, v in CITIES.items():
            if self.where(v)[2]:
                assert "dot" in self.drawn(v), name
            else:
                assert self.drawn(v) == set(), f"{name} is behind the globe at {self.t:.2f} s, turned by {self.turned:.2f}"
        for name in self.route() or ():
            assert self.where(CITIES[name])[2], f"the caption tells about {name}, which is behind the globe"


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_scenes_render(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/research/", color_scheme=scheme)
    for scene in SCENES:
        show(page, scene)
        before = page.evaluate(PICTURE, scene)
        page.wait_for_function(f"([id, was]) => ({PICTURE})(id) !== was", arg=[scene, before], timeout=5000)
        assert page.locator("section.area.in").filter(has=page.locator("#" + scene)).count() == 1
    page.wait_for_timeout(2000)
    for scene in SCENES:
        assert page.evaluate(COLOURS, scene) > 100, scene
    assert page.errors == []


def test_phy_tabs(base_url_empty, open_page):
    page = open_page(base_url_empty + "/research/", init_script=RECORD)
    tabs = page.locator("#phyTabs button")
    assert tabs.all_inner_texts() == TABS
    under = page.locator("section.area", has=page.locator("#sP")).locator(".desc")
    for i in (1, 2, 3, 0):
        pick_tab(page, i)
        assert page.evaluate("[...document.querySelectorAll('#phyTabs button.on')].map((b) => b.dataset.i)") == [str(i)]
        assert page.evaluate("[...document.querySelectorAll('#phyTabs [aria-pressed=true]')].map((b) => b.dataset.i)") == [str(i)]
        show(page, "sP")
        wait_drawn_text(page, PHY[i])
        assert under.inner_text() == LINES[2]   # one line for all four
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_no_dashes(site_empty, base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/research/", height=TALL, color_scheme=scheme, init_script=RECORD)
    for i in (0, 1, 2, 3):
        if i:
            pick_tab(page, i)
        wait_drawn_text(page, PHY[i])
        page.wait_for_timeout(1000)
    assert set(page.evaluate("Object.keys(__draws)")) >= set(SCENES)
    assert page.evaluate("__dash") == []
    # the scenes' later moments too
    assert "setLineDash" not in (site_empty / "assets/js/research.js").read_text()
    assert not re.search(r"dashed|dotted", (site_empty / "assets/css/research.css").read_text())


def test_theme_live(base_url_empty, open_page):
    page = open_page(base_url_empty + "/research/", height=1400)
    show(page, "sN")
    page.wait_for_function(f"() => ({LUM})() < .2", timeout=5000)
    page.evaluate("window.__same = true")
    page.click("#themeBtn")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    page.wait_for_function(f"() => ({LUM})() > .3", timeout=5000)
    assert page.evaluate("window.__same") is True
    assert page.errors == []


def test_text_colours(base_url_empty, open_page):
    # amber and rose text: the darker ink shades by day, the plain colours at night. Two pages with the same random numbers say the same.
    said = {}
    for scheme in ("dark", "light"):
        page = open_page(base_url_empty + "/research/", height=TALL, color_scheme=scheme, init_script=RECORD + COLOURED + STEPPED)
        page.wait_for_function("window.__coast", polling=50)
        for i in (1, 2):   # the PHY scenes with coloured words; 9 s in all, for the globe's second job and the first jammer
            pick_tab(page, i, polling=50)
            page.evaluate("__step(280)")
        said[scheme] = {c: set(words) for c, words in page.evaluate("__said").items()}
        assert page.errors == []
    dark, light = said["dark"], said["light"]
    amber, rose = dark["#ffb547"], dark["#ff6092"]
    assert amber >= {"momentum", "1  start", "2  descend", "communicate", "localize", "neural recovery", "locked", "neural receiver", "4  react"}
    assert any(s.startswith("tone jammer") for s in amber) and any(re.fullmatch("[01]{4}", s) for s in amber)
    assert rose >= {"user A", "user B", "IoT", "user B moves to a free channel"}
    assert dark["#f988a8"] == {"Adam"}
    assert light["#a3600c"] == amber and light["#c2185b"] == rose | {"Adam"}
    assert not {"#e08a00", "#d81b60"} & light.keys() and not {"#a3600c", "#c2185b"} & dark.keys()


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_route_ends_at_the_horizon(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/research/", color_scheme=scheme, init_script=RECORD + PLACED + STEPPED)
    globe = Globe(page)
    globe.run(60)
    for name in globe.route():
        assert globe.drawn(CITIES[name]) == {"dot", "mark", "cone", "label"}
    shown = set()
    for _ in range(130):   # a little over one turn
        globe.run(1, turn=.05)
        globe.check_cities()
        shown.add(globe.route())
    assert len(shown - {None}) > 1
    # it goes on with something in view
    globe.run(60)
    texts = globe.texts()
    assert globe.route() or texts.get("user terminal", 0) > .9, texts
    globe.check_cities()
    assert page.errors == []


@pytest.mark.parametrize("job", ["route", "terminal"])
def test_fades_towards_the_horizon(base_url_empty, open_page, job):
    page = open_page(base_url_empty + "/research/", init_script=RECORD + PLACED + STEPPED)
    globe = Globe(page)
    globe.run(60 if job == "route" else 450)
    names = globe.route()[:1] if job == "route" else ("user terminal", "terminal located")
    seen, start = [], globe.t
    while label := next((globe.texts()[n] for n in names if n in globe.texts()), None):
        seen.append(label)
        globe.run(1, turn=.01)
        assert globe.t < start + 5, "ended by its time, not by the horizon"
    assert seen[0] == .95 and seen[-1] < .2, seen
    assert max(a - b for a, b in zip(seen, seen[1:])) < .4, seen
    assert page.errors == []


@pytest.mark.parametrize("scheme,start", [("dark", 0), ("light", 1.56)])   # from 1.56 it meets views without two cities for a route
def test_terminal_ends_at_the_horizon(base_url_empty, open_page, scheme, start):
    page = open_page(base_url_empty + "/research/", color_scheme=scheme, init_script=RECORD + PLACED + STEPPED)
    globe = Globe(page)
    globe.run(1, turn=start)
    while "user terminal" not in globe.texts():
        globe.run(30)
        assert globe.t < 10
    globe.run(60)
    terminal = globe.place_at(*globe.terminal())
    assert globe.drawn(terminal) == {"mark", "label"}
    behind = empty = 0
    for _ in range(70):
        globe.run(1, turn=.05)
        globe.check_cities()
        if not globe.where(terminal)[2]:
            behind += 1
            assert globe.drawn(terminal) == set(), f"{globe.t:.2f} s, turned by {globe.turned:.2f}"
        texts = globe.texts()
        located = any("terminal transmits" in s for s in texts)   # the step row, for this terminal or a later one
        assert located == (globe.terminal() is not None)
        empty = 0 if located or globe.route() else empty + 1   # while it turns, a frame can pass before something in view is found
        assert empty < 5, f"nothing is shown at {globe.t:.2f} s, turned by {globe.turned:.2f}"
    assert behind > 10
    assert page.errors == []


def test_terminal_follows_when_no_route_is_in_view(base_url_empty, open_page):
    # turned by 4.2, the first terminal ends by its time (8.5 s) while no two cities in view make a route
    page = open_page(base_url_empty + "/research/", init_script=RECORD + PLACED + STEPPED)
    globe = Globe(page)
    globe.run(1, turn=4.2)
    globe.run(479)
    first = globe.place_at(*globe.terminal())
    for _ in range(60):   # from 8 s to 9 s
        globe.run(1)
        assert globe.terminal(), f"nothing is shown at {globe.t:.2f} s"
    globe.run(30)
    assert globe.texts()["user terminal"] == .95
    assert math.dist(globe.place_at(*globe.terminal()), first) > .01
    assert page.errors == []


@pytest.mark.parametrize("width", [375, 360])
def test_phone(base_url_empty, open_page, width):
    page = open_page(base_url_empty + "/research/", width=width, height=812)
    page.evaluate("document.fonts.ready.then(() => 1)")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for scene in SCENES:
        show(page, scene)
        assert page.locator("#" + scene).bounding_box()["width"] == width - 32 - 2   # side padding and the panel's border
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_no_empty_frame_while_the_window_changes_its_size(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/research/", width=1000, height=1400, color_scheme=scheme)
    show(page, "sN")
    page.evaluate(WATCH_RESIZE, "sN")
    for width in (980, 960, 940):
        page.set_viewport_size({"width": width, "height": 1400})
        page.wait_for_function("(w) => document.getElementById('sN').width === w - 34", arg=width, timeout=5000)
    page.wait_for_function("__painted.length >= 3", timeout=5000)   # once for every size
    assert min(page.evaluate("__painted")) > 30
    assert page.errors == []


def test_scenes_off_screen_rest(base_url_empty, open_page):
    page = open_page(base_url_empty + "/research/", init_script=RECORD)
    draws = "(id) => __draws[id] || 0"

    def running(scene, still):
        """SCENE goes on drawing and STILL does not."""
        page.locator("#" + scene).scroll_into_view_if_needed()
        page.wait_for_function("(id) => { const n = __draws[id]; return new Promise((r) => setTimeout(() => r(__draws[id] > n), 100)); }",
                               arg=scene, timeout=5000)
        page.wait_for_timeout(300)   # the observer has told the scene that left the screen
        a, b = page.evaluate(draws, scene), page.evaluate(draws, still)
        page.wait_for_function("([id, n]) => __draws[id] > n + 20", arg=[scene, a], timeout=10000)
        assert page.evaluate(draws, still) == b

    running("sL", "sS")
    running("sS", "sL")
    assert page.errors == []


def test_first_frame_older_than_the_scenes(base_url_empty, open_page):
    # on a slow start the first frame carries a time from before the scenes were mounted; that must not run them backwards
    page = open_page(base_url_empty + "/research/", height=TALL, init_script=RECORD + """(() => {
      const raf = window.requestAnimationFrame, end = performance.now() + 1000;
      window.requestAnimationFrame = (f) => raf((t) => f(t < end ? t - 1000 : t)); })();""")
    page.wait_for_function("(ids) => ids.every((id) => __draws[id] > 90)", arg=SCENES, timeout=10000)
    for scene in SCENES:
        assert page.evaluate(COLOURS, scene) > 100, scene
    assert page.errors == []


def test_reduced_motion(base_url_empty, open_page):
    page = open_still(open_page, base_url_empty)
    first = {s: page.evaluate(PICTURE, s) for s in SCENES}
    page.wait_for_timeout(1000)
    for scene in SCENES:
        assert page.evaluate(PICTURE, scene) == first[scene], scene
        assert page.evaluate(COLOURS, scene) > 100, scene
    assert page.evaluate("__frames") == 0   # no animation loop
    # sections and tabs do not fade
    assert page.evaluate("[...document.querySelectorAll('section.area')].map((s) => getComputedStyle(s).opacity)") == ["1"] * 5
    assert page.evaluate("""['section.area', '#sP'].map((s) => getComputedStyle(document.querySelector(s)).transitionDuration)
      .every((d) => /^0s(, 0s)*$/.test(d))""")
    # still scenes follow the theme too
    page.click("#themeBtn")
    for scene in SCENES:
        assert page.evaluate(PICTURE, scene) != first[scene], scene
    assert page.evaluate(LUM) > 0.3
    assert page.errors == []


def test_reduced_motion_tabs(base_url_empty, open_page):
    page = open_still(open_page, base_url_empty)
    seen = {page.evaluate(PICTURE, "sP")}
    others = [page.evaluate(PICTURE, s) for s in SCENES if s != "sP"]
    for i in (1, 2, 3):
        page.click(f"#phyTabs button >> nth={i}")
        assert page.evaluate("(s) => __text.sP.some((x) => x.includes(s))", PHY[i])   # at once, no fade
        assert page.evaluate(COLOURS, "sP") > 100
        seen.add(page.evaluate(PICTURE, "sP"))
    assert len(seen) == 4
    assert [page.evaluate(PICTURE, s) for s in SCENES if s != "sP"] == others
    assert page.evaluate("__frames") == 0
    assert page.errors == []


@pytest.mark.parametrize("scene,other", [("sN", "sL"), ("sL", "sN")])
def test_reduced_motion_drag(base_url_empty, open_page, scene, other):
    page = open_still(open_page, base_url_empty, height=1400)
    first, rest = page.evaluate(PICTURE, scene), page.evaluate(PICTURE, other)
    drag(page, scene, 0, 60)
    tilted = page.evaluate(PICTURE, scene)
    drag(page, scene, 90, 0)
    turned = page.evaluate(PICTURE, scene)
    assert len({first, tilted, turned}) == 3
    # it stops where it was left
    page.wait_for_timeout(300)
    assert page.evaluate(PICTURE, scene) == turned
    assert page.evaluate(PICTURE, other) == rest
    assert page.errors == []


def test_reduced_motion_route_follows_the_globe(base_url_empty, open_page):
    # a still globe shows a route between two cities in view, wherever it is turned, and its caption tells about that route
    page = open_still(open_page, base_url_empty, height=1400, more_script=PLACED + SEEDED)
    globe, seen = Globe(page, t=121 / 60), set()   # the first frame at 2 s or later
    for _ in range(9):
        texts, route = globe.texts(), globe.route()
        assert [texts[name] for name in route] == [.95, .95]   # their names on the globe, not faded
        assert globe.drawn(CITIES[route[0]]) == {"dot", "mark", "cone", "label"}
        globe.check_cities()
        seen.add(route)
        drag(page, "sN", 87, 0)   # 9 x 87 px is one turn
        globe.turned, globe.at = globe.turned + 87 * .008, page.evaluate("__at")
    assert len(seen) > 5
    assert page.errors == []


def test_reduced_motion_never_shows_a_terminal(base_url_empty, open_page):
    # the globe scene run by hand as a still picture is, from start angles all the way round: a route may end in the unseen first 2 s,
    # or none may be in view. Then it is dragged. RECORD keeps the texts that can be seen.
    page = open_still(open_page, base_url_empty)
    pictures = page.evaluate("""() => { const c = document.createElement('canvas'), x = c.getContext('2d'), out = [];
      c.id = 'probe'; c.width = 1068; c.height = 428; window.fetch = () => new Promise(() => {});
      const texts = (sim, t) => { x.clearRect(0, 0, 1068, 428); sim.draw(x, 1068, 428, t); return __text.probe; };
      for (let k = 0; k < 126; k++) { let n = 1, t = 0; Math.random = () => (n = n * 16807 % 2147483647) / 2147483647;
        const sim = globeSim(); sim.resize(1068, 428); sim.drag(k * .05 / .008, 0); while (t < STILL_T) { t += 1 / 60; sim.step(1 / 60, t); }
        out.push([k, 'first', texts(sim, t)]); sim.drag(100, 0); sim.turned(t); out.push([k, 'dragged', texts(sim, t)]); }
      return out; }""")
    routes = 0
    for k, when, texts in pictures:
        assert not any("terminal" in s for s in texts), (k, when, texts)
        for said in (s for s in texts if " → " in s):
            routes += 1
            assert set(said.split("   ·   ")[0].split(" → ")) <= set(texts), (k, when, texts)
    assert routes > 126
    assert page.errors == []


def test_reduced_motion_resize(base_url_empty, open_page):
    page = open_still(open_page, base_url_empty)
    page.set_viewport_size({"width": 700, "height": 900})
    page.wait_for_function("(ids) => ids.every((id) => document.getElementById(id).width < 700)", arg=SCENES, timeout=5000)
    for scene in SCENES:
        page.wait_for_function(f"(id) => ({COLOURS})(id) > 100", arg=scene, timeout=5000)
    assert page.errors == []


@pytest.mark.parametrize("late,first,scene", [
    (PICTURES, "window.__coast && realEarth.dbg().land && document.fonts.ready.then(() => true)", "sN"),
    ("**/manrope-latin-700.woff2", "window.__coast", "sP"),   # the labels' weight
])
def test_reduced_motion_late_files(base_url_empty, open_page, late, first, scene):
    # a file that arrives after the still picture was drawn shows up in it; the other late file is in before the comparison
    page = open_page(base_url_empty + "/404.html", reduced_motion=True, init_script=RECORD)
    held = []
    page.route(late, held.append)
    page.goto(base_url_empty + "/research/", wait_until="domcontentloaded")
    page.wait_for_function(first)
    page.wait_for_function("(id) => __draws[id] > 0", arg=scene)
    assert held
    before = page.evaluate(PICTURE, scene)
    assert page.evaluate(COLOURS, scene) > 100
    for request in held:
        request.continue_()
    page.wait_for_function(f"([id, was]) => ({PICTURE})(id) !== was", arg=[scene, before], timeout=5000)
    assert page.errors == []


def test_coastlines_missing(base_url_empty, open_page):
    page = open_page(base_url_empty + "/404.html")
    page.route(COASTLINES, lambda r: r.abort())
    page.goto(base_url_empty + "/research/")
    for scene in SCENES:
        show(page, scene)
    show(page, "sN")
    before = page.evaluate(PICTURE, "sN")
    page.wait_for_function(f"(was) => ({PICTURE})('sN') !== was", arg=before, timeout=5000)
    pick_tab(page, 1)
    assert [e for e in page.errors if "Failed to load resource" not in e] == []


# Is the day globe's land where the coastlines say, all the way to the globe's edge? Two copies of the page draw the same still
# picture, one without the coastlines: where the first is clearly redder, there is land. Both are without NASA's pictures, so all land has one colour. What lies
# over the globe is the same in both; where it hides the second picture's sea, and close to a satellite, a pixel is left out. Every other pixel of the disc is turned back into a
# place on Earth and looked up in a flat map. Places within 3 px of a coast or 4 px of the edge are left out. The camera is the
# scene's own: see cam, resize() and turn() in globeSim, and P().
LAND = """async ([yaw, pitch, bare]) => {
  const topo = await (await fetch('/assets/data/world-atlas-2.0.2/land-110m.json')).json(), W = 1440, H = 720;
  const m = document.createElement('canvas'); m.width = W; m.height = H; const x = m.getContext('2d');
  const proj = d3.geoEquirectangular().fitSize([W, H], { type: 'Sphere' });
  x.beginPath(); d3.geoPath(proj, x)(topojson.feature(topo, topo.objects.land)); x.fill();
  const map = x.getImageData(0, 0, W, H).data, c = document.getElementById('sN'), w = c.width, h = c.height;
  const pixels = async (src) => { const im = new Image(); im.src = src; await im.decode();
    const k = document.createElement('canvas'); k.width = w; k.height = h; const g = k.getContext('2d'); g.drawImage(im, 0, 0);
    return new Uint32Array(g.getImageData(0, 0, w, h).data.buffer); };
  const A = await pixels(c.toDataURL()), B = await pixels(bare);
  const F = 7, cx = w * .6, cy = h * .47, R = Math.min(h * .36, w * .25), { cos, sin, PI } = Math;
  const land = (sx, sy) => { const u = (sx - cx) / R, v = (cy - sy) / R, q = (u * u + v * v) / F / F;
    const Z = (-q * F - Math.sqrt(q * q * F * F - (q + 1) * (q * F * F - 1))) / (q + 1), X = u * (F + Z) / F, Y = v * (F + Z) / F;
    const y = Y * cos(pitch) - Z * sin(pitch), z = Y * sin(pitch) + Z * cos(pitch);
    const [mx, my] = proj([Math.atan2(X * cos(yaw) - z * sin(yaw), -X * sin(yaw) - z * cos(yaw)) * 180 / PI, Math.asin(y) * 180 / PI]);
    return map[(Math.min(H - 1, my | 0) * W + Math.min(W - 1, mx | 0)) * 4 + 3] > 127; };
  const NEAR = []; for (let a = -3; a < 4; a++) for (let b = -3; b < 4; b++) NEAR.push([a, b]);
  // around every satellite's silver body: its wings, and its shadow
  const over = new Set(); for (let i = 0; i < B.length; i++) if ((B[i] & 255) > 200 && (B[i] >> 8 & 255) > 200 && (B[i] >> 16 & 255) > 200) for (let a = -9; a < 10; a++) for (let b = -5; b < 6; b++) over.add(i + b * w + a);
  const n = { sea: 0, spilled: 0, land: 0, missing: 0 };
  for (let sy = Math.ceil(cy - R); sy < cy + R; sy += 2) for (let sx = Math.ceil(cx - R); sx < cx + R; sx += 2) {
    if (Math.hypot(sx + .5 - cx, sy + .5 - cy) > R - 4) continue;
    const under = B[sy * w + sx], red = under & 255, blue = under >> 16 & 255;
    if (blue < 90 || blue < red + 30 || blue < (under >> 8 & 255) + 10) continue;
    if (over.has(sy * w + sx)) continue;
    const is = land(sx + .5, sy + .5);
    if (NEAR.some(([a, b]) => land(sx + .5 + a, sy + .5 + b) !== is)) continue;
    const drawn = (A[sy * w + sx] & 255) - red > 18;
    if (is) { n.land++; if (!drawn) n.missing++; } else { n.sea++; if (drawn) n.spilled++; } }
  return n; }"""


def test_day_land_follows_the_coastlines(base_url_empty, open_page):
    pages = []
    for with_land in (True, False):
        page = open_page(base_url_empty + "/404.html", height=1400, color_scheme="light", reduced_motion=True, init_script=RECORD + SEEDED)
        page.route(PICTURES, lambda r: r.abort())
        if not with_land:
            page.route(COASTLINES, lambda r: r.abort())
        page.goto(base_url_empty + "/research/")
        page.evaluate("document.fonts.ready.then(() => 1)")
        pages.append(page)
    page, bare = pages
    page.wait_for_function("window.__coast && realEarth.dbg().land")
    bare.wait_for_function("realEarth.dbg().started")
    yaw, tilt = -.35 + 2 * .05, .42   # the still picture is taken 2 s in
    # all the way round, with the Arctic (tilt 1.1) and Antarctica (tilt -.3) in view and, in between, at the horizon
    for to in (.42, 1.1, -.3):
        for _ in range(6):
            dx, dy = 131, (to - tilt) / .005   # 6 x 131 px is one turn
            for p in pages:
                for part in (.5, .5):   # in two goes, to stay inside the panel
                    drag(p, "sN", dx * part, dy * part)
            yaw, tilt = yaw + dx * .008, to
            n = page.evaluate(LAND, [yaw, tilt, bare.evaluate(PICTURE, "sN")])
            where = f"yaw {yaw:.2f}, tilt {tilt}: {n}"
            assert n["land"] + n["sea"] > 10000, where
            assert n["spilled"] <= 5 and n["missing"] <= 5, where   # islands too small for the flat map
    assert [e for e in page.errors if "Failed to load resource" not in e] == []


# what the globe scene's picture shows, in pixels: on the Earth sea, land, sand and city lights; on it and beside it the blue of the satellites' wings, right next to the
# silver of their bodies
SHOWS = """() => { const c = document.getElementById('sN'), w = c.width, h = c.height, d = c.getContext('2d').getImageData(0, 0, w, h).data, R = Math.min(h * .36, w * .25);
  const n = { sea: 0, green: 0, sand: 0, lights: 0, wings: 0, wingsBeside: 0 };
  const near = (x, y, r, g, b, by) => { const i = (y * w + x) * 4; return Math.hypot(d[i] - r, d[i + 1] - g, d[i + 2] - b) < by; }, silver = (x, y) => [-6, -5, -4, -3, 3, 4, 5, 6].some((a) => near(x + a, y, 244, 247, 251, 8));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const [r, g, b] = d.slice((y * w + x) * 4, (y * w + x) * 4 + 3), at = Math.hypot(x + .5 - w * .6, y + .5 - h * .47), wing = near(x, y, 58, 79, 134, 14) && silver(x, y);
    if (at < R - 3) { if (wing) n.wings++; else if (b > r + 50 && b > g + 15) n.sea++; else if (r > 170 && r > g + 15 && g > b + 15 && r < 250) n.sand++; else if (g > b + 25 && g > r - 25 && r < 170) n.green++; if (r > 200 && g > 150 && r > b + 15) n.lights++; }
    else if (at > R * 1.05 && at < R * 1.3 && wing) n.wingsBeside++; }
  return n; }"""
# after GPU_MEMORY: how often the page has asked for WebGL
ASKED = "(() => { const H = HTMLCanvasElement.prototype, get = H.getContext; window.__gl = 0; H.getContext = function (type, ...a) { if (/webgl/.test(type)) __gl++; return get.call(this, type, ...a); }; })();"
STARTED, SHOWN = "realEarth.dbg().started", "realEarth.dbg().land && realEarth.dbg().pictures === 1"


def test_the_globe_is_the_earth_of_home(base_url_empty, open_page):
    page = open_page(base_url_empty + "/404.html", height=1400, init_script=GPU_MEMORY + ASKED)
    asked = []
    page.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]))
    page.goto(base_url_empty + "/research/")
    show(page, "sN")
    page.wait_for_function(SHOWN, timeout=10000)
    page.wait_for_function(f"() => {{ const n = ({SHOWS})(); return n.lights > 250 && n.sand + n.green < 1500; }}", timeout=10000)
    assert {"countries-110m.json", "ground-2048.webp", "lights-2048.webp", "border.webp"} <= set(asked)
    night = page.evaluate("__mb()")
    page.click("#themeBtn")
    page.wait_for_function(SHOWN, timeout=10000)
    page.wait_for_function(f"() => {{ const n = ({SHOWS})(); return n.sea > 9000 && n.green > 3000 && n.sand > 2500; }}", timeout=10000)
    assert not [name for name in asked if "three" in name or "4096" in name]
    assert page.locator(".scene canvas").count() == len(SCENES)   # its own canvas is not on the page
    # the map of land and the ground, 11 MB each, and a small one; at night the lights too, in grey
    day = page.evaluate("__mb()")
    assert day == pytest.approx(21.7, abs=.5) and night - day == pytest.approx(2.67, abs=.1)
    # and back without asking for the files again
    before = len(asked)
    page.click("#themeBtn")
    page.wait_for_function(f"(mb) => {SHOWN} && ({LUM})() < .3 && __mb() === mb", arg=night, timeout=10000)
    assert page.evaluate("__gl") == 1 and len(asked) == before
    assert page.errors == []


@pytest.mark.parametrize("scheme,files", [("dark", 3), ("light", 2)])
def test_the_earth_waits_for_the_screen(base_url_empty, open_page, scheme, files):
    page = open_page(base_url_empty + "/404.html", height=500, color_scheme=scheme, init_script=ASKED)
    asked = []
    page.on("request", lambda r: asked.append(r.url) if "/img/earth/" in r.url else None)
    page.goto(base_url_empty + "/research/")
    page.wait_for_function(f"(id) => ({COLOURS})(id) > 100", arg="sL")
    page.wait_for_timeout(700)
    assert page.evaluate(f"[__gl, {STARTED}]") == [0, False] and asked == []
    page.locator("#sN").scroll_into_view_if_needed()
    page.wait_for_function(SHOWN, timeout=10000)
    assert len(asked) == files
    # and it rests when the globe has left the screen
    page.evaluate("(() => { const draw = WebGL2RenderingContext.prototype.drawArrays; window.__drawn = 0; WebGL2RenderingContext.prototype.drawArrays = function (...a) { __drawn++; return draw.apply(this, a); }; })()")
    page.wait_for_function("__drawn > 5", timeout=5000)
    page.locator("#sS").scroll_into_view_if_needed()
    page.wait_for_timeout(500)
    drawn = page.evaluate("__drawn")
    page.wait_for_timeout(500)
    assert page.evaluate("__drawn") == drawn
    assert page.errors == []


def test_satellites_keep_their_colours_by_day(base_url_empty, open_page):
    # over the panel and over the Earth alike: blue wings and a silver body
    page = open_page(base_url_empty + "/research/", height=1400, color_scheme="light", reduced_motion=True, init_script=SEEDED)
    page.wait_for_function(SHOWN, timeout=10000)
    seen = page.evaluate(SHOWS)
    assert seen["wings"] > 60 and seen["wingsBeside"] > 60, seen


@pytest.mark.parametrize("scheme,body", [("dark", "208, 204, 195"), ("light", "244, 247, 251")])
def test_satellites_behind_the_globe_are_hidden(base_url_empty, open_page, scheme, body):
    # every satellite's body as it is drawn; those farther away than the globe's middle are drawn fainter. Inside the globe's disc, as the camera sees it, there are none of these
    page = open_page(base_url_empty + "/research/", height=1400, color_scheme=scheme, reduced_motion=True, init_script=SEEDED + """window.__sats = [];
      (() => { const P = CanvasRenderingContext2D.prototype, f = P.fillRect; P.fillRect = function (x, y, w, h) { const m = /^rgba?\\((\\d+, \\d+, \\d+)(?:, ([\\d.]+))?\\)$/.exec(this.fillStyle);
        if (m && m[1] === '%s' || /^#(d0ccc3|f4f7fb)$/.test(this.fillStyle)) __sats.push([x + w / 2, y + h / 2, m && m[2] ? +m[2] : 1]); return f.call(this, x, y, w, h); }; })();""" % body)
    page.wait_for_function(SHOWN, timeout=10000)
    front, inside, beside = page.evaluate("""() => { __sats = []; dispatchEvent(new Event('sim-redraw')); const c = document.getElementById('sN'), w = c.clientWidth, h = c.clientHeight, R = Math.min(h * .36, w * .25) * 7 / Math.sqrt(48), n = [0, 0, 0];
      for (const [x, y, a] of __sats) { const at = Math.hypot(x - w * .6, y - h * .47); if (at < R - .5) n[a === 1 ? 0 : 1]++; else if (a < 1) n[2]++; } return n; }""")
    assert front >= 8 and beside >= 5 and inside == 0, (front, inside, beside)


def test_the_flat_day_globe_without_webgl(base_url_empty, open_page):
    page = open_page(base_url_empty + "/research/", height=1400, color_scheme="light", init_script="""(() => { const H = HTMLCanvasElement.prototype, get = H.getContext;
      H.getContext = function (type, ...a) { return /webgl/.test(type) ? null : get.call(this, type, ...a); }; })();""")
    show(page, "sN")
    page.wait_for_function(f"() => ({LUM})() > .6", timeout=5000)
    seen = page.evaluate(SHOWS)
    assert seen["sea"] < 500 and seen["wings"] > 60 and seen["wingsBeside"] > 60, seen
    assert page.errors == []


@pytest.mark.parametrize("still", [False, True])
def test_the_flat_day_globe_while_the_graphics_card_is_away(base_url_empty, open_page, still):
    page = open_page(base_url_empty + "/research/", height=1400, color_scheme="light", reduced_motion=still, init_script="""(() => { const H = HTMLCanvasElement.prototype, get = H.getContext;
      H.getContext = function (type, ...a) { const c = get.call(this, type, ...a); if (type === 'webgl2') window.__card = c.getExtension('WEBGL_lose_context'); return c; }; })();""")
    page.wait_for_function(SHOWN, timeout=10000)
    assert page.evaluate(LUM) < .6
    page.evaluate("__card.loseContext()")
    page.wait_for_function(f"() => ({LUM})() > .6", timeout=5000)
    page.evaluate("__card.restoreContext()")
    page.wait_for_function(f"() => {SHOWN} && ({LUM})() < .6", timeout=10000)
    assert page.evaluate(SHOWS)["sand"] > 2500
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("width", [1280, 736, 402])
def test_the_panels_fading_keeps_off_the_earth(base_url_empty, open_page, width, scheme):
    page = open_page(base_url_empty + "/research/", width=width, height=1400, color_scheme=scheme, reduced_motion=True)
    page.locator("#sN").scroll_into_view_if_needed()
    page.wait_for_function(SHOWN, timeout=10000)
    # the Earth's middle, bottom and top, close to its edge: on the page they look as they are drawn. (At night the top may be faint, behind the caption)
    at = page.evaluate("""() => { const c = document.getElementById('sN'), w = c.width, h = c.height, n = w < 500, R = Math.min(h * .36, w * (n ? .34 : .25)), b = c.getBoundingClientRect(), x = c.getContext('2d');
      return [0, .93, -.93].map((k) => { const X = Math.round(w * (n ? .5 : .6)), Y = Math.round(h * (n ? .5 : .47) + k * R); return [Math.round(b.left) + X, Math.round(b.top) + Y, [...x.getImageData(X, Y, 1, 1).data].slice(0, 3)]; }); }""")
    seen = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    for x, y, drawn in at[:3 if scheme == "light" else 2]:
        assert max(abs(a - b) for a, b in zip(seen.getpixel((x, y)), drawn)) <= 12, (x, y, seen.getpixel((x, y)), drawn)


@pytest.mark.parametrize("width", [600, 768, 960, 1280])
def test_no_part_of_the_caption_over_the_day_earth_is_pale(base_url_empty, open_page, width):
    # the longest caption reaches towards the globe, where the panel's fading stops. If that lay over the caption, one half would be pale and the other dark
    page = open_page(base_url_empty + "/research/", width=width, height=1000, color_scheme="light", init_script=RECORD + STEPPED)
    page.wait_for_function("window.__coast", polling=50)
    page.evaluate("document.fonts.ready.then(() => 1)")
    page.locator("#sN").scroll_into_view_if_needed()
    page.wait_for_function(f"() => {{ __step(10); return {SHOWN}; }}", polling=50, timeout=10000)
    page.wait_for_function("() => { __step(10); return __text.sN.some((s) => s.startsWith('a user terminal on the ground')); }", polling=20, timeout=20000)
    page.evaluate("__step(40)")   # it has faded in
    panel = Image.open(io.BytesIO(page.locator(".scene.globe").screenshot())).convert("L")
    end = 16 + page.evaluate("""() => { const x = document.createElement('canvas').getContext('2d'); x.font = '600 12px Manrope'; return x.measureText(__text.sN.find((s) => s.startsWith('a user'))).width; }""")
    ink = [panel.crop((x, 40, x + 60, 60)).getextrema()[0] for x in range(16, int(end) - 60, 60)]   # the darkest pixel of every 60 px: 85 as it is drawn, 137 under the fading
    assert len(ink) > 5 and max(ink) < 110, ink


def test_the_day_earth_is_printed(base_url_empty, open_page):
    page = open_page(base_url_empty + "/research/", height=1400, color_scheme="light")
    page.wait_for_function(SHOWN, timeout=10000)
    page.evaluate("dispatchEvent(new Event('beforeprint'))")   # draws every scene once, in its own canvas: the picture that goes on paper
    seen = page.evaluate(SHOWS)
    assert seen["sea"] > 9000 and seen["sand"] > 2500, seen
    # without the panel's fading, which would be printed as hard bands because of the hole in it
    page.emulate_media(media="print")
    assert page.evaluate("['::before', '::after'].map((e) => getComputedStyle(document.querySelector('.scene.globe'), e).content)") == ["none", "none"]
    assert page.errors == []


def test_counts_read_well(base_url_empty, open_page):
    # "1 user", "2 users": every text that the scenes with counts draw in a minute, run by hand
    page = open_still(open_page, base_url_empty, more_script=SEEDED)
    said = page.evaluate("""() => { const c = document.createElement('canvas'), x = c.getContext('2d'), said = {}; c.id = 'probe'; c.width = 1068; c.height = 428;
      for (const make of [citySim, specSim, globeSim]) for (const w of [1068, 343]) { const sim = make(); sim.resize(w, 428);
        for (let n = 1; n <= 3600; n++) { sim.step(1 / 60, n / 60); if (n % 20 === 0) { x.clearRect(0, 0, 1068, 428); sim.draw(x, w, 428, n / 60); for (const s of __text.probe) said[s] = 1; } } }
      return Object.keys(said); }""")
    counted = {m[0] for s in said for m in re.finditer(r"\b\d+ (users?|targets?|reflected paths?|free channels?|hops?|satellites?)\b", s)}
    wrong = {c for c in counted if (c.split()[0] == "1") == c.endswith("s")}
    assert wrong == set()
    assert {"1 user", "2 users", "1 target", "1 reflected path", "0 reflected paths"} <= counted, counted


def test_everything_is_self_hosted(base_url_empty, open_page):
    page = open_page(base_url_empty + "/404.html")
    urls = []
    page.on("request", lambda r: urls.append(r.url))
    page.goto(base_url_empty + "/research/")
    for scene in SCENES:
        show(page, scene)
    assert [u for u in urls if not u.startswith((base_url_empty + "/", "data:", "blob:"))] == []
    for part in ("d3-7.9.0/d3.min.js", "topojson-client-3.1.0/topojson-client.min.js", "world-atlas-2.0.2/land-110m.json"):
        assert any(u.endswith(part) for u in urls), part


def test_page_text_and_licences(site_empty):
    s = soup(site_empty, "/research/")
    assert s.select_one("h1").get_text() == "Research interests"
    assert [n.get_text() for n in s.select(".scene .label .n")] == \
        ["01 · AI/ML", "02 · NTN", "03 · PHY", "04 · ISAC", "05 · SPECTRUM"]
    assert [c["id"] for c in s.select(".scene canvas")] == SCENES
    # little text: the title, and one line under each scene
    assert [p.get_text() for p in s.select("main p")] == LINES
    assert len(s.select("header.page > *")) == 2
    # for screen readers each scene is a picture, named by its area and described by its line
    for canvas, line in zip(s.select(".scene canvas"), LINES):
        assert canvas["role"] == "img"
        assert s.find(id=canvas["aria-labelledby"]) is canvas.parent.h2
        assert s.find(id=canvas["aria-describedby"]).get_text() == line
    assert [b.get_text() for b in s.select("#phyTabs button")] == TABS
    assert not re.search("mockup|previous B", s.get_text(), re.I)
    assert len(s.select("nav.top")) == 1 and len(s.select("footer")) == 1
    scripts = [x["src"] for x in s.body.find_all("script") if x.get("src")]
    assert scripts == ["/assets/js/theme.js", "/assets/vendor/d3-7.9.0/d3.min.js",
                       "/assets/vendor/topojson-client-3.1.0/topojson-client.min.js", "/assets/js/earth.js", "/assets/js/research.js"]
    for folder in ("d3-7.9.0", "topojson-client-3.1.0"):
        assert (site_empty / "assets/vendor" / folder / "LICENSE").exists()
