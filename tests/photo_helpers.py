"""Images for the photo-tool tests, all made with Pillow (no image files are committed)."""
from pathlib import Path

from PIL import Image, ImageCms

GPS_XMP = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
           b'<rdf:Description xmlns:exif="http://ns.adobe.com/exif/1.0/" exif:GPSLatitude="41,0.5N" '
           b'exif:GPSLongitude="29,0.1E"/></rdf:RDF></x:xmpmeta>')
PLAIN_XMP = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
             b'<rdf:Description xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:CreatorTool="Camera"/>'
             b'</rdf:RDF></x:xmpmeta>')


def srgb_profile() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def gps_exif(orientation: int | None = 6) -> Image.Exif:
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    exif[0x010F] = "SecretCamera Inc."
    exif[0x8825] = {1: "N", 2: (41.0, 0.0, 30.0), 3: "E", 4: (29.0, 0.0, 6.0)}
    return exif


def make_gps_jpeg(path: Path, size=(4000, 3000), orientation: int | None = 6, **save_kw) -> Path:
    """A JPEG with a GPS IFD, camera make, Orientation, a comment and (by default) an XMP packet."""
    save_kw.setdefault("comment", b"shot at the secret place")
    save_kw.setdefault("xmp", PLAIN_XMP)
    img = Image.new("RGB", size, (200, 120, 40))
    img.paste((20, 60, 200), (0, 0, size[0] // 2, size[1] // 2))  # a visible top-left block
    img.save(path, "JPEG", exif=gps_exif(orientation), **save_kw)
    return path


def make_plain_jpeg(path: Path, size=(1200, 800)) -> Path:
    Image.new("RGB", size, (90, 140, 90)).save(path, "JPEG")
    return path


# ---- hand-built containers for the check_photos cases ----------------------

import io
import struct
import zlib


def app1_exif(exif: Image.Exif) -> bytes:
    """A JPEG APP1 segment holding EXIF."""
    body = exif.tobytes()
    assert body.startswith(b"Exif\x00\x00")
    return b"\xff\xe1" + struct.pack(">H", len(body) + 2) + body


def jpeg_with_two_exif_blocks(path: Path) -> Path:
    """First EXIF block is clean, a second one right after it has a GPS IFD."""
    clean = Image.Exif()
    clean[0x010F] = "Camera"
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (5, 5, 5)).save(buf, "JPEG", exif=clean)
    data = buf.getvalue()
    start = data.index(b"\xff\xe1")
    end = start + 2 + struct.unpack(">H", data[start + 2:start + 4])[0]
    path.write_bytes(data[:end] + app1_exif(gps_exif(None)) + data[end:])
    return path


def mpo_with_gps_in_second_frame(path: Path) -> Path:
    """A two-frame multi-picture JPEG: the first frame is clean, the second has GPS EXIF."""
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (1, 2, 3)).save(
        buf, "MPO", save_all=True, append_images=[Image.new("RGB", (64, 48), (9, 9, 9))])
    data = buf.getvalue()
    second = data.index(b"\xff\xd8\xff", 2) + 2
    path.write_bytes(data[:second] + app1_exif(gps_exif(None)) + data[second:])
    return path


def jpeg_with_gps_jpeg_appended(path: Path) -> Path:
    gps = make_gps_jpeg(path.with_name("_tmp_gps.jpg"), size=(32, 24))
    clean = make_plain_jpeg(path, size=(64, 48))
    path.write_bytes(clean.read_bytes() + gps.read_bytes())
    gps.unlink()
    return path


def png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def png_with_chunks(path: Path, before_idat: list[bytes] = (), after_idat: list[bytes] = ()) -> Path:
    """A small clean PNG with extra chunks placed before the pixel data and before IEND."""
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), (50, 60, 70)).save(buf, "PNG")
    data = buf.getvalue()
    idat = data.index(b"IDAT") - 4
    iend = data.index(b"IEND") - 4
    path.write_bytes(data[:idat] + b"".join(before_idat) + data[idat:iend] + b"".join(after_idat) + data[iend:])
    return path


def itxt_xmp_chunk(xmp: bytes) -> bytes:
    """A compressed iTXt chunk with an XMP packet."""
    return png_chunk(b"iTXt", b"XML:com.adobe.xmp\x00\x01\x00\x00\x00" + zlib.compress(xmp))


def raw_profile_chunk(name: str, payload: bytes) -> bytes:
    """ImageMagick's hex-encoded `Raw profile type NAME` text chunk."""
    hexed = payload.hex()
    lines = "\n".join(hexed[i:i + 72] for i in range(0, len(hexed), 72))
    text = f"\n{name}\n{len(payload):8d}\n{lines}\n"
    return png_chunk(b"tEXt", f"Raw profile type {name}".encode() + b"\x00" + text.encode())
