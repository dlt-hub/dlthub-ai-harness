"""The Claude Code marketplace lists only the launcher; dlt reads every toolkit from workbench/."""

import json
from pathlib import Path

from tests.utils import REPO_ROOT
from tests.validate_toolkits.utils import toolkit, write

from tools import validate_toolkits as V

LAUNCHER = "dlthub-setup"


def marketplace(root: Path, *entries: dict) -> None:
    write(root / V._MARKETPLACE, json.dumps({"name": "dlthub-ai-harness", "plugins": list(entries)}))


def entry(name: str, version: str = "0.1.0") -> dict:
    return {"name": name, "source": f"./{V.AI_DIR}/{name}", "version": version}


def marketplace_errors(root: Path) -> list[str]:
    errors: list[str] = []
    V.validate_marketplace(root, set(V.build_component_inventory(root)), errors)
    return errors


def test_shipped_marketplace_lists_only_the_launcher() -> None:
    assert marketplace_errors(REPO_ROOT) == []


def test_the_launcher_alone_passes(tmp_path: Path) -> None:
    toolkit(tmp_path, LAUNCHER)
    toolkit(tmp_path, "rest-api-pipeline")
    marketplace(tmp_path, entry(LAUNCHER))

    assert marketplace_errors(tmp_path) == []


def test_a_listed_toolkit_is_an_error(tmp_path: Path) -> None:
    toolkit(tmp_path, LAUNCHER)
    toolkit(tmp_path, "rest-api-pipeline")
    marketplace(tmp_path, entry(LAUNCHER), entry("rest-api-pipeline"))

    errors = marketplace_errors(tmp_path)

    assert len(errors) == 1 and "[rest-api-pipeline] is listed" in errors[0]


def test_a_missing_launcher_is_an_error(tmp_path: Path) -> None:
    toolkit(tmp_path, LAUNCHER)
    marketplace(tmp_path)

    assert marketplace_errors(tmp_path) == [f"[{LAUNCHER}] is missing from {V._MARKETPLACE}"]


def test_the_launcher_version_follows_its_plugin_json(tmp_path: Path) -> None:
    toolkit(tmp_path, LAUNCHER)
    marketplace(tmp_path, entry(LAUNCHER, version="0.2.0"))

    errors = marketplace_errors(tmp_path)

    assert len(errors) == 1 and "version 0.2.0 != plugin.json version 0.1.0" in errors[0]


def test_a_launcher_without_a_folder_is_an_error(tmp_path: Path) -> None:
    marketplace(tmp_path, entry(LAUNCHER))

    assert marketplace_errors(tmp_path) == [
        f"[{LAUNCHER}] is listed in {V._MARKETPLACE} but has no folder in {V.AI_DIR}/"
    ]


def test_a_toolkit_needs_no_marketplace_entry(tmp_path: Path) -> None:
    """A toolkit folder is validated on its own; the full run checks the marketplace apart."""
    toolkit(tmp_path, "rest-api-pipeline")

    errors, _, skills = V.validate(tmp_path, "rest-api-pipeline")

    assert "rest-api-pipeline" in skills
    assert not [e for e in errors if "marketplace" in e]
