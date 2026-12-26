"""An iPhone's edges: what is read or touched stays clear of the notch, the rounded corners and the bar at the lower edge, while backgrounds and Home's scene go
all the way. Safari tells a page how far these reach in from each edge (safe-area insets); Chromium can be told to say the same.
"""
import pytest

PAGES = ["/", "/research/", "/blog/", "/blog/2026/long/", "/photos/", "/reading/", "/about/", "/404.html"]
# an iPhone 18 Pro in Safari, held sideways, and upright as a web app from the home screen, where the page reaches under the clock. Upright in Safari all are 0
SIDEWAYS = {"width": 874, "height": 402, "insets": {"top": 0, "right": 62, "bottom": 20, "left": 62}}
UPRIGHT = {"width": 402, "height": 874, "insets": {"top": 62, "right": 0, "bottom": 34, "left": 0}}
HOLDS = pytest.mark.parametrize("phone", [SIDEWAYS, UPRIGHT], ids=["sideways", "upright"])

# every line of text, control, photo and scene panel that reaches out of the part between the insets (what scrolls in a box of its own counts as far as the box shows it)
OUT = """({ top, right, left }) => { const out = [], see = (e, b) => { let l = b.left, r = b.right;
    for (let p = e.parentElement; p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') { const q = p.getBoundingClientRect(); l = Math.max(l, q.left); r = Math.min(r, q.right); }
    if (r > l && (l < left || r > innerWidth - right || b.top + scrollY < top)) out.push([e.tagName, e.textContent.trim().slice(0, 24), Math.round(l), Math.round(r), Math.round(b.top + scrollY)]); };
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
