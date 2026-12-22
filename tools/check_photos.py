"""Fail if any file under the given paths carries GPS data, or can't be shown to be clean.

    python3 tools/check_photos.py assets
    python3 tools/check_photos.py _site
    python3 tools/check_photos.py photo.jpg notes.md

Uses only Pillow and the standard library. It fails closed. A file is accepted only if
  (a) its suffix is on the known non-image list, or
  (b) it opens as an image, loads completely, and holds no GPS in any EXIF block, XMP or text chunk, or
  (c) it is not an image and its whole content is UTF-8 text (or it is .DS_Store).
Everything else is reported: images with GPS, unreadable or truncated images, and binary files of any
other kind (for example .heic, .hif, .cr3, .mov, or HEIC bytes with no suffix).
"""
import io
import os
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image

GPS_IFD = 0x8825
MARKERS = (b"gpslatitude", b"gpslongitude", b"gpsposition", b"gpsaltitude", b"gpscoordinates",
           b"exif:gps", b"geo:lat")  # compared in lower case
NON_IMAGE_SUFFIXES = {".woff", ".woff2", ".ttf", ".otf", ".eot", ".js", ".mjs", ".map", ".json", ".svg",
                      ".css", ".html", ".txt", ".md", ".yml", ".yaml", ".xml"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".jfif", ".png", ".webp", ".heic", ".heif", ".hif", ".gif", ".tif", ".tiff",
                  ".bmp", ".avif", ".jp2", ".jxl", ".dng", ".ico", ".mpo"}
MAX_TEXT_CHUNK = 50_000_000
TIFF_HEADERS = (b"II*\x00", b"MM\x00*")


def _has_marker(data: bytes) -> bool:
    low = data.lower()
    return any(marker in low for marker in MARKERS)


def _exif_has_gps(data: bytes) -> bool:
    """True if one EXIF block (with or without the `Exif\\0\\0` prefix) has a GPS IFD. Raises if it can't be parsed."""
    if data.startswith(b"Exif\x00\x00"):
        data = data[6:]
    if data[:4] not in TIFF_HEADERS:
        raise ValueError("not a TIFF header")
    exif = Image.Exif()
    exif.load(data)
    return GPS_IFD in exif or bool(exif.get_ifd(GPS_IFD))


def _blob_has_gps(data: bytes) -> bool:
    """Markers anywhere in DATA, and every `Exif\\0\\0` block found in it."""
    if _has_marker(data):
        return True
    pos = data.find(b"Exif\x00\x00")
    while pos != -1:
        if _exif_has_gps(data[pos:]):
            return True
        pos = data.find(b"Exif\x00\x00", pos + 6)
    return False


def _inflate(data: bytes) -> bytes:
    inflater = zlib.decompressobj()
    out = inflater.decompress(data, MAX_TEXT_CHUNK)
    if inflater.unconsumed_tail:
        raise ValueError("text chunk too large")
    return out


def _png_text(kind: bytes, body: bytes) -> tuple[bytes, bytes]:
    """(keyword, text) of a tEXt, zTXt or iTXt chunk."""
    keyword, _, rest = body.partition(b"\x00")
    if kind == b"zTXt":
        return keyword, _inflate(rest[1:])
    if kind == b"iTXt":
        compressed = rest[0]
        text = rest[2:].split(b"\x00", 2)[2]
        return keyword, _inflate(text) if compressed else text
    return keyword, rest


def _png_has_gps(data: bytes) -> bool:
    """Walk every PNG chunk: eXIf blocks, text chunks (also compressed) and ImageMagick raw profiles."""
    pos = 8
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("truncated PNG")
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if len(body) != length:
            raise ValueError("truncated PNG")
        pos += 12 + length
        if kind == b"eXIf" and _exif_has_gps(body):
            return True
        if kind in (b"tEXt", b"zTXt", b"iTXt"):
            keyword, text = _png_text(kind, body)
            if _blob_has_gps(text):
                return True
            if keyword.lower().startswith(b"raw profile type"):
                tokens = text.split()  # name, length, then the profile as hex
                if _blob_has_gps(bytes.fromhex(b"".join(tokens[2:]).decode("ascii"))):
                    return True
    return False


def _webp_has_gps(data: bytes) -> bool:
    pos = 12
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("truncated WebP")
        kind, size = struct.unpack("<4sI", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + size]
        if len(body) != size:
            raise ValueError("truncated WebP")
        pos += 8 + size + (size & 1)
        if kind == b"EXIF" and _exif_has_gps(body):
            return True
    return False


def _image_has_gps(path: Path, im: Image.Image, data: bytes) -> bool:
    """Check every frame, then the raw bytes. Raises if anything can't be read."""
    for index in range(getattr(im, "n_frames", 1)):
        im.seek(index)
        im.load()
        exif = im.getexif()
        if GPS_IFD in exif or exif.get_ifd(GPS_IFD):
            return True
        for value in im.info.values():
            raw = value if isinstance(value, bytes) else str(value).encode("utf-8", "ignore")
            if _has_marker(raw):
                return True
    if _blob_has_gps(data):
        return True
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return _png_has_gps(data)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return _webp_has_gps(data)
    return False


def _is_reportable(path: Path) -> bool:
    """True if PATH has GPS or can't be shown to be clean."""
    suffix = path.suffix.lower()
    if path.name == ".DS_Store":
        return False
    if suffix == ".xmp":  # a sidecar is text, but it can hold a location
        data = path.read_bytes()
        data.decode("utf-8")
        return _has_marker(data)
    if suffix in NON_IMAGE_SUFFIXES:
        return False
    data = path.read_bytes()
    try:
        im = Image.open(io.BytesIO(data))
    except Exception:
        im = None
    if im is not None:
        with im:
            return _image_has_gps(path, im, data)
    if suffix in IMAGE_SUFFIXES:
        return True
    data.decode("utf-8")  # raises for binary content
    return False


def _check(path: Path) -> bool:
    try:
        return _is_reportable(path)
    except Exception:
        return True


def find_gps(root: Path) -> list[Path]:
    """Files under ROOT (a folder, or one file) that have GPS data or can't be shown to be clean. Sorted."""
    root = Path(root)
    if root.is_file():
        return [root] if _check(root) else []
    if not root.is_dir():
        raise FileNotFoundError(f"{root} does not exist")
    found = []
    for folder, _dirs, names in os.walk(root):
        for name in names:
            path = Path(folder, name)
            if _check(path):
                found.append(path)
    return sorted(found)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("usage: check_photos.py PATH [PATH ...]  (files or folders)", file=sys.stderr)
        return 1
    failed = False
    found: list[Path] = []
    for arg in args:
        try:
            found += find_gps(Path(arg))
        except FileNotFoundError as err:
            print(f"error: {err}", file=sys.stderr)
            failed = True
    for path in found:
        print(path)
    if found:
        print("These files have GPS data or could not be shown to be clean. "
              "Run tools/prepare_photos.py on the originals.", file=sys.stderr)
    return 1 if found or failed else 0


if __name__ == "__main__":
    sys.exit(main())
