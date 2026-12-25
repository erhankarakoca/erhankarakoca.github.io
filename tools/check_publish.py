"""Fail while the built site is not ready to be public: a page still has placeholders, or something that is not part of the
site lies next to its pages, at the top or in about/, photos/, reading/ and research/. Nothing inside assets/ is looked at,
and blog/ is searched for placeholders only: everything you put there is public.

    python3 tools/check_publish.py _site

Uses only the standard library, and runs on Python 3.9.
"""
from __future__ import annotations

import sys
from html.parser import HTMLParser
from pathlib import Path

ABOUT = "about/index.html"
# what the site has at its top level; anything else there got in by accident (notes, a script, an export)
SITE_PARTS = {"404.html", "about", "assets", "blog", "feed.xml", "index.html", "photos", "reading", "research",
              "robots.txt", "sitemap.xml"}
PAGE_FOLDERS = ("about", "photos", "reading", "research")  # each holds its page, index.html, and nothing else
IGNORED = {".DS_Store"}  # written by Finder on a Mac when the folder is opened


class _Placeholders(HTMLParser):
    """Collects the line numbers of placeholder elements: class `ph` on any page; on About also a link to a bare `#`
    and the photo circle. It reads real elements only, so a post may show such HTML in its text or code."""

    def __init__(self, on_about: bool):
        super().__init__()
        self.on_about = on_about
        self.lines: list[int] = []

    def handle_starttag(self, tag, attrs):
        given = {name: value or "" for name, value in attrs}
        empty = given.get("href") == "#" or given.get("aria-label", "").lower() == "photo placeholder"
        if "ph" in given.get("class", "").split() or (self.on_about and empty):
            line = self.getpos()[0]
            if line not in self.lines:
                self.lines.append(line)


def find_placeholders(site_dir: Path) -> list[tuple[str, str]]:
    """(page, line) for every line of a built page that holds a placeholder. The About page must exist. HTML files in
    assets/ are no pages of the site."""
    site_dir = Path(site_dir)
    if not (site_dir / ABOUT).is_file():
        raise FileNotFoundError(ABOUT)
    found = []
    for path in sorted(site_dir.rglob("*.html")):
        page = path.relative_to(site_dir).as_posix()
        if page.startswith("assets/"):
            continue
        html = path.read_text(encoding="utf-8", errors="replace")
        parser = _Placeholders(page == ABOUT)
        parser.feed(html)
        parser.close()
        lines = html.split("\n")
        found += [(page, lines[n - 1].strip()) for n in parser.lines]
    return found


def find_strays(site_dir: Path) -> list[str]:
    """What lies at the top of the built site, or next to a page in the page's own folder, and is not part of it, sorted."""
    site_dir = Path(site_dir)
    found = [p for p in site_dir.iterdir() if p.name not in SITE_PARTS | IGNORED]
    for name in PAGE_FOLDERS:
        found += [p for p in (site_dir / name).glob("*") if p.name not in IGNORED | {"index.html"}]
    return sorted(p.relative_to(site_dir).as_posix() for p in found)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: check_publish.py SITE_DIR", file=sys.stderr)
        return 1
    site = Path(args[0])
    if not site.is_dir():
        print(f"error: {site} is not a folder (build the site first)", file=sys.stderr)
        return 1
    try:
        placeholders = find_placeholders(site)
    except FileNotFoundError:
        print(f"About page not found: {ABOUT} is missing from the built site")
        return 1
    strays = find_strays(site)
    if placeholders:
        print("Placeholders are still there:")
        for page, line in placeholders:
            print(f"  {page}: {line}")
    if strays:
        print("These are not part of the site, but would be public. Move them out of this folder or list them under "
              "`exclude:` in _config.yml. If one should be public, add it to SITE_PARTS in tools/check_publish.py:")
        for name in strays:
            print(f"  {name}")
    return 1 if placeholders or strays else 0


if __name__ == "__main__":
    sys.exit(main())
