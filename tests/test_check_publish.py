import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import soup
from tools import check_publish as cpub

REPO = Path(__file__).resolve().parent.parent


def about(site: Path, html: str):
    (site / "about").mkdir(parents=True, exist_ok=True)
    (site / "about" / "index.html").write_text(html, encoding="utf-8")


def test_check_publish(tmp_path, capsys):
    about(tmp_path, '<p>Hello</p>\n<div class="ph">Add your bio</div>\n<p>x</p>\n')
    assert cpub.main([str(tmp_path)]) == 1
    assert "About still has placeholders" in capsys.readouterr().out
    about(tmp_path, "<p>Real bio</p>\n")
    assert cpub.main([str(tmp_path)]) == 0
    assert capsys.readouterr().out == ""


def test_find_placeholders_returns_the_lines(tmp_path):
    about(tmp_path, '<p>a</p>\n  <span class="ph">one</span>\n<i class="ph">two</i>\n')
    assert cpub.find_placeholders(tmp_path) == ['<span class="ph">one</span>', '<i class="ph">two</i>']


def test_other_class_names_and_extra_classes(tmp_path):
    about(tmp_path, '<div class="photo">x</div><div class="ph-wide">y</div>\n<div class="about-photo ph">z</div>\n')
    assert cpub.find_placeholders(tmp_path) == ['<div class="about-photo ph">z</div>']


def test_missing_about_page_fails(tmp_path, capsys):
    assert cpub.main([str(tmp_path)]) == 1
    assert "about/index.html" in capsys.readouterr().out


def test_cli_exit_codes(tmp_path):
    script = str(REPO / "tools/check_publish.py")
    about(tmp_path, '<div class="ph"></div>')
    bad = subprocess.run([sys.executable, script, str(tmp_path)], capture_output=True, text=True)
    assert bad.returncode == 1 and "About still has placeholders" in bad.stdout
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
    assert capsys.readouterr().out == f"About still has placeholders\n  {line}\n"


@pytest.mark.parametrize("photo", ['<div class="photo"><img src="/assets/img/me.jpg" alt=""></div>\n', ""])
def test_filled_in_page_passes(tmp_path, photo):
    about(tmp_path, FILLED_IN + photo)
    assert cpub.main([str(tmp_path)]) == 0


def test_built_about_passes_once_its_own_placeholders_are_filled(site_empty, tmp_path):
    """Nothing from the shared layout (menu, footer, theme switch) counts as a placeholder."""
    page = soup(site_empty, "/about/")
    for tag in page.select(".ph"):
        tag["class"] = [c for c in tag["class"] if c != "ph"]
    for link in page.select(".contact a"):
        link["href"] = "https://example.org/"
    for circle in page.select('[aria-label="Photo placeholder"]'):
        circle.decompose()
    about(tmp_path, str(page))
    assert cpub.find_placeholders(tmp_path) == []
