"""Research: five canvas scenes in both themes, the PHY tabs, still scenes with reduced motion.

The scenes are 2D canvas and run at normal speed here. The tests wait for conditions; a fixed wait is used only where the point
is that something runs, or stays still, for that long.
"""
import re

import pytest

from tests.conftest import soup

SCENES = ["sL", "sN", "sP", "sI", "sS"]
TABS = ["A · Channel estimation", "B · Constellation recovery", "C · Neural receiver", "D · Constellation shaping"]
# how each PHY description starts, and a label that only that PHY scene draws
PHY = [("An OFDM resource grid", "frequency · subcarriers"), ("Carrier recovery", "after recovery"),
       ("A neural receiver from the inside", "neural receiver"), ("Constellation shaping", "learned constellation")]
COASTLINES = "**/world-atlas-2.0.2/*"
TALL = 3600   # a window this tall shows all five scenes at once

# how many different colours a canvas shows in a 64 x 64 copy: 1 when blank, 100 and more for every scene
COLOURS = """(id) => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d');
  x.drawImage(document.getElementById(id), 0, 0, 64, 64); const d = x.getImageData(0, 0, 64, 64).data, s = new Set();
  for (let i = 0; i < d.length; i += 4) s.add(d[i] << 24 | d[i + 1] << 16 | d[i + 2] << 8 | d[i + 3]); return s.size; }"""
PICTURE = "(id) => document.getElementById(id).toDataURL()"
# the median brightness of the 21 x 21 pixels at the centre of the globe scene: a point on the globe, left of its middle.
# The median, because a satellite, a link or a city can cross any single pixel.
LUM = """() => { const c = document.getElementById('sN'), n = 21,
    d = c.getContext('2d').getImageData((c.width - n) >> 1, (c.height - n) >> 1, n, n).data, l = [];
  for (let i = 0; i < d.length; i += 4) l.push((.2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2]) / 255);
  return l.sort((a, b) => a - b)[l.length >> 1]; }"""
# what the page does: draws per canvas, the texts to be seen in each canvas's last draw, dashed lines, animation frames, and
# whether the coastlines are in (they are read back from a flat map, 1440 px wide, and drawn in the same go)
RECORD = """(() => { const P = CanvasRenderingContext2D.prototype, raf = window.requestAnimationFrame;
  window.__draws = {}; window.__text = {}; window.__dash = []; window.__frames = 0; window.__coast = false;
  const wrap = (k, f) => { const g = P[k]; P[k] = function (...a) { f.call(this, this.canvas.id, ...a); return g.apply(this, a); }; };
  wrap('clearRect', (id) => { __draws[id] = (__draws[id] || 0) + 1; __text[id] = []; });
  wrap('fillText', function (id, s) { const a = /^rgba.*, ([\\d.e-]+)\\)$/.exec(this.fillStyle); if (!a || a[1] > .1) (__text[id] = __text[id] || []).push(s); });
  wrap('setLineDash', (id, d) => { if (d.length) __dash.push([id, ...d]); });
  wrap('getImageData', (id, x, y, w) => { if (w === 1440) __coast = true; });
  window.requestAnimationFrame = (f) => { __frames++; return raf(f); }; })();"""
# the same random numbers every time
SEEDED = "(() => { let n = 1; Math.random = () => (n = n * 16807 % 2147483647) / 2147483647; })();"


def show(page, scene):
    """Scroll to a scene and wait until it has drawn something."""
    page.locator("#" + scene).scroll_into_view_if_needed()
    page.wait_for_function(f"(id) => ({COLOURS})(id) > 100", arg=scene, timeout=10000)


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
    first = page.inner_text("#phyDesc")
    assert first.startswith(PHY[0][0])
    for i in (1, 2, 3, 0):
        tabs.nth(i).click()
        assert page.evaluate("[...document.querySelectorAll('#phyTabs button.on')].map((b) => b.dataset.i)") == [str(i)]
        assert page.evaluate("[...document.querySelectorAll('#phyTabs [aria-pressed=true]')].map((b) => b.dataset.i)") == [str(i)]
        page.wait_for_function("(s) => document.getElementById('phyDesc').textContent.startsWith(s)", arg=PHY[i][0], timeout=5000)
        show(page, "sP")
        wait_drawn_text(page, PHY[i][1])
    assert page.inner_text("#phyDesc") == first
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_no_dashes(site_empty, base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/research/", height=TALL, color_scheme=scheme, init_script=RECORD)
    for i in (0, 1, 2, 3):
        if i:
            page.click(f"#phyTabs button >> nth={i}")
        wait_drawn_text(page, PHY[i][1])
        page.wait_for_timeout(1000)
    assert set(page.evaluate("Object.keys(__draws)")) >= set(SCENES)
    assert page.evaluate("__dash") == []
    # the scenes' later moments too
    assert "setLineDash" not in (site_empty / "assets/js/research.js").read_text()
    assert not re.search(r"dashed|dotted", (site_empty / "assets/css/research.css").read_text())


def test_theme_live(base_url_empty, open_page):
    page = open_page(base_url_empty + "/research/", height=1400)
    show(page, "sN")
    page.wait_for_function(f"() => ({LUM})() < .3", timeout=5000)
    page.evaluate("window.__same = true")
    page.click("#themeBtn")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    page.wait_for_function(f"() => ({LUM})() > .6", timeout=5000)
    assert page.evaluate("window.__same") is True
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
    assert page.evaluate("""['section.area', '#sP', '#phyDesc'].map((s) => getComputedStyle(document.querySelector(s)).transitionDuration)
      .every((d) => /^0s(, 0s)*$/.test(d))""")
    # still scenes follow the theme too
    page.click("#themeBtn")
    for scene in SCENES:
        assert page.evaluate(PICTURE, scene) != first[scene], scene
    assert page.evaluate(LUM) > 0.6
    assert page.errors == []


def test_reduced_motion_tabs(base_url_empty, open_page):
    page = open_still(open_page, base_url_empty)
    seen = {page.evaluate(PICTURE, "sP")}
    others = [page.evaluate(PICTURE, s) for s in SCENES if s != "sP"]
    for i in (1, 2, 3):
        page.click(f"#phyTabs button >> nth={i}")
        assert page.inner_text("#phyDesc").startswith(PHY[i][0])   # at once, no fade
        assert page.evaluate("(s) => __text.sP.some((x) => x.includes(s))", PHY[i][1])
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
    page = open_still(open_page, base_url_empty, height=1400, more_script=SEEDED)
    seen = set()
    for _ in range(9):
        texts = page.evaluate("__text.sN")
        a, b = next(s for s in texts if " → " in s).split("   ·   ")[0].split(" → ")
        assert a in texts and b in texts, texts   # their names on the globe
        seen.add((a, b))
        drag(page, "sN", 87, 0)   # 9 x 87 px is one turn
    assert len(seen) > 5
    assert page.errors == []


def test_reduced_motion_resize(base_url_empty, open_page):
    page = open_still(open_page, base_url_empty)
    page.set_viewport_size({"width": 700, "height": 900})
    page.wait_for_function("(ids) => ids.every((id) => document.getElementById(id).width < 700)", arg=SCENES, timeout=5000)
    for scene in SCENES:
        page.wait_for_function(f"(id) => ({COLOURS})(id) > 100", arg=scene, timeout=5000)
    assert page.errors == []


@pytest.mark.parametrize("late,first,scene", [
    (COASTLINES, "document.fonts.ready.then(() => true)", "sN"),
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
    assert len(held) == 1
    before = page.evaluate(PICTURE, scene)
    assert page.evaluate(COLOURS, scene) > 100
    held[0].continue_()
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
    page.click("#phyTabs button >> nth=1")
    page.wait_for_function("(s) => document.getElementById('phyDesc').textContent.startsWith(s)", arg=PHY[1][0], timeout=5000)
    assert [e for e in page.errors if "Failed to load resource" not in e] == []


# Is the day globe's land where the coastlines say, all the way to the globe's edge? Two copies of the page draw the same still
# picture, one without the coastlines: where the two differ, there is land. Every other pixel of the disc is turned back into a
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
  const n = { sea: 0, spilled: 0, land: 0, missing: 0 };
  for (let sy = Math.ceil(cy - R); sy < cy + R; sy += 2) for (let sx = Math.ceil(cx - R); sx < cx + R; sx += 2) {
    if (Math.hypot(sx + .5 - cx, sy + .5 - cy) > R - 4) continue;
    const is = land(sx + .5, sy + .5);
    if (NEAR.some(([a, b]) => land(sx + .5 + a, sy + .5 + b) !== is)) continue;
    const drawn = A[sy * w + sx] !== B[sy * w + sx];
    if (is) { n.land++; if (!drawn) n.missing++; } else { n.sea++; if (drawn) n.spilled++; } }
  return n; }"""


def test_day_land_follows_the_coastlines(base_url_empty, open_page):
    pages = []
    for with_land in (True, False):
        page = open_page(base_url_empty + "/404.html", height=1400, color_scheme="light", reduced_motion=True, init_script=RECORD + SEEDED)
        if not with_land:
            page.route(COASTLINES, lambda r: r.abort())
        page.goto(base_url_empty + "/research/")
        page.evaluate("document.fonts.ready.then(() => 1)")
        pages.append(page)
    page, bare = pages
    page.wait_for_function("window.__coast")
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
            assert n["spilled"] <= 5, where                 # islands too small for the flat map
            assert n["missing"] <= .01 * n["land"], where   # satellites, cities and names are drawn over the land
    assert page.errors == []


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
    assert [b.get_text() for b in s.select("#phyTabs button")] == TABS
    assert not re.search("mockup|previous B", s.get_text(), re.I)
    assert len(s.select("nav.top")) == 1 and len(s.select("footer")) == 1
    scripts = [x["src"] for x in s.body.find_all("script") if x.get("src")]
    assert scripts == ["/assets/js/theme.js", "/assets/vendor/d3-7.9.0/d3.min.js",
                       "/assets/vendor/topojson-client-3.1.0/topojson-client.min.js", "/assets/js/research.js"]
    for folder in ("d3-7.9.0", "topojson-client-3.1.0"):
        assert (site_empty / "assets/vendor" / folder / "LICENSE").exists()
