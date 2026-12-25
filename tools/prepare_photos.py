"""Prepare photos for the site: web-sized copies with no metadata, listed in _data/albums.yml.

    .venv/bin/python tools/prepare_photos.py SRC_DIR --album ID [--title T --place P --date YYYY-MM]

Phone photos carry the GPS position where they were taken. Every image written here is built
from the pixels alone (plus the ICC colour profile of RGB images), so nothing else is carried over.
"""
import argparse
import os
import re
import sys
import unicodedata
from pathlib import Path

import yaml
from PIL import Image, ImageOps

FULL_LONG_SIDE = 2000
THUMB_HEIGHT = 480
QUALITY = 82
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALBUM_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ALBUM_DATE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
SIXTEEN_BIT = {"I", "I;16", "I;16L", "I;16B", "I;16N"}


class CannotWrite(Exception):
    """A copy or the album list could not be written, for example because the disk is full."""


def _cannot_write(path: Path, err: OSError) -> CannotWrite:
    return CannotWrite(f"cannot write {path}: {err.strerror or err}")


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


JEKYLL_HIDDEN = ".#_~"  # Jekyll drops files whose names start with one of these


def output_name(stem: str) -> str:
    """The published file name for a photo called STEM: NFC, no leading character Jekyll would drop."""
    return (_nfc(stem).lstrip(JEKYLL_HIDDEN) or "photo") + ".jpg"


def _flatten_to_rgb(im: Image.Image) -> Image.Image:
    """RGB copy of IM; transparency goes onto white and 16-bit values are scaled, not clipped."""
    if im.mode in SIXTEEN_BIT:
        im = im.point(lambda v: v * (1 / 256)).convert("L")
    if im.has_transparency_data:  # alpha channel, or a palette/colour-key tRNS entry
        rgba = im.convert("RGBA")
        base = Image.new("RGB", rgba.size, (255, 255, 255))
        base.paste(rgba, mask=rgba.getchannel("A"))
        return base
    return im.convert("RGB")


def _save(im: Image.Image, dest: Path, icc: bytes | None) -> None:
    """Write IM as JPEG through a temporary file, so a failure never leaves a half-written photo."""
    tmp = dest.with_name(dest.name + ".part")
    try:
        im.save(tmp, "JPEG", quality=QUALITY, progressive=True, optimize=True,
                **({"icc_profile": icc} if icc else {}))
        os.replace(tmp, dest)
    except OSError as err:
        raise _cannot_write(dest, err) from err
    finally:
        tmp.unlink(missing_ok=True)


def prepare_photo(src: Path, full_dir: Path, thumb_dir: Path) -> dict:
    """Write the full-size and thumbnail versions of SRC; return {"file", "w", "h"} of the full one."""
    with Image.open(src) as opened:
        icc = opened.info.get("icc_profile") if opened.mode in ("RGB", "RGBA") else None
        im = _flatten_to_rgb(ImageOps.exif_transpose(opened))
    im.info = {}  # nothing from the source (comment, XMP, EXIF, DPI) may reach the output

    scale = min(1.0, FULL_LONG_SIDE / max(im.size))
    if scale < 1.0:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
        im.info = {}
    thumb_h = min(THUMB_HEIGHT, im.height)
    thumb = im if thumb_h == im.height else im.resize(
        (max(1, round(im.width * thumb_h / im.height)), thumb_h), Image.LANCZOS)
    thumb.info = {}

    name = output_name(src.stem)
    for folder in (full_dir, thumb_dir):
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as err:
            raise _cannot_write(folder, err) from err
    _save(im, full_dir / name, icc)
    _save(thumb, thumb_dir / name, icc)
    return {"file": name, "w": im.width, "h": im.height}


# ---- albums.yml ----------------------------------------------------------

class _Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):  # indent list items under their key
        return super().increase_indent(flow, False)


def _split_header(text: str) -> tuple[str, str]:
    """The leading block of comment and blank lines, and the rest."""
    lines = text.splitlines(keepends=True)
    n = 0
    while n < len(lines) and (not lines[n].strip() or lines[n].lstrip().startswith("#")):
        n += 1
    return "".join(lines[:n]), "".join(lines[n:])


def _load_albums(path: Path) -> tuple[str, list[dict]]:
    if not path.exists():
        return "", []
    header, body = _split_header(path.read_text(encoding="utf-8"))
    try:
        data = yaml.safe_load(body)
    except yaml.YAMLError as err:
        raise ValueError(f"{path.name} is not valid YAML, so nothing was changed: {err}") from err
    if data is None:
        data = []
    ok = isinstance(data, list) and all(
        isinstance(a, dict) and isinstance(a.get("photos", []) or [], list)
        and all(isinstance(p, dict) for p in (a.get("photos") or []))
        for a in data)
    if not ok:
        raise ValueError(f"{path.name} must be a list of albums, each with a photos list, so nothing was changed")
    return header, data


def _write_albums(path: Path, header: str, albums: list[dict]) -> None:
    albums.sort(key=lambda a: str(a.get("date", "")), reverse=True)
    body = yaml.dump(albums, Dumper=_Dumper, allow_unicode=True, sort_keys=False, default_flow_style=False, width=1000)
    tmp = path.with_name(path.name + ".part")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(header + body, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as err:
        raise _cannot_write(path, err) from err
    finally:
        tmp.unlink(missing_ok=True)


def _same(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:  # one of them doesn't exist
        return False


def _refuse_originals_in_output(src_dir: Path, site_root: Path, album_id: str) -> None:
    """Raise if SRC_DIR is the assets folder or inside it, or is the album's output or thumb folder.

    Compared by identity (os.path.samefile), so letter case, symlinks and firmlinks such as
    /System/Volumes/Data can't get past it. The web copies would overwrite the originals.
    """
    assets = site_root / "assets"
    out_dir = assets / "photos" / album_id
    candidates = {src_dir, *src_dir.parents, src_dir.resolve(), *src_dir.resolve().parents}
    if any(_same(c, assets) for c in candidates) or any(_same(src_dir, d) for d in (out_dir, out_dir / "thumb")):
        raise ValueError(f"{src_dir} is inside the site's assets/ folder, where the web copies are written: "
                         "they would replace the originals. Keep the original photos in a folder outside assets/")


def prepare_album(src_dir: Path, site_root: Path, album_id: str, title: str | None,
                  place: str | None, date: str | None) -> list[dict]:
    """Process the photos in SRC_DIR into assets/photos/<album_id>/ and list them in _data/albums.yml.

    Returns the entries added by this call. TITLE, PLACE and DATE (YYYY-MM) are required for a new
    album and ignored for an existing one, so hand edits are never overwritten. A photo that cannot be read is
    skipped with a message; if something cannot be written (CannotWrite), the album list stays as it was.
    """
    src_dir, site_root = Path(src_dir), Path(site_root)
    if not ALBUM_ID.match(album_id or ""):
        raise ValueError(f"album id {album_id!r} must be lowercase letters, digits and hyphens, starting with a letter or digit")
    if not src_dir.is_dir():
        raise ValueError(f"{src_dir} is not a folder")
    _refuse_originals_in_output(src_dir, site_root, album_id)
    yml = site_root / "_data" / "albums.yml"
    header, albums = _load_albums(yml)
    entry = next((a for a in albums if a.get("id") == album_id), None)
    if entry is None:
        if not (title and title.strip()) or not (place and place.strip()) or not date:
            raise ValueError("a new album needs --title, --place and --date (YYYY-MM)")
        if not ALBUM_DATE.match(date):
            raise ValueError(f"date {date!r} must look like YYYY-MM, for example 2026-11")
        entry = {"id": album_id, "title": title.strip(), "place": place.strip(), "date": date, "photos": []}
        new_album = True
    else:
        new_album = False
    photos = entry.get("photos") or []
    listed = {_nfc(str(p.get("file", ""))).casefold() for p in photos}

    out_dir = site_root / "assets" / "photos" / album_id
    added: list[dict] = []
    taken: dict[str, str] = {}  # output name (casefolded) -> source name that produced it
    for path in sorted((p for p in src_dir.iterdir() if not p.name.startswith(".")),
                       key=lambda p: (_nfc(p.name).casefold(), _nfc(p.name))):
        if path.is_dir():
            print(f"skipped (a folder: run the tool on it too, with the same --album): {path.name}")
            continue
        if path.suffix.lower() not in EXTENSIONS:
            print(f"skipped (unsupported format, export as JPEG first): {path.name}")
            continue
        out_name = output_name(path.stem)
        key = out_name.casefold()
        if key in listed:
            print(f"skipped (already in album; rename it if it is a different photo): {path.name}")
            continue
        if key in taken:
            print(f"skipped (same output name as {taken[key]}): {path.name}")
            continue
        try:
            result = prepare_photo(path, out_dir, out_dir / "thumb")
        except CannotWrite:
            raise
        except Exception:  # damaged or unsupported content: keep going with the others
            print(f"skipped (cannot read image): {path.name}")
            continue
        taken[key] = result["file"]
        added.append(result)

    if added:
        entry["photos"] = photos + added
        if new_album:
            albums.append(entry)
        _write_albums(yml, header, albums)
    return added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make web-sized, metadata-free copies of photos and list them in _data/albums.yml.")
    parser.add_argument("src_dir", type=Path, metavar="SRC_DIR", help="folder with the photos")
    parser.add_argument("--album", required=True, metavar="ID", help="album id: lowercase letters, digits, hyphens")
    parser.add_argument("--title", help="album title (new albums)")
    parser.add_argument("--place", help="album place (new albums)")
    parser.add_argument("--date", help="album month, YYYY-MM (new albums)")
    parser.add_argument("--site-root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="the site's folder (default: the repo this script is in)")
    args = parser.parse_args(argv)
    try:
        added = prepare_album(args.src_dir, args.site_root, args.album, args.title, args.place, args.date)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    except CannotWrite as err:
        print(f"error: {err}\nThe album list is unchanged: nothing was added. Run the same command again once this is solved.",
              file=sys.stderr)
        return 1
    print(f"processed {len(added)} photo(s)" if added else "nothing was processed")
    return 0 if added else 2


if __name__ == "__main__":
    sys.exit(main())
