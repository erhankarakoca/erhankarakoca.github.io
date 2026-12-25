import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import _clean_copy, build, soup
from tools import check_publish as cpub

REPO = Path(__file__).resolve().parent.parent


def page(site: Path, rel: str, html: str):
    (site / rel).parent.mkdir(parents=True, exist_ok=True)
    (site / rel).write_text(html, encoding="utf-8")


def about(site: Path, html: str):
    page(site, "about/index.html", html)


def test_check_publish(tmp_path, capsys):
    about(tmp_path, '<p>Hello</p>\n<div class="ph">Add your bio</div>\n<p>x</p>\n')
    assert cpub.main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "Placeholders are still there" in out and 'about/index.html: <div class="ph">Add your bio</div>' in out
    about(tmp_path, "<p>Real bio</p>\n")
    assert cpub.main([str(tmp_path)]) == 0
    assert capsys.readouterr().out == ""


def test_find_placeholders_returns_the_page_and_the_line(tmp_path):
    about(tmp_path, '<p>a</p>\n  <span class="ph">one</span> <b class="ph">same line</b>\n<i class="ph">two</i>\n')
    assert cpub.find_placeholders(tmp_path) == [
        ("about/index.html", '<span class="ph">one</span> <b class="ph">same line</b>'),
        ("about/index.html", '<i class="ph">two</i>')]


def test_every_page_is_checked(tmp_path):
    about(tmp_path, "<p>Real bio</p>")
    page(tmp_path, "index.html", "<h1>Home</h1>")
    page(tmp_path, "blog/index.html", '<h1>Blog</h1>\n<p><span class="ph">What you write about.</span></p>')
    page(tmp_path, "blog/2026/post/index.html", '<p class="lead ph">x</p>')
    page(tmp_path, "404.html", '<p class="ph">x</p>')
    assert [where for where, _line in cpub.find_placeholders(tmp_path)] == [
        "404.html", "blog/2026/post/index.html", "blog/index.html"]


def test_what_is_in_assets_is_not_judged(tmp_path):
    """An exported notebook, for example, may use the class for its own purposes."""
    about(tmp_path, "<p>Real bio</p>")
    page(tmp_path, "assets/files/notebook.html", '<div class="ph">x</div>')
    assert cpub.main([str(tmp_path)]) == 0


def test_html_that_a_page_only_shows_is_no_placeholder(tmp_path):
    about(tmp_path, '<p>done</p>\n<!-- <span class="ph">an old one</span> -->')
    page(tmp_path, "blog/2026/html/index.html",
         '<p>Write <code>&lt;span class="ph"&gt;text&lt;/span&gt;</code> or <code>class="ph"</code>.</p>\n'
         '<a class="top" href="#">Back to top</a>\n<script>var s = \'<b class="ph">\';</script>')
    assert cpub.find_placeholders(tmp_path) == []


def test_a_post_about_placeholders_can_be_published(tmp_path):
    """The same through Jekyll: inline code, a code block and indented code that show the class."""
    src = _clean_copy(tmp_path / "src")
    (src / "_posts" / "2026-01-01-html.md").write_text(
        '---\ntitle: "How this site marks placeholders"\n---\nWrite `<span class="ph">text</span>` or `class="ph"`.\n\n'
        '```html\n<span class="ph">your text</span> <a href="#">x</a>\n```\n\n    <b class="ph">indented</b>\n')
    site = build(src, tmp_path / "site")
    assert [where for where, _line in cpub.find_placeholders(site) if where.startswith("blog/")] == []


def test_other_class_names_and_extra_classes(tmp_path):
    about(tmp_path, '<div class="photo">x</div><div class="ph-wide">y</div>\n<div class="about-photo ph">z</div>\n')
    assert cpub.find_placeholders(tmp_path) == [("about/index.html", '<div class="about-photo ph">z</div>')]


def test_missing_about_page_fails(tmp_path, capsys):
    assert cpub.main([str(tmp_path)]) == 1
    assert "about/index.html" in capsys.readouterr().out


def test_missing_folder_fails(tmp_path, capsys):
    assert cpub.main([str(tmp_path / "nope")]) == 1
    assert "nope" in capsys.readouterr().err


def test_cli_exit_codes(tmp_path):
    script = str(REPO / "tools/check_publish.py")
    about(tmp_path, '<div class="ph"></div>')
    bad = subprocess.run([sys.executable, script, str(tmp_path)], capture_output=True, text=True)
    assert bad.returncode == 1 and "Placeholders are still there" in bad.stdout
    about(tmp_path, "<p>ok</p>")
    assert subprocess.run([sys.executable, script, str(tmp_path)]).returncode == 0


@pytest.mark.skipif(not Path("/usr/bin/python3").exists(), reason="no system Python")
def test_check_scripts_run_with_the_system_python(tmp_path):
    """The README and the workflow run both checks with a plain python3, which may be 3.9."""
    (tmp_path / "about").mkdir()
    (tmp_path / "about" / "index.html").write_text("<p>done</p>\n")
    for script in ("check_photos.py", "check_publish.py"):
        result = subprocess.run(["/usr/bin/python3", str(REPO / "tools" / script), str(tmp_path)],
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


FILLED_IN = ('<div class="contact"><a href="https://github.com/someone"><b>GitHub</b></a></div>\n'
             '<a href="#education">Education</a> <a href=\'/blog/#top\'>Blog</a> <span data-href="#">x</span>\n')


@pytest.mark.parametrize("line", [
    '<a href="#"><b>Email</b></a>',
    "<a href='#'>x</a>",
    "<a class=x href=#>x</a>",
    '<div class="photo" role="img" aria-label="Photo placeholder"><span>EK</span></div>',
])
def test_empty_link_or_photo_placeholder_alone_fails(tmp_path, capsys, line):
    about(tmp_path, f"{FILLED_IN}  {line}\n")
    assert cpub.main([str(tmp_path)]) == 1
    assert f"about/index.html: {line}\n" in capsys.readouterr().out


@pytest.mark.parametrize("photo", ['<div class="photo"><img src="/assets/img/me.jpg" alt=""></div>\n', ""])
def test_filled_in_page_passes(tmp_path, photo):
    about(tmp_path, FILLED_IN + photo)
    assert cpub.main([str(tmp_path)]) == 0


def test_built_about_passes_once_its_own_placeholders_are_filled(site_empty, tmp_path):
    """Nothing from the shared layout (menu, footer, theme switch) counts as a placeholder."""
    built = soup(site_empty, "/about/")
    for tag in built.select(".ph"):
        tag["class"] = [c for c in tag["class"] if c != "ph"]
    for link in built.select(".contact a"):
        link["href"] = "https://example.org/"
    for circle in built.select('[aria-label="Photo placeholder"]'):
        circle.decompose()
    about(tmp_path, str(built))
    assert cpub.find_placeholders(tmp_path) == []


def test_only_about_has_placeholders(site_full):
    assert {where for where, _line in cpub.find_placeholders(site_full)} <= {"about/index.html"}


# --- files that are not part of the site ---

def test_everything_jekyll_builds_belongs_to_the_site(site_full):
    assert cpub.find_strays(site_full) == []


def test_stray_files_stop_the_deploy_and_are_no_pages(tmp_path, capsys):
    """Notes left in the folder are never made into pages, and the check names what would still be copied: at the top, and
    next to a page in the page's own folder. What is in assets/ is public, but no page either."""
    src = _clean_copy(tmp_path / "src")
    for name in ("CLAUDE.md", "NOTES.md", "old/TODO.md", "assets/img/raw/README.md", "research/todo.md", "research/README.md",
                 "about/old/TODO.md"):
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        (src / name).write_text("# Private notes\n\nNot for the web.\n")
    (src / "research" / "draft.pdf").write_bytes(b"%PDF-1.7\n%%EOF\n")
    site = build(src, tmp_path / "site")
    assert not [p for p in site.rglob("*.html") if "Private notes" in p.read_text(encoding="utf-8")]
    listed = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert not [name for name in ("CLAUDE", "NOTES", "TODO", "todo", "README", "raw") if name in listed]
    strays = ["CLAUDE.md", "NOTES.md", "about/old", "old", "research/README.md", "research/draft.pdf", "research/todo.md"]
    assert cpub.find_strays(site) == strays
    about(site, "<p>Real bio</p>\n")
    assert cpub.main([str(site)]) == 1
    out = capsys.readouterr().out
    assert "not part of the site" in out and "exclude" in out and "_config.yml" in out
    assert [line.strip() for line in out.splitlines() if line.startswith("  ")] == strays


def test_a_finder_file_is_no_stray(tmp_path):
    about(tmp_path, "<p>ok</p>")
    for folder in (tmp_path, tmp_path / "about"):
        (folder / ".DS_Store").write_bytes(b"\0\1")
    assert cpub.find_strays(tmp_path) == []
