import pytest

PRIVATE = ["tools", "tests", "README.md", "Gemfile", "Gemfile.lock", ".venv", ".superpowers",
           ".claude", "requirements-dev.txt", "pytest.ini", "vendor", ".bundle"]


@pytest.mark.parametrize("fixture", ["site_empty", "site_repo"])
def test_builds_and_keeps_private_folders_out(fixture, request):
    site = request.getfixturevalue(fixture)
    assert (site / "index.html").exists()
    for p in PRIVATE:
        assert not (site / p).exists(), p


def test_a_mistake_in_a_posts_front_matter_stops_the_build(tmp_path):
    """An unquoted colon in a title. Without strict_front_matter the post goes online untitled, with today's date."""
    from tests.conftest import _clean_copy, build

    src = _clean_copy(tmp_path / "src")
    (src / "_posts" / "2026-01-01-colon.md").write_text("---\ntitle: Channel estimation: a first note\n---\nWords.\n")
    with pytest.raises(RuntimeError, match=r"2026-01-01-colon\.md[^\n]*line 2"):
        build(src, tmp_path / "site")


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
    for folder in ("photos", "img"):
        (src / "assets" / folder).mkdir()
        (src / "assets" / folder / "a.jpg").write_text("x")
    out = _clean_copy(tmp_path / "out", src)
    assert (out / "assets" / "vendor" / "lib.js").exists()
    assert not (out / "vendor").exists()
    assert not (out / ".git").exists()
    # the owner's albums are not copied (there may be many photos); pictures that posts and About show are
    assert not (out / "assets" / "photos").exists() and (out / "assets" / "img" / "a.jpg").exists()
