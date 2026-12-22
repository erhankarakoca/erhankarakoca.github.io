import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from tests.photo_helpers import GPS_XMP, PLAIN_XMP, make_gps_jpeg, make_plain_jpeg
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
