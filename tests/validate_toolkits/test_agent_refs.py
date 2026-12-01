"""An agent's skills load on demand, so one from a toolkit that is not a dependency is optional.

A run skips a skill whose toolkit the workspace did not install. A rule is inlined into every
turn, so it has to come with the toolkit.
"""

from tools import validate_toolkits as V


def inventory() -> dict[str, dict]:
    return {
        "platform": {"skills": {"debug"}, "rules": {"resources"}, "dependencies": ["init"]},
        "init": {"skills": {"troubleshoot"}, "rules": {"workspace"}, "dependencies": []},
        "rest-api": {"skills": {"debug-pipeline"}, "rules": {"workflow"}, "dependencies": []},
    }


def test_a_skill_of_a_dependency_passes() -> None:
    optional: list[str] = []

    assert V._check_ref("init:troubleshoot", "skills", "platform", inventory(), optional) is None
    assert optional == []


def test_a_skill_of_another_toolkit_is_noted_not_failed() -> None:
    optional: list[str] = []

    assert V._check_ref("rest-api:debug-pipeline", "skills", "platform", inventory(), optional) is None
    assert len(optional) == 1
    assert "rest-api" in optional[0] and "installed" in optional[0]


def test_an_optional_skill_must_still_resolve() -> None:
    optional: list[str] = []

    msg = V._check_ref("rest-api:missing", "skills", "platform", inventory(), optional)

    assert msg is not None and "does not resolve" in msg


def test_a_rule_of_another_toolkit_fails() -> None:
    msg = V._check_ref("rest-api:workflow", "rules", "platform", inventory())

    assert msg is not None and "not a declared dependency" in msg
