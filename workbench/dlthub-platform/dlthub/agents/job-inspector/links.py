"""Write the workspace entities that an agent summary names as links to their web UI pages.

The agent writes an entity as a code span holding dlt's entity shorthand, `{type}/{unique id}`,
the `id` of an `object` entry in a job result:

| span | page |
|---|---|
| `job-runs/<run id>` | the job run, with its log |
| `job/<job ref>` | the job |
| `pipeline/<pipeline name>` | the pipeline |
| `pipeline-runs/<pipeline run id>` | the pipeline run and its trace |
| `dataset/[<destination>/]<dataset name>` | the dataset |
| `workspace/<workspace id>` | the workspace, only the one the agent runs in |

`pipeline-runs` is not a dlt entity type: the web UI serves the page, and a summary cites the
trace. Only these spans become links. A bare id or a span without a type stays as written, so
nothing is linked as the wrong kind of entity.

The platform checks what it can: a job run, a job, a pipeline run and a pipeline. One it does not
know stays as written, and a job run or a pipeline run gets a label. An entity that cannot be
checked, because there is no SDK, no token or no network, is linked unchecked.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, Iterable, List, Mapping, NamedTuple, Optional, Tuple
from urllib.parse import quote

__all__ = [
    "ENTITY_TYPES",
    "EntityRef",
    "entity_url",
    "find_entities",
    "labels_from_platform",
    "link_summary",
    "linkify",
    "web_ui",
]


class EntityRef(NamedTuple):
    """A workspace entity: its type, and its unique id without the type."""

    type: str  # noqa: A003
    id: str  # noqa: A003

    def __str__(self) -> str:
        return f"{self.type}/{self.id}"


ENTITY_TYPES = ("job-runs", "job", "pipeline-runs", "pipeline", "dataset", "workspace")
"""dlt's `THubEntityType` values and `pipeline-runs`."""

_ENTITY_SPAN = re.compile(r"`(" + "|".join(map(re.escape, ENTITY_TYPES)) + r")/([^`\s]+)`")

_SKIPPED = re.compile(r"```.*?```|\[[^\]\n]*\]\([^)\n]*\)", re.DOTALL)
"""A fenced block or an existing link: nothing inside either becomes a link."""

_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*")
_DATASET = re.compile(r"(?:[A-Za-z0-9_.\-]+/)?([A-Za-z0-9_][A-Za-z0-9_.\-]*)")

_PAGES = {
    # redirects to the run page under its job, which shows the log; the redirect drops a query
    "job-runs": "runs",
    "job": "jobs",
    "pipeline": "pipelines",
    # resolves the pipeline of the run and redirects to its page
    "pipeline-runs": "pipeline-runs",
    "dataset": "datasets",
}
"""The web UI page of each type under `/w/<workspace id>/`, as the web app's `routes.tsx`."""


def web_ui() -> Tuple[str, str]:
    """The web UI base and the workspace id, both empty when not available."""
    try:
        from dlt._workspace._workspace_context import active
        from dlt_runtime import urls

        return urls.web_ui_base(), str(active().runtime_config.workspace_id or "")
    except Exception:  # links are optional: no runtime or workspace leaves the text plain
        return "", ""


def find_entities(text: str) -> List[EntityRef]:
    """The entities that `text` names as typed spans, in order and once each."""
    found: List[EntityRef] = []
    for chunk in _linkable(text or ""):
        for match in _ENTITY_SPAN.finditer(chunk):
            entity = _parse(match.group(1), match.group(2))
            if entity and entity not in found:
                found.append(entity)
    return found


def entity_url(base: str, workspace: str, entity: EntityRef) -> str:
    """The web UI page of `entity` in `workspace`."""
    if entity.type == "workspace":
        return f"{base}/w/{_seg(entity.id)}"
    return f"{base}/w/{_seg(workspace)}/{_PAGES[entity.type]}/{_seg(entity.id)}"


def linkify(
    text: str,
    links: Tuple[str, str] = ("", ""),
    labels: Optional[Mapping[EntityRef, Optional[str]]] = None,
) -> str:
    """`text` with each typed entity span written as a link to its page.

    `labels` holds what the platform said: the link text for an entity, or `None` for one that it
    does not know, which stays as written. An entity missing from `labels` was not checked: it is
    linked with its id as the text.
    """
    base, workspace = links
    if not base or not workspace or not text:
        return text
    known = labels or {}

    def link(match: "re.Match[str]") -> str:
        entity = _parse(match.group(1), match.group(2))
        if entity is None or (entity in known and known[entity] is None):
            return match.group(0)
        if entity.type == "workspace" and entity.id != workspace.lower():
            return match.group(0)
        shown = known.get(entity) or f"`{match.group(2)}`"
        return f"[{shown}]({entity_url(base, workspace, entity)})"

    written: List[str] = []
    last = 0
    for skipped in _SKIPPED.finditer(text):
        written.append(_ENTITY_SPAN.sub(link, text[last : skipped.start()]))
        written.append(skipped.group(0))
        last = skipped.end()
    written.append(_ENTITY_SPAN.sub(link, text[last:]))
    return "".join(written)


def labels_from_platform(
    entities: Iterable[EntityRef], workspace: Any = None
) -> Dict[EntityRef, Optional[str]]:
    """What the platform says about each entity: its link text, or `None` when it does not know it.

    Best effort: an entity that cannot be checked is left out, and so linked unchecked.
    `workspace` is a `dlthub_sdk` workspace, by default the one this run belongs to.
    """
    checkable = [entity for entity in entities if entity.type in _CHECKS]
    if not checkable:
        return {}
    if workspace is None:
        workspace = _connect()
        if workspace is None:
            return {}
    labels: Dict[EntityRef, Optional[str]] = {}
    for entity in checkable:
        try:
            labels[entity] = _CHECKS[entity.type](workspace, entity.id)
        except Exception as ex:
            if _is_missing(ex):
                labels[entity] = None
    return labels


def link_summary(output: Dict[str, Any]) -> Dict[str, Any]:
    """The agent output with the entities in its summary written as links."""
    summary = output.get("summary", "")
    if not summary or not isinstance(summary, str):
        return output
    links = web_ui()
    if not all(links):
        return output
    labels = labels_from_platform(find_entities(summary))
    return {**output, "summary": linkify(summary, links, labels)}


def _linkable(text: str) -> Iterable[str]:
    """The parts of `text` outside fenced blocks and existing links."""
    last = 0
    for skipped in _SKIPPED.finditer(text):
        yield text[last : skipped.start()]
        last = skipped.end()
    yield text[last:]


def _parse(entity_type: str, raw: str) -> Optional[EntityRef]:
    """The entity that a span names, or `None` when its id cannot be one of that type."""
    if entity_type in ("job-runs", "pipeline-runs", "workspace"):
        return EntityRef(entity_type, raw.lower()) if _UUID.fullmatch(raw) else None
    if entity_type == "dataset":
        name = _DATASET.fullmatch(raw)
        return EntityRef(entity_type, name.group(1)) if name else None
    if not _NAME.fullmatch(raw):
        return None
    if entity_type == "job" and not raw.startswith("jobs."):
        raw = f"jobs.{raw}"
    return EntityRef(entity_type, raw)


def _seg(value: str) -> str:
    # as dlt_runtime.urls: every reserved character percent-encoded
    return quote(value, safe="")


def _short_ref(job_ref: str) -> str:
    return job_ref[len("jobs.") :] if job_ref.startswith("jobs.") else job_ref


def _job_run(workspace: Any, run_id: str) -> Optional[str]:
    run = workspace.job_runs.get(id=run_id)
    number, job_ref = getattr(run, "number", None), getattr(run, "job_ref", "")
    run_text = f"run #{number}" if number not in (None, "") else "run"
    return f"`{_short_ref(job_ref)}` {run_text}" if job_ref else run_text


def _job(workspace: Any, job_ref: str) -> Optional[str]:
    job = workspace.jobs.get_by_ref(job_ref)
    return f"`{_short_ref(getattr(job, 'job_ref', '') or job_ref)}`"


def _pipeline_run(workspace: Any, run_id: str) -> Optional[str]:
    run = workspace.telemetry.pipeline_runs.get(id=run_id)
    name = getattr(run, "pipeline_name", "")
    return f"`{name}` pipeline run" if name else "pipeline run"


def _pipeline(workspace: Any, name: str) -> Optional[str]:
    for found in workspace.telemetry.pipelines(pipeline_name=name, limit=5):
        if getattr(found, "pipeline_name", name) == name:
            return f"`{name}`"
    return None


_CHECKS: Dict[str, Callable[[Any, str], Optional[str]]] = {
    "job-runs": _job_run,
    "job": _job,
    "pipeline-runs": _pipeline_run,
    "pipeline": _pipeline,
}


def _is_missing(ex: BaseException) -> bool:
    """The platform refused the lookup: the entity does not exist or its id cannot name one."""
    # by name, so the check needs no SDK import: dlthub_sdk.errors.NotFound and BadRequest
    return any(cls.__name__ in ("NotFound", "BadRequest") for cls in type(ex).__mro__)


def _connect() -> Any:
    """The workspace this run belongs to, or `None` without a token, a workspace or the SDK."""
    try:
        import dlthub_sdk
        from dlt._workspace._workspace_context import active

        config = active().runtime_config
        # the token is not renewed: an expired JWT costs only the checks
        token = str(config.api_key or config.auth_token or "")
        if not token or not config.workspace_id:
            return None
        runtime = dlthub_sdk.connect(
            token=token, base_url=config.api_base_url or "https://api.dlthub.com"
        )
        return runtime.workspaces.get(id=str(config.workspace_id))
    except Exception:
        return None
