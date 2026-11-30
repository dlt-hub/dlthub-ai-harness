"""The router index lists every listed workflow toolkit, and no unlisted one.

An unlisted toolkit (`"listed": false`) is installed by name only, for example by customers on a
specific plan, so the index that every workspace loads must not advertise it.
"""

from pathlib import Path

from tests.validate_toolkits.utils import fake_root, toolkit

from tools import validate_toolkits as V


def drift_errors(root: Path, toolkit_names: set[str]) -> list[str]:
    errors: list[str] = []
    V.validate_index_drift(root, toolkit_names, V.build_component_inventory(root), errors)
    return errors


def test_unlisted_toolkit_needs_no_index_row(tmp_path: Path) -> None:
    root = fake_root(tmp_path, ["rest-api-pipeline"])
    toolkit(root, "rest-api-pipeline")
    toolkit(root, "payg-pricing", listed=False)

    assert drift_errors(root, {"rest-api-pipeline", "payg-pricing"}) == []


def test_unlisted_toolkit_in_the_index_is_an_error(tmp_path: Path) -> None:
    root = fake_root(tmp_path, ["payg-pricing"])
    toolkit(root, "payg-pricing", listed=False)

    errors = drift_errors(root, {"payg-pricing"})

    assert len(errors) == 1 and "'payg-pricing' which is not a listed workflow toolkit" in errors[0]


def test_listed_toolkit_missing_from_the_index_is_an_error(tmp_path: Path) -> None:
    root = fake_root(tmp_path, [])
    toolkit(root, "rest-api-pipeline")

    errors = drift_errors(root, {"rest-api-pipeline"})

    assert errors == ["[init] dlthub-router index is missing workflow toolkit 'rest-api-pipeline'"]
