import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest
import yaml
from PIL import Image

from tests.conftest import _clean_copy, build
from tests.photo_helpers import GPS_XMP, make_gps_jpeg, make_plain_jpeg, srgb_profile
from tools import prepare_photos as pp

REPO = Path(__file__).resolve().parent.parent


def run_one(src: Path, tmp_path: Path):
    full, thumb = tmp_path / "full", tmp_path / "full" / "thumb"
    full.mkdir(exist_ok=True)
    thumb.mkdir(exist_ok=True)
    return pp.prepare_photo(src, full, thumb), full, thumb


def album(site: Path, **kw):
    kw.setdefault("title", "Istanbul")
    kw.setdefault("place", "Istanbul, Türkiye")
    kw.setdefault("date", "2026-11")
    return pp.prepare_album(kw.pop("src"), site, kw.pop("album_id", "istanbul"), kw["title"], kw["place"], kw["date"])


def albums(site: Path):
    return yaml.safe_load((site / "_data" / "albums.yml").read_text(encoding="utf-8"))


@pytest.fixture
def src(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    return d


@pytest.fixture
def site(tmp_path):
    d = tmp_path / "site"
    d.mkdir()
    return d


# ---- prepare_photo -------------------------------------------------------

def test_strips_metadata_and_gps(tmp_path):
    src = make_gps_jpeg(tmp_path / "a.jpg", size=(400, 300))
    entry, full, thumb = run_one(src, tmp_path)
    for path in (full / entry["file"], thumb / entry["file"]):
        with Image.open(path) as out:
            assert dict(out.getexif()) == {}
            assert "exif" not in out.info
            assert "comment" not in out.info
            assert "xmp" not in out.info
        raw = path.read_bytes()
        for needle in (b"Exif", b"GPS", b"SecretCamera", b"secret place", b"xmpmeta", b"ns.adobe.com"):
            assert needle not in raw, needle


def test_strips_gps_in_xmp_and_comment(tmp_path):
    src = make_gps_jpeg(tmp_path / "a.jpg", size=(400, 300), xmp=GPS_XMP, comment=b"lat 41.0")
    entry, full, thumb = run_one(src, tmp_path)
    raw = (full / entry["file"]).read_bytes() + (thumb / entry["file"]).read_bytes()
    assert b"GPSLatitude" not in raw and b"lat 41" not in raw


def test_sizes(tmp_path):
    big = make_gps_jpeg(tmp_path / "big.jpg")
    entry, full, thumb = run_one(big, tmp_path)
    assert entry == {"file": "big.jpg", "w": 1500, "h": 2000}
    assert Image.open(full / "big.jpg").size == (1500, 2000)
    assert Image.open(thumb / "big.jpg").size == (360, 480)
    small = make_plain_jpeg(tmp_path / "small.jpg")
    entry, full, thumb = run_one(small, tmp_path)
    assert entry == {"file": "small.jpg", "w": 1200, "h": 800}
    assert Image.open(full / "small.jpg").size == (1200, 800)
    assert Image.open(thumb / "small.jpg").size == (720, 480)


def test_rotated_photo_comes_out_upright(tmp_path):
    src = make_gps_jpeg(tmp_path / "r.jpg", size=(400, 300), orientation=6)
    entry, full, _ = run_one(src, tmp_path)
    out = Image.open(full / entry["file"]).convert("RGB")
    assert out.size == (300, 400)
    # orientation 6 turns the top-left block to the top-right
    assert out.getpixel((280, 20))[2] > 150 and out.getpixel((20, 380))[2] < 100


def test_never_upscales_the_thumbnail(tmp_path):
    src = make_plain_jpeg(tmp_path / "tiny.jpg", size=(300, 200))
    entry, full, thumb = run_one(src, tmp_path)
    assert Image.open(full / "tiny.jpg").size == (300, 200)
    assert Image.open(thumb / "tiny.jpg").size == (300, 200)


def test_saved_as_progressive_jpeg(tmp_path):
    entry, full, _ = run_one(make_plain_jpeg(tmp_path / "p.jpg"), tmp_path)
    img = Image.open(full / entry["file"])
    assert img.format == "JPEG" and img.info.get("progressive")


def test_icc_profile_kept_for_rgb(tmp_path):
    src = tmp_path / "c.jpg"
    Image.new("RGB", (100, 80)).save(src, icc_profile=srgb_profile())
    entry, full, thumb = run_one(src, tmp_path)
    assert Image.open(full / "c.jpg").info["icc_profile"] == srgb_profile()
    assert Image.open(thumb / "c.jpg").info["icc_profile"] == srgb_profile()


def test_icc_profile_dropped_for_other_modes(tmp_path):
    src = tmp_path / "k.jpg"
    Image.new("CMYK", (100, 80), (0, 0, 0, 0)).save(src, icc_profile=srgb_profile())
    entry, full, thumb = run_one(src, tmp_path)
    for path in (full / "k.jpg", thumb / "k.jpg"):
        out = Image.open(path)
        assert out.mode == "RGB" and "icc_profile" not in out.info


@pytest.mark.parametrize("mode,fill", [("L", 128), ("P", 3), ("I;16", 40000), ("LA", (128, 255)), ("RGBA", (10, 20, 30, 255))])
def test_other_modes_become_rgb(tmp_path, mode, fill):
    src = tmp_path / "m.png"
    Image.new(mode, (60, 40), fill).save(src)
    entry, full, _ = run_one(src, tmp_path)
    assert Image.open(full / entry["file"]).mode == "RGB"


def test_16_bit_is_scaled_not_clipped(tmp_path):
    src = tmp_path / "w.png"
    Image.new("I;16", (20, 20), 32768).save(src)
    entry, full, _ = run_one(src, tmp_path)
    assert 120 <= Image.open(full / entry["file"]).getpixel((5, 5))[0] <= 136


def test_transparency_is_flattened_on_white(tmp_path):
    src = tmp_path / "t.png"
    Image.new("RGBA", (40, 40), (0, 0, 0, 0)).save(src)
    entry, full, _ = run_one(src, tmp_path)
    assert Image.open(full / entry["file"]).getpixel((5, 5)) == (255, 255, 255)


def test_palette_transparency_is_flattened_on_white(tmp_path):
    src = tmp_path / "pt.png"
    Image.new("P", (40, 40), 0).save(src, transparency=0)
    entry, full, _ = run_one(src, tmp_path)
    assert Image.open(full / entry["file"]).getpixel((5, 5)) == (255, 255, 255)


def test_webp_is_converted(tmp_path):
    src = tmp_path / "w.webp"
    Image.new("RGB", (60, 40), (10, 200, 10)).save(src)
    entry, full, _ = run_one(src, tmp_path)
    assert entry["file"] == "w.jpg" and Image.open(full / "w.jpg").format == "JPEG"


def test_output_name_is_nfc(tmp_path):
    nfd = unicodedata.normalize("NFD", "İstanbul-şğü.jpg")
    assert nfd != unicodedata.normalize("NFC", nfd)
    src = make_plain_jpeg(tmp_path / nfd, size=(100, 80))
    entry, full, thumb = run_one(src, tmp_path)
    assert entry["file"] == unicodedata.normalize("NFC", "İstanbul-şğü.jpg")
    assert [p.name for p in full.glob("*.jpg")] == [entry["file"]]
    assert [p.name for p in thumb.glob("*.jpg")] == [entry["file"]]


def test_unreadable_photo_raises_and_leaves_no_files(tmp_path):
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"not an image at all")
    full, thumb = tmp_path / "f", tmp_path / "f" / "thumb"
    full.mkdir()
    thumb.mkdir()
    with pytest.raises(Exception):
        pp.prepare_photo(bad, full, thumb)
    assert list(full.iterdir()) == [thumb] and list(thumb.iterdir()) == []


# ---- prepare_album -------------------------------------------------------

def test_updates_albums_yml(src, site, capsys):
    make_gps_jpeg(src / "b.jpg", size=(400, 300))
    make_plain_jpeg(src / "a.jpg")
    added = album(site, src=src)
    assert added == [{"file": "a.jpg", "w": 1200, "h": 800}, {"file": "b.jpg", "w": 300, "h": 400}]
    data = albums(site)
    assert data == [{"id": "istanbul", "title": "Istanbul", "place": "Istanbul, Türkiye", "date": "2026-11",
                     "photos": [{"file": "a.jpg", "w": 1200, "h": 800}, {"file": "b.jpg", "w": 300, "h": 400}]}]
    assert (site / "assets/photos/istanbul/a.jpg").exists()
    assert (site / "assets/photos/istanbul/thumb/b.jpg").exists()
    text = (site / "_data/albums.yml").read_text(encoding="utf-8")
    assert "Türkiye" in text and "\\u" not in text

    # a caption added by hand survives, and a re-run changes nothing
    data[0]["photos"][0]["caption"] = "Galata at dusk"
    (site / "_data/albums.yml").write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    before = (site / "_data/albums.yml").read_bytes()
    assert album(site, src=src) == []
    assert (site / "_data/albums.yml").read_bytes() == before
    assert albums(site)[0]["photos"][0]["caption"] == "Galata at dusk"
    # camera names repeat, so it says what to do when it is another photo
    assert "skipped (already in album; rename it if it is a different photo): a.jpg" in capsys.readouterr().out


def test_second_run_adds_only_new_photos_in_filename_order(src, site):
    make_plain_jpeg(src / "b.jpg")
    album(site, src=src)
    make_plain_jpeg(src / "a.jpg")
    make_plain_jpeg(src / "c.jpg")
    assert [e["file"] for e in album(site, src=src)] == ["a.jpg", "c.jpg"]
    assert [e["file"] for e in albums(site)[0]["photos"]] == ["b.jpg", "a.jpg", "c.jpg"]


def test_new_album_needs_title_place_and_date(src, site):
    make_plain_jpeg(src / "a.jpg")
    for kw in ({"date": None}, {"title": None}, {"place": None}, {"date": "2026-13"}, {"date": "Nov 2026"}, {"title": ""}):
        with pytest.raises(ValueError):
            album(site, src=src, **kw)
    assert not (site / "_data/albums.yml").exists()
    assert not (site / "assets").exists()


def test_existing_album_needs_no_details(src, site):
    make_plain_jpeg(src / "a.jpg")
    album(site, src=src)
    make_plain_jpeg(src / "b.jpg")
    added = pp.prepare_album(src, site, "istanbul", None, None, None)
    assert [e["file"] for e in added] == ["b.jpg"]
    assert albums(site)[0]["title"] == "Istanbul"


@pytest.mark.parametrize("bad", ["", "Istanbul", "-x", "a b", "a/b", "../x", "ist_anbul", "şehir"])
def test_album_id_is_checked(src, site, bad):
    make_plain_jpeg(src / "a.jpg")
    with pytest.raises(ValueError):
        album(site, src=src, album_id=bad)
    assert not (site / "assets").exists()


def test_albums_sorted_newest_first(src, site):
    make_plain_jpeg(src / "a.jpg")
    album(site, src=src, album_id="old", date="2025-03")
    album(site, src=src, album_id="new", date="2026-11")
    album(site, src=src, album_id="mid", date="2026-01")
    assert [a["id"] for a in albums(site)] == ["new", "mid", "old"]


def test_heic_is_skipped(src, site, capsys):
    (src / "IMG_0001.HEIC").write_bytes(b"\x00\x00\x00\x18ftypheic")
    make_plain_jpeg(src / "IMG_0002.jpg")
    added = album(site, src=src)
    out = capsys.readouterr().out
    assert "skipped (unsupported format, export as JPEG first): IMG_0001.HEIC" in out
    assert [e["file"] for e in added] == ["IMG_0002.jpg"]
    assert not list((site / "assets").rglob("*HEIC*")) and not list((site / "assets").rglob("*heic*"))


def test_extensions_are_case_insensitive_and_hidden_files_ignored(src, site, capsys):
    make_plain_jpeg(src / "A.JPG")
    (src / ".DS_Store").write_bytes(b"x")
    (src / "._A.JPG").write_bytes(b"x")
    (src / ".hidden").mkdir()
    assert [e["file"] for e in album(site, src=src)] == ["A.jpg"]
    assert capsys.readouterr().out == ""


def test_same_output_name_is_skipped_with_message(src, site, capsys):
    Image.new("RGB", (50, 40), (255, 0, 0)).save(src / "a.png")
    make_plain_jpeg(src / "a.jpg")
    added = album(site, src=src)
    assert [e["file"] for e in added] == ["a.jpg"] and added[0]["w"] == 1200  # a.jpg sorts before a.png
    assert "skipped (same output name as a.jpg): a.png" in capsys.readouterr().out


def test_damaged_photo_is_skipped_others_processed(src, site, capsys):
    (src / "a.jpg").write_bytes(b"garbage")
    make_plain_jpeg(src / "b.jpg")
    added = album(site, src=src)
    assert [e["file"] for e in added] == ["b.jpg"]
    assert "skipped (cannot read image): a.jpg" in capsys.readouterr().out
    assert not (site / "assets/photos/istanbul/a.jpg").exists()


def test_source_folder_is_untouched(src, site):
    make_gps_jpeg(src / "a.jpg", size=(400, 300))
    before = {p.name: p.read_bytes() for p in src.iterdir()}
    album(site, src=src)
    album(site, src=src)
    assert {p.name: p.read_bytes() for p in src.iterdir()} == before


def test_nfd_names_are_not_added_twice(src, site):
    nfd = unicodedata.normalize("NFD", "şğü.jpg")
    make_plain_jpeg(src / nfd, size=(100, 80))
    album(site, src=src)
    assert album(site, src=src) == []
    assert [e["file"] for e in albums(site)[0]["photos"]] == [unicodedata.normalize("NFC", "şğü.jpg")]


@pytest.mark.parametrize("content", [None, "", "[]\n", "# only a comment\n", "# c\n\n[]\n"])
def test_works_when_albums_file_is_missing_empty_or_list(src, site, content):
    make_plain_jpeg(src / "a.jpg")
    if content is not None:
        (site / "_data").mkdir()
        (site / "_data/albums.yml").write_text(content)
    assert len(album(site, src=src)) == 1
    assert len(albums(site)) == 1


def test_keeps_header_comments_and_unknown_fields(src, site):
    (site / "_data").mkdir()
    header = "# Albums for the Photos page.\n#\n# Edit captions by hand.\n\n"
    (site / "_data/albums.yml").write_text(header + """\
- id: istanbul
  title: "İstanbul"
  place: "İstanbul, Türkiye"
  date: 2026-11
  cover: z.jpg
  photos:
    - file: z.jpg
      w: 10
      h: 20
      caption: "Çay"
    - file: y.jpg
      w: 30
      h: 40
""", encoding="utf-8")
    make_plain_jpeg(src / "a.jpg")
    album(site, src=src)
    text = (site / "_data/albums.yml").read_text(encoding="utf-8")
    assert text.startswith(header)
    data = albums(site)[0]
    assert data["cover"] == "z.jpg" and data["title"] == "İstanbul"
    assert [p["file"] for p in data["photos"]] == ["z.jpg", "y.jpg", "a.jpg"]  # hand order kept, new at the end
    assert data["photos"][0]["caption"] == "Çay"
    assert "Çay" in text and "İstanbul" in text


def test_invalid_yaml_stops_and_changes_nothing(src, site):
    (site / "_data").mkdir()
    bad = "- id: x\n  title: [unclosed\n"
    (site / "_data/albums.yml").write_text(bad)
    make_plain_jpeg(src / "a.jpg")
    with pytest.raises(ValueError, match="albums.yml"):
        album(site, src=src)
    assert (site / "_data/albums.yml").read_text() == bad
    assert not (site / "assets").exists()


@pytest.mark.parametrize("content", ["title: not a list\n", "- just a string\n", "- id: x\n  photos: nope\n"])
def test_wrong_shape_stops_and_changes_nothing(src, site, content):
    (site / "_data").mkdir()
    (site / "_data/albums.yml").write_text(content)
    make_plain_jpeg(src / "a.jpg")
    with pytest.raises(ValueError, match="albums.yml"):
        pp.prepare_album(src, site, "x", "T", "P", "2026-01")
    assert (site / "_data/albums.yml").read_text() == content
    assert not (site / "assets").exists()


def test_missing_source_folder_raises(site, tmp_path):
    with pytest.raises(ValueError):
        album(site, src=tmp_path / "nope")


# ---- command line --------------------------------------------------------

def cli(*args, cwd):
    return subprocess.run([sys.executable, str(REPO / "tools/prepare_photos.py"), *map(str, args),
                           "--site-root", str(cwd)], capture_output=True, text=True)


def test_cli_exit_codes(src, site):
    (site / "_data").mkdir()
    make_gps_jpeg(src / "a.jpg", size=(400, 300))
    (src / "x.heic").write_bytes(b"x")
    first = cli(src, "--album", "trip", "--title", "Trip", "--place", "Here", "--date", "2026-05", cwd=site)
    assert first.returncode == 0, first.stderr
    assert "skipped (unsupported format, export as JPEG first): x.heic" in first.stdout
    assert (site / "assets/photos/trip/a.jpg").exists()
    again = cli(src, "--album", "trip", cwd=site)
    assert again.returncode == 2
    empty = src.parent / "empty"
    empty.mkdir()
    assert cli(empty, "--album", "trip", cwd=site).returncode == 2


def test_cli_reports_errors_without_traceback(src, site):
    make_plain_jpeg(src / "a.jpg")
    result = cli(src, "--album", "new", cwd=site)  # new album, no details
    assert result.returncode == 1 and "Traceback" not in result.stderr and "title" in result.stderr
    assert not (site / "assets").exists()


# ---- fix round 1 -------------------------------------------------------------

def test_source_inside_assets_is_refused_and_untouched(site):
    folder = site / "assets" / "photos" / "istanbul"
    folder.mkdir(parents=True)
    original = make_gps_jpeg(folder / "a.jpg")
    before = original.read_bytes()
    for src in (folder, site / "assets", folder / "thumb"):
        src.mkdir(exist_ok=True)
        with pytest.raises(ValueError, match="assets"):
            album(site, src=src)
    assert original.read_bytes() == before
    assert not (site / "_data").exists()


def test_source_inside_assets_through_a_symlink_is_refused(site, tmp_path):
    (site / "assets").mkdir()
    real = site / "assets" / "inbox"
    real.mkdir()
    make_plain_jpeg(real / "a.jpg")
    link = tmp_path / "link"
    link.symlink_to(real)
    with pytest.raises(ValueError, match="assets"):
        album(site, src=link)


def test_source_next_to_assets_is_fine(src, site):
    (site / "assets").mkdir()
    make_plain_jpeg(src / "a.jpg")
    assert len(album(site, src=src)) == 1


@pytest.mark.parametrize("stem,out", [("_DSC0123", "DSC0123"), ("#1", "1"), ("~tmp", "tmp"), ("__a_b", "a_b"),
                                      ("_#~.x", "x"), ("___", "photo"), ("a_b", "a_b")])
def test_output_name_never_starts_with_a_character_jekyll_drops(tmp_path, stem, out):
    src = make_plain_jpeg(tmp_path / f"{stem}.jpg", size=(100, 80))
    entry, full, thumb = run_one(src, tmp_path)
    assert entry["file"] == out + ".jpg"
    assert (full / entry["file"]).exists() and (thumb / entry["file"]).exists()


def test_underscore_name_is_listed_under_the_published_name(src, site, capsys):
    make_plain_jpeg(src / "_DSC0123.JPG")
    make_plain_jpeg(src / "DSC0123.jpg")
    added = album(site, src=src)
    assert [e["file"] for e in added] == ["DSC0123.jpg"]
    assert "same output name" in capsys.readouterr().out
    assert album(site, src=src) == []  # a second run knows the name


def test_underscore_photo_ends_up_in_the_built_site(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    src = tmp_path / "in"
    src.mkdir()
    make_plain_jpeg(src / "_DSC0123.JPG", size=(300, 200))
    work = _clean_copy(root / "src")
    album(work, src=src)
    built = build(work, root / "site")
    name = albums(work)[0]["photos"][0]["file"]
    assert (built / "assets/photos/istanbul" / name).exists()
    assert (built / "assets/photos/istanbul/thumb" / name).exists()


@pytest.mark.parametrize("mode,kw,fill", [("RGB", {"transparency": (10, 20, 30)}, (10, 20, 30)),
                                          ("L", {"transparency": 7}, 7)])
def test_png_with_trns_chunk_is_flattened_on_white(tmp_path, mode, kw, fill):
    src = tmp_path / "t.png"
    Image.new(mode, (40, 40), fill).save(src, **kw)
    assert Image.open(src).has_transparency_data
    entry, full, _ = run_one(src, tmp_path)
    assert Image.open(full / entry["file"]).getpixel((5, 5)) == (255, 255, 255)


# ---- fix round 2: the originals guard compares identity, not text ---------------

def case_insensitive(folder: Path) -> bool:
    probe = folder / "CaseProbe"
    probe.write_text("x")
    try:
        return (folder / "caseprobe").exists()
    finally:
        probe.unlink()


def test_source_given_in_other_letter_case_is_refused(tmp_path):
    if not case_insensitive(tmp_path):
        pytest.skip("case-sensitive disk")
    site = tmp_path / "Site"
    folder = site / "assets" / "photos" / "orig"
    folder.mkdir(parents=True)
    original = make_gps_jpeg(folder / "a.jpg")
    before = original.read_bytes()
    for text in ("SITE/ASSETS/Photos/orig", "site/assets/photos/ORIG", "SITE/assets"):
        with pytest.raises(ValueError, match="assets"):
            pp.prepare_album(tmp_path / text, site, "orig", "T", "P", "2026-01")
    assert original.read_bytes() == before


def test_source_reached_through_a_symlinked_parent_is_refused(tmp_path):
    site = tmp_path / "site"
    folder = site / "assets" / "inbox"
    folder.mkdir(parents=True)
    make_plain_jpeg(folder / "a.jpg")
    (tmp_path / "shortcut").symlink_to(site, target_is_directory=True)
    with pytest.raises(ValueError, match="assets"):
        album(site, src=tmp_path / "shortcut" / "assets" / "inbox")


def test_source_that_is_the_output_folder_behind_a_symlinked_photos_folder(tmp_path):
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    elsewhere = tmp_path / "elsewhere"
    (elsewhere / "orig" / "thumb").mkdir(parents=True)
    (site / "assets" / "photos").symlink_to(elsewhere, target_is_directory=True)
    original = make_gps_jpeg(elsewhere / "orig" / "a.jpg")
    before = original.read_bytes()
    for src in (elsewhere / "orig", elsewhere / "orig" / "thumb", site / "assets" / "photos" / "orig"):
        with pytest.raises(ValueError):
            pp.prepare_album(src, site, "orig", "T", "P", "2026-01")
    assert original.read_bytes() == before
    assert not (site / "_data").exists()


def test_other_folders_beside_the_site_are_fine(tmp_path):
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    src = tmp_path / "site-originals"
    src.mkdir()
    make_plain_jpeg(src / "a.jpg")
    assert len(album(site, src=src)) == 1


# ---- nothing is left out without a word, and a write error is not blamed on the photo ----------

def test_photos_in_subfolders_are_mentioned(src, site, capsys):
    make_plain_jpeg(src / "a.jpg")
    (src / "day 2").mkdir()
    make_plain_jpeg(src / "day 2" / "b.jpg")
    assert [e["file"] for e in album(site, src=src)] == ["a.jpg"]
    assert capsys.readouterr().out == "skipped (a folder: run the tool on it too, with the same --album): day 2\n"


def test_a_folder_that_cannot_be_written_stops_the_run(src, site, capsys):
    make_plain_jpeg(src / "a.jpg", size=(60, 40))
    out = site / "assets" / "photos" / "istanbul"
    out.mkdir(parents=True)
    out.chmod(0o500)
    try:
        with pytest.raises(pp.CannotWrite, match="Permission denied"):
            album(site, src=src)
    finally:
        out.chmod(0o700)
    assert "cannot read image" not in capsys.readouterr().out
    assert not (site / "_data").exists()


def test_a_full_disk_is_reported_as_such(src, site, monkeypatch, capsys):
    make_plain_jpeg(src / "a.jpg", size=(60, 40))
    make_plain_jpeg(src / "b.jpg", size=(60, 40))

    def no_space(self, *args, **kw):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Image.Image, "save", no_space)
    args = [str(src), "--album", "trip", "--title", "Trip", "--place", "Here", "--date", "2026-05", "--site-root", str(site)]
    assert pp.main(args) == 1
    captured = capsys.readouterr()
    assert "a.jpg: No space left on device" in captured.err and "nothing was added" in captured.err
    assert "cannot read image" not in captured.out
    monkeypatch.undo()
    assert pp.main(args) == 0   # with space again, the same command does it all
    assert [p["file"] for p in albums(site)[0]["photos"]] == ["a.jpg", "b.jpg"]


def test_a_list_that_cannot_be_written_is_reported_too(src, site, capsys):
    make_plain_jpeg(src / "a.jpg", size=(60, 40))
    (site / "_data").mkdir()
    (site / "_data" / "albums.yml").write_text("[]\n")
    (site / "_data").chmod(0o500)
    try:
        with pytest.raises(pp.CannotWrite, match="albums.yml: Permission denied"):
            album(site, src=src)
    finally:
        (site / "_data").chmod(0o700)
    assert (site / "_data" / "albums.yml").read_text() == "[]\n"
