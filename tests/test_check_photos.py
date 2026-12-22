import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from tests.photo_helpers import (GPS_XMP, PLAIN_XMP, gps_exif, itxt_xmp_chunk, jpeg_with_gps_jpeg_appended,
                                 jpeg_with_two_exif_blocks, make_gps_jpeg, make_plain_jpeg,
                                 mpo_with_gps_in_second_frame, png_chunk, png_with_chunks, raw_profile_chunk)
from tools import check_photos as cp

REPO = Path(__file__).resolve().parent.parent


def run(root, capsys):
    code = cp.main([str(root)])
    return code, capsys.readouterr().out


def test_check_photos(tmp_path, capsys):
    (tmp_path / "sub").mkdir()
    bad = make_gps_jpeg(tmp_path / "sub" / "bad.jpg", size=(40, 30))
    code, out = run(tmp_path, capsys)
    assert code == 1 and str(bad) in out

    clean = tmp_path / "clean"
    clean.mkdir()
    make_plain_jpeg(clean / "ok.jpg", size=(40, 30))
    code, out = run(clean, capsys)
    assert code == 0 and out == ""


def test_find_gps_returns_only_offending_files(tmp_path):
    make_plain_jpeg(tmp_path / "ok.jpg", size=(40, 30))
    bad = make_gps_jpeg(tmp_path / "bad.jpg", size=(40, 30))
    assert cp.find_gps(tmp_path) == [bad]


def test_gps_in_xmp_only_is_reported(tmp_path):
    bad = tmp_path / "x.jpg"
    Image.new("RGB", (20, 20)).save(bad, xmp=GPS_XMP)
    assert cp.find_gps(tmp_path) == [bad]


def test_non_gps_xmp_and_comment_are_fine(tmp_path):
    ok = tmp_path / "x.jpg"
    Image.new("RGB", (20, 20)).save(ok, xmp=PLAIN_XMP, comment=b"hello")
    assert cp.find_gps(tmp_path) == []


def test_gps_in_png_and_webp_is_reported(tmp_path):
    from tests.photo_helpers import gps_exif
    png, webp = tmp_path / "a.png", tmp_path / "a.webp"
    Image.new("RGB", (20, 20)).save(png, exif=gps_exif())
    Image.new("RGB", (20, 20)).save(webp, exif=gps_exif())
    assert sorted(cp.find_gps(tmp_path)) == [png, webp]


def test_gps_in_a_renamed_file_is_reported(tmp_path):
    odd = tmp_path / "photo.dat"
    make_gps_jpeg(odd, size=(40, 30))
    assert cp.find_gps(tmp_path) == [odd]


def test_unopenable_photo_files_are_reported(tmp_path):
    heic, broken = tmp_path / "a.heic", tmp_path / "b.jpg"
    heic.write_bytes(b"\x00\x00\x00\x18ftypheic")
    broken.write_bytes(b"not an image")
    assert sorted(cp.find_gps(tmp_path)) == [heic, broken]


def test_fonts_scripts_json_svg_and_other_text_are_ignored(tmp_path):
    for name, data in {"f.woff2": b"wOF2\x00", "a.js": b"var GPSLatitude=1", "d.json": b'{"GPSLatitude": 1}',
                       "m.svg": b"<svg/>", "s.css": b"a{}", ".DS_Store": b"\x00\x01", "notes.txt": b"x"}.items():
        (tmp_path / name).write_bytes(data)
    assert cp.find_gps(tmp_path) == []


def test_missing_folder_fails(tmp_path, capsys):
    assert cp.main([str(tmp_path / "nope")]) == 1
    with pytest.raises(FileNotFoundError):
        cp.find_gps(tmp_path / "nope")


def test_cli_exit_codes(tmp_path):
    make_plain_jpeg(tmp_path / "ok.jpg", size=(40, 30))
    script = str(REPO / "tools/check_photos.py")
    ok = subprocess.run([sys.executable, script, str(tmp_path)], capture_output=True, text=True)
    assert ok.returncode == 0
    bad = make_gps_jpeg(tmp_path / "bad.jpg", size=(40, 30))
    res = subprocess.run([sys.executable, script, str(tmp_path)], capture_output=True, text=True)
    assert res.returncode == 1 and str(bad) in res.stdout


# ---- fail closed: every file is accepted only when shown to be clean ---------

HEIC_BYTES = b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic\xff\xfe\xfd binary"


@pytest.mark.parametrize("name", ["a.hif", "a.heics", "a.cr3", "a.nef", "a.mov", "a.mp4", "a.bin", "heic-no-suffix"])
def test_unopenable_binary_files_with_any_suffix_are_reported(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(HEIC_BYTES)
    assert cp.find_gps(tmp_path) == [path]


@pytest.mark.parametrize("name", ["photo.jpg.bak", "photo.jfif", "photo", "photo.hif"])
def test_gps_jpeg_under_any_name_is_reported(tmp_path, name):
    path = make_gps_jpeg(tmp_path / name, size=(40, 30))
    assert cp.find_gps(tmp_path) == [path]


def test_clean_jpeg_under_odd_names_passes(tmp_path):
    for name in ("photo.jfif", "photo.jpg.bak", "photo"):
        make_plain_jpeg(tmp_path / name, size=(40, 30))
    assert cp.find_gps(tmp_path) == []


def test_text_files_pass_whatever_their_name(tmp_path):
    (tmp_path / "LICENSE").write_text("MIT License\nTürkiye ğ\n", encoding="utf-8")
    (tmp_path / ".gitkeep").write_bytes(b"")
    (tmp_path / "CNAME").write_text("example.org\n")
    (tmp_path / "notes.weird").write_text("plain text\n")
    assert cp.find_gps(tmp_path) == []


def test_xmp_sidecar_is_checked(tmp_path):
    bad, ok = tmp_path / "a.xmp", tmp_path / "b.xmp"
    bad.write_bytes(GPS_XMP)
    ok.write_bytes(PLAIN_XMP)
    assert cp.find_gps(tmp_path) == [bad]


def test_multi_picture_jpeg_with_gps_in_second_frame(tmp_path):
    path = mpo_with_gps_in_second_frame(tmp_path / "m.jpg")
    assert cp.find_gps(tmp_path) == [path]


def test_clean_jpeg_with_gps_jpeg_appended(tmp_path):
    path = jpeg_with_gps_jpeg_appended(tmp_path / "x.jpg")
    assert cp.find_gps(tmp_path) == [path]


def test_second_exif_block_with_gps(tmp_path):
    path = jpeg_with_two_exif_blocks(tmp_path / "x.jpg")
    assert cp.find_gps(tmp_path) == [path]


def test_unparsable_exif_block_is_reported(tmp_path):
    path = tmp_path / "x.jpg"
    make_plain_jpeg(path, size=(40, 30))
    data = path.read_bytes()
    broken = b"\xff\xe1\x00\x10Exif\x00\x00JUNKJUNKJUNK"
    path.write_bytes(data[:2] + broken + data[2:])
    assert cp.find_gps(tmp_path) == [path]


@pytest.mark.parametrize("spelling", [b'drone-dji:GpsLatitude="41.0"', b"<exif:gpslongitude>29</exif:gpslongitude>",
                                      b"GPSLATITUDE", b"<GPSPosition>41 29</GPSPosition>"])
def test_xmp_spelled_differently(tmp_path, spelling):
    path = tmp_path / "x.jpg"
    Image.new("RGB", (20, 20)).save(path, xmp=b"<x:xmpmeta>" + spelling + b"</x:xmpmeta>")
    assert cp.find_gps(tmp_path) == [path]


def test_png_exif_chunk_first_then_compressed_xmp_after_pixels(tmp_path):
    clean = Image.Exif()
    clean[0x010F] = "Camera"
    path = png_with_chunks(tmp_path / "x.png", [png_chunk(b"eXIf", clean.tobytes()[6:])], [itxt_xmp_chunk(GPS_XMP)])
    assert cp.find_gps(tmp_path) == [path]


def test_png_clean_with_same_chunks_passes(tmp_path):
    clean = Image.Exif()
    clean[0x010F] = "Camera"
    png_with_chunks(tmp_path / "x.png", [png_chunk(b"eXIf", clean.tobytes()[6:])], [itxt_xmp_chunk(PLAIN_XMP)])
    assert cp.find_gps(tmp_path) == []


def test_png_second_exif_chunk_with_gps(tmp_path):
    clean = Image.Exif()
    clean[0x010F] = "Camera"
    path = png_with_chunks(tmp_path / "x.png", [png_chunk(b"eXIf", clean.tobytes()[6:])],
                           [png_chunk(b"eXIf", gps_exif(None).tobytes()[6:])])
    assert cp.find_gps(tmp_path) == [path]


@pytest.mark.parametrize("kind,payload", [("exif", gps_exif(None).tobytes()),
                                          ("APP1", gps_exif(None).tobytes()),
                                          ("xmp", GPS_XMP)])
def test_png_imagemagick_hex_raw_profiles(tmp_path, kind, payload):
    path = png_with_chunks(tmp_path / "x.png", [raw_profile_chunk(kind, payload)])
    assert cp.find_gps(tmp_path) == [path]


def test_png_clean_raw_profile_passes(tmp_path):
    clean = Image.Exif()
    clean[0x010F] = "Camera"
    png_with_chunks(tmp_path / "x.png", [raw_profile_chunk("exif", clean.tobytes()), raw_profile_chunk("xmp", PLAIN_XMP)])
    assert cp.find_gps(tmp_path) == []


def test_truncated_image_is_reported(tmp_path):
    path = make_plain_jpeg(tmp_path / "x.jpg", size=(400, 300))
    path.write_bytes(path.read_bytes()[:-400])
    assert cp.find_gps(tmp_path) == [path]


def test_files_and_folders_on_the_command_line(tmp_path, capsys):
    good = tmp_path / "notes.md"
    good.write_text("hello")
    bad = make_gps_jpeg(tmp_path / "bad.jpg", size=(40, 30))
    ok = make_plain_jpeg(tmp_path / "ok.jpg", size=(40, 30))
    assert cp.main([str(good), str(ok)]) == 0
    assert cp.main([str(good), str(bad)]) == 1
    assert str(bad) in capsys.readouterr().out
    assert cp.find_gps(bad) == [bad] and cp.find_gps(ok) == []


def test_missing_path_is_an_error_but_others_are_still_checked(tmp_path, capsys):
    bad = make_gps_jpeg(tmp_path / "bad.jpg", size=(40, 30))
    assert cp.main([str(tmp_path / "nope"), str(bad)]) == 1
    captured = capsys.readouterr()
    assert "nope" in captured.err and str(bad) in captured.out
    assert cp.main([str(tmp_path / "nope")]) == 1


def test_a_built_site_passes(site_full):
    assert cp.find_gps(site_full) == []
