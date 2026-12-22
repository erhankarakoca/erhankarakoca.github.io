import pytest

PRIVATE = ["tools", "tests", "README.md", "Gemfile", "Gemfile.lock", ".venv", ".superpowers",
           ".claude", "requirements-dev.txt", "pytest.ini", "vendor", ".bundle"]


@pytest.mark.parametrize("fixture", ["site_empty", "site_repo"])
def test_builds_and_keeps_private_folders_out(fixture, request):
    site = request.getfixturevalue(fixture)
    assert (site / "index.html").exists()
    for p in PRIVATE:
        assert not (site / p).exists(), p


def test_site_full_builds(site_full):
    assert (site_full / "index.html").exists()


def test_harness_serves_and_drives_a_page(site_empty, base_url_empty, open_page):
    from tests.conftest import soup  # noqa: F401  (resolved via pythonpath)

    assert "That page does not exist" in soup(site_empty, "/404.html").get_text()
    page = open_page(base_url_empty + "/404.html")
    assert "That page does not exist" in page.inner_text("body")
    assert page.errors == []


def test_clean_copy_keeps_assets_vendor_but_drops_root_vendor(tmp_path):
    from tests.conftest import _clean_copy

    src = tmp_path / "src"
    (src / "assets" / "vendor").mkdir(parents=True)
    (src / "assets" / "vendor" / "lib.js").write_text("x")
    (src / "vendor" / "bundle").mkdir(parents=True)
    (src / "vendor" / "bundle" / "gem.rb").write_text("x")
    (src / ".git").mkdir()
    out = _clean_copy(tmp_path / "out", src)
    assert (out / "assets" / "vendor" / "lib.js").exists()
    assert not (out / "vendor").exists()
    assert not (out / ".git").exists()
