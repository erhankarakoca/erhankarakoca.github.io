import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest


def test_istanbul_clock(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/")
    text = page.inner_text("#clock")
    assert re.fullmatch(r"\d{2}:\d{2} local time", text)
    now = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%H:%M")
    # allow the minute to roll over between the page load and this check
    prev = datetime.fromtimestamp(datetime.now().timestamp() - 60, ZoneInfo("Europe/Istanbul")).strftime("%H:%M")
    assert text.split(" ")[0] in (now, prev)
    assert page.errors == []


def test_phone_layout(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/", width=375)
    if not page.query_selector(".contact a"):
        pytest.skip("About has no contact links")
    cols = page.evaluate(
        "getComputedStyle(document.querySelector('.contact')).gridTemplateColumns.split(' ').length")
    assert cols == 2
    # Email, if the owner gives one, has a row of its own. It is found by its label: its class is what gives it the row
    side = "(e)=>{const r=e.getBoundingClientRect();return [r.left,r.right]}"
    grid = page.locator(".contact").evaluate(side)
    for card in page.locator(".contact a", has=page.locator("b", has_text=re.compile("^Email$"))).all():
        left, right = card.evaluate(side)
        assert abs(left - grid[0]) < 1 and abs(right - grid[1]) < 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


CHECK_CARDS = """
[...document.querySelectorAll('.contact a')].map(a=>{
  const box=a.getBoundingClientRect();
  const problems=[];
  for(const el of a.children){
    if(el.scrollWidth>el.clientWidth) problems.push('clipped '+el.textContent);
    const range=document.createRange();range.selectNodeContents(el);
    for(const r of range.getClientRects()){
      if(r.right>box.right-1||r.left<box.left) problems.push('outside '+el.textContent);
    }
  }
  const b=a.querySelector('b');const range=document.createRange();range.selectNodeContents(b);
  const label=range.getBoundingClientRect();
  // the arrow is drawn 13px from the card's right edge and is about 13px wide
  if(label.right>box.right-26) problems.push('label under arrow '+b.textContent);
  return problems;
}).flat()
"""


@pytest.mark.parametrize("width", [1280, 837, 695, 640, 561, 402, 360])
def test_contact_cards_fit(base_url_empty, open_page, width):
    page = open_page(base_url_empty + "/about/", width=width)
    assert page.evaluate(CHECK_CARDS) == []
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


# values as long as real ones, whatever the page holds: a 33-character address, and an ORCID of the widest digits
REAL_CARDS = """() => { const values = { Email: 'firstname.lastname@example.edu.tr', GitHub: 'firstname-lastname', Scholar: 'Google Scholar', LinkedIn: 'in/firstname-lastname', ORCID: '0000-0000-0000-0000' };
  const box = document.querySelector('.contact'); if (!box) return false;
  box.innerHTML = Object.entries(values).map(([k, v]) => `<a${k === 'Email' ? ' class="wide"' : ''} href="#"><b>${k}</b><span>${v}</span></a>`).join(''); return true; }"""


@pytest.mark.parametrize("width", [1280, 1024, 900, 837, 640, 561, 560, 402, 375, 360])
def test_real_contact_values_stay_in_one_piece(base_url_empty, open_page, width):
    page = open_page(base_url_empty + "/about/", width=width)
    page.evaluate("document.fonts.ready.then(() => 1)")
    if not page.evaluate(REAL_CARDS):
        pytest.skip("About has no contact links")
    assert page.evaluate(CHECK_CARDS) == []
    lines = page.evaluate("""[...document.querySelectorAll('.contact a span')].map((s) => { const r = document.createRange(); r.selectNodeContents(s);
      return [s.textContent, new Set([...r.getClientRects()].map((q) => Math.round(q.top))).size]; })""")
    assert [text for text, n in lines if n > 1] == []
    # the five cards fill their rows: no hole, and Email is the wide one
    cards = page.evaluate("""(() => { const g = document.querySelector('.contact').getBoundingClientRect(); return [...document.querySelectorAll('.contact a')].map((a) => { const r = a.getBoundingClientRect();
      return [Math.round(r.top), r.left - g.left, g.right - r.right, r.width]; }); })()""")
    for top in {c[0] for c in cards}:
        row = [c for c in cards if c[0] == top]
        assert min(c[1] for c in row) < 1 and min(c[2] for c in row) < 1, row
    assert cards[0][3] > 1.9 * cards[1][3]


LOW = {"width": 375, "height": 320}   # a window so low that Education starts below it, however little About says


def education(page):
    section = page.locator("#education")
    if not section.count():
        pytest.skip("About has no education section")
    assert section.bounding_box()["y"] > LOW["height"]
    return section


def test_sections_fade_in_when_they_are_scrolled_to(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/", **LOW)
    section = education(page)
    page.wait_for_function("getComputedStyle(document.getElementById('education')).opacity === '0'")
    section.scroll_into_view_if_needed()
    page.wait_for_function("getComputedStyle(document.getElementById('education')).opacity === '1'")
    assert page.errors == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_sections_are_there_at_once_with_reduced_motion(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/about/", color_scheme=scheme, reduced_motion=True, **LOW)
    education(page)
    assert page.evaluate("(() => { const c = getComputedStyle(document.getElementById('education')); return [c.opacity, c.transform, c.transitionDuration]; })()") == ["1", "none", "0s"]
    assert page.errors == []


def test_a_degree_without_its_years_keeps_its_column(base_url_empty, open_page):
    # two degrees of the test's own: the owner may have deleted any line
    page = open_page(base_url_empty + "/about/")
    left = page.evaluate("""() => { const box = document.querySelector('.edu'), what = '<div class="what"><div class="deg">Degree, field</div></div>'; if (!box) return null;
      box.innerHTML = `<div class="row"><div class="yr">2020 – 2024</div>${what}</div><div class="row">${what}</div>`; return [...box.querySelectorAll('.deg')].map((d) => d.getBoundingClientRect().left); }""")
    if left is None:
        pytest.skip("About has no education section")
    assert left[0] == left[1] > 150


@pytest.mark.parametrize("width", [1280, 1024, 901, 900, 640, 375])
def test_the_photo_is_shown_whole_beside_the_text_or_above_it(base_url_empty, open_page, width):
    page = open_page(base_url_empty + "/about/", width=width)
    if not page.query_selector(".photo img"):
        pytest.skip("About has no photo")
    page.wait_for_function("document.querySelector('.photo img').complete")
    img, box, text = page.evaluate("""(() => { const i = document.querySelector('.photo img'), at = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
      return [[i.naturalWidth / i.naturalHeight, i.clientWidth / i.clientHeight], at(i), at(document.querySelector('.about .intro'))]; })()""")
    assert abs(img[0] - img[1]) < 0.02, "the photo is cropped or stretched"
    if width > 900:
        assert box[0] > text[2]
    else:
        assert box[3] < text[1]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    # without the photo the text has the whole width
    assert page.evaluate("(() => { document.querySelector('.photo').remove(); return getComputedStyle(document.querySelector('header.about')).gridTemplateColumns.split(' ').length; })()") == 1
