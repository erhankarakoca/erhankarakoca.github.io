"""Fail while the built About page still holds placeholders.

    python3 tools/check_publish.py _site

Uses only the standard library.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CLASS_ATTR = re.compile(r"""class\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
EMPTY_LINK = re.compile(r"""(?<![-\w])href\s*=\s*(?:"#"|'#'|#(?=[\s>/]))""", re.IGNORECASE)
PHOTO_PLACEHOLDER = re.compile(r"""aria-label\s*=\s*(["'])Photo placeholder\1""", re.IGNORECASE)


def _is_placeholder(line: str) -> bool:
    if any("ph" in (m.group(1) or m.group(2) or "").split() for m in CLASS_ATTR.finditer(line)):
        return True
    return bool(EMPTY_LINK.search(line) or PHOTO_PLACEHOLDER.search(line))


def find_placeholders(site_dir: Path) -> list[str]:
    """Lines of about/index.html with a `ph` class, a link to a bare `#`, or the photo placeholder."""
    about = Path(site_dir) / "about" / "index.html"
    lines = about.read_text(encoding="utf-8", errors="replace").splitlines()
    return [line.strip() for line in lines if _is_placeholder(line)]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: check_publish.py SITE_DIR", file=sys.stderr)
        return 1
    try:
        found = find_placeholders(Path(args[0]))
    except FileNotFoundError:
        print("About page not found: about/index.html is missing from the built site")
        return 1
    if found:
        print("About still has placeholders")
        for line in found:
            print(f"  {line}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
