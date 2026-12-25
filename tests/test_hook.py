"""tools/hooks/pre-commit, run by real `git commit` calls in throwaway repositories."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.photo_helpers import make_gps_jpeg, make_plain_jpeg

REPO = Path(__file__).resolve().parent.parent
TURKISH = "01 İstanbul akşam şğü.jpg"


def git_env() -> dict:
    """An environment cut off from the user's git settings and from any outer git command."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="nobody",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="nobody")
    return env


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, env=git_env(), capture_output=True, text=True)


def commits(repo: Path) -> int:
    result = git(repo, "rev-list", "--count", "HEAD")
    return int(result.stdout) if result.returncode == 0 else 0


def commit_all(repo: Path, *extra: str) -> subprocess.CompletedProcess:
    assert git(repo, "add", "-A").returncode == 0
    return git(repo, "commit", "-m", "test", *extra)


@pytest.fixture
def repo(tmp_path) -> Path:
    """An empty repository holding the hook and the checker, with the hook switched on as the README says."""
    root = tmp_path / "my site"  # a space in the path, too
    (root / "tools" / "hooks").mkdir(parents=True)
    shutil.copy2(REPO / "tools" / "check_photos.py", root / "tools")
    shutil.copy2(REPO / "tools" / "hooks" / "pre-commit", root / "tools" / "hooks")
    assert git(root, "init", "-q").returncode == 0
    assert git(root, "config", "core.hooksPath", "tools/hooks").returncode == 0
    (root / "assets").mkdir()
    return root


@pytest.mark.parametrize("name", ["photo.jpg", TURKISH])
def test_gps_photo_is_refused(repo, name):
    make_gps_jpeg(repo / "assets" / name, size=(40, 30))
    result = commit_all(repo)
    assert result.returncode != 0
    assert f"assets/{name}: has a GPS position" in result.stdout + result.stderr
    assert "Commit stopped" in result.stderr
    assert commits(repo) == 0


@pytest.mark.parametrize("name", ["photo.jpg", TURKISH])
def test_clean_photo_is_accepted(repo, name):
    make_plain_jpeg(repo / "assets" / name, size=(40, 30))
    result = commit_all(repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert commits(repo) == 1


def test_commits_without_images_work(repo):
    (repo / "notes.md").write_text("first\n")
    assert commit_all(repo).returncode == 0
    (repo / "notes.md").unlink()  # a commit that only deletes: nothing to check
    result = commit_all(repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert commits(repo) == 2


def test_the_staged_bytes_are_checked_not_the_file_on_disk(repo):
    photo = repo / "assets" / "photo.jpg"
    make_gps_jpeg(photo, size=(40, 30))
    assert git(repo, "add", "-A").returncode == 0
    make_plain_jpeg(photo, size=(40, 30))  # cleaned afterwards, but not added again
    assert git(repo, "commit", "-m", "test").returncode != 0
    assert commits(repo) == 0


def test_a_changed_photo_is_checked_again(repo):
    photo = repo / "assets" / "photo.jpg"
    make_plain_jpeg(photo, size=(40, 30))
    assert commit_all(repo).returncode == 0
    make_gps_jpeg(photo, size=(40, 30))
    assert git(repo, "commit", "-am", "test").returncode != 0
    assert commits(repo) == 1


def test_a_rename_to_a_picture_name_is_checked(repo):
    make_gps_jpeg(repo / "data.json", size=(40, 30))  # accepted by its ending, so it can be committed
    assert commit_all(repo).returncode == 0
    assert git(repo, "mv", "data.json", "photo.jpg").returncode == 0
    result = git(repo, "commit", "-m", "test")
    assert result.returncode != 0
    assert "photo.jpg: has a GPS position" in result.stderr
    assert commits(repo) == 1


def test_a_commit_from_a_subfolder_is_checked(repo):
    make_plain_jpeg(repo / "assets" / "clean.jpg", size=(40, 30))
    assert git(repo / "assets", "add", "clean.jpg").returncode == 0
    result = git(repo / "assets", "commit", "-m", "test")
    assert result.returncode == 0, result.stdout + result.stderr
    make_gps_jpeg(repo / "assets" / "bad.jpg", size=(40, 30))
    assert git(repo / "assets", "add", "bad.jpg").returncode == 0
    result = git(repo / "assets", "commit", "-m", "test")
    assert result.returncode != 0 and "assets/bad.jpg: has a GPS position" in result.stderr
    assert commits(repo) == 1


def assert_stopped_because_the_check_did_not_run(repo, result):
    assert result.returncode != 0
    assert "the location check did not run" in result.stderr
    assert "files listed above" not in result.stderr
    assert commits(repo) == 0


def test_missing_python_blocks_the_commit(repo, tmp_path):
    (repo / "notes.md").write_text("first\n")
    assert git(repo, "add", "-A").returncode == 0
    tools = tmp_path / "bin"  # everything the hook needs, except python3
    tools.mkdir()
    for name in ("git", "sh", "mktemp", "rm", "mkdir"):
        (tools / name).symlink_to(shutil.which(name))
    result = subprocess.run([str(tools / "git"), "commit", "-m", "test"], cwd=repo,
                            env=dict(git_env(), PATH=str(tools)), capture_output=True, text=True)
    assert "python3" in result.stderr
    assert_stopped_because_the_check_did_not_run(repo, result)


def test_a_crashing_checker_blocks_the_commit(repo):
    (repo / "tools" / "check_photos.py").write_text("raise RuntimeError('broken checker')\n")
    result = commit_all(repo)
    assert "broken checker" in result.stderr
    assert_stopped_because_the_check_did_not_run(repo, result)


def test_hook_is_committed_as_executable():
    listed = subprocess.run(["git", "ls-files", "-s", "tools/hooks/pre-commit"], cwd=REPO,
                            capture_output=True, text=True, check=True).stdout
    assert listed.startswith("100755 ")


def test_the_readme_switches_the_hook_on_before_the_first_commit():
    """It is off in every fresh copy, and a pushed photo is public for good."""
    first = (REPO / "README.md").read_text(encoding="utf-8").split("### The first time", 1)[1].split("### After that")[0]
    assert -1 < first.find("git config core.hooksPath tools/hooks") < first.find("git commit")
    # a comment behind a command is passed on to it by a zsh with its default settings
    text = (REPO / "README.md").read_text(encoding="utf-8")
    assert [line for block in text.split("```sh\n")[1:] for line in block.split("```")[0].split("\n") if "#" in line] == []
