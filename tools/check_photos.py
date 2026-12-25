"""Fail if any file under the given paths carries a location, or isn't of a kind this check understands.

    python3 tools/check_photos.py assets
    python3 tools/check_photos.py _site
    python3 tools/check_photos.py photo.jpg notes.md

Standard library only, and it runs on Python 3.9. It does not search for locations: it accepts a file only
when its whole structure is known and clean, and prints `PATH: reason` for every other file.

A file is accepted only if one of these holds:
  1. its suffix is on the non-image list (fonts, scripts, JSON, SVG, ...);
  2. it is a JPEG (by its first bytes, whatever its name) made only of JFIF, clean EXIF, clean standard XMP,
     ICC, Adobe and comment segments and the coding segments, ending at EOI with at most zero bytes after;
  3. it is a PNG made only of the standard chunks plus clean eXIf and clean text chunks, ending at IEND;
  4. it is a WebP made only of the known chunks plus clean EXIF and XMP, with a RIFF size that matches the file;
  5. it is plain UTF-8 text without NUL bytes (and without a location, for .xmp), with a name that is
     not a photo, video or raw name, or it is .DS_Store.
Everything else is reported: GIF, TIFF, AVIF, HEIC, JP2, MPO, video, raw files, other binaries, symbolic links.
"""
from __future__ import annotations

import os
import re
import struct
import sys
import zlib
from pathlib import Path
from typing import List, Optional, Tuple

GPS_IFD = 0x8825
EXIF_IFD, INTEROP_IFD = 0x8769, 0xA005
MARKERS = (b"gpslatitude", b"gpslongitude", b"gpslongtitude", b"gpsposition", b"gpsaltitude",
           b"gpscoordinates", b"exif:gps", b"geo:lat", b"iso6709")  # compared in lower case
# XMP can say the same in words: photoshop:City, Iptc4xmpCore:Location, Iptc4xmpExt:LocationCreated ... under any prefix
PLACE_MARKERS = (b":city", b":state", b":provincestate", b":country", b":location", b":sublocation", b":worldregion")
# some editors write LocationCreated and LocationShown into every export, with nothing in them; those name no place (lower case)
EMPTY_PLACE = re.compile(rb"<([\w.-]+:location(?:created|shown))\s*(?:/>|>\s*(?:<([\w.-]+:(?:bag|seq|alt))\s*(?:/>|>\s*</\2\s*>)\s*)?</\1\s*>)")
NON_IMAGE_SUFFIXES = {".woff", ".woff2", ".ttf", ".otf", ".eot", ".js", ".mjs", ".map", ".json", ".svg",
                      ".css", ".html", ".txt", ".md", ".yml", ".yaml", ".xml"}
MEDIA_SUFFIXES = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".webp", ".gif", ".tif", ".tiff", ".bmp", ".ico",
                  ".avif", ".heic", ".heif", ".hif", ".heics", ".heifs", ".jp2", ".j2k", ".jpx", ".jxl", ".mpo",
                  ".psd", ".dng", ".cr2", ".cr3", ".crw", ".nef", ".nrw", ".arw", ".orf", ".raf", ".rw2", ".pef",
                  ".srw", ".raw", ".3fr", ".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm", ".3gp", ".3g2", ".mts",
                  ".wmv"}
SIDECAR_SUFFIXES = {".gpx", ".kml", ".kmz", ".srt"}
SIDECAR = "can hold a location (sidecar file)"
UNSUPPORTED = "unsupported type, export as JPEG, PNG or WebP"
HAS_GPS = "has a GPS position"
NAMES_A_PLACE = "names a place"
AFTER_END = "has data after the end of the picture"
MAX_INFLATED = 50_000_000


class Reject(Exception):
    """The reason a file is not accepted."""


def _no_marker(data: bytes) -> None:
    """Raise Reject if a piece of metadata text gives a position or names a place."""
    low = data.lower()
    if any(marker in low for marker in MARKERS):
        raise Reject(HAS_GPS)
    low = EMPTY_PLACE.sub(b"", low)
    if any(marker in low for marker in PLACE_MARKERS):
        raise Reject(NAMES_A_PLACE)


# ---- EXIF ---------------------------------------------------------------------

TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
UNREADABLE_EXIF = "has an EXIF block that cannot be read"
MAX_DIRECTORIES = 32


def check_exif(block: bytes, depth: int = 0) -> None:
    """Walk every directory of one EXIF/TIFF block; raise Reject for GPS or anything unreadable."""
    if block.startswith(b"Exif\x00\x00"):
        block = block[6:]
    if block[:4] not in (b"II*\x00", b"MM\x00*"):
        raise Reject(UNREADABLE_EXIF)
    end = "<" if block[:2] == b"II" else ">"
    u16 = lambda at: struct.unpack_from(end + "H", block, at)[0]
    u32 = lambda at: struct.unpack_from(end + "I", block, at)[0]
    queue = [u32(4)]  # a directory offset of 0 is allowed only as the end of the chain
    seen = set()
    try:
        while queue:
            at = queue.pop()
            if at in seen or at == 0 or len(seen) >= MAX_DIRECTORIES or at + 2 > len(block):
                raise Reject(UNREADABLE_EXIF)
            seen.add(at)
            count = u16(at)
            if at + 2 + count * 12 + 4 > len(block):
                raise Reject(UNREADABLE_EXIF)
            fields = {}
            for i in range(count):
                tag, kind, n = struct.unpack_from(end + "HHI", block, at + 2 + i * 12)
                if kind not in TYPE_SIZES:
                    raise Reject(UNREADABLE_EXIF)
                size = TYPE_SIZES[kind] * n
                where = at + 2 + i * 12 + 8
                if size > 4:
                    where = u32(where)
                    if where + size > len(block):
                        raise Reject(UNREADABLE_EXIF)
                fields[tag] = (kind, n, where, size)
            for tag, (kind, n, where, size) in fields.items():
                if tag == GPS_IFD:
                    raise Reject(HAS_GPS)
                if tag in (EXIF_IFD, INTEROP_IFD):
                    if kind not in (4, 13) or n != 1:
                        raise Reject(UNREADABLE_EXIF)
                    queue.append(u32(where))
                elif tag == 700:  # XMP packet inside the TIFF
                    _no_marker(block[where:where + size])
            if u32(at + 2 + count * 12):
                queue.append(u32(at + 2 + count * 12))  # the next directory in the chain
            _check_thumbnail(block, fields, u32, depth)
    except struct.error:
        raise Reject(UNREADABLE_EXIF)


def _check_thumbnail(block: bytes, fields: dict, u32, depth: int) -> None:
    """A JPEG thumbnail inside EXIF (tags 0x0201 and 0x0202) is a picture too."""
    if 0x0201 not in fields or 0x0202 not in fields:
        return
    start, length = u32(fields[0x0201][2]), u32(fields[0x0202][2])
    if depth or start + length > len(block):
        raise Reject("has an EXIF thumbnail that cannot be read")
    try:
        check_jpeg(block[start:start + length], depth=1)
    except Reject as err:
        raise Reject(f"has an EXIF thumbnail that {err}")


# ---- JPEG ---------------------------------------------------------------------

NEXT_MARKER = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")
CODING = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,  # SOFn
          0xC4, 0xCC, 0xDB, 0xDD, 0xDC}  # DHT, DAC, DQT, DRI, DNL
XMP_ID = b"http://ns.adobe.com/xap/1.0/\x00"


def check_jpeg(data: bytes, depth: int = 0) -> None:
    pos = 2
    while True:
        while data[pos:pos + 2] == b"\xff\xff":  # fill bytes
            pos += 1
        if data[pos:pos + 1] != b"\xff" or pos + 2 > len(data):
            raise Reject("is damaged or has no end marker" if pos >= len(data) - 1 else "is damaged")
        marker = data[pos + 1]
        if marker == 0xD9:  # EOI
            if data[pos + 2:].strip(b"\x00"):
                raise Reject(AFTER_END)
            return
        if 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if pos + 4 > len(data):
            raise Reject("is damaged")
        length = struct.unpack_from(">H", data, pos + 2)[0]
        body = data[pos + 4:pos + 2 + length]
        if length < 2 or len(body) != length - 2:
            raise Reject("is damaged")
        pos += 2 + length
        if marker in CODING:
            continue
        if marker == 0xDA:  # SOS: skip the entropy-coded data up to the next marker
            found = NEXT_MARKER.search(data, pos)
            pos = found.start() if found else len(data)
        elif marker == 0xFE:
            _no_marker(body)
        elif 0xE0 <= marker <= 0xEF:
            _check_app(marker, body, depth)
        else:
            raise Reject(f"has an unsupported JPEG segment (0xFF{marker:02X})")


def _check_app(marker: int, body: bytes, depth: int) -> None:
    if marker == 0xE0 and body[:5] in (b"JFIF\x00", b"JFXX\x00"):
        return
    if marker == 0xE1 and body.startswith(b"Exif\x00\x00"):
        check_exif(body, depth)
    elif marker == 0xE1 and body.startswith(XMP_ID):
        _no_marker(body)
    elif marker == 0xE2 and body.startswith(b"ICC_PROFILE\x00"):
        return
    elif marker == 0xEE and body.startswith(b"Adobe"):
        return
    elif marker == 0xED and _is_macos_app13(body):
        return
    else:
        raise Reject(f"has an unsupported JPEG segment (APP{marker - 0xE0})")


PHOTOSHOP_ID = b"Photoshop 3.0\x00"
MACOS_RESOURCES = {0x0404: 0, 0x0425: 16}  # resource id -> the only data length accepted


def _is_macos_app13(body: bytes) -> bool:
    """True if BODY is `Photoshop 3.0\\0` plus only the empty 0x0404 and 16-byte 0x0425 8BIM resources
    that macOS writes, without names. Any other resource (IPTC is 0x0404 with data), or a name, can name a place."""
    if not body.startswith(PHOTOSHOP_ID):
        return False
    pos = len(PHOTOSHOP_ID)
    while pos < len(body):
        if body[pos:pos + 4] != b"8BIM" or pos + 7 > len(body):
            return False
        rid = struct.unpack_from(">H", body, pos + 4)[0]
        if body[pos + 6]:  # the length of its name
            return False
        pos += 8  # the empty name is padded to two bytes
        if pos + 4 > len(body):
            return False
        size = struct.unpack_from(">I", body, pos)[0]
        if MACOS_RESOURCES.get(rid) != size:
            return False
        pos += 4 + size + (size & 1)
    return pos == len(body)


# ---- PNG ----------------------------------------------------------------------

PNG_CHUNKS = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT",
              b"bKGD", b"hIST", b"pHYs", b"sPLT", b"tIME", b"cICP", b"acTL", b"fcTL", b"fdAT", b"iDOT"}


def _inflate(data: bytes) -> bytes:
    inflater = zlib.decompressobj()
    try:
        out = inflater.decompress(data, MAX_INFLATED)
    except zlib.error:
        raise Reject("has a text chunk that cannot be read")
    if inflater.unconsumed_tail:
        raise Reject("has a text chunk that is too large")
    return out


def _check_png_text(kind: bytes, body: bytes) -> None:
    keyword, sep, rest = body.partition(b"\x00")
    if not sep:
        raise Reject("has a text chunk that cannot be read")
    if keyword.lower().startswith(b"raw profile type"):
        raise Reject("has an embedded raw profile (hex-encoded EXIF or XMP)")
    if kind == b"zTXt":
        rest = _inflate(rest[1:])
    elif kind == b"iTXt":
        parts = rest[2:].split(b"\x00", 2)
        if len(parts) != 3:
            raise Reject("has a text chunk that cannot be read")
        rest = _inflate(parts[2]) if rest[:1] == b"\x01" else parts[2]
    _no_marker(keyword + b"\x00" + rest)


def check_png(data: bytes) -> None:
    pos = 8
    first = True
    while True:
        if pos + 8 > len(data):
            raise Reject("is damaged or has no end chunk")
        length, kind = struct.unpack_from(">I4s", data, pos)
        body = data[pos + 8:pos + 8 + length]
        if len(body) != length or pos + 12 + length > len(data):
            raise Reject("is damaged")
        pos += 12 + length
        if first and kind != b"IHDR":
            raise Reject("is damaged")
        first = False
        if kind == b"eXIf":
            check_exif(body)
        elif kind in (b"tEXt", b"zTXt", b"iTXt"):
            _check_png_text(kind, body)
        elif kind not in PNG_CHUNKS:
            raise Reject(f"has an unsupported PNG chunk ({kind.decode('latin-1')})")
        if kind == b"IEND":
            if pos != len(data):
                raise Reject(AFTER_END)
            return


# ---- WebP ---------------------------------------------------------------------

WEBP_CHUNKS = {b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ANIM", b"ANMF", b"ICCP", b"EXIF", b"XMP "}
WEBP_FRAME_CHUNKS = {b"VP8 ", b"VP8L", b"ALPH"}


def _webp_chunks(data: bytes, pos: int, end: int, allowed: set) -> None:
    while pos < end:
        if pos + 8 > end:
            raise Reject("is damaged")
        kind, size = struct.unpack_from("<4sI", data, pos)
        body = data[pos + 8:pos + 8 + size]
        if len(body) != size:
            raise Reject("is damaged")
        if kind not in allowed:
            raise Reject(f"has an unsupported WebP chunk ({kind.decode('latin-1').strip()})")
        if kind == b"EXIF":
            check_exif(body)
        elif kind == b"XMP ":
            _no_marker(body)
        elif kind == b"ANMF":
            if size < 16:
                raise Reject("is damaged")
            _webp_chunks(data, pos + 8 + 16, pos + 8 + size, WEBP_FRAME_CHUNKS)
        pos += 8 + size + (size & 1)
    if pos != end:
        raise Reject("is damaged")


def check_webp(data: bytes) -> None:
    size = struct.unpack_from("<I", data, 4)[0]
    if size + 8 < len(data):
        raise Reject(AFTER_END)
    if size + 8 > len(data) or size < 4:
        raise Reject("is damaged")
    _webp_chunks(data, 12, len(data), WEBP_CHUNKS)


# ---- text and the rest ----------------------------------------------------------

def check_text(path: Path, data: bytes) -> None:
    if path.suffix.lower() in MEDIA_SUFFIXES:
        raise Reject(UNSUPPORTED)
    if b"\x00" in data:
        raise Reject(UNSUPPORTED)
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise Reject(UNSUPPORTED)
    if path.suffix.lower() == ".xmp":
        _no_marker(data)


def is_sidecar(path: Path) -> bool:
    """A file that holds locations by nature, or a photo/video name plus another suffix (IMG_1.jpg.json)."""
    suffixes = [x.lower() for x in path.suffixes]
    return bool(suffixes) and (suffixes[-1] in SIDECAR_SUFFIXES or any(x in MEDIA_SUFFIXES for x in suffixes[:-1]))


def check_file(path: Path) -> Optional[str]:
    """None if PATH is accepted, else the reason it is reported."""
    try:
        if path.is_symlink():
            return "is a symbolic link"
        if path.name == ".DS_Store":
            return None
        if is_sidecar(path):
            return SIDECAR
        if path.suffix.lower() in NON_IMAGE_SUFFIXES:
            return None
        data = path.read_bytes()
        if path.suffix.lower() == ".pdf":
            return None if data.startswith(b"%PDF-") else UNSUPPORTED
        if data[:2] == b"\xff\xd8":
            check_jpeg(data)
        elif data[:8] == b"\x89PNG\r\n\x1a\n":
            check_png(data)
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            check_webp(data)
        else:
            check_text(path, data)
    except Reject as err:
        return str(err)
    except Exception:
        return "could not be read"
    return None


def find_problems(root: Path) -> List[Tuple[Path, str]]:
    """(path, reason) for every file under ROOT (a folder, or one file) that is not accepted, sorted."""
    root = Path(root)
    if root.is_symlink():
        return [(root, "is a symbolic link")]
    if root.is_file():
        reason = check_file(root)
        return [(root, reason)] if reason else []
    if not root.is_dir():
        raise FileNotFoundError(f"{root} does not exist")
    found = []
    for folder, dirs, names in os.walk(root):
        for name in list(dirs):
            if Path(folder, name).is_symlink():
                found.append((Path(folder, name), "is a symbolic link"))
                dirs.remove(name)
        for name in names:
            path = Path(folder, name)
            reason = check_file(path)
            if reason:
                found.append((path, reason))
    return sorted(found)


def find_gps(root: Path) -> List[Path]:
    """The paths from find_problems()."""
    return [path for path, _reason in find_problems(root)]


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("usage: check_photos.py PATH [PATH ...]  (files or folders)", file=sys.stderr)
        return 1
    failed = False
    found: List[Tuple[Path, str]] = []
    for arg in args:
        try:
            found += find_problems(Path(arg))
        except FileNotFoundError as err:
            print(f"error: {err}", file=sys.stderr)
            failed = True
    for path, reason in found:
        print(f"{path}: {reason}")
    if found:
        print("These files have a location or could not be shown to be clean. "
              "Run .venv/bin/python tools/prepare_photos.py on the originals.", file=sys.stderr)
    return 1 if found or failed else 0


if __name__ == "__main__":
    sys.exit(main())
