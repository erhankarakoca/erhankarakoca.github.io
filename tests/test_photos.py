import shutil
from urllib.parse import unquote

from tests.conftest import _clean_copy, build, soup
from tools import prepare_photos as pp

EMPTY_TEXT = "No photos yet. The first album is on its way."
REPO = pp.Path(__file__).resolve().parent.parent


def squash(node):
    return " ".join(node.get_text(" ").split())


def test_albums(site_full):
    s = soup(site_full, "/photos/")
    sections = s.select("#gallery section.album")
    assert [x.select_one("h2").get_text() for x in sections] == ["Istanbul", "Album B"]
    assert squash(sections[0].select_one(".where")) == "Istanbul, Türkiye · November 2026 · 7 photos"
    assert squash(sections[1].select_one(".where")) == "Place, country · August 2026 · 3 photos"
    imgs = sections[0].select("img")
    assert imgs[2]["alt"] == "Istanbul, photo 3 of 7"
    assert sections[1].select("img")[0]["alt"] == "Album B, photo 1 of 3"
    for img in s.select("#gallery img"):
        assert img["width"].isdigit() and img["height"].isdigit()
        assert img["loading"] == "lazy" and img["decoding"] == "async"
    tile = sections[0].select_one("button.tile")
    assert tile["type"] == "button"
    assert abs(float(tile["style"].split("--r:")[1].rstrip(";")) - 1.5) < 0.001
    assert [squash(b) for b in s.select("#albums button")] == ["All 10", "Istanbul 7", "Album B 3"]
    assert not s.select_one(".empty")


def test_urls_are_escaped_and_files_exist(site_full):
    s = soup(site_full, "/photos/")
    for img in s.select("#gallery img"):
        for url in (img["src"], img["data-full"]):
            assert url.startswith("/assets/photos/")
            assert " " not in url and "#" not in url.split("/")[-1]
            assert (site_full / unquote(url).lstrip("/")).is_file(), url
    assert "/thumb/" in s.select_one("#gallery img")["src"]
    assert "/thumb/" not in s.select_one("#gallery img")["data-full"]
    odd = [i for i in s.select("#gallery img") if "%23" in i["src"]]
    assert len(odd) == 1 and "%25" in odd[0]["src"] and "%26" in odd[0]["src"]


def test_caption_is_escaped(site_full):
    html = (site_full / "photos" / "index.html").read_text(encoding="utf-8")
    assert "<b>& more</b>" not in html
    s = soup(site_full, "/photos/")
    assert s.select("#gallery button.tile")[1]["data-caption"] == 'A "caption" <b>& more</b>'


def test_page_loads_its_own_css_and_js(site_full):
    s = soup(site_full, "/photos/")
    assert s.select_one('link[href="/assets/css/photos.css"]')
    assert s.select_one('script[src="/assets/js/photos.js"]')
    assert s.select_one("dialog#viewer")


def test_albums_in_html_without_js(site_full):
    html = (site_full / "photos" / "index.html").read_text(encoding="utf-8")
    assert "Istanbul" in html and "Album B" in html
    assert len(soup(site_full, "/photos/").select("#gallery img")) == 10


def test_empty_state(site_empty):
    s = soup(site_empty, "/photos/")
    assert squash(s.select_one(".empty")) == EMPTY_TEXT
    assert not s.select("#albums button") and not s.select("#gallery img")


def test_hand_edited_albums(tmp_path):
    """No caption or place, an empty photos list, both date forms, unordered albums, special characters."""
    src = _clean_copy(tmp_path / "src")
    (src / "_data" / "albums.yml").write_text('''
- id: old
  title: "Old & \\"quoted\\" <i>"
  place: ""
  date: 2025-03-09
  photos:
    - {file: "ö ş.jpg", w: 300, h: 200}
- id: empty
  title: "Empty one"
  date: 2027-01
  photos: []
- id: nophotos
  title: "No photos key"
  date: 2027-02
- id: new
  title: "Newest"
  place: "Somewhere"
  date: 2026-11
  photos:
    - {file: "a.jpg", w: 300, h: 200}
    - {file: "bad.jpg", w: 0, h: 0}
    - {file: "b.jpg", w: 200, h: 300, caption: "Cap"}
''', encoding="utf-8")
    s = soup(build(src, tmp_path / "site"), "/photos/")
    secs = s.select("#gallery section.album")
    assert [x.select_one("h2").get_text() for x in secs] == ["Newest", 'Old & "quoted" <i>']
    assert squash(secs[0].select_one(".where")) == "Somewhere · November 2026 · 2 photos"
    assert squash(secs[1].select_one(".where")) == "March 2025 · 1 photo"
    assert [squash(b) for b in s.select("#albums button")] == ["All 3", "Newest 2", 'Old & "quoted" <i> 1']
    assert secs[1].select_one("img")["alt"] == 'Old & "quoted" <i>, photo 1 of 1'
    assert not s.select_one(".empty")


def test_albums_yml_header_survives_prepare_album(tmp_path):
    src = tmp_path / "src"
    (src / "_data").mkdir(parents=True)
    shutil.copy(REPO / "_data" / "albums.yml", src / "_data" / "albums.yml")
    from tests.photo_helpers import make_scene_jpeg
    pics = tmp_path / "pics"
    pics.mkdir()
    make_scene_jpeg(pics / "x.jpg", (300, 200))
    # the file may hold real albums, older or newer than this one
    header, _ = pp._split_header((src / "_data" / "albums.yml").read_text(encoding="utf-8"))
    _, before = pp._load_albums(src / "_data" / "albums.yml")
    assert "tools/prepare_photos.py" in header and "originals" in header
    pp.prepare_album(pics, src, "header-test", "T", "P", "2026-01")
    after = (src / "_data" / "albums.yml").read_text(encoding="utf-8")
    assert after.startswith(header)
    assert {a["id"] for a in pp._load_albums(src / "_data" / "albums.yml")[1]} == {a["id"] for a in before} | {"header-test"}


def test_nothing_tells_the_reader_to_run_prepare_photos_with_system_python():
    """The system python3 has no Pillow or PyYAML; the venv's python must be named."""
    for folder in ("tools", "_data"):
        for path in (REPO / folder).rglob("*"):
            if path.is_file() and path.suffix in {".py", ".yml", ".md"}:
                assert "python3 tools/prepare_photos.py" not in path.read_text(encoding="utf-8"), path
    assert ".venv/bin/python tools/prepare_photos.py" in (REPO / "_data" / "albums.yml").read_text(encoding="utf-8")
