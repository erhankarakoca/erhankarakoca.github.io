import re

import pytest

from tests.conftest import CAPTION

NO_OVERFLOW = "document.documentElement.scrollWidth <= innerWidth"

ROWS_JS = """() => [...document.querySelectorAll('section.album:not([hidden]) .rows')].map(row => {
  const box = row.getBoundingClientRect();
  const tiles = [...row.children].map(t => {const r = t.getBoundingClientRect(); return {l: r.left, r: r.right, t: Math.round(r.top), h: r.height, w: r.width}});
  const lines = {};
  tiles.forEach(t => (lines[t.t] = lines[t.t] || []).push(t));
  return {left: box.left, right: box.right, target: parseFloat(getComputedStyle(row).getPropertyValue('--rh')),
          gap: parseFloat(getComputedStyle(row).columnGap), lines: Object.keys(lines).map(Number).sort((a, b) => a - b).map(k => lines[k])};
})"""


def check_rows(page, target):
    rows = page.evaluate(ROWS_JS)
    assert rows
    for row in rows:
        assert row["target"] == target
        for n, line in enumerate(row["lines"]):
            heights = [t["h"] for t in line]
            assert max(heights) - min(heights) < 0.05, "one height per row"
            last = n == len(row["lines"]) - 1
            filled = abs(line[-1]["r"] - row["right"]) <= 1 and abs(line[0]["l"] - row["left"]) <= 1
            if not last:
                assert filled
            else:
                width = sum(t["w"] for t in line) + row["gap"] * (len(line) - 1)
                at_target = abs(heights[0] - target) <= 1
                if at_target:
                    assert width < 0.85 * (row["right"] - row["left"]) + 1 or filled
                else:
                    assert filled, "a last row that is not at the target height must be full"


@pytest.mark.parametrize("width,target", [(1280, 240), (375, 140)])
def test_rows(base_url_full, open_page, width, target):
    page = open_page(base_url_full + "/photos/", width=width)
    page.wait_for_load_state("load")
    check_rows(page, target)
    assert page.evaluate(NO_OVERFLOW)
    assert page.errors == []


def check_rows_soon(page, target, seconds=5):
    """Rows are re-laid out in an animation frame after a resize: retry until they settle."""
    for _ in range(seconds * 10):
        try:
            return check_rows(page, target)
        except AssertionError:
            page.wait_for_timeout(100)
    check_rows(page, target)


def test_rows_rerun_on_resize(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/", width=1280)
    for width, target in ((800, 240), (500, 140), (1100, 240)):
        page.set_viewport_size({"width": width, "height": 900})
        check_rows_soon(page, target)
        assert page.evaluate(NO_OVERFLOW)


def test_filter(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    page.click("#albums button:has-text('Album B')")
    assert page.locator("section.album:visible").count() == 1
    assert page.locator("section.album:visible h2").inner_text() == "Album B"
    assert page.get_attribute("#albums button:has-text('Album B')", "aria-pressed") == "true"
    assert page.get_attribute("#albums button:has-text('All')", "aria-pressed") == "false"
    check_rows(page, 240)  # a section that was hidden is laid out when it is shown
    page.click("#albums button:has-text('All')")
    assert page.locator("section.album:visible").count() == 2
    check_rows(page, 240)
    assert page.errors == []


def tile(page, n):
    return page.locator("button.tile").nth(n - 1)


def test_viewer(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    tile(page, 10).click()
    assert page.evaluate("document.getElementById('viewer').open")
    assert page.inner_text("#vcount") == "10 / 10"
    assert page.evaluate("getComputedStyle(document.documentElement).overflow") == "hidden"
    page.click("#vnext")
    assert page.inner_text("#vcount") == "1 / 10"
    assert page.inner_text("#vcap b") == "Istanbul"
    assert page.inner_text("#vcap span") == "Istanbul, Türkiye · November 2026"
    page.keyboard.press("ArrowLeft")
    assert page.inner_text("#vcount") == "10 / 10"
    assert page.inner_text("#vcap b") == "Album B"
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    assert page.inner_text("#vcount") == "2 / 10"
    assert page.inner_text("#vcap b") == CAPTION  # shown as text, not parsed as HTML
    assert page.locator("#vcap b *").count() == 0
    assert page.inner_text("#vcap span") == "Istanbul, Türkiye · November 2026"
    page.click("#vnext")
    page.click("#vnext")
    page.click("#vnext")
    assert page.inner_text("#vcount") == "5 / 10"
    page.keyboard.press("Escape")
    assert not page.evaluate("document.getElementById('viewer').open")
    assert page.evaluate("document.activeElement === document.querySelectorAll('button.tile')[9]")
    assert page.evaluate("getComputedStyle(document.documentElement).overflow") != "hidden"
    assert page.errors == []


def test_viewer_focus_stays_inside_and_close_button(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    tile(page, 3).click()
    for _ in range(8):
        page.keyboard.press("Tab")
        assert page.evaluate("document.getElementById('viewer').contains(document.activeElement)")
    page.click("#vclose")
    assert page.evaluate("document.activeElement === document.querySelectorAll('button.tile')[2]")


@pytest.mark.parametrize("by", ["mouse", "touch", "keyboard"])
def test_the_viewers_focus_ring_is_for_the_keyboard(base_url_full, open_page, by):
    """The script puts the focus on the close button, and back on the photo. Chromium draws the ring only after a key by itself. Safari goes by what the script asks for,
    and only if the element does not have the focus already: showModal() and close() may have put it there, ring and all."""
    page = open_page(base_url_full + "/photos/", touch=by == "touch", init_script="""(() => { const f = HTMLElement.prototype.focus; window.__asked = [];
      HTMLElement.prototype.focus = function (o) { __asked.push([o && o.focusVisible, document.activeElement === this]); f.call(this, o); }; })();""")

    def press(selector):
        if by == "keyboard":
            page.keyboard.press("Enter")
        else:
            (page.tap if by == "touch" else page.click)(selector)

    if by == "keyboard":
        while not page.evaluate("document.activeElement.matches('button.tile')"):
            page.keyboard.press("Tab")
    for n, control in enumerate(("button.tile", "#vclose"), 1):
        press(control)
        page.wait_for_function("(n) => window.__asked.length === n", arg=n, timeout=5000)
        focused = "#vclose" if control == "button.tile" else "button.tile"
        assert page.evaluate("(s) => document.activeElement.matches(s)", focused)
        assert page.evaluate("document.activeElement.matches(':focus-visible')") == (by == "keyboard")
    assert page.evaluate("window.__asked") == [[by == "keyboard", False]] * 2


# what an iPhone says about its window: held sideways, clientHeight leaves out the 110 px that Safari's bars give free when they go; and innerHeight shrinks while
# someone has zoomed in
BARS_AWAY = "Object.defineProperty(document.documentElement, 'clientHeight', { get: () => innerHeight - 110 })"
ZOOMED_IN = "(() => { const h = innerHeight / 2; Object.defineProperty(window, 'innerHeight', { get: () => h }); })()"


@pytest.mark.parametrize("edge,window", [("top", None), ("bottom", None), ("bottom", BARS_AWAY), ("bottom", ZOOMED_IN)], ids=["top", "bottom", "bars-away", "zoomed-in"])
@pytest.mark.parametrize("by", ["mouse", "keyboard"])
def test_the_page_stays_where_it_was_when_the_viewer_closes(base_url_full, open_page, by, edge, window):
    # opened from a photo that the edge of the window cuts off: it gets the focus back, but the page does not scroll to show the rest of it
    page = open_page(base_url_full + "/photos/", height=500)
    page.evaluate("document.fonts.ready.then(() => 1)")
    here = "document.activeElement === document.querySelectorAll('button.tile')[4]"
    if by == "keyboard":
        while not page.evaluate(here):
            page.keyboard.press("Tab")
    # scroll until 80 px of it can be seen; x, y: the middle of these
    x, y, seen, height, was = page.evaluate("""(edge) => { const t = document.querySelectorAll('button.tile')[4], r = t.getBoundingClientRect();
      scrollTo(0, scrollY + (edge === 'top' ? r.bottom - 80 : r.top + 80 - innerHeight)); const b = t.getBoundingClientRect(), from = Math.max(0, b.top), to = Math.min(innerHeight, b.bottom);
      return [b.left + b.width / 2, (from + to) / 2, to - from, b.height, scrollY]; }""", edge)
    assert seen == pytest.approx(80, abs=1) and height > 160
    if window:
        page.evaluate(window)
    page.mouse.click(x, y) if by == "mouse" else page.keyboard.press("Enter")
    page.wait_for_function("document.getElementById('viewer').open")
    assert page.evaluate("scrollY") == was
    # the photo has the focus as soon as the viewer is closed; what the page itself does then comes with the close event
    page.evaluate("document.getElementById('viewer').addEventListener('close', () => { window.__closed = true; })")
    page.click("#vclose") if by == "mouse" else page.keyboard.press("Escape")
    page.wait_for_function("window.__closed")
    assert page.evaluate(here) and page.evaluate("scrollY") == was


# where the page is, and where photo n is in the window; and time for the rows, which are laid out in an animation frame
PLACE = "(n) => { const b = document.querySelectorAll('button.tile')[n].getBoundingClientRect(); return [scrollY, b.left, b.top, b.width, b.height].map(Math.round); }"
FRAMES = "() => new Promise((done) => { let n = 3; (function f() { n-- ? requestAnimationFrame(f) : done(); })(); })"


def open_photo(page, n):
    """A click on photo n by its place in the window: Playwright's own click would scroll to it first."""
    _y, left, top, _width, _height = page.evaluate(PLACE, n)
    page.mouse.click(left + 20, top + 20)
    page.wait_for_function("document.getElementById('viewer').open")
    page.evaluate(FRAMES)


def close_viewer(page):
    """The page does its part in the close event, which comes a little after the viewer has gone: so wait for that."""
    page.evaluate("() => { window.__closed = false; document.getElementById('viewer').addEventListener('close', () => { window.__closed = true; }, { once: true }); }")
    page.click("#vclose")
    page.wait_for_function("window.__closed")
    page.evaluate(FRAMES)


def test_the_page_stays_where_it_was_across_too(base_url_full, open_page):
    # a page that someone has zoomed in on a phone can be moved across as well; here it is wider than the window instead
    page = open_page(base_url_full + "/photos/", width=960, height=500)
    page.add_style_tag(content="body{min-width:1500px}")
    page.evaluate(FRAMES)
    page.evaluate("() => { document.querySelectorAll('button.tile')[4].scrollIntoView({ block: 'center' }); scrollTo(260, scrollY); }")
    was = page.evaluate("[scrollX, scrollY]")
    assert was[0] == 260
    page.mouse.click(480, 250)
    page.wait_for_function("document.getElementById('viewer').open")
    close_viewer(page)
    assert page.evaluate("[scrollX, scrollY]") == was


def open_large_album(open_page, base, **kw):
    """The Photos page with 42 photos in the first album (its seven, six times over): long enough to be moved."""
    page = open_page(base + "/404.html", **kw)

    def answer(route):
        r = route.fetch()
        route.fulfill(response=r, body=re.sub(r'(<div class="rows">)(.*?)(\n    </div>)', lambda m: m[1] + m[2] * 6 + m[3], r.text(), count=1, flags=re.S))
    page.route("**/photos/", answer)
    page.goto(base + "/photos/")
    page.evaluate("document.fonts.ready.then(() => 1)")
    assert page.locator("button.tile").count() == 45
    return page


# A scrollbar that takes room, as on Windows: the viewer takes it away, so the page is wider while it is open. The browser of these tests has none; a margin that is away while
# the viewer is open stands in for one
SCROLLBAR = "html:not(:has(dialog[open])){padding-right:15px}"


def test_a_scrollbar_that_takes_room_does_not_move_the_page(base_url_full, open_page):
    page = open_large_album(open_page, base_url_full, width=960, height=800)
    page.add_style_tag(content=SCROLLBAR)
    check_rows_soon(page, 240)
    moved = {}
    for n in range(0, 45, 4):
        page.evaluate("(n) => document.querySelectorAll('button.tile')[n].scrollIntoView({ block: 'center' })", n)
        was = page.evaluate(PLACE, n)
        open_photo(page, n)
        close_viewer(page)
        if page.evaluate(PLACE, n) != was:
            moved[n] = was, page.evaluate(PLACE, n)
    assert moved == {}


def test_a_phone_turned_there_and_back_leaves_the_page_where_it_was(base_url_full, open_page):
    # the rows wait while the viewer is open, so the page behind it is shorter sideways, and the browser cuts its place short: left alone, it would be at 1811 instead of 2126
    page = open_large_album(open_page, base_url_full, width=402, height=714, touch=True)
    page.evaluate("document.querySelectorAll('button.tile')[35].scrollIntoView({ block: 'center' })")
    was = page.evaluate(PLACE, 35)
    open_photo(page, 35)
    for width, height in ((874, 402), (402, 714)):
        page.set_viewport_size({"width": width, "height": height})
        page.evaluate(FRAMES)
    close_viewer(page)
    assert page.evaluate(PLACE, 35) == was
    assert page.evaluate("document.activeElement === document.querySelectorAll('button.tile')[35]")


def test_a_photo_that_a_turned_phone_moved_away_comes_back(base_url_full, open_page):
    # tapped upright, closed sideways: the photos lie in other rows then, but the page has not moved with them. An iPhone does not scroll because a button gets the focus,
    # so here it does not either: the page has to do it
    page = open_page(base_url_full + "/photos/", width=402, height=714, touch=True, init_script="""(() => { const f = HTMLElement.prototype.focus;
      HTMLElement.prototype.focus = function (o) { f.call(this, { ...o, preventScroll: true }); }; })();""")
    page.evaluate("document.fonts.ready.then(() => 1)")
    tile(page, 10).tap()
    page.wait_for_function("document.getElementById('viewer').open")
    page.set_viewport_size({"width": 874, "height": 402})
    page.evaluate(FRAMES)
    was = page.evaluate("scrollY")
    close_viewer(page)
    check_rows(page, 240)   # the photo is looked for in the new rows
    now, _left, top, _width, height = page.evaluate(PLACE, 9)
    assert not was - height < now + top < was + 402   # it is outside of the window that the page had: or this would test nothing
    assert top >= 0 and top + height <= 402
    assert page.evaluate("document.activeElement === document.querySelectorAll('button.tile')[9]")
    page.set_viewport_size({"width": 402, "height": 714})   # the rows no longer wait
    check_rows_soon(page, 140)


# The close event comes a little after the viewer has closed, and Firefox often draws a frame before it. This holds it back for as many frames: after 2 the page has been told
# of the gallery's new width, after 3 the new rows would be there as well
LATE = """addEventListener('close', (e) => { if (!e.isTrusted) return; e.stopImmediatePropagation();
  (function f(n) { n ? requestAnimationFrame(() => f(n - 1)) : e.target.dispatchEvent(new Event('close')); })(%d); }, true);"""


@pytest.mark.parametrize("late", [0, 2, 3])
def test_a_window_made_larger_while_a_photo_is_open_shows_it_again(late, base_url_full, open_page):
    page = open_large_album(open_page, base_url_full, width=700, height=800, init_script=LATE % late)
    page.add_style_tag(content=SCROLLBAR)
    check_rows_soon(page, 240)
    page.evaluate("document.querySelectorAll('button.tile')[24].scrollIntoView({ block: 'center' })")
    open_photo(page, 24)
    page.set_viewport_size({"width": 1080, "height": 900})   # not wider: from 1115 on the gallery no longer grows, and a scrollbar changes nothing
    page.evaluate(FRAMES)
    was = page.evaluate("scrollY")
    close_viewer(page)
    check_rows(page, 240)
    now, _left, top, _width, height = page.evaluate(PLACE, 24)
    assert not was - height < now + top < was + 900   # it is outside of the window that the page had: or this would test nothing
    assert top >= 0 and top + height <= 900
    page.set_viewport_size({"width": 700, "height": 800})   # the rows no longer wait
    page.evaluate(FRAMES)
    check_rows(page, 240)


def test_a_turned_phone_leaves_the_page_alone_while_a_part_of_the_photo_can_be_seen(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/", width=402, height=714, touch=True)
    page.evaluate("document.fonts.ready.then(() => 1)")
    page.evaluate("scrollTo(0, 200)")
    open_photo(page, 3)
    page.set_viewport_size({"width": 874, "height": 402})
    page.evaluate(FRAMES)
    close_viewer(page)
    now, _left, top, _width, height = page.evaluate(PLACE, 3)
    assert 0 < top < 402 < top + height   # cut off
    assert now == 200


def test_viewer_only_cycles_the_filtered_album(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    page.click("#albums button:has-text('Album B')")
    tile(page, 8).click()
    assert page.inner_text("#vcount") == "1 / 3"
    page.keyboard.press("ArrowLeft")
    assert page.inner_text("#vcount") == "3 / 3"


def test_viewer_swipe(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/", width=375, height=800)
    tile(page, 1).click()

    def swipe(dx, dy=0):
        page.evaluate("""([dx, dy]) => {const s = document.getElementById('stage');
          const f = (type, x, y) => s.dispatchEvent(new PointerEvent(type, {pointerType: 'touch', clientX: x, clientY: y, bubbles: true}));
          f('pointerdown', 200, 300); f('pointerup', 200 + dx, 300 + dy);}""", [dx, dy])
    swipe(-80)
    assert page.inner_text("#vcount") == "2 / 10"
    swipe(30)
    assert page.inner_text("#vcount") == "2 / 10"
    swipe(80)
    assert page.inner_text("#vcount") == "1 / 10"
    swipe(80, 200)
    assert page.inner_text("#vcount") == "1 / 10"


def pinch(page, factor):
    """Two fingers around the middle of what is on the screen."""
    x, y = page.evaluate("[visualViewport.width / 2, visualViewport.height / 2]")
    page.context.new_cdp_session(page).send("Input.synthesizePinchGesture", {
        "x": x, "y": y, "scaleFactor": factor, "relativeSpeed": 800, "gestureSourceType": "touch"})


def drag_finger(page, points):
    """One real finger, along POINTS."""
    client = page.context.new_cdp_session(page)
    for kind, at in [("touchStart", points[0])] + [("touchMove", p) for p in points[1:]] + [("touchEnd", None)]:
        client.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": at[0], "y": at[1]}] if at else []})


def test_an_open_photo_can_be_zoomed(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/", width=375, height=800, touch=True)
    tile(page, 1).tap()
    sideways = [(300 - 10 * i, 400) for i in range(16)]
    drag_finger(page, sideways)
    page.wait_for_function("document.getElementById('vcount').textContent === '2 / 10'")   # a swipe turns to the next photo
    pinch(page, 2.5)
    page.wait_for_function("visualViewport.scale > 2")
    # zoomed in, a finger moves the picture about; it does not turn to the next photo
    page.wait_for_function("getComputedStyle(document.getElementById('stage')).touchAction === 'auto'")
    left = page.evaluate("visualViewport.offsetLeft")
    drag_finger(page, sideways)
    page.wait_for_function("(was) => visualViewport.offsetLeft > was + 20", arg=left)
    page.evaluate("""() => { const f = (type, x) => document.getElementById('stage').dispatchEvent(new PointerEvent(type, { pointerType: 'touch', clientX: x, clientY: 300, bubbles: true }));
      f('pointerdown', 200); f('pointerup', 100); }""")   # nor in a browser that hands the drag to the page
    assert page.inner_text("#vcount") == "2 / 10"
    pinch(page, .3)
    page.wait_for_function("visualViewport.scale < 1.01")
    drag_finger(page, sideways)
    page.wait_for_function("document.getElementById('vcount').textContent === '3 / 10'")
    assert page.errors == []


def test_the_viewer_tells_screen_readers_which_photo_is_shown(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    tile(page, 1).click()
    page.keyboard.press("ArrowRight")
    live = page.locator("#viewer [aria-live=polite]")
    assert live.count() == 1 and live.get_attribute("aria-atomic") == "true"
    assert live.inner_text().split("\n") == ["2 / 10", CAPTION, "Istanbul, Türkiye · November 2026"]
    # the counter still sits in the top left corner of the viewer
    box = page.evaluate("document.getElementById('vcount').getBoundingClientRect().toJSON()")
    assert box["left"] == 18 and box["top"] == 20


def test_no_gap_for_missing_album_buttons(base_url_empty, open_page):
    page = open_page(base_url_empty + "/photos/")
    gap = page.evaluate("document.querySelector('header.phead').getBoundingClientRect().bottom - document.querySelector('h1').getBoundingClientRect().bottom")
    assert gap == 6   # the header's own padding


def test_viewer_fits_wide_and_tall_photos_at_375(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/", width=375, height=700)
    for n in (3, 2):  # 16:9, then 2:3
        if n == 2:
            page.keyboard.press("Escape")
        tile(page, n).click()
        page.wait_for_function("document.getElementById('vimg').complete")
        box = page.evaluate("(() => {const r = document.getElementById('vimg').getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom, r.width / r.height]})()")
        assert box[0] >= 0 and box[1] <= 375 and box[2] >= 0 and box[3] <= 700
        assert abs(box[4] - {3: 16 / 9, 2: 2 / 3}[n]) < 0.01


def hold_full_photos(page, held):
    """Hold every request for a full-size Istanbul photo (not a thumbnail) until the test releases it."""
    def handler(route):
        if "/thumb/" in route.request.url:
            route.continue_()
        else:
            held.append(route)
    page.route("**/assets/photos/istanbul/**", handler)


def vimg_src(page):
    return page.evaluate("document.getElementById('vimg').getAttribute('src')")


def test_slow_full_photo_shows_the_thumbnail_of_the_new_photo(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    held = []
    hold_full_photos(page, held)
    tile(page, 1).click()
    page.wait_for_timeout(200)
    for r in held:
        r.continue_()
    held.clear()
    page.wait_for_function("document.getElementById('vimg').getAttribute('src').indexOf('/thumb/') < 0")
    page.click("#vnext")  # photo 2: its full version is held
    assert page.inner_text("#vcount") == "2 / 10"
    assert page.inner_text("#vcap b") == CAPTION
    page.wait_for_timeout(300)
    assert held, "the full photo was requested"
    assert "/thumb/" in vimg_src(page) and "02.jpg" in vimg_src(page)
    # the thumbnail is scaled up to the size the full photo will have
    size = page.evaluate("(() => {const r = document.getElementById('vimg').getBoundingClientRect(); return [r.width, r.height]})()")
    assert size[1] > 480 or size[1] > 0.9 * min(600, 0.78 * 900) - 5
    assert abs(size[0] / size[1] - 2 / 3) < 0.01
    for r in held:
        r.continue_()
    page.wait_for_function("document.getElementById('vimg').getAttribute('src').indexOf('/thumb/') < 0")
    assert "02.jpg" in vimg_src(page)


def release(routes):
    for r in routes:
        try:
            r.continue_()
        except Exception:  # the page already cancelled this request
            pass


def test_a_photo_opened_again_before_the_close_event_is_not_mixed_up(base_url_full, open_page):
    # as with Enter held down, which opens and closes in turn: the event of the first closing comes when the next photo is open already, and must not stop its full version
    # from loading, nor forget where the focus has to go
    page = open_page(base_url_full + "/photos/", init_script=LATE % 2)
    held = []
    hold_full_photos(page, held)
    page.evaluate("""() => { const t = document.querySelectorAll('button.tile'), close = document.getElementById('vclose'); window.__events = 0;
      document.getElementById('viewer').addEventListener('close', () => { window.__events++; }); t[1].click(); close.click(); t[2].click(); }""")
    page.wait_for_function("window.__events === 1")
    assert page.evaluate("document.getElementById('viewer').open")
    release(held)
    page.wait_for_function("document.getElementById('vimg').getAttribute('src').indexOf('/thumb/') < 0")
    assert "/03" in vimg_src(page)
    page.click("#vclose")
    page.wait_for_function("window.__events === 2")
    assert page.evaluate("document.activeElement === document.querySelectorAll('button.tile')[2]")
    assert page.errors == []


def test_quick_arrows_end_on_the_right_photo(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    held = []
    hold_full_photos(page, held)
    tile(page, 1).click()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    assert page.inner_text("#vcount") == "4 / 10"
    page.wait_for_timeout(500)
    assert [r.request.url.rsplit("/", 1)[1] for r in held][-1] == "04.jpg"
    release(reversed(held))  # the newest first, then the older ones
    page.wait_for_function("document.getElementById('vimg').getAttribute('src').indexOf('/thumb/') < 0")
    page.wait_for_timeout(300)
    assert "04.jpg" in vimg_src(page)


def test_paused_photo_arriving_late_does_not_replace_the_new_one(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    held = []
    hold_full_photos(page, held)
    tile(page, 1).click()
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(400)  # photo 2's full file is requested and held
    page.keyboard.press("ArrowRight")  # photo 3
    page.wait_for_timeout(50)
    release(held)
    page.wait_for_timeout(100)
    assert page.inner_text("#vcount") == "3 / 10"
    assert "03" in vimg_src(page) and "/thumb/" in vimg_src(page)


def test_failed_full_photo_keeps_the_thumbnail(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    page.route("**/assets/photos/istanbul/02.jpg", lambda r: r.abort())
    tile(page, 1).click()
    page.click("#vnext")
    page.wait_for_timeout(400)
    assert page.inner_text("#vcount") == "2 / 10"
    assert "/thumb/" in vimg_src(page)
    assert page.evaluate("document.getElementById('vimg').naturalWidth") > 0


def test_themes_and_empty_page(base_url_full, base_url_empty, open_page):
    for scheme in ("dark", "light"):
        page = open_page(base_url_full + "/photos/", color_scheme=scheme)
        assert page.evaluate("getComputedStyle(document.querySelector('.tile')).borderRadius") == "6px"
    page = open_page(base_url_empty + "/photos/")
    assert page.locator(".empty").inner_text().split() == "No photos yet. The first album is on its way.".split()
    assert page.locator("#albums button").count() == 0
    assert page.errors == []


def watch_full_requests(page):
    """Record requests for full-size Istanbul photos (not thumbnails); return (urls, failed)."""
    urls, failed = [], []
    page.on("request", lambda r: urls.append(r.url) if "/assets/photos/istanbul/" in r.url and "/thumb/" not in r.url else None)
    page.on("requestfailed", lambda r: failed.append(r.url) if "/assets/photos/istanbul/" in r.url and "/thumb/" not in r.url else None)
    return urls, failed


def test_quick_paging_downloads_only_the_first_and_last_full_photo(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    urls, _ = watch_full_requests(page)
    tile(page, 1).click()
    for _ in range(5):
        page.keyboard.press("ArrowRight")
    assert page.inner_text("#vcount") == "6 / 10"
    page.wait_for_function("document.getElementById('vimg').getAttribute('src').indexOf('/thumb/') < 0")
    page.wait_for_timeout(300)
    names = [u.rsplit("/", 1)[1] for u in urls]
    assert len(names) == 2 and names[0].startswith("01") and names[1] == "06.jpg", names
    assert "06.jpg" in vimg_src(page)


def test_closing_right_after_paging_starts_no_full_request(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    urls, _ = watch_full_requests(page)
    tile(page, 1).click()
    page.wait_for_timeout(300)
    before = len(urls)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    assert len(urls) == before


def test_full_load_in_flight_is_aborted_when_the_viewer_moves_on(base_url_full, open_page):
    page = open_page(base_url_full + "/photos/")
    held = []
    page.route("**/assets/photos/istanbul/**", lambda r: r.continue_() if "/thumb/" in r.request.url else held.append(r))
    failed = []
    page.on("requestfailed", lambda r: failed.append(r.url) if "/thumb/" not in r.url else None)
    tile(page, 1).click()
    page.wait_for_timeout(300)
    assert held  # photo 1's full file is requested and still in flight
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(500)
    assert any("01" in u for u in failed), failed
