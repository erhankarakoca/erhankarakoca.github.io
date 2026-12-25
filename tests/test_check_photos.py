import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from tests.photo_helpers import (jpeg_with_app1, tiff_block,
                                 GPS_XMP, PLAIN_XMP, gps_exif, itxt_xmp_chunk, jpeg_with_gps_jpeg_appended,
                                 jpeg_with_two_exif_blocks, make_gps_jpeg, make_plain_jpeg, srgb_profile,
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
    for name in ("photo.jfif", "photo"):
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


def test_png_raw_profile_is_reported_even_when_clean(tmp_path):
    clean = Image.Exif()
    clean[0x010F] = "Camera"
    path = png_with_chunks(tmp_path / "x.png", [raw_profile_chunk("exif", clean.tobytes())])
    assert cp.find_gps(tmp_path) == [path]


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


# ---- new design: only files whose whole structure is known are accepted ----------

import io
import os
import shutil
import struct
import zlib

from PIL import PngImagePlugin

from tools import prepare_photos as pp


def reasons(root):
    return {p.name: r for p, r in cp.find_problems(root)}


def jpeg_bytes(**kw) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (3, 4, 5)).save(buf, "JPEG", **kw)
    return buf.getvalue()


def png_bytes(**kw) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), (3, 4, 5)).save(buf, "PNG", **kw)
    return buf.getvalue()


def webp_bytes(**kw) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), (3, 4, 5)).save(buf, "WEBP", **kw)
    return buf.getvalue()


GPS_PNG = lambda: png_bytes(exif=gps_exif(None))  # noqa: E731
GPS_WEBP = lambda: webp_bytes(exif=gps_exif(None))  # noqa: E731


def write(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def clean_exif() -> Image.Exif:
    exif = Image.Exif()
    exif[0x010F] = "Camera Co"
    exif[0x0110] = "Model 7"
    exif[0x0132] = "2026:11:02 10:00:00"
    exif[0x8769] = {0x9003: "2026:11:02 10:00:00", 0x829A: (1, 250), 0x8827: 200}
    return exif


@pytest.mark.parametrize("tail", [
    b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 8 + b"\xa9xyz+41.0085+028.9784/",  # a motion-photo clip
    b"\x00\x00\x00\x14ftypqt  moov",
    b"some other binary \xff\xfe\x01",
    b"text after the picture",
])
def test_data_after_the_end_of_a_jpeg_is_reported(tmp_path, tail):
    path = write(tmp_path, "x.jpg", jpeg_bytes() + tail)
    assert reasons(tmp_path) == {"x.jpg": "has data after the end of the picture"}


@pytest.mark.parametrize("make", [GPS_PNG, GPS_WEBP, lambda: jpeg_bytes(exif=gps_exif(None))])
def test_a_gps_picture_appended_to_a_jpeg_is_reported(tmp_path, make):
    write(tmp_path, "x.jpg", jpeg_bytes() + make())
    assert list(reasons(tmp_path)) == ["x.jpg"]


def test_a_gps_tiff_appended_to_a_jpeg_is_reported(tmp_path):
    tiff = io.BytesIO()
    loaded = Image.Exif()
    loaded.load(gps_exif(None).tobytes())
    Image.new("RGB", (8, 8)).save(tiff, "TIFF", exif=loaded)
    write(tmp_path, "x.jpg", jpeg_bytes() + tiff.getvalue())
    assert list(reasons(tmp_path)) == ["x.jpg"]


def test_zero_bytes_after_a_jpeg_are_allowed(tmp_path):
    write(tmp_path, "x.jpg", jpeg_bytes() + b"\x00" * 40)
    assert cp.find_gps(tmp_path) == []


def test_data_after_png_iend_and_webp_riff_end(tmp_path):
    write(tmp_path, "x.png", png_bytes() + b"\x00\x00\x00\x14ftypmp42")
    write(tmp_path, "x.webp", webp_bytes() + b"\x00\x00\x00\x14ftypmp42")
    assert reasons(tmp_path) == {"x.png": "has data after the end of the picture",
                                 "x.webp": "has data after the end of the picture"}


@pytest.mark.parametrize("dirs,links", [
    ([[(0x010F, 2, 8, 9999)]], {}),                                  # value offset outside the block
    ([[(0x010F, 99, 1, 0)]], {}),                                    # unknown field type
    ([[(0x010F, 2, 1, 0)], [(0x0110, 2, 1, 0)]], {0: 1, 1: 0}),      # chain loop
    ([[(0x8769, 4, 1, ("dir", 0))]], {}),                            # sub-directory points at itself
    ([[(0x8769, 4, 1, 99999)]], {}),                                 # directory outside the block
])
def test_exif_with_an_unreadable_directory_is_reported(tmp_path, dirs, links):
    block = tiff_block(dirs, links, prefix=b"Exif\x00\x00")
    path = jpeg_with_app1(tmp_path / "x.jpg", b"\xe1" + block)
    assert reasons(tmp_path) == {"x.jpg": "has an EXIF block that cannot be read"}


def test_exif_count_past_the_end_is_reported(tmp_path):
    block = tiff_block([[(0x010F, 2, 1, 0)]], prefix=b"Exif\x00\x00")
    broken = block[:6 + 8] + struct.pack("<H", 50) + block[6 + 10:]
    jpeg_with_app1(tmp_path / "x.jpg", b"\xe1" + broken)
    assert reasons(tmp_path) == {"x.jpg": "has an EXIF block that cannot be read"}


@pytest.mark.parametrize("big", [False, True])
def test_gps_pointer_in_every_directory_kind(tmp_path, big):
    gps = [(0x8825, 4, 1, 0)]
    cases = {
        "ifd0": ([gps], {}),
        "ifd1": ([[(0x010F, 3, 1, 1)], gps], {0: 1}),
        "exif": ([[(0x8769, 4, 1, ("dir", 1))], gps], {}),
        "interop": ([[(0x8769, 4, 1, ("dir", 1))], [(0xA005, 4, 1, ("dir", 2))], gps], {}),
    }
    for name, (dirs, links) in cases.items():
        block = tiff_block(dirs, links, big_endian=big, prefix=b"Exif\x00\x00")
        jpeg_with_app1(tmp_path / f"{name}.jpg", b"\xe1" + block)
    assert set(reasons(tmp_path).values()) == {"has a GPS position"}
    assert set(reasons(tmp_path)) == {f"{n}.jpg" for n in cases}


def test_clean_nested_directories_pass(tmp_path):
    for big in (False, True):
        block = tiff_block([[(0x8769, 4, 1, ("dir", 1)), (0x010F, 3, 1, 1)], [(0xA005, 4, 1, ("dir", 2))],
                            [(0x0001, 2, 1, 0)]], {}, big_endian=big, prefix=b"Exif\x00\x00")
        jpeg_with_app1(tmp_path / f"{big}.jpg", b"\xe1" + block)
    assert cp.find_gps(tmp_path) == []


def test_exif_thumbnail_is_checked_too(tmp_path):
    def with_thumb(thumb: bytes, name: str):
        block = tiff_block([[(0x010F, 3, 1, 1)], [(0x0201, 4, 1, ("blob", 0)), (0x0202, 4, 1, ("bloblen", 0))]],
                           {0: 1}, blobs=[thumb], prefix=b"Exif\x00\x00")
        jpeg_with_app1(tmp_path / name, b"\xe1" + block)
    with_thumb(jpeg_bytes(), "clean.jpg")
    with_thumb(jpeg_bytes(exif=gps_exif(None)), "gps.jpg")
    with_thumb(b"\xff\xd8 not a jpeg", "broken.jpg")
    assert set(reasons(tmp_path)) == {"gps.jpg", "broken.jpg"}


@pytest.mark.parametrize("name,segment", [
    ("mpf", b"\xe2MPF\x00" + b"\x00" * 20),
    ("app13", b"\xed Photoshop 3.0\x008BIM"),
    ("extxmp", b"\xe1http://ns.adobe.com/xmp/extension/\x00" + b"\x00" * 40),
    ("app3", b"\xe3Meta\x00"),
    ("app1-other", b"\xe1NotExif or XMP"),
    ("app0-other", b"\xe0AVI1\x00"),
    ("reserved", b"\xf0\x00\x00"),
])
def test_unsupported_jpeg_segments_are_reported(tmp_path, name, segment):
    jpeg_with_app1(tmp_path / "x.jpg", segment)
    assert "unsupported JPEG segment" in reasons(tmp_path)["x.jpg"]


def test_jpeg_comment_with_a_marker_is_reported_and_clean_is_accepted(tmp_path):
    jpeg_with_app1(tmp_path / "bad.jpg", b"\xfeGPSLatitude 41")
    jpeg_with_app1(tmp_path / "ok.jpg", b"\xfehello")
    assert reasons(tmp_path) == {"bad.jpg": "has a GPS position"}


def test_damaged_jpegs_are_reported(tmp_path):
    good = jpeg_bytes()
    write(tmp_path, "noeoi.jpg", good[:-2])
    write(tmp_path, "badlen.jpg", good[:4] + b"\xff\xff" + good[6:])
    write(tmp_path, "cut.jpg", good[:-400])
    write(tmp_path, "soi.jpg", b"\xff\xd8")
    assert set(reasons(tmp_path)) == {"noeoi.jpg", "badlen.jpg", "cut.jpg", "soi.jpg"}


def test_accepted_jpegs(tmp_path):
    xmp = jpeg_bytes(xmp=PLAIN_XMP)
    write(tmp_path, "camera.jpg", jpeg_bytes(exif=clean_exif(), xmp=PLAIN_XMP, comment=b"a note"))
    write(tmp_path, "progressive.jpg", jpeg_bytes(progressive=True, optimize=True, quality=82))
    write(tmp_path, "icc.jpg", jpeg_bytes(icc_profile=srgb_profile()))
    write(tmp_path, "xmp.jpg", xmp)
    write(tmp_path, "fill.jpg", jpeg_bytes()[:2] + b"\xff\xff" + jpeg_bytes()[2:])
    cmyk = io.BytesIO()
    Image.new("CMYK", (16, 16)).save(cmyk, "JPEG")  # carries an Adobe APP14 segment
    write(tmp_path, "cmyk.jpg", cmyk.getvalue())
    assert b"Adobe" in cmyk.getvalue()
    assert reasons(tmp_path) == {}


def test_png_text_chunks(tmp_path):
    info = PngImagePlugin.PngInfo()
    info.add_text("Software", "matplotlib version 3.9")
    info.add_text("Comment", "a long enough note " * 20, zip=True)
    info.add_itxt("Title", "İstanbul şğü")
    write(tmp_path, "software.png", png_bytes(pnginfo=info, dpi=(72, 72), icc_profile=srgb_profile()))
    bad = PngImagePlugin.PngInfo()
    bad.add_text("Comment", "GPSLatitude=41", zip=True)
    write(tmp_path, "bad.png", png_bytes(pnginfo=bad))
    badkey = PngImagePlugin.PngInfo()
    badkey.add_text("gpslongitude", "x")
    write(tmp_path, "badkey.png", png_bytes(pnginfo=badkey))
    write(tmp_path, "exif.png", png_bytes(exif=clean_exif()))
    assert reasons(tmp_path) == {"bad.png": "has a GPS position", "badkey.png": "has a GPS position"}


def test_png_other_chunks_and_structure(tmp_path):
    png_with_chunks(tmp_path / "idot.png", [png_chunk(b"iDOT", b"\x00" * 28), png_chunk(b"tIME", b"\x07\xea\x0b\x02\x0a\x00\x00")])
    png_with_chunks(tmp_path / "unknown.png", [png_chunk(b"prVt", b"hello")])
    png_with_chunks(tmp_path / "zip.png", [png_chunk(b"zTXt", b"Comment\x00\x00" + zlib.compress(b"hi"))])
    write(tmp_path, "cut.png", png_bytes()[:-12])
    write(tmp_path, "badlen.png", png_bytes()[:8] + b"\x7f\xff\xff\xff" + png_bytes()[12:])
    write(tmp_path, "noihdr.png", png_bytes()[:8] + png_bytes()[33:])
    assert set(reasons(tmp_path)) == {"unknown.png", "cut.png", "badlen.png", "noihdr.png"}
    assert "unsupported PNG chunk (prVt)" in reasons(tmp_path)["unknown.png"]


def test_png_animated_and_palette_are_accepted(tmp_path):
    frames = [Image.new("RGB", (16, 16), c) for c in ((1, 2, 3), (200, 0, 0))]
    frames[0].save(tmp_path / "anim.png", save_all=True, append_images=frames[1:], duration=50)
    Image.new("P", (8, 8), 3).save(tmp_path / "pal.png", transparency=0)
    assert cp.find_gps(tmp_path) == []


def test_webp_kinds(tmp_path):
    write(tmp_path, "lossy.webp", webp_bytes(quality=80))
    write(tmp_path, "lossless.webp", webp_bytes(lossless=True))
    frames = [Image.new("RGB", (16, 16), c) for c in ((1, 2, 3), (200, 0, 0))]
    frames[0].save(tmp_path / "anim.webp", save_all=True, append_images=frames[1:], duration=50)
    buf = io.BytesIO()
    Image.new("RGBA", (16, 16), (1, 2, 3, 100)).save(buf, "WEBP")
    write(tmp_path, "alpha.webp", buf.getvalue())
    write(tmp_path, "icc.webp", webp_bytes(icc_profile=srgb_profile()))
    write(tmp_path, "exif.webp", webp_bytes(exif=clean_exif()))
    write(tmp_path, "xmp.webp", webp_bytes(xmp=PLAIN_XMP))
    assert reasons(tmp_path) == {}


def test_webp_rejections(tmp_path):
    good = webp_bytes()
    write(tmp_path, "gpsexif.webp", GPS_WEBP())
    write(tmp_path, "gpsxmp.webp", webp_bytes(xmp=GPS_XMP))
    write(tmp_path, "short.webp", good[:-4])
    write(tmp_path, "size.webp", good[:4] + struct.pack("<I", len(good)) + good[8:])
    extra = b"JUNK" + struct.pack("<I", 4) + b"abcd"
    write(tmp_path, "junk.webp", good[:4] + struct.pack("<I", len(good) - 8 + len(extra)) + good[8:] + extra)
    assert set(reasons(tmp_path)) == {"gpsexif.webp", "gpsxmp.webp", "short.webp", "size.webp", "junk.webp"}
    assert "unsupported WebP chunk (JUNK)" in reasons(tmp_path)["junk.webp"]


def test_unsupported_formats_are_reported_even_when_clean(tmp_path):
    for fmt, name in (("GIF", "a.gif"), ("TIFF", "a.tif"), ("BMP", "a.bmp"), ("ICO", "a.ico")):
        Image.new("RGB", (16, 16)).save(tmp_path / name, fmt)
    write(tmp_path, "a.avif", b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00avifmif1" + b"\x01" * 20)
    write(tmp_path, "a.heic", b"\x00\x00\x00\x18ftypheic" + b"\x01" * 20)
    write(tmp_path, "a.jp2", b"\x00\x00\x00\x0cjP  \r\n\x87\n" + b"jp2c GPSLatitude")
    mpo = io.BytesIO()
    Image.new("RGB", (16, 16)).save(mpo, "MPO", save_all=True, append_images=[Image.new("RGB", (16, 16))])
    write(tmp_path, "a.mpo", mpo.getvalue())
    found = reasons(tmp_path)
    assert set(found) == {"a.gif", "a.tif", "a.bmp", "a.ico", "a.avif", "a.heic", "a.jp2", "a.mpo"}
    assert found["a.gif"] == cp.UNSUPPORTED and found["a.heic"] == cp.UNSUPPORTED


def test_text_that_is_not_text(tmp_path):
    for name in ("fake.mov", "fake.nef", "fake.cr3", "fake.mp4", "fake.jpg", "fake.heic"):
        write(tmp_path, name, b"plain words\n")
    write(tmp_path, "nul.dat", b"looks fine\x00\x00\x00ftypmp42")
    write(tmp_path, "nul.mov", b"\x00\x00\x00\x14ftypqt  ")
    write(tmp_path, "binary", b"\xff\xfe\xfd\x80")
    write(tmp_path, "ok.txt2", "Türkiye ğ\n".encode())
    assert set(reasons(tmp_path)) == {"fake.mov", "fake.nef", "fake.cr3", "fake.mp4", "fake.jpg", "fake.heic",
                                      "nul.dat", "nul.mov", "binary"}


def test_xmp_sidecar_with_nul_or_marker(tmp_path):
    write(tmp_path, "a.xmp", PLAIN_XMP)
    write(tmp_path, "b.xmp", PLAIN_XMP.replace(b"Camera", b"iso6709 +41"))
    write(tmp_path, "c.xmp", b"<x/>\x00")
    assert set(reasons(tmp_path)) == {"b.xmp", "c.xmp"}


@pytest.mark.parametrize("spelling", [b"drone-dji:GpsLongtitude", b"ISO6709", b"xmp:GPSAltitude"])
def test_more_marker_spellings(tmp_path, spelling):
    write(tmp_path, "x.jpg", jpeg_bytes(xmp=b"<x:xmpmeta>" + spelling + b"</x:xmpmeta>"))
    assert list(reasons(tmp_path)) == ["x.jpg"]


def test_suffix_list_still_wins_over_content(tmp_path):
    write(tmp_path, "data.json", b"\x00\x01 binary")
    write(tmp_path, "font.woff2", b"wOF2\x00\x01")
    assert cp.find_gps(tmp_path) == []


def test_symbolic_links_are_reported_and_not_followed(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    make_plain_jpeg(real / "a.jpg", size=(40, 30))
    (tmp_path / "link.jpg").symlink_to(real / "a.jpg")
    (tmp_path / "linkdir").symlink_to(real, target_is_directory=True)
    assert reasons(tmp_path) == {"link.jpg": "is a symbolic link", "linkdir": "is a symbolic link"}
    assert cp.find_gps(tmp_path / "linkdir") == [tmp_path / "linkdir"]


def test_output_names_the_reason(tmp_path, capsys):
    bad = make_gps_jpeg(tmp_path / "bad.jpg", size=(40, 30))
    odd = write(tmp_path, "odd.gif", b"GIF89a")
    assert cp.main([str(tmp_path)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert f"{bad}: has a GPS position" in lines
    assert f"{odd}: {cp.UNSUPPORTED}" in lines


def test_prepare_photo_output_is_accepted(tmp_path):
    src = make_gps_jpeg(tmp_path / "in.jpg", size=(1200, 900), xmp=GPS_XMP)
    full, thumb = tmp_path / "full", tmp_path / "full" / "thumb"
    full.mkdir()
    thumb.mkdir()
    pp.prepare_photo(src, full, thumb)
    icc = tmp_path / "icc.jpg"
    Image.new("RGB", (300, 200)).save(icc, icc_profile=srgb_profile())
    pp.prepare_photo(icc, full, thumb)
    png = tmp_path / "t.png"
    Image.new("RGBA", (300, 200), (0, 0, 0, 0)).save(png)
    pp.prepare_photo(png, full, thumb)
    assert cp.find_problems(full) == []


def test_the_repos_assets_folder_is_accepted():
    assert cp.find_problems(REPO / "assets") == []


@pytest.mark.skipif(not os.path.exists("/usr/bin/python3"), reason="no system python")
def test_runs_on_the_system_python(tmp_path):
    make_plain_jpeg(tmp_path / "ok.jpg", size=(40, 30))
    script = str(REPO / "tools/check_photos.py")
    ok = subprocess.run(["/usr/bin/python3", script, str(tmp_path)], capture_output=True, text=True)
    assert (ok.returncode, ok.stdout, ok.stderr) == (0, "", "")
    bad = make_gps_jpeg(tmp_path / "bad.jpg", size=(40, 30))
    res = subprocess.run(["/usr/bin/python3", script, str(tmp_path)], capture_output=True, text=True)
    assert res.returncode == 1 and f"{bad}: has a GPS position" in res.stdout


# ---- fix round 3 ---------------------------------------------------------------

def app13(*resources, name=b"\x00\x00", ident=b"Photoshop 3.0\x00") -> bytes:
    """An APP13 segment (marker byte + body) holding 8BIM resources given as (id, data)."""
    body = ident
    for rid, data in resources:
        body += b"8BIM" + struct.pack(">H", rid) + name + struct.pack(">I", len(data)) + data + b"\x00" * (len(data) & 1)
    return b"\xed" + body


def test_macos_app13_with_only_the_two_known_resources_is_accepted(tmp_path):
    jpeg_with_app1(tmp_path / "a.jpg", app13((0x0404, b""), (0x0425, b"\x11" * 16)))
    jpeg_with_app1(tmp_path / "b.jpg", app13((0x0425, b"\x11" * 16)))
    jpeg_with_app1(tmp_path / "c.jpg", app13())
    assert reasons(tmp_path) == {}


@pytest.mark.parametrize("name,segment", [
    ("iptc", app13((0x0404, b"\x1c\x02\x5a\x00\x05Paris"))),         # IPTC data can name a place
    ("digest-size", app13((0x0425, b"\x11" * 15))),
    ("other-id", app13((0x0404, b""), (0x03ED, b"\x00" * 16))),
    ("trailing", app13((0x0404, b"")) + b"junk"),
    ("cut", app13((0x0425, b"\x11" * 16))[:-3]),
    ("not-photoshop", app13((0x0404, b""), ident=b"Photoshop 4.0\x00")),
    ("named", app13((0x0404, b""), name=b"\x05Paris")),              # so can the name of an empty resource
])
def test_other_app13_content_is_reported(tmp_path, name, segment):
    jpeg_with_app1(tmp_path / "x.jpg", segment)
    assert list(reasons(tmp_path)) == ["x.jpg"]


@pytest.mark.skipif(shutil.which("sips") is None, reason="sips only exists on macOS")
def test_a_jpeg_written_by_sips_is_accepted(tmp_path):
    Image.new("RGB", (64, 48), (10, 120, 200)).save(tmp_path / "in.png")
    done = subprocess.run(["sips", "-s", "format", "jpeg", str(tmp_path / "in.png"), "--out", str(tmp_path / "out.jpg")],
                          capture_output=True)
    assert done.returncode == 0
    (tmp_path / "in.png").unlink()
    assert cp.find_problems(tmp_path) == []


@pytest.mark.parametrize("name", ["track.gpx", "places.kml", "places.KMZ", "subs.srt", "IMG_1.jpg.json", "IMG_1.HEIC.json",
                                  "clip.mov.txt", "a.png.yml", "x.mp4.xml", "photo.jpg.bak"])
def test_sidecar_files_are_reported(tmp_path, name):
    write(tmp_path, name, b"{}\n")
    assert reasons(tmp_path) == {name: "can hold a location (sidecar file)"}


def test_ordinary_names_with_dots_still_pass(tmp_path):
    for name in ("jquery.min.js", "katex.min.css", "data.v2.json", "notes.final.txt", "my.photo.notes.md"):
        write(tmp_path, name, b"x\n")
    assert reasons(tmp_path) == {}


def test_pdf_is_accepted_only_with_pdf_content(tmp_path):
    write(tmp_path, "paper.pdf", b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\n%%EOF\n")
    write(tmp_path, "fake.pdf", b"just text\n")
    write(tmp_path, "jpeg.pdf", jpeg_bytes())
    assert set(reasons(tmp_path)) == {"fake.pdf", "jpeg.pdf"}


def test_exif_directory_offset_zero_is_reported_except_as_a_chain_end(tmp_path):
    for name, dirs in (("ifd0", None), ("exifptr", [[(0x8769, 4, 1, 0)]]), ("interop", [[(0xA005, 4, 1, 0)]])):
        block = tiff_block(dirs or [[(0x010F, 3, 1, 1)]], prefix=b"Exif\x00\x00")
        if dirs is None:
            block = block[:6 + 4] + b"\x00\x00\x00\x00" + block[6 + 8:]
        jpeg_with_app1(tmp_path / f"{name}.jpg", b"\xe1" + block)
    jpeg_with_app1(tmp_path / "ok.jpg", b"\xe1" + tiff_block([[(0x010F, 3, 1, 1)]], prefix=b"Exif\x00\x00"))
    assert set(reasons(tmp_path)) == {"ifd0.jpg", "exifptr.jpg", "interop.jpg"}


# ---- place names: a city in the XMP says where a photo was taken, as a GPS position does ----------

def xmp_packet(body: str) -> bytes:
    return ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            f'<rdf:Description {body if body.startswith("p") else ""}>{"" if body.startswith("p") else body}'
            '</rdf:Description></rdf:RDF></x:xmpmeta>').encode()


PLACES = {
    "city": "<photoshop:City>Istanbul</photoshop:City>",
    "attribute": 'photoshop:City="Istanbul"',
    "state": "<photoshop:State>Marmara</photoshop:State>",
    "country": "<photoshop:Country>Türkiye</photoshop:Country>",
    "code": "<Iptc4xmpCore:CountryCode>TR</Iptc4xmpCore:CountryCode>",
    "street": "<Iptc4xmpCore:Location>Home, Example Sokak 5</Iptc4xmpCore:Location>",
    "created": "<Iptc4xmpExt:LocationCreated><rdf:Bag><rdf:li Iptc4xmpExt:Sublocation=\"Home\"/></rdf:Bag></Iptc4xmpExt:LocationCreated>",
    "shown": "<Iptc4xmpExt:LocationShown><rdf:Bag><rdf:li><rdf:Description Iptc4xmpExt:LocationName=\"Home\"/></rdf:li></rdf:Bag></Iptc4xmpExt:LocationShown>",
    "shown-text": "<Iptc4xmpExt:LocationShown>Home</Iptc4xmpExt:LocationShown>",
    "empty-and-filled": "<Iptc4xmpExt:LocationCreated><rdf:Bag/></Iptc4xmpExt:LocationCreated><Iptc4xmpExt:LocationShown><rdf:Bag><rdf:li>Home</rdf:li></rdf:Bag></Iptc4xmpExt:LocationShown>",
    "attribute-of-an-empty-one": "<Iptc4xmpExt:LocationShown Iptc4xmpExt:CountryName=\"Türkiye\"/>",
    "other-prefix": "<ps:City>Istanbul</ps:City>",
}


@pytest.mark.parametrize("name", PLACES)
def test_place_names_in_xmp_are_reported(tmp_path, name):
    packet = xmp_packet(PLACES[name])
    write(tmp_path, "a.jpg", jpeg_bytes(xmp=packet))
    write(tmp_path, "a.webp", webp_bytes(xmp=packet))
    png_with_chunks(tmp_path / "a.png", [itxt_xmp_chunk(packet)])
    write(tmp_path, "a.xmp", packet)
    assert reasons(tmp_path) == dict.fromkeys(["a.jpg", "a.webp", "a.png", "a.xmp"], "names a place")


@pytest.mark.parametrize("body", [
    "<Iptc4xmpExt:LocationShown><rdf:Bag/></Iptc4xmpExt:LocationShown>",
    "<Iptc4xmpExt:LocationCreated>\n   <rdf:Bag/>\n  </Iptc4xmpExt:LocationCreated>\n  <Iptc4xmpExt:LocationShown>\n   <rdf:Bag/>\n  </Iptc4xmpExt:LocationShown>",
    "<Iptc4xmpExt:LocationCreated><rdf:Bag></rdf:Bag></Iptc4xmpExt:LocationCreated>",
    "<Iptc4xmpExt:LocationCreated></Iptc4xmpExt:LocationCreated><Iptc4xmpExt:LocationShown/>",
    "<ext:LocationCreated><rdf:Seq/></ext:LocationCreated>",
])
def test_empty_place_fields_name_no_place(tmp_path, body):
    """Some editors write both fields into every export, with nothing in them."""
    packet = xmp_packet(body)
    write(tmp_path, "a.jpg", jpeg_bytes(xmp=packet))
    write(tmp_path, "a.webp", webp_bytes(xmp=packet))
    png_with_chunks(tmp_path / "a.png", [itxt_xmp_chunk(packet)])
    write(tmp_path, "a.xmp", packet)
    assert reasons(tmp_path) == {}


def test_what_photo_editors_write_about_everything_else_is_accepted(tmp_path):
    packet = ('<x:xmpmeta xmlns:x="adobe:ns:meta/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="a b">'
              '<rdf:Description xmp:CreatorTool="Adobe Photoshop Lightroom Classic 15.0" xmp:MetadataDate="2026-11-02T10:00:00+03:00" '
              'photoshop:DateCreated="2026-11-02T09:00:00" photoshop:ColorMode="3" photoshop:ICCProfile="sRGB" dc:format="image/jpeg" '
              'xmpMM:DocumentID="xmp.did:1" crs:Version="15.0" aux:Lens="XF23mmF2 R WR" stEvt:action="saved" exif:PixelXDimension="900"/>'
              '</x:xmpmeta>').encode()
    write(tmp_path, "a.jpg", jpeg_bytes(xmp=packet))
    write(tmp_path, "a.webp", webp_bytes(xmp=packet))
    assert reasons(tmp_path) == {}
