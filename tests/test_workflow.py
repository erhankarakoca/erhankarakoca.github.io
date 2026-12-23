"""The deploy workflow: photo and placeholder checks stand between a push and the public site."""
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "pages.yml"


def load():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def step_name(step) -> str:
    """An action without its version, or the command a step runs."""
    return step["uses"].split("@")[0] if "uses" in step else step["run"].strip()


def test_workflow_order():
    workflow = load()
    steps = workflow["jobs"]["build"]["steps"]
    assert [step_name(s) for s in steps] == [
        "actions/checkout",
        "actions/setup-python",
        "python tools/check_photos.py assets",
        "actions/configure-pages",
        "actions/jekyll-build-pages",
        "python tools/check_photos.py _site",
        "python tools/check_publish.py _site",
        "actions/upload-pages-artifact",
    ]
    assert steps[1]["with"] == {"python-version": "3.12"}
    assert steps[4]["with"] == {"source": "./", "destination": "./_site"}
    # no step may be allowed to fail, or be skipped
    assert not [s for s in steps if "continue-on-error" in s or "if" in s]

    deploy = workflow["jobs"]["deploy"]
    assert deploy["needs"] == "build"
    assert "if" not in deploy
    assert [step_name(s) for s in deploy["steps"]] == ["actions/deploy-pages"]
    assert deploy["environment"]["name"] == "github-pages"


def test_workflow_triggers_and_permissions():
    workflow = load()
    on = workflow[True]  # YAML 1.1 reads the key `on` as the boolean true
    assert set(on) == {"push", "workflow_dispatch"}
    assert on["push"] == {"branches": ["main"]}
    assert workflow["permissions"] == {"contents": "read", "pages": "write", "id-token": "write"}
    assert workflow["concurrency"] == {"group": "pages", "cancel-in-progress": False}
