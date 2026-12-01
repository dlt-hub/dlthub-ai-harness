---
name: create-background-agent
description: "Use when work should happen on its own on dltHub after an event or on a schedule ('whenever a job fails, diagnose it', 'every Monday summarise what broke'), or the user asks how to write or deploy an AGENT.md, its access, inputs or output, for a dltHub background agent. Not for .claude/agents/ subagents, a scheduled pipeline (deploy-workspace) or one failure right now (debug-workspace-deployment)."
---

# Create a background agent

A **background agent** is a dltHub job that runs a model loop unattended: on a schedule, after a
job fails, or when someone starts it. It is written as an `AGENT.md`, much like a `SKILL.md`. The
working example is `workbench/dlthub-platform/dlthub/agents/job-inspector/AGENT.md`, installed as
`<agent folder>/dlthub/agents/dlthub-platform/job-inspector/AGENT.md`. The agent folder is the one of
the coding agent: `.claude/`, `.cursor/`, `.agents/` or `.cortex/`.

**Essential reading**
- Background agents, one task per section: `https://dlthub.com/docs/hub/agents.md`
- Agent definition reference, every field and argument: `https://dlthub.com/docs/hub/agents/agent-definitions.md`
- Profiles: `https://dlthub.com/docs/hub/pipeline-operations/profiles.md`

The docs say how each part works. The files beside this skill hold what the docs do not, learned
from deployed runs:

- [agent-md-reference.md](agent-md-reference.md): the MCP tool catalogue with page sizes, the cost
  of skills and rules, rows versus restore, the provider schema limits, and sizing the budget.
- [deployment.md](deployment.md): the deploy stops, the offline test, and the hook that reads rows.
- [summary-format.md](summary-format.md): the shape of `summary` and the link helper.
- [check_agent.py](check_agent.py): checks one `AGENT.md` against the provider limits and sizes its
  prompt against the turn budget.

## 1. Decide whether this is an agent at all

Route back when the user wants one of these:

- **A scheduled pipeline or a plain job**: the work is deterministic and a person writes the code.
  That is `deploy-workspace`.
- **One failure explained now**: `debug-workspace-deployment`.
- **A host subagent**, for example in `.claude/agents/`, which runs inside a conversation. A dltHub
  agent runs on the platform with no conversation around it.

A background agent is right when the decision needs a model, nobody watches the run, and the output
stands on its own.

## 2. Scaffold the folder

```
agents/<name>/AGENT.md                              # in a workspace, for example
workbench/<toolkit>/dlthub/agents/<name>/AGENT.md   # in a toolkit of this repo
```

- **In a workspace**: put the folder where the workspace keeps such things, or ask. Declare it by
  path with `name=`: `run.agent("agents/<name>", name="<name>")`. A path is no Python identifier,
  so without `name=` the deploy fails with `InvalidJobName`.
- **In a toolkit**: `dlthub ai toolkit install <toolkit>` copies the folder to
  `<agent folder>/dlthub/agents/<toolkit>/<name>/`, and the workspace declares it as `<toolkit>:<name>`.
  Check the install output for the `+ agent <name>` line. A toolkit's plain `agents/` folder is the
  host's own subagents folder, which dltHub ignores.
- Put an agent that one workspace runs in that workspace. A toolkit agent travels to everyone who
  installs the toolkit, and every change costs a reinstall.

```yaml
---
name: <folder name>
description: what it does and when to run it
tools: []
access: {}
inputs: {type: object, properties: {}, required: []}
output: {type: object, properties: {}, required: [status, summary]}
defaults:
  limits: {max_turns: 30, max_tokens: 1000000}
---
```

## 3. Build it, one case at a time

Each case links its section of the docs. The bullets are what the harness learned on top.

### Write the `AGENT.md`
Docs: `https://dlthub.com/docs/hub/agents.md#build-an-agent-with-an-agentmd`,
`.../agent-definitions.md#system-prompt-body`

The body is the system prompt, for a reader that has the tools and none of the context. Cover, in
this order, with `job-inspector` as the example:

1. The role in two sentences, unattended setting included.
2. What `succeeded`, `failed` and `aborted` mean for this agent. With constrained decoding the cheap
   escape from `failed` is a guess dressed as success, so name it.
3. What to do with each input and with its absence, in order, down to `aborted`.
4. The first steps concretely, with a page size for every list tool (the parameters are in "The
   catalogue" of [agent-md-reference.md](agent-md-reference.md)).
5. Constraints as rules: "Never edit code, never deploy, never re-run a job".
6. A table per enum: each value and when it applies, `unknown` and `low` included.
7. A counted turn to stop reading at about half of `max_turns`, with open questions going to the
   open points. A run that reads until the limit returns nothing.

Then the summary skeleton from [summary-format.md](summary-format.md). Keep the body under about
200 lines. The model already gets the rules, the skill descriptions, the output schema, the tools
and the workspace paths: do not restate them.

### Customize an existing agent
Docs: `https://dlthub.com/docs/hub/agents.md#customize-an-existing-agent`

Before writing a new definition, check whether an installed one does the job with other settings.
The agent job changes it with no copy and no function:

```python
inspector = run.agent(
    "dlthub-platform:job-inspector",
    trigger="job.fail:tag:ingest",
    access={"local": ["read"], "context": ["read"], "data": ["read"]},
    instructions="Our ingest jobs load into Snowflake. Check the warehouse first.",
)
```

- `access`, `tools`, `skills` and `rules` replace the definition's lists as a whole: name every
  axis and every skill the agent still needs.
- The task of this workspace goes in `instructions`, the first user message of each run.
- The definition keeps its prompt, schemas and `agent.py`, and follows toolkit updates. Copy the
  folder only to change the prompt itself, and say that the copy stops following the toolkit.
- A wider grant is no longer the one the definition was graded with. Run the offline test again.

### Validate with `agent.py`
Docs: `https://dlthub.com/docs/hub/agents.md#validate-inputs-and-outputs-with-agentpy`

- Abort in `validate_input` when the inputs leave nothing to do: the run ends before the model is
  called.
- To link the job runs, jobs, pipelines and datasets that `summary` names, have the body mark them
  as typed spans (`` `job-runs/<run id>` ``), copy `links.py` from the job-inspector folder and
  call `link_summary` from `validate_output` (see [summary-format.md](summary-format.md)).
- An agent that needs warehouse rows reads them in `validate_input` and renders a bounded window
  into the prompt: "Row evidence through a hook" in [deployment.md](deployment.md).
- With an `agent.py`, pass no `inputs_validator` or `outputs_validator` to `run.agent`: both run,
  so the hook would run twice.

### Build a fully custom agent
Docs: `https://dlthub.com/docs/hub/agents.md#build-a-fully-custom-agent`

Take a decorated function only when code has to run around the loop. Changing the grant, the
skills or the settings of a shipped definition needs no function (see the case above). "Code
around the loop" in [deployment.md](deployment.md) has the traps: no docstring, a `dict` return,
one parameter per input, and `JobAbortedException` on every path that skipped the loop. A
decorated function runs no `agent.py`.

### Test it
Docs: `https://dlthub.com/docs/hub/agents.md#test-agent-jobs`

1. Run [check_agent.py](check_agent.py) over the folder, and keep it as a pytest case:

   ```bash
   uv run python <agent folder>/skills/create-background-agent/check_agent.py agents/<name>
   ```

   It reports the schema size, the optional properties against the cap, untyped enums, bare
   objects, the `status` and `summary` contract, undeclared placeholders, groups that lack an
   access axis, and the prompt floor against the budget.
2. Run the whole loop offline with a null model: "Check it offline, before it costs a run" in
   [deployment.md](deployment.md). Assert `unresolved_placeholders == []` on every agent.
3. After the first real runs, read the trace: a tool the task does not need is an axis to drop.

### Sandbox it with `access`
Docs: `https://dlthub.com/docs/hub/agents.md#sandbox-the-agent-with-access`

- **Grant an axis only where the agent chooses what it reads.** `job-inspector` grants
  `local: read` and `context: read` because it investigates an open question. An agent that
  answers a fixed list of questions grants nothing: the code around the loop fetches what the
  questions read.
- **Leave `local: execute` out.** The shell runs with the job's credentials and around the
  credential-file rules. Grant it only where the task has no other route, and write into the body
  what it may run.
- **`data` is an opt-in.** For rows, prefer the hook. Where the agent can't know which pipeline it
  needs, list `restore_pipeline` and `pipeline` and leave `data` to the workspace, as
  `job-inspector` does: the workspace grants it with `run.agent("<toolkit>:<name>", access=...)`.
  "Data: hook or restore" in [agent-md-reference.md](agent-md-reference.md) has both routes.
- **Stay on `pydantic-ai`.** The shipped agents are graded on it. A copied definition with a wider
  `access` is no longer the graded one.

### Give it skills and rules
Docs: `https://dlthub.com/docs/hub/agents.md#give-the-agent-skills-and-rules`

- Prefer skills: a skill costs its description until the agent loads it, a rule costs its full
  text on every turn.
- A skill from a toolkit that is not a dependency is optional: the run skips it where the workspace
  did not install it, and `make validate-toolkits` warns.
- The skills are written for a person at a terminal. Say in the body that the agent has no shell
  and no user, and which steps it never follows.

### Use structured input and output
Docs: `https://dlthub.com/docs/hub/agents.md#use-structured-input-and-output`

- Inputs are usually optional. Say in the body what each empty input means.
- `interval_start` and `interval_end` are often empty, even on a schedule: give the window a
  fallback ("Inputs: the interval pair is optional" in [agent-md-reference.md](agent-md-reference.md)).
- Keep `status` and `summary` standard, and give a domain outcome its own field.
- The provider limits fail a run on its first model call: "Output: what a provider refuses" in
  [agent-md-reference.md](agent-md-reference.md).

### Use platform entities as inputs and outputs
Docs: `https://dlthub.com/docs/hub/agents.md#use-platform-entities-as-inputs-and-outputs`

- `entity_type: job-runs` for a run, `job` for a job ref. `job-run` is the legacy name.
- When the agent may resolve another entity than the one it got, declare the same name on the
  output, and put it in `required`: a grader resolves the entity from it.

### Control the budget
Docs: `https://dlthub.com/docs/hub/agents.md#control-the-agent-budget`

- Size `max_turns` from the tokens one turn costs, read off the trace, against `max_tokens`.
  "Budget" in [agent-md-reference.md](agent-md-reference.md) has measured runs.
- A run that reaches the limit is a body that did not say where to stop. Fix the body, not
  `max_tokens`.

## 4. Deploy it

**STOP and show the deployment plan before writing it**: the trigger, the profile, the model,
and which jobs the agent watches. The minimum is `run.agent("<toolkit>:<name>", trigger=...)` and
a model with its key, kept where the user chooses: in `[agent]` of `.dlt/config.toml` and a key
placeholder in `[agent]` of the shared `.dlt/secrets.toml`, or as the workspace variables
`AGENT__MODEL` and `AGENT__API_KEY`. The user types the key either way. Never put it in a command
or an `export` yourself.
Write the `AGENT.md` as the whole definition and put in the deployment only what this workspace
changes.

Three stops apply to every agent job. [deployment.md](deployment.md) has the details:

- **Never write data access, never `prod`.** Declare no profile: without `data` the job gets
  `no-access`.
- **No `job.fail:*`** where another agent job can fail: name or tag the jobs to watch.
- **`agent.verbosity` stays at 1.** At 0 the log keeps tool names only.

## 5. Check list

- The folder name is the agent's name; `description` says when to run it.
- `tools` and `access` hold only what the task needs: no `execute`, no `data` it does not read.
- Every input has a `description`, entity inputs have `entity_type`, and the body names every input
  and says what to do when it is empty.
- `output` keeps `status` and `summary`, describes its own fields, and types every enum.
- The body defines the three statuses and every enum, gives the first steps with page sizes, and
  names the turn to stop reading.
- `defaults` holds limits, no `model` and no `trigger`.
- `check_agent.py` reports no errors, and the offline test passes.
- For a toolkit agent: `make validate-toolkits` passes.

An unattended agent is read only when its output matters, so its adherence to its own instructions
goes unchecked. Read a sample of its runs after it goes live, against the body and the trace.
