"""Fail if any image under a folder carries GPS data, or can't be checked.

    python3 tools/check_photos.py assets

Uses only Pillow and the standard library. It fails safe: an image file it can't open (for example a
.heic) is reported too, because it can't be shown to be free of a location.
"""
import os
import sys
from pathlib import Path

from PIL import Image

GPS_IFD = 0x8825
GPS_MARKERS = (b"GPSLatitude", b"GPSLongitude", b"GPSPosition", b"exif:GPS")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif", ".tif", ".tiff", ".bmp",
                  ".avif", ".jp2", ".jxl", ".dng", ".ico"}
IGNORED_SUFFIXES = {".woff", ".woff2", ".ttf", ".otf", ".eot", ".js", ".mjs", ".map", ".json", ".svg",
                    ".css", ".html", ".txt", ".md", ".yml", ".yaml", ".xml"}


def _has_gps(path: Path) -> bool:
    """True if the image at PATH has GPS in EXIF or XMP. Raises if the file can't be opened as an image."""
    with Image.open(path) as im:
        exif = im.getexif()
        if GPS_IFD in exif or exif.get_ifd(GPS_IFD):
            return True
        for value in im.info.values():  # XMP and text chunks (PNG may compress them, Pillow decodes)
            raw = value if isinstance(value, bytes) else str(value).encode("utf-8", "ignore")
            if any(marker in raw for marker in GPS_MARKERS):
                return True
    return any(marker in path.read_bytes() for marker in GPS_MARKERS)  # XMP anywhere in the file, any format


def find_gps(root: Path) -> list[Path]:
    """Image files under ROOT with GPS data, plus image files that can't be opened. Sorted."""
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"{root} is not a folder")
    found = []
    for folder, _dirs, names in os.walk(root):
        for name in names:
            path = Path(folder, name)
            suffix = path.suffix.lower()
            if suffix in IGNORED_SUFFIXES:
                continue
            try:
                if _has_gps(path):
                    found.append(path)
            except Exception:
                if suffix in IMAGE_SUFFIXES:
                    found.append(path)
    return sorted(found)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: check_photos.py FOLDER", file=sys.stderr)
        return 1
    try:
        found = find_gps(Path(args[0]))
    except FileNotFoundError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    for path in found:
        print(path)
    if found:
        print("These images have GPS data or could not be checked. Run tools/prepare_photos.py on the originals.",
              file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
