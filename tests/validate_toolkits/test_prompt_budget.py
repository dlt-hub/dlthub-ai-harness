"""The checker sizes the system prompt and the turns it has to fit in.

Two deployed runs died on `max_tokens` because the turn count, not the ceiling, was the budget.
"""

from pathlib import Path

from tests.utils import REPO_ROOT
from tests.validate_toolkits.test_checker_agrees import check_agent

from tools import validate_toolkits as V


def write_agent(root: Path, body: str = "prompt", **frontmatter) -> Path:
    import yaml

    folder = root / "agents" / "a"
    folder.mkdir(parents=True)
    head = yaml.safe_dump({"name": "a", **frontmatter}, sort_keys=False)
    (folder / "AGENT.md").write_text(f"---\n{head}---\n\n{body}\n", encoding="utf-8")
    return folder / "AGENT.md"


def budget(path: Path) -> tuple[list[str], list[str], tuple]:
    frontmatter, body = check_agent.split_frontmatter(path.read_text())
    errors: list[str] = []
    warnings: list[str] = []
    report = check_agent.check_prompt_budget(path, frontmatter, body, errors, warnings)
    return errors, warnings, report


def test_a_prompt_that_fits_passes(tmp_path: Path) -> None:
    path = write_agent(tmp_path, defaults={"limits": {"max_turns": 5, "max_tokens": 1_000_000}})

    errors, warnings, _ = budget(path)

    assert errors == [] and warnings == []


def test_turns_times_the_prompt_over_the_ceiling_fails(tmp_path: Path) -> None:
    path = write_agent(
        tmp_path, body="x" * 40_000, defaults={"limits": {"max_turns": 40, "max_tokens": 50_000}}
    )

    errors, _, _ = budget(path)

    assert len(errors) == 1
    assert "40 turns" in errors[0] and "50,000" in errors[0]


def test_half_the_ceiling_warns(tmp_path: Path) -> None:
    """History is counted on top of the floor, so half the ceiling leaves little room."""
    path = write_agent(
        tmp_path, body="x" * 4_000, defaults={"limits": {"max_turns": 10, "max_tokens": 15_000}}
    )

    errors, warnings, _ = budget(path)

    assert errors == []
    assert len(warnings) == 1 and "over half" in warnings[0]


def test_no_limits_is_neither(tmp_path: Path) -> None:
    path = write_agent(tmp_path)

    errors, warnings, (_, _, _, max_turns, max_tokens) = budget(path)

    assert errors == [] and warnings == []
    assert max_turns is None and max_tokens is None


def test_an_unresolved_reference_warns(tmp_path: Path) -> None:
    path = write_agent(tmp_path, rules=["nowhere:missing"])

    _, warnings, _ = budget(path)

    assert len(warnings) == 1 and "nowhere:missing" in warnings[0]


def inspector() -> Path:
    return REPO_ROOT / V.AI_DIR / "dlthub-platform" / V._AGENTS_PATH / "job-inspector" / "AGENT.md"


def test_the_shipped_inspector_resolves_every_component() -> None:
    path = inspector()
    frontmatter, _ = check_agent.split_frontmatter(path.read_text())

    errors, warnings, (parts, floor, floor_tokens, _, _) = budget(path)

    assert errors == [] and warnings == []
    # the body plus each listed rule and skill, all found in the repo layout
    rules = frontmatter.get("rules") or []
    assert set(parts) == {"body", *frontmatter["skills"], *rules}
    assert floor_tokens == floor // check_agent.CHARS_PER_TOKEN


def test_a_skill_counts_its_description_not_its_body(tmp_path: Path) -> None:
    """Skills load on demand: the prompt carries the name and description, a rule its whole text."""
    skill = tmp_path / ".claude" / "skills" / "s" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: s\ndescription: short\n---\n\n" + "x" * 50_000, encoding="utf-8")
    path = write_agent(tmp_path, skills=["tk:s"])

    _, _, (parts, _, _, _, _) = budget(path)

    assert parts["tk:s"] == len("s: short")


def access_errors(**frontmatter) -> list[str]:
    errors: list[str] = []
    check_agent.check_access(frontmatter, errors)
    return errors


def access_warnings(**frontmatter) -> list[str]:
    errors: list[str] = []
    warnings: list[str] = []
    check_agent.check_access(frontmatter, errors, warnings)
    assert errors == []
    return warnings


def test_tools_without_an_axis_fails() -> None:
    """The server serves the toolkit catalogue alone; every other group's tools need an axis."""
    errors = access_errors(tools=["jobs", "logs"], access={})

    assert len(errors) == 2
    assert "tools lists jobs but access grants no context" in errors[0]
    assert "tools lists logs but access grants no context" in errors[1]


def test_tools_with_an_axis_passes() -> None:
    assert access_errors(tools=["jobs"], access={"context": ["read"]}) == []


def test_a_group_lacking_only_data_waits_for_the_deployment() -> None:
    """`pipeline` is served by `data`, which a deployment grants; the file may leave it out."""
    warnings = access_warnings(tools=["pipeline"], access={"context": ["read"]})

    assert len(warnings) == 1
    assert "tools lists pipeline but access grants no data" in warnings[0]
    assert "deployment grants data: read" in warnings[0]


def test_restore_pipeline_needs_both_its_axes() -> None:
    assert access_warnings(tools=["restore_pipeline"], access={"context": ["read"]}) != []
    assert access_errors(tools=["restore_pipeline"], access={"local": ["read"]}) == [
        "tools lists restore_pipeline but access grants no context and no data;"
        " none of its tools are served"
    ]
    assert access_errors(
        tools=["restore_pipeline"], access={"context": ["read"], "data": ["read"]}
    ) == []


def test_an_unknown_group_is_checked_against_the_axes_as_a_whole() -> None:
    assert len(access_errors(tools=["someplugin"], access={})) == 1
    assert access_errors(tools=["someplugin"], access={"local": ["read"]}) == []


def test_the_toolkit_group_asks_for_no_access() -> None:
    assert access_errors(tools=["toolkit"], access={}) == []


def test_no_tools_is_no_finding() -> None:
    assert access_errors(access={"local": ["read"]}) == []


def test_an_empty_axis_list_does_not_count_as_a_grant() -> None:
    assert len(access_errors(tools=["jobs"], access={"local": []})) == 1


def test_the_shipped_inspector_grants_an_axis_for_its_groups() -> None:
    frontmatter, _ = check_agent.split_frontmatter(inspector().read_text())

    assert access_errors(**frontmatter) == []
