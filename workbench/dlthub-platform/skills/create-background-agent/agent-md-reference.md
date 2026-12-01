# What the docs don't say about an `AGENT.md`

Every field of an agent definition is in the dlt docs:
`https://dlthub.com/docs/hub/agents/agent-definitions.md`. This file holds what deployed runs taught
on top of it. The procedure is in [SKILL.md](SKILL.md), the shape of `summary` in
[summary-format.md](summary-format.md), and the offline test and the deploy stops in
[deployment.md](deployment.md).

## The catalogue

The feature groups of the dlthub MCP server, the tools each one holds, and the parameter that pages
it, on `dlthub-client` 0.33.0. Up to 0.28.8 the job run tools were named without `job_`
(`dlthub_list_runs`, `dlthub_get_run_logs`, `dlthub_this_run` with `prev_run_id`). Check a workspace
with `dlthub ai mcp run --stdio --no-default-features --features <group>`, since a dependency can add
tools to a group the agent already lists.

| group | access it needs | tools | page parameter |
|---|---|---|---|
| `jobs` | `context: read` | `dlthub_get_workspace`, `dlthub_get_current_job_run`, `dlthub_list_jobs`, `dlthub_get_job`, `dlthub_list_job_runs`, `dlthub_get_job_run`, `dlthub_get_job_run_result`, `dlthub_get_job_run_agent_trace` | `limit` on both list tools: 20 by default, 100 at most, with `offset` to page. `members` on `dlthub_get_workspace`: 50 by default, 200 at most, 0 to skip |
| `logs` | `context: read` | `dlthub_get_job_run_logs`, `dlthub_grep_job_run_logs` | `max_lines` on `dlthub_get_job_run_logs`: 200 trailing lines by default, 5000 at most. `max_matches` on `dlthub_grep_job_run_logs`: 200 by default, 2000 at most, and `context` up to 50 lines a side |
| `telemetry` | `context: read` | `dlthub_get_telemetry_status`, `dlthub_list_pipeline_runs`, `dlthub_get_pipeline_run`, `dlthub_get_pipeline_run_trace`, `dlthub_list_pipelines`, `dlthub_list_datasets` | `limit` on the three list tools: 20 for runs, 50 for pipelines and datasets, 100 at most. `days` bounds the window: 7 for runs and pipelines, 30 for datasets, 365 at most. `max_chars` on `dlthub_get_pipeline_run_trace`: 20,000 by default, 200,000 at most |
| `config` | `context: read` | `dlthub_list_variables`, `dlthub_get_configuration_files` | none |
| `restore_pipeline` | `context: read` and `data: read` | `dlthub_restore_pipeline_from_job_run`, `dlthub_restore_pipeline` | `days` on `dlthub_restore_pipeline`: 30 by default, 365 at most |
| `context` | `context: read` | `search_dlthub_sources` | none |
| `pipeline` | `data: read` | `list_tables`, `get_table_schema`, `get_table_create_sql`, `preview_table`, `execute_sql_query`, `get_row_counts`, `get_local_pipeline_state`, `export_schema` (`local: write` too) | none; bound `execute_sql_query` with `LIMIT` in the SQL |
| `workspace` | `local: read`, plus `data: read` for `list_pipelines` | `list_pipelines`, `list_profiles`, `get_workspace_info` | none |
| `secrets` | `local: read`, `local: write` for the update | `secrets_list`, `secrets_view_redacted`, `secrets_update_fragment` | none |
| `toolkit` | none | `list_toolkits`, `toolkit_info` | none |

What the table does not show:

- **A list tool left to the model takes its largest page.** Its result is sent again on every
  later turn, so name the page size in the body for every list call. A run that opened with
  `dlthub_list_jobs {"limit": 100}` and `dlthub_list_job_runs {"limit": 100}` died at 448,613 tokens
  against a 400,000 ceiling in seven turns; the same task at `limit: 40` finished at 326,688.
- **`dlthub_list_job_runs` already carries the row counts.** Each row holds the run's
  `pipeline_run_summaries`: pipeline, dataset, destination, status, duration, `total_rows`. A body
  that calls `dlthub_get_job_run` per row pays a turn for figures the listing handed over.
- **`dlthub_list_job_runs` without `job_ref` returns the runs of archived jobs** beside the live
  ones. Pass `job_ref` when the question is about one job, and say how far back the window reaches.
- **`dlthub_get_job_run_logs` pages on `max_lines`, not `limit`,** and returns trailing lines:
  raising it brings a cut traceback back whole.
- **`secrets` reads the agent's own profile**, `no-access` for an agent without `data`, never the
  profile of a job it inspects. A credential missing there says nothing about that job.
- **A group that lacks only `data` is legal.** Its tools are served once a deployment grants
  `data: read`, and `check_agent.py` and `make validate-toolkits` warn rather than fail.

## Skills and rules cost

A rule is inlined into the system prompt, which every turn sends again: a 9,500-character rule on
a 20-turn run is 190,000 characters of context. A skill costs its name and description until the
model loads it, then its body for the rest of the run. Dropping one interactive-session rule (setup
commands, a toolkit index, "explain each step to the user") cut a measured system prompt by 29%
with no change in what the agent found.

- List what the agent decides with, and prefer skills to rules.
- A skill from a toolkit that is not a declared dependency is optional: the run skips it where the
  workspace did not install it. A rule must come from the toolkit or a dependency.
- Up to dlt 1.33.0a4 pydantic-ai inlined every listed skill too, so size an agent on an older
  runtime as if each skill were a rule.

## Data: hook or restore

Every data tool takes a `pipeline_name` and attaches that pipeline under the active profile. An
agent job starts in a fresh run directory, and the pipelines wrote their state on another machine,
so a data tool alone comes back with `No local state found`. Nothing catches this earlier: the spec
validates, the deployment succeeds, and the model is offered the tools.

Two routes work:

- **The hook.** `validate_input` reads the rows with `dlt.dataset()` and renders a bounded window
  into the prompt; `access` leaves `data` out. It costs no turn and no grant to the model. Take it
  when you know which tables the agent needs: "Row evidence through a hook" in
  [deployment.md](deployment.md).
- **Restore.** List `restore_pipeline` and `pipeline`. `dlthub_restore_pipeline_from_job_run` reads
  the pipeline's state back from its destination, and the data tools then work by name. It costs a
  turn and a sync, gives the model `data: read` for the rest of the run, and fails unless the
  job's profile holds credentials for that destination. Pass `{{ run_context.profile }}`, the
  profile the job runs on, to the restore and to every data tool: their default falls back to the
  environment's write profile. Take it when the agent can't know in advance which pipeline it needs.

Either way, write "never write data" into the body of an agent that has `execute`.

## Inputs: the interval pair is optional

`interval_start` and `interval_end` are `NotRequired` in `TJobRunContext`. `schedule:<cron>` and
`every:<period>` carry a real window. `once:`, `manual:`, `http:`, `webhook:`, `tag:`,
`deployment:`, `job.success:` and `job.fail:` are points in time, where the two are equal and say
nothing. A deployed agent job on a `schedule:` trigger was measured without the pair at all: the
body rendered `{{ run_context.interval_end }}` as empty text and the run was wasted.

Name a fallback for the window the agent audits, usually an explicit input with today's date
behind it, and assert `unresolved_placeholders == []` offline before you deploy.

`run_context.profile` is the profile the job runs with. On a dlt release that does not carry it
yet, the placeholder renders empty and is listed as unresolved.

## Output: what a provider refuses

Constrained decoding guarantees the shape of the output and nothing else: a misread field comes
back confident, schema-valid and wrong. The body defines what each value means. The schema reaches
the model as declared, apart from `entity_type`, which moves into `$comment`. Each of these fails
the run on its first model call:

- **An enum without `type`.** Anthropic answers `Schema must have a 'type', 'anyOf', 'oneOf', or
  'allOf' field`. Write `type: string` beside the enum.
- **More than 24 optional properties**, nested ones counted: `Schemas contains too many optional
  parameters (N)`. A property in its object's `required` does not count, and a nested `required`
  binds only when the model writes that object.
- **`minimum`, `maximum`, `minLength`, `maxLength`**, which Anthropic rejects. Put the bound in the
  description.
- **A bare `type: object`**, which strict validators refuse. Every object names its `properties`,
  a field that Python fills included.

A large schema has stopped a job from launching. Keep the whole `output` under 8,000 characters,
and an item schema to the fields a reader acts on.

dltHub writes its own descriptions over `status` and `summary`, so what the three statuses mean for
this agent belongs in the body. An output that carries an entity the agent resolved belongs in
`required`: a model leaves an optional field out, and whatever reads the run afterwards loses the
entity.

## Budget

`max_turns` is pydantic-ai's `request_limit`: it counts model requests, and the run ends on
`UsageLimitExceeded: The next request would exceed the request_limit of <n>`. The run header
(`── succeeded ── 9 turns · 176,583 tokens ──`), `trace["turn_count"]` and the log's `turn N` lines
count the same thing.

`max_turns` is the budget and `max_tokens` is the ceiling it has to fit under. Every turn sends the
system prompt and the whole history again, so the spend is about the turn count times a context
that grows. A measured agent on Sonnet came to about 45,000 tokens a turn: one run reached
1,073,446 tokens in 23 turns and died on the ceiling, while the same audit finished in 4 turns for
157,241.

- Size `max_turns` from the tokens one turn costs, from the trace, against the `max_tokens` you
  accept. Raising `max_tokens` alone buys a wandering agent more turns.
- Write the stop turn into the body as a count of requests, about half of `max_turns`. A run that
  obeyed every other rule still spent its tenth turn on one more check and ended with no output.
- `check_agent.py` prints the prompt floor times `max_turns`. Hold it under half of `max_tokens`:
  the history comes on top.

## The model and the loop

- A definition shipped in a toolkit names no model: an Azure workspace has no alias, so a shipped
  `model: sonnet` is a default it can't resolve, and `make validate-toolkits` rejects it. Say in
  the body which class of model the instructions are written for, such as "at least as capable as
  Claude Sonnet 5".
- The workspace sets the model once: `[agent] model` in `.dlt/config.toml`, or the
  `AGENT__MODEL` workspace variable ("Deploy stops" in [deployment.md](deployment.md)).
  Configuration outranks `run.agent(model=...)`, so a model in the deployment code is silently
  beaten by the configured one.
- `claude-agent-sdk` runs Anthropic models only, and the agents of this repo are written and tested
  on `pydantic-ai`. Pinning the loop is a model decision: leave it to the workspace.
