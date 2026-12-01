# Testing and deploying an agent

How an agent job is declared, run and deployed is in the dlt docs:
`https://dlthub.com/docs/hub/agents.md` for the tasks and
`https://dlthub.com/docs/hub/agents/agent-definitions.md` for every argument, trigger and
configuration key. This file holds the stops and traps that deployed runs found, the offline test,
and the hook that reads rows. The definition itself is in
[agent-md-reference.md](agent-md-reference.md).

## Deploy stops

**Never write data access, never `prod`.** A deployment gives an agent job the default profile of
the data access that its definition declares
(`https://dlthub.com/docs/hub/agents/agent-definitions.md#profile-of-an-agent-job`):

- no `data` in `access`: `no-access`, which holds no data credentials. Declare no profile.
- `data: read`: `access`. Give `access` settings files with read-only credentials first. Without
  them the job gets `prod`, and deploy only warns.
- a job that must not share `access`: a profile of its own with `require={"profile": "<name>"}`,
  as step 3 of (`configure-job-profiles`) shows.

Nothing rejects an explicit `require={"profile": "prod"}`. Work that needs production write
credentials belongs in a pipeline or a plain job that a person wrote.

**Triggers that would loop.** `job.fail:*` expands onto every other job, agent jobs included. A
failure there is inspected, the inspection fails in turn, and it starts the first agent again. Name
the jobs, tag them, or watch `job.fail:pipeline_name:*`. A tag that matches no job is reported at
deploy time as `matched no job`.

**`agent.verbosity` stays at 1**, the default. At 0 the log keeps tool names only, and every check
that reads the tool arguments or the agent's own statements goes blind.

**A path reference needs `name=`.** `run.agent("agents/<name>")` takes its job name from the
reference, and a path is no Python identifier, so the deploy fails with `InvalidJobName`.

**Pin a floor for the loop.** The runner installs `pydantic-ai-slim` with no version bound, and a
workspace whose other pins push the solver back gets an old loop that fails to import. Put
`pydantic-ai-slim>=2.52.0` beside the other workspace dependencies.

**The model and its key are configuration.** They resolve like any dlt setting, from the `agent`
section for every agent job, or `jobs.<section>.<job>.agent` for one job
(`https://dlthub.com/docs/hub/agents/agent-definitions.md#model-and-credentials`). Ask the user
whether they keep them in the settings files or as workspace variables, and use one of the two:
a key in both places makes local and deployed runs use different keys.

In the settings files:

```toml
# .dlt/config.toml
[agent]
model = "anthropic:claude-sonnet-5"
```

```toml
# .dlt/secrets.toml
[agent]
api_key = "<paste-your-api-key-here>"
```

- **Write the key as a placeholder** with `secrets_update_fragment`, as (`setup-secrets`) does for
  every secret, and ask the person to paste the key into the file. Never pass the key through a
  tool, a command line, an `export` or the conversation, and never read it back.
- **Use the shared `.dlt/secrets.toml`**, not a profile's file. An agent job without `data` runs on
  `no-access`, which reads only the shared settings files, so a key in `prod.secrets.toml` never
  reaches it. The shared files deploy with every environment, and a local run reads them too.
- **The four are one set.** `model`, `api_key`, `api_url` and `api_version` come all from the
  workspace or all from the runtime's own endpoint. Setting `api_key` alone sends the default model
  to the public endpoint and gets `401 API key is invalid`. Azure takes `api_url` and
  `api_version` in `config.toml` beside the model.

As workspace variables, often more convenient for a person: set once from a terminal, every agent
job of the workspace deployment gets them, and they override the settings files on the runner.
`AGENT__MODEL`, `AGENT__API_URL` and `AGENT__API_VERSION` are plain, `AGENT__API_KEY` is secret:

```bash
dlthub variable set AGENT__MODEL --value 'anthropic:claude-sonnet-5' --plain --workspace
dlthub variable set AGENT__API_KEY --secret --workspace   # the user runs it and types the key
```

- You may run the plain ones. Give the user the secret one: without `--value` it prompts, so the
  key stays out of the shell history. Never pipe or pass the key yourself.
- A local run gets the plain variables, not the secret ones, and dies at
  `Set the ANTHROPIC_API_KEY environment variable`. For a local run the user exports
  `AGENT__API_KEY` in their own terminal and says when it is set. You never export it, and never
  read it back.

| Provider | Smallest model that fits the shipped agents | Alias |
|---|---|---|
| Anthropic | `anthropic:claude-sonnet-5` | `sonnet` |
| OpenAI | `openai:gpt-5.4-mini` | `gpt-mini` |
| Azure OpenAI | `azure:<your deployment>`, with `api_url` and `api_version` | none |
| Google | `google:gemini-3.5-flash` | `gemini` |

**Read the result** with `dlthub job runs result <run id> --json`, or `--only-payload` for the agent
output alone. `dlthub_get_job_run_result` is the same artifact through the MCP server.

## Check it offline, before it costs a run

Three calls exercise a definition with no provider key and no tokens spent. Run them before the
first deployed run, and again whenever the frontmatter changes.

**The spec.** `load_agent_spec` holds the `AGENT.md` to the contract, so a bad `access` verb, an
empty body or an `inputs.prompt` fails here and not at manifest time:

```python
from dlt._workspace.deployment.agent.manifest import load_agent_spec

spec = load_agent_spec("agents/<name>")
```

**The hooks.** `load_agent_module` imports `agent.py` the way a run does, as a package, so
`from .coverage import collect` works inside it:

```python
from dlt._workspace.deployment.agent.manifest import load_agent_module

module = load_agent_module("agents/<name>")
assert module.validate_input({"audit_date": "2026-10-01"})["coverage"]
```

**The whole loop, with the model answered offline.** Subclass `PydanticAILoop`, return
pydantic-ai's `TestModel` from `_build_model`, register the subclass through the
`plug_agent_loop` plugin hook, and name its `LOOP_TYPE` in `loop=`. The run then renders the
prompt, runs the hooks, wires the tools, and validates the output against the schema. Both the
subclass and the registration are needed: an unregistered loop type raises `UnknownAgentLoop`, and
without `loop=` the job calls the real provider.

```python
import pytest
from pydantic_ai.models.test import TestModel

from dlt.common.configuration.plugins import hookimpl, manager
from dlt._workspace.deployment.agent.loops.pydantic_ai import PydanticAILoop
from dlt.hub import run


class NullModelLoop(PydanticAILoop):
    LOOP_TYPE = "null-pydantic-ai"
    output = None
    """What the model answers. `None` lets `TestModel` fill it from the declared schema."""

    def _build_model(self):
        return TestModel(call_tools=[], custom_output_args=NullModelLoop.output)

    def _build_toolsets(self):
        return []


class NullModelLoopPlugin:
    @hookimpl(specname="plug_agent_loop")
    def plug_agent_loop(self, loop_type):
        return NullModelLoop if loop_type == NullModelLoop.LOOP_TYPE else None


# session-scoped: pluggy raises `ValueError: Plugin name already registered` on the second test
@pytest.fixture(scope="session")
def null_model_loop():
    manager().register(NullModelLoopPlugin(), name="null-model-loop")


@pytest.fixture
def agent_job(null_model_loop):
    NullModelLoop.output = None
    return run.agent("<toolkit>:<name>", loop=NullModelLoop.LOOP_TYPE)


@pytest.mark.asyncio
async def test_the_agent_runs(agent_job) -> None:
    run_context = {"run_id": "r-test", "trigger": "job.fail:jobs.ingest", "refresh": False,
                   "profile": "no-access"}
    # every required property, so dltHub validates the answer the way it validates a real one
    NullModelLoop.output = {"status": "succeeded", "summary": "- it broke",
                            "root_cause": "the producer loaded nothing",
                            "classification": "upstream_data", "confidence": "high",
                            "evidence": [], "open_points": [], "requires_human": False}

    report = await agent_job(failed_run_id="r-failed-42", run_context=run_context)

    assert report["classification"] == "upstream_data"
    job_result = agent_job.last_job_result
    assert {"type": "job-runs", "id": "job-runs/r-failed-42"} in job_result["object"]
    trace = job_result["trace"]
    # a placeholder the run did not resolve rendered as empty text: the agent read a sentence
    # with a hole in it
    assert trace["unresolved_placeholders"] == []
    # `agent.loop` in configuration overrides `loop=`, so check which loop ran
    assert trace["loop_type"] == NullModelLoop.LOOP_TYPE
    assert trace["local_tools"] == {"Read": "read", "Glob": "read", "Grep": "read"}
    assert "<toolkit>:<skill>" in trace["native_skills"]
```

- **Fix the answer** through `custom_output_args` wherever you assert a field the model writes.
  Left at `None`, `TestModel` invents a value from the schema.
- **Build `run_context` per call, and always pass it.** The run adds its `ai_loop` to the mapping in
  place, so a shared dict carries a loop into the next test. Without it, dltHub builds a local
  context (`run_id: local`, `trigger: manual:`), and a body that reads the interval or the profile
  reports them as unresolved although the deployment fills them.
- **`trace["local_tools"]` is what `access` wired**, computed from the grant: that assertion
  catches a verb you did not mean to give. `trace["tools_used"]` is what the model called, empty
  under `TestModel(call_tools=[])`.
- **Read each call's output off that call.** `last_job_result` holds the call that finished last,
  so with calls awaited together through `asyncio.gather` it holds one of them only.
- **Score prose, don't match it.** Assert the headings of `summary` and leave its content to a
  cheap scoring model.
- **To check the MCP server**, drop the `_build_toolsets` override. The real server starts over
  stdio and prints `Starting dlt MCP server with features: ...` and
  `Access granted to the caller: ...`. The loop's `dlt-workspace-mcp connected` line is printed
  whenever the file lists `tools`, server or not, so it proves nothing.

The harness repo wires the same loop into pytest in `tests/agents/conftest.py`, with the toolkit
installed into a temporary workspace, and `tests/agents/test_agents_run.py` is a test over it.

## Row evidence through a hook

An agent that needs warehouse rows reads them in `validate_input` and renders a bounded window into
the prompt: the MCP data tools alone have no pipeline state on the runner ("Data: hook or restore"
in [agent-md-reference.md](agent-md-reference.md)).

`agents/<name>/coverage.py`, resolving the tables against the schema rather than guessing them:

```python
import dlt


def collect(audit_date, tables):
    destination = dlt.config["destination.name"]
    for dataset_name in {t.dataset for t in tables}:
        dataset = dlt.dataset(destination=destination, dataset_name=dataset_name)
        known = {name.lower() for name in dataset.schema.tables}
        # a table the warehouse does not carry is a note in the window, not a row count of zero
```

`agents/<name>/agent.py` beside it:

```python
from .coverage import TABLES, collect, render


def validate_input(inputs):
    audit_date = inputs.get("audit_date") or str(
        (inputs.get("run_context") or {}).get("interval_start")
    )[:10]
    return {**inputs, "audit_date": audit_date, "coverage": render(collect(audit_date, TABLES))}
```

- The `AGENT.md` declares `coverage` as an input that no caller sets: a body placeholder must be
  declared. The body renders `{{ coverage }}` as the only row evidence the agent has.
- **Write every identifier in the form the tools take.** A hook that rendered a job as
  `__deployment__.ingest_reporting` cost a five-turn run two turns to recover the `jobs.` prefix.
  Render the full `jobs.<section>.<name>` ref and run uuids.
- The hook is also the cheaper run: the counts arrive in the system prompt instead of costing a
  turn each.

## Code around the loop

The decorated form (`https://dlthub.com/docs/hub/agents.md#build-a-fully-custom-agent`) owns
the run. Driving a shipped definition through `agent=`, it keeps that definition's prompt and
schemas:

```python
import sys

from dlt.hub import run

# <agent folder> is the folder of the coding agent: .claude, .cursor, .agents or .cortex
sys.path.insert(0, "<agent folder>/dlthub/agents/<toolkit>/<agent>")
from helpers import after, before


@run.agent(agent="<toolkit>:<agent>", trigger="schedule:0 7 * * *")
async def wrapped_agent(run_context: run.TJobRunContext = None, target_run_id: str = "") -> dict:
    prep = before(run_context, target_run_id=target_run_id)
    if prep.aborted:
        raise run.JobAbortedException(prep.abort_reason, prep.aborted_output)
    answer = await run_context["ai_loop"].run(inputs=prep.inputs)
    return after(answer, prep)
```

- **No docstring**: a docstring replaces the body.
- **Return `dict`**: a return type deriving from `TAgentOutput` replaces the output schema.
- **One parameter for every input a caller may set**: configured inputs reach a decorated function
  only through its signature. Inputs that the code supplies itself travel through
  `loop.run(inputs=...)`.
- **`access=` replaces the whole block**, so name every axis.
- **Raise `JobAbortedException` on every path that skipped the loop.** dltHub reads `loop.trace` on
  every returned dict that carries `status`, so returning from the abort branch fails with
  `AgentTraceNotAvailable` and loses the reason.
- **No `agent.py` runs.** Call its functions yourself, `link_summary` from `links.py` included.
- **Set `section=`** when the triggers of the agent are used in the same module: `.success` and
  `.fail` are read at import time, and without it the manifest is rejected with
  `triggers referencing unknown jobs`.
- **Platform credentials come from `active().runtime_config`** (`api_key` or `auth_token`,
  `workspace_id`, `api_base_url`), which resolves locally and on the runner alike. The JWT that
  `dlthub login` writes expires after about an hour, so pass a credentials object the SDK renews.
