"""Shared fixtures: Jekyll builds, a local server per built site, and Playwright pages."""
import functools
import http.server
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

REPO = Path(__file__).resolve().parent.parent
FIXTURE_SITE = REPO / "tests" / "fixtures" / "site"
ROOT_ONLY_IGNORE = {".git", ".venv", "vendor", "_site", ".jekyll-cache", ".superpowers", ".bundle"}
ANYWHERE_IGNORE = {"__pycache__", ".pytest_cache"}


def _copy_ignore(src: Path):
    """copytree ignore: root-level names only (so assets/vendor/ survives), caches at any depth, and the owner's photo
    albums: the copies start without albums, and a real photo folder can be large."""
    def ignore(directory, names):
        skip = {n for n in names if n in ANYWHERE_IGNORE}
        if Path(directory) == Path(src):
            skip |= {n for n in names if n in ROOT_ONLY_IGNORE}
        elif Path(directory) == Path(src) / "assets":
            skip |= {n for n in names if n == "photos"}
        return skip
    return ignore


def ruby_bin() -> str | None:
    """Directory holding the Ruby to build with: $SITE_RUBY_BIN, then Homebrew's ruby@3.3, then ruby."""
    override = os.environ.get("SITE_RUBY_BIN")
    if override:
        return override
    for formula in ("ruby@3.3", "ruby"):
        for prefix in ("/opt/homebrew/opt", "/usr/local/opt"):
            candidate = Path(prefix) / formula / "bin"
            if (candidate / "bundle").exists():
                return str(candidate)
    return None


def build(src: Path, dest: Path) -> Path:
    """Run `bundle exec jekyll build` for SRC into DEST (production env) and return DEST."""
    env = dict(os.environ, JEKYLL_ENV="production", BUNDLE_GEMFILE=str(REPO / "Gemfile"),
               LC_ALL="en_US.UTF-8", LANG="en_US.UTF-8")
    bin_dir = ruby_bin()
    if bin_dir:
        env["PATH"] = bin_dir + os.pathsep + env["PATH"]
    result = subprocess.run(
        ["bundle", "exec", "jekyll", "build", "-s", str(src), "-d", str(dest)],
        cwd=REPO, env=env, capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"jekyll build failed:\n{result.stdout}\n{result.stderr}")
    return dest


def _clean_copy(dest: Path, src: Path = REPO) -> Path:
    """Copy the repo, with the user's real posts, books and albums emptied out."""
    shutil.copytree(src, dest, ignore=_copy_ignore(src))
    shutil.rmtree(dest / "_posts", ignore_errors=True)
    (dest / "_posts").mkdir()
    for name in ("books.yml", "albums.yml"):
        data = dest / "_data" / name
        if data.exists():
            data.write_text("[]\n")
    return dest


@pytest.fixture(scope="session")
def site_repo(tmp_path_factory) -> Path:
    """The repo built in place (real content), into a temp destination."""
    return build(REPO, tmp_path_factory.mktemp("repo_out") / "site")


@pytest.fixture(scope="session")
def site_empty(tmp_path_factory) -> Path:
    """The repo with no posts, books or albums, built."""
    root = tmp_path_factory.mktemp("empty")
    return build(_clean_copy(root / "src"), root / "site")


# Names with spaces, Turkish letters and URL-special characters must reach the browser intact.
ISTANBUL_PHOTOS = [  # (file name, size): mixed 3:2, 2:3, 16:9 and 1:1
    ("01 İstanbul akşam.jpg", (900, 600)), ("02.jpg", (600, 900)), ("03 a#b%c&d.jpg", (960, 540)),
    ("04.jpg", (900, 600)), ("05.jpg", (600, 600)), ("06.jpg", (900, 600)), ("07.jpg", (600, 900)),
]
ALBUM_B_PHOTOS = [("b1.jpg", (900, 600)), ("b2.jpg", (600, 900)), ("b3.jpg", (600, 600))]
CAPTION = 'A "caption" <b>& more</b>'


def add_fixture_albums(src: Path) -> None:
    """Write the fixture albums into the site copy SRC with prepare_album (no image is committed)."""
    from tests.photo_helpers import make_scene_jpeg
    from tools import prepare_photos as pp

    for album_id, title, place, date, photos in (
            ("istanbul", "Istanbul", "Istanbul, Türkiye", "2026-11", ISTANBUL_PHOTOS),
            ("album-b", "Album B", "Place, country", "2026-08", ALBUM_B_PHOTOS)):
        folder = src.parent / f"originals-{album_id}"
        folder.mkdir()
        for i, (name, size) in enumerate(photos):
            make_scene_jpeg(folder / name, size, i)
        pp.prepare_album(folder, src, album_id, title, place, date)
    yml = src / "_data" / "albums.yml"
    header, albums = pp._load_albums(yml)
    next(a for a in albums if a["id"] == "istanbul")["photos"][1]["caption"] = CAPTION
    pp._write_albums(yml, header, albums)


@pytest.fixture(scope="session")
def site_full(tmp_path_factory) -> Path:
    """The emptied repo with tests/fixtures/site/ overlaid, built."""
    root = tmp_path_factory.mktemp("full")
    src = _clean_copy(root / "src")
    shutil.copytree(FIXTURE_SITE, src, dirs_exist_ok=True)
    add_fixture_albums(src)
    return build(src, root / "site")


def _overlay_build(tmp_path_factory, name: str, fixture: str | None) -> Path:
    root = tmp_path_factory.mktemp(name)
    src = _clean_copy(root / "src")
    if fixture:
        shutil.copytree(REPO / "tests" / "fixtures" / fixture, src, dirs_exist_ok=True)
    return build(src, root / "site")


@pytest.fixture(scope="session")
def site_odd(tmp_path_factory) -> Path:
    """Emptied repo plus tests/fixtures/odd/: a wide table, indented code, odd headings; three posts."""
    return _overlay_build(tmp_path_factory, "odd", "odd")


@pytest.fixture(scope="session")
def site_one(tmp_path_factory) -> Path:
    """Emptied repo plus tests/fixtures/one/: a blog with a single post."""
    return _overlay_build(tmp_path_factory, "one", "one")


def soup(site: Path, url_path: str) -> BeautifulSoup:
    """Parse a built page: "/reading/" resolves to site/reading/index.html."""
    rel = url_path.lstrip("/")
    path = site / rel
    if url_path.endswith("/") or not path.suffix:
        path = path / "index.html"
    return BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")


# an init script for a page: __mb() tells how many megabytes of pictures and drawing buffers it holds on the graphics card
GPU_MEMORY = """(() => { const P = WebGL2RenderingContext.prototype, held = new Map(), at = {}; let unit = 33984, rb = null;
  const on = (k, f) => { const g = P[k]; P[k] = function (...a) { const r = g.apply(this, a); f(...a); return r; }; };
  const size = (w, h, levels = 1, f) => { let s = 0; for (let i = 0; i < levels; i++) s += Math.max(1, w >> i) * Math.max(1, h >> i) * ({ 33321: 1, 33323: 2 }[f] || 4); return s; };   // R8 and RG8: one and two channels
  on('activeTexture', (u) => { unit = u; }); on('bindTexture', (t, x) => { if (t === 3553) at[unit] = x; }); on('bindRenderbuffer', (t, x) => { rb = x; });
  on('texStorage2D', (t, levels, f, w, h) => { if (t === 3553) held.set(at[unit], size(w, h, levels, f)); }); on('deleteTexture', (x) => held.delete(x));
  on('texImage2D', (t, l, f, a, b, c) => { if (t === 3553 && typeof c === 'object' && c) held.set(at[unit], size(c.naturalWidth || c.width, c.naturalHeight || c.height, 14, f)); });   // with its smaller copies
  on('renderbufferStorage', (t, f, w, h) => held.set(rb, size(w, h))); on('renderbufferStorageMultisample', (t, n, f, w, h) => held.set(rb, n * size(w, h)));
  on('deleteRenderbuffer', (x) => held.delete(x)); window.__mb = () => [...held.values()].reduce((a, b) => a + b, 0) / 2 ** 20; })();"""


# an observer that runs after the page's own one looks at a canvas in every frame in which its size changes, just before the browser paints: how many colours it has
WATCH_RESIZE = """(id) => { window.__painted = []; new ResizeObserver(() => { const c = document.createElement('canvas'); c.width = c.height = 32; const x = c.getContext('2d');
  x.drawImage(document.getElementById(id), 0, 0, 32, 32); __painted.push(new Set(new Uint32Array(x.getImageData(0, 0, 32, 32).data.buffer)).size); }).observe(document.getElementById(id)); }"""


def contrast(ink, ground) -> float:
    """The WCAG contrast of a text colour (r, g, b, and opacity if it has one) on a ground colour (r, g, b), 1 to 21."""
    opacity = ink[3] if len(ink) > 3 else 1

    def light(colour):
        parts = [v / 255 / 12.92 if v <= 10.31475 else ((v / 255 + .055) / 1.055) ** 2.4 for v in colour]
        return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]
    low, high = sorted((light([i * opacity + g * (1 - opacity) for i, g in zip(ink, ground)]), light(ground)))
    return (high + .05) / (low + .05)


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class _Server(http.server.ThreadingHTTPServer):
    # the default backlog of 5 drops some of Chromium's parallel connections (ERR_SOCKET_NOT_CONNECTED)
    request_queue_size = 128


def _serve(site: Path):
    handler = functools.partial(_Quiet, directory=str(site))
    server = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture(scope="session")
def base_url_empty(site_empty):
    server = _serve(site_empty)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def base_url_full(site_full):
    server = _serve(site_full)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def base_url_odd(site_odd):
    server = _serve(site_odd)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def base_url_one(site_one):
    server = _serve(site_one)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def _browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        # WebGL is drawn in software. 2D canvas is kept away from it: through it, the research scenes run at 3 frames a second
        # SITE_BROWSER=chrome: the Google Chrome of this computer, instead of the Chromium that Playwright downloads
        browser = p.chromium.launch(channel=os.environ.get("SITE_BROWSER"), args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                          "--disable-accelerated-2d-canvas"])
        yield browser
        browser.close()


@pytest.fixture
def open_page(_browser):
    """Return open_page(url, width, height, color_scheme, reduced_motion, init_script, touch) -> Page.

    page.errors collects console errors and uncaught page errors. Pages close after the test.
    """
    contexts = []

    def _open(url, width=1280, height=900, color_scheme="dark", reduced_motion=False, init_script=None, touch=False):
        context = _browser.new_context(
            viewport={"width": width, "height": height},
            color_scheme=color_scheme,
            reduced_motion="reduce" if reduced_motion else "no-preference",
            has_touch=touch, is_mobile=touch,
        )
        contexts.append(context)
        if init_script:
            context.add_init_script(init_script)
        page = context.new_page()
        page.errors = []
        page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.goto(url)
        return page

    yield _open
    for context in contexts:
        context.close()
