"""An iPhone's edges: what is read or touched stays clear of the notch, the rounded corners and the bar at the lower edge, while backgrounds and Home's scene go
all the way. Safari tells a page how far these reach in from each edge (safe-area insets); Chromium can be told to say the same.

Upright, Safari shows the page's background colour behind the clock, above the page. What the pages do about that is in rules that only Safari on phones and
tablets follows: the tests let these through.
"""
import io

import pytest
from PIL import Image

PAGES = ["/", "/research/", "/blog/", "/blog/2026/long/", "/photos/", "/reading/", "/about/", "/404.html"]
# an iPhone 18 Pro in Safari, held sideways, and upright as a web app from the home screen, where the page reaches under the clock. Upright in Safari all are 0
SIDEWAYS = {"width": 874, "height": 402, "insets": {"top": 0, "right": 62, "bottom": 20, "left": 62}}
UPRIGHT = {"width": 402, "height": 874, "insets": {"top": 62, "right": 0, "bottom": 34, "left": 0}}
HOLDS = pytest.mark.parametrize("phone", [SIDEWAYS, UPRIGHT], ids=["sideways", "upright"])

# every line of text, control, photo and scene panel that reaches out of the part between the insets (what scrolls in a box of its own counts as far as the box shows it)
OUT = """({ top, right, bottom, left }) => { const out = [], end = document.documentElement.scrollHeight - bottom, see = (e, b) => { let l = b.left, r = b.right;
    for (let p = e.parentElement; p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') { const q = p.getBoundingClientRect(); l = Math.max(l, q.left); r = Math.min(r, q.right); }
    if (r > l && (l < left || r > innerWidth - right || b.top + scrollY < top || b.bottom + scrollY > end)) out.push([e.tagName, e.textContent.trim().slice(0, 24), Math.round(l), Math.round(r), Math.round(b.top + scrollY)]); };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const n = walk.currentNode, e = n.parentElement, g = document.createRange(); if (!n.data.trim() || !e.checkVisibility()) continue; g.selectNodeContents(n); for (const b of g.getClientRects()) see(e, b); }
  for (const e of document.querySelectorAll('a, button, summary, img, .scene')) if (e.checkVisibility()) see(e, e.getBoundingClientRect());
  return out; }"""


def open_phone(open_page, base, path, phone, **kw):
    page = open_page(base + "/404.html", width=phone["width"], height=phone["height"], **kw)
    page.context.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride", {"insets": phone["insets"]})
    page.goto(base + path)
    page.evaluate("document.fonts.ready.then(() => 1)")
    return page


@HOLDS
@pytest.mark.parametrize("path", PAGES)
def test_text_and_controls_stay_clear_of_the_edges(base_url_full, open_page, path, phone):
    page = open_phone(open_page, base_url_full, path, phone, reduced_motion=True)
    if path == "/":
        page.wait_for_function("() => document.querySelector('.jback.on')", timeout=60000)
    assert page.evaluate(OUT, phone["insets"]) == []
    assert page.evaluate("document.documentElement.scrollWidth") == phone["width"]
    # Safari lets a page reach the edges only if it says that it knows about them; without this it gives no insets either
    assert "viewport-fit=cover" in page.locator("meta[name=viewport]").get_attribute("content")
    assert page.errors == []


def test_homes_scene_reaches_the_edges(base_url_empty, open_page):
    page = open_phone(open_page, base_url_empty, "/", SIDEWAYS, reduced_motion=True)
    page.wait_for_function("() => window.__sim && window.__sim.gl && G3.land", timeout=60000)
    sky, scene, button, free = page.evaluate("""() => { const x = (s) => { const b = document.querySelector(s).getBoundingClientRect(); return [b.left, b.right]; };
      return [x('.hero'), x('#gl'), x('.jback'), layout(document.getElementById('gl')).Z.x1]; }""")
    assert sky == scene == [0, 874]
    # the globe is centred in the room beside the text, and that ends where the button does
    assert button[1] == free == 874 - 62 - 16


@HOLDS
def test_the_open_photo_stays_clear_of_the_edges(base_url_full, open_page, phone):
    page = open_phone(open_page, base_url_full, "/photos/", phone)
    page.locator("button.tile").first.click()
    w, h, inset = phone["width"], phone["height"], phone["insets"]
    for part in ("#vclose", "#vprev", "#vnext", "#vcount", "#vimg", "#vcap b", "#vcap span"):
        box = page.locator(part).bounding_box()
        assert box["x"] >= inset["left"] and box["x"] + box["width"] <= w - inset["right"], (part, box)
        assert box["y"] >= inset["top"] and box["y"] + box["height"] <= h - inset["bottom"], (part, box)
    # the dark behind it goes all the way
    assert page.locator("#viewer").bounding_box() == {"x": 0, "y": 0, "width": w, "height": h}


@pytest.mark.parametrize("height", [292, 402])   # with Safari's bars and without
@pytest.mark.parametrize("n", [0, 1, 2])   # 3:2, 2:3 with a caption of its own, 16:9
def test_a_photo_seen_sideways_leaves_room_for_its_caption(base_url_full, open_page, height, n):
    page = open_phone(open_page, base_url_full, "/photos/", {**SIDEWAYS, "height": height}, touch=True)
    page.locator("button.tile").nth(n).tap()
    box = lambda part: page.locator(part).bounding_box()
    photo, caption = box("#vimg"), box("#vcap b")
    assert photo["y"] >= 0 and photo["y"] + photo["height"] <= caption["y"]
    assert photo["height"] > .6 * height or photo["width"] > .6 * 874   # and it is as large as that allows
    # beside the buttons and the count, which lie in the corners and at the sides
    assert max(box("#vprev")["x"] + 46, box("#vcount")["x"] + box("#vcount")["width"]) <= photo["x"]
    assert photo["x"] + photo["width"] <= min(box("#vnext")["x"], box("#vclose")["x"])


def open_as_iphone(open_page, base, path, width=402, height=714, **kw):
    """The page with the rules for Safari on phones and tablets, which alone knows -webkit-touch-callout."""
    page = open_page(base + "/404.html", width=width, height=height, **kw)

    def let_through(route):
        answer = route.fetch()
        route.fulfill(response=answer, body=answer.text().replace("(-webkit-touch-callout:none)", "(color:red)"))
    page.route("**/assets/css/*.css", let_through)
    page.goto(base + path)
    return page


BEHIND_THE_CLOCK = "getComputedStyle(document.body).backgroundColor.match(/\\d+/g).slice(0, 3).map(Number)"


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_glow_rises_from_the_colour_behind_the_clock(base_url_empty, open_page, scheme):
    page = open_as_iphone(open_page, base_url_empty, "/about/", color_scheme=scheme)
    page.add_style_tag(content=".wrap{visibility:hidden}")
    seen, x = Image.open(io.BytesIO(page.screenshot())).convert("RGB"), 314   # where the glow is strongest
    apart = lambda a, b: max(abs(p - q) for p, q in zip(a, b))
    column = [tuple(page.evaluate(BEHIND_THE_CLOCK))] + [seen.getpixel((x, y)) for y in range(300)]
    assert max(apart(a, b) for a, b in zip(column, column[1:])) <= 2   # no edge anywhere, least of all at the top of the page
    assert max(apart(c, column[0]) for c in column) >= (12 if scheme == "dark" else 6)   # and there is a glow


def test_the_sky_goes_on_behind_the_clock(base_url_empty, open_page):
    # on Home by day: the top of the sky at first; paper once the page has moved up behind the clock, because Safari shows the same colour below the page's end
    page = open_as_iphone(open_page, base_url_empty, "/", color_scheme="light", reduced_motion=True)
    assert page.evaluate(BEHIND_THE_CLOCK) == [220, 231, 241]
    page.evaluate("scrollTo(0, 9999)")
    page.wait_for_function(BEHIND_THE_CLOCK + ".join() === '246,243,236'", timeout=5000)


@pytest.mark.parametrize("width,height", [(402, 714), (874, 292), (820, 1106), (1180, 746)])   # an iPhone upright and sideways, an iPad upright and sideways
def test_home_is_longer_only_where_the_colour_needs_it(base_url_empty, open_page, width, height):
    scroll = "document.documentElement.scrollHeight - innerHeight"
    plain = open_page(base_url_empty + "/", width=width, height=height, color_scheme="light").evaluate(scroll)
    page = open_as_iphone(open_page, base_url_empty, "/", width=width, height=height, color_scheme="light")
    if width == 402:
        assert page.evaluate(scroll) == 110 > plain   # Safari's lower bar shrinks on the way, by 40 px: the colour has still changed (at 64) before the page's end is there
    else:
        assert page.evaluate(scroll) == plain
