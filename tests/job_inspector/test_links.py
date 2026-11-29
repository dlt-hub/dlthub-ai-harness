"""Tests for `links.py`, which writes the typed entity spans of an agent summary as web UI links."""

import importlib.util
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest

from tests.utils import REPO_ROOT

AGENT_DIR = REPO_ROOT / "workbench/dlthub-platform/dlthub/agents"
_spec = importlib.util.spec_from_file_location("links", AGENT_DIR / "job-inspector" / "links.py")
assert _spec and _spec.loader
links = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(links)

E = links.EntityRef
BASE, WS = "https://app.example", "651acf34-b692-4daf-a65c-4d83e4917ede"
WEB = (BASE, WS)
RUN = "7182fef4-14c1-4e71-a4b0-fab9ce404829"
PIPELINE_RUN = "83cfcf1f-57f7-4230-a208-559c05a921a9"
JOB = "jobs.orders_report.orders_report"
RUN_URL = f"{BASE}/w/{WS}/runs/{RUN}"
JOB_URL = f"{BASE}/w/{WS}/jobs/{JOB}"


# find_entities


def test_finds_each_typed_span_in_order_once():
    text = (
        f"`job/{JOB}` failed (`job-runs/{RUN}` line 68), see `job-runs/{RUN}` again;"
        f" `pipeline/jaffle` wrote `dataset/jaffle_dataset` (`pipeline-runs/{PIPELINE_RUN}`)"
    )
    assert links.find_entities(text) == [
        E("job", JOB),
        E("job-runs", RUN),
        E("pipeline", "jaffle"),
        E("dataset", "jaffle_dataset"),
        E("pipeline-runs", PIPELINE_RUN),
    ]


@pytest.mark.parametrize(
    "text",
    [
        f"bare {RUN} and {JOB}",
        f"`{RUN}` and `{JOB}` without a type",
        f"`dlthub job runs logs {RUN}`",
        "`orders_report.py` line 9, `cursor_path=\"ordered_at\"`",
        "`job-runs/not-a-uuid`, `pipeline-runs/123`, `workspace/main`",
        "`jobs/x` and `pipelines/x`: plural types that dlt does not have",
    ],
)
def test_finds_nothing_but_a_well_formed_typed_span(text: str):
    assert links.find_entities(text) == []


def test_ignores_spans_in_fenced_blocks_and_existing_links():
    text = f"```\n`job-runs/{RUN}`\n```\n[`job/{JOB}`](https://elsewhere/x)"
    assert links.find_entities(text) == []


def test_reads_a_job_ref_without_its_prefix_a_dataset_with_its_destination_and_any_case():
    text = f"`job/orders_report.orders_report` `dataset/playground/jaffle_dataset` `job-runs/{RUN.upper()}`"
    assert links.find_entities(text) == [
        E("job", JOB),
        E("dataset", "jaffle_dataset"),
        E("job-runs", RUN),
    ]


def test_an_entity_reads_back_as_its_shorthand():
    assert str(E("job-runs", RUN)) == f"job-runs/{RUN}"


# entity_url


@pytest.mark.parametrize(
    "entity, path",
    [
        (E("job-runs", RUN), f"/w/{WS}/runs/{RUN}"),
        (E("job", JOB), f"/w/{WS}/jobs/{JOB}"),
        (E("pipeline", "jaffle"), f"/w/{WS}/pipelines/jaffle"),
        (E("pipeline-runs", PIPELINE_RUN), f"/w/{WS}/pipeline-runs/{PIPELINE_RUN}"),
        (E("dataset", "jaffle_dataset"), f"/w/{WS}/datasets/jaffle_dataset"),
        (E("workspace", WS), f"/w/{WS}"),
    ],
)
def test_each_type_opens_its_web_ui_page(entity: Any, path: str):
    assert links.entity_url(BASE, WS, entity) == BASE + path


def test_an_id_is_percent_encoded():
    assert links.entity_url(BASE, WS, E("pipeline", "a/b")) == f"{BASE}/w/{WS}/pipelines/a%2Fb"


# linkify


def test_an_unchecked_entity_is_linked_with_its_id_as_the_text():
    out = links.linkify(f"(`job-runs/{RUN}` line 68)", WEB)
    assert out == f"([`{RUN}`]({RUN_URL}) line 68)"


def test_a_label_from_the_platform_becomes_the_link_text():
    labels = {E("job-runs", RUN): "`orders_report.orders_report` run #2"}
    out = links.linkify(f"(`job-runs/{RUN}` line 68)", WEB, labels)
    assert out == f"([`orders_report.orders_report` run #2]({RUN_URL}) line 68)"


def test_an_entity_the_platform_does_not_know_stays_as_written():
    """A pipeline run id written as a job run: the platform knows no such job run."""
    text = f"(`job-runs/{PIPELINE_RUN}`)"
    assert links.linkify(text, WEB, {E("job-runs", PIPELINE_RUN): None}) == text


def test_a_job_ref_keeps_how_the_agent_wrote_it():
    out = links.linkify("`job/orders_report.orders_report`", WEB)
    assert out == f"[`orders_report.orders_report`]({JOB_URL})"


def test_only_the_workspace_of_the_run_is_linked():
    other = "00000000-0000-4000-8000-000000000000"
    out = links.linkify(f"`workspace/{WS}` not `workspace/{other}`", WEB)
    assert out == f"[`{WS}`]({BASE}/w/{WS}) not `workspace/{other}`"


def test_untyped_spans_bare_ids_fences_and_links_are_left_alone():
    text = (
        f"`orders_report.py` line 9, bare {RUN}, `{JOB}`\n"
        f"```\n`job-runs/{RUN}`\n```\n"
        f"[`job/{JOB}`](https://elsewhere/x)"
    )
    assert links.linkify(text, WEB) == text


def test_linking_twice_changes_nothing():
    labels = {E("job-runs", RUN): "`orders_report.orders_report` run #2"}
    once = links.linkify(f"`job-runs/{RUN}` and `job/{JOB}`", WEB, labels)
    assert links.linkify(once, WEB, labels) == once


def test_nothing_is_linked_without_a_web_ui_or_a_workspace():
    text = f"`job-runs/{RUN}`"
    assert links.linkify(text, ("", "")) == text
    assert links.linkify(text, (BASE, "")) == text


# labels_from_platform


class NotFound(Exception):
    """Named as `dlthub_sdk.errors.NotFound`, which is all the check looks at."""


class BadRequest(Exception):
    pass


class FakeWorkspace:
    """The parts of a `dlthub_sdk` workspace that the checks call."""

    def __init__(self, error: Exception = NotFound()) -> None:
        self.error = error
        self.calls: List[str] = []
        self.job_runs = SimpleNamespace(get=self._job_run)
        self.jobs = SimpleNamespace(get_by_ref=self._job)
        self.telemetry = SimpleNamespace(
            pipeline_runs=SimpleNamespace(get=self._pipeline_run), pipelines=self._pipelines
        )

    def _job_run(self, *, id: str) -> Any:  # noqa: A002
        self.calls.append(f"job-runs/{id}")
        if id != RUN:
            raise self.error
        return SimpleNamespace(id=RUN, number=2, job_ref=JOB)

    def _job(self, ref: str) -> Any:
        self.calls.append(f"job/{ref}")
        if ref != JOB:
            raise self.error
        return SimpleNamespace(job_ref=JOB)

    def _pipeline_run(self, *, id: str) -> Any:  # noqa: A002
        self.calls.append(f"pipeline-runs/{id}")
        if id != PIPELINE_RUN:
            raise self.error
        return SimpleNamespace(id=PIPELINE_RUN, pipeline_name="jaffle")

    def _pipelines(self, *, pipeline_name: str, limit: int) -> Any:
        self.calls.append(f"pipeline/{pipeline_name}")
        # a filter that also returns names it only contains
        return iter([SimpleNamespace(pipeline_name=n) for n in ("jaffle_v2", "jaffle")])


def test_the_platform_labels_what_it_knows():
    entities = [
        E("job-runs", RUN),
        E("job", JOB),
        E("pipeline-runs", PIPELINE_RUN),
        E("pipeline", "jaffle"),
    ]
    assert links.labels_from_platform(entities, FakeWorkspace()) == {
        E("job-runs", RUN): "`orders_report.orders_report` run #2",
        E("job", JOB): "`orders_report.orders_report`",
        E("pipeline-runs", PIPELINE_RUN): "`jaffle` pipeline run",
        E("pipeline", "jaffle"): "`jaffle`",
    }


@pytest.mark.parametrize("error", [NotFound(), BadRequest()])
def test_an_entity_the_platform_refuses_is_unknown(error: Exception):
    entities = [
        E("job-runs", PIPELINE_RUN),
        E("job", "jobs.nope.nope"),
        E("pipeline-runs", RUN),
        E("pipeline", "jaff"),
    ]
    labels = links.labels_from_platform(entities, FakeWorkspace(error))
    assert labels == {entity: None for entity in entities}


def test_an_entity_that_cannot_be_checked_is_left_out():
    """A network failure says nothing about the entity: it is linked unchecked."""
    labels = links.labels_from_platform([E("job-runs", PIPELINE_RUN)], FakeWorkspace(ConnectionError()))
    assert labels == {}


def test_datasets_and_workspaces_are_not_checked():
    workspace = FakeWorkspace()
    assert links.labels_from_platform([E("dataset", "x"), E("workspace", WS)], workspace) == {}
    assert workspace.calls == []


def test_no_platform_yields_no_labels(monkeypatch: pytest.MonkeyPatch):
    """Without `dlthub_sdk`, a token or a workspace there is nothing to connect to."""
    monkeypatch.setattr(links, "_connect", lambda: None)
    assert links.labels_from_platform([E("job-runs", RUN)]) == {}


def test_nothing_to_check_connects_to_nothing(monkeypatch: pytest.MonkeyPatch):
    def fail() -> Any:
        raise AssertionError("connected with nothing to check")

    monkeypatch.setattr(links, "_connect", fail)
    assert links.labels_from_platform([E("dataset", "x")]) == {}


# link_summary


def test_link_summary_links_the_summary_and_keeps_the_rest(monkeypatch: pytest.MonkeyPatch):
    seen: Dict[str, Any] = {}

    def labels(entities: Any) -> Dict[Any, Any]:
        seen["entities"] = list(entities)
        return {E("job-runs", RUN): "`orders_report.orders_report` run #2"}

    monkeypatch.setattr(links, "web_ui", lambda: WEB)
    monkeypatch.setattr(links, "labels_from_platform", labels)
    output = {"status": "succeeded", "summary": f"(`job-runs/{RUN}` line 36)", "classification": "code"}

    out = links.link_summary(output)

    assert out["summary"] == f"([`orders_report.orders_report` run #2]({RUN_URL}) line 36)"
    assert out["status"] == "succeeded" and out["classification"] == "code"
    assert output["summary"] == f"(`job-runs/{RUN}` line 36)"
    assert seen["entities"] == [E("job-runs", RUN)]


def test_link_summary_asks_the_platform_nothing_outside_a_workspace(monkeypatch: pytest.MonkeyPatch):
    """On a local replay `web_ui` resolves nothing: the summary stays and nothing is looked up."""

    def fail(entities: Any) -> Dict[Any, Any]:
        raise AssertionError("looked up without a workspace")

    monkeypatch.setattr(links, "web_ui", lambda: ("", ""))
    monkeypatch.setattr(links, "labels_from_platform", fail)
    output = {"summary": f"`job-runs/{RUN}`"}
    assert links.link_summary(output) is output


def test_link_summary_returns_an_output_without_a_summary_as_it_came():
    output = {"status": "aborted", "summary": ""}
    assert links.link_summary(output) is output
