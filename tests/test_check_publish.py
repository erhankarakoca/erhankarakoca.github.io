import subprocess
import sys
from pathlib import Path

import pytest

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
