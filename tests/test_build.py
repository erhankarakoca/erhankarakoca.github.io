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

    assert "Coming soon" in soup(site_empty, "/").get_text()
    page = open_page(base_url_empty + "/")
    assert "Coming soon" in page.inner_text("body")
    assert page.errors == []
