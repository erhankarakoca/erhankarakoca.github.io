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
    boxes = page.evaluate(
        "[...document.querySelectorAll('.contact a')].map(a=>{const r=a.getBoundingClientRect();return [r.left,r.right]})")
    grid = page.evaluate(
        "(()=>{const r=document.querySelector('.contact').getBoundingClientRect();return [r.left,r.right]})()")
    assert abs(boxes[0][0] - grid[0]) < 1 and abs(boxes[0][1] - grid[1]) < 1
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


@pytest.mark.parametrize("width", [1280, 837, 360])
def test_contact_cards_fit(base_url_empty, open_page, width):
    page = open_page(base_url_empty + "/about/", width=width)
    assert page.evaluate(CHECK_CARDS) == []
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_five_in_a_row_on_desktop(base_url_empty, open_page):
    page = open_page(base_url_empty + "/about/", width=1280)
    tops = page.evaluate("[...document.querySelectorAll('.contact a')].map(a=>Math.round(a.getBoundingClientRect().top))")
    assert len(set(tops[:5])) <= 1  # a sixth card starts the next row


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_sections_visible_after_scroll_and_reduced_motion(base_url_empty, open_page, scheme):
    page = open_page(base_url_empty + "/about/", color_scheme=scheme, reduced_motion=True)
    assert page.evaluate("getComputedStyle(document.querySelector('section.area')).opacity") == "1"
    assert page.errors == []
