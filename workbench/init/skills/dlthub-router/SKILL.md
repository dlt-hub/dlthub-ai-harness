---
name: dlthub-router
description: "Use when the user asks 'what can you do', 'what can I build', 'what are toolkits', 'where do I start', or seems unsure what to do next after setup, and when no installed toolkit matches the user's goal: a dlt pipeline from a REST API, a SQL database or files, reports and dashboards, transformations, data models, dbt models, an existing dbt project to run on dltHub, data quality checks, a failed deployed job or a background agent without a platform toolkit, Snowflake without its destination toolkit, or a handover to a toolkit that is not installed, for the toolkit to install and start. Not for a request to deploy or schedule (prepare-deployment), an installed toolkit that matches, or a task in progress (debugging a pipeline, adding endpoints)."
---

# dlthub-router

Route the user to the right toolkit, install it when it is missing, and hand over to its entry skill.

> **Router vs handovers.** This skill handles **cold start**: picking a toolkit when none of the installed ones fits, or installing the target of a handover. Inside a workflow, the **handover** sections of the toolkit's `workflow.md` route to the next skill and carry the context forward (pipeline name, dataset, destination). Do **not** use this skill mid-workflow when the relevant toolkit is already installed.

## Toolkits

```
intent                                                                               → toolkit               | entry skill
ingest from REST / HTTP APIs — production-grade pipeline                             → rest-api-pipeline     | find-source
ingest from SQL databases (Postgres, MySQL, Snowflake…)                              → sql-database-pipeline | find-sql-database-source
load files (CSV/Parquet/JSONL) from disk/S3/GCS/Azure/SFTP                           → filesystem-pipeline   | create-filesystem-pipeline
explore & profile loaded data, build charts & dashboards                             → data-exploration      | explore-data
transform & model loaded data (Kimball), as dbt models or an existing dbt project    → transformations       | annotate-sources
add data quality checks (nulls, keys, freshness, references); a check failed         → data-quality          | setup-data-quality
optimize / speed up a slow or memory-heavy pipeline — parallelism, workers, batching → performance           | optimize-performance
guided end-to-end tour, ingest to dashboard (uses the real toolkits)                 → quick-start           | quick-start
load into a named destination: its connection, semantic layer, native tables         → a destination toolkit | its workflow entry
deploy, schedule, run remotely or in production                                      → no toolkit to pick    | prepare-deployment, installed with init
jobs that are deployed: a failed job run, logs, operations, a background agent       → a platform toolkit    | the skill that its workflow rule names
```

## Route

1. **Match** the user's intent, or the toolkit a handover names, to a row.
2. **A destination toolkit** carries what one destination needs: the connection, loading into it, the semantic layer and the destination's native tables. When the user names a destination to load into or to model on, run `uv run dlthub --non-interactive ai toolkit list` and offer the toolkit whose description starts with `Destination toolkit (<destination>)`. It comes next to the workflow toolkit, which still owns the pipeline or the model: a new pipeline into Snowflake gets the pipeline toolkit and the destination toolkit of Snowflake.
3. **A deployment starts at `prepare-deployment`**, which is installed with `init`. A request to deploy, to schedule, or to run remotely or in production goes there and not through this skill, also when no platform toolkit is installed: `prepare-deployment` asks for one when it needs it.
   **A platform toolkit** deploys and runs the workspace on one platform: deployments, schedules, job runs and their logs. Install one only when `prepare-deployment` or another handover asks for it, or when the user works with jobs that are deployed already (a failed job run, logs, a background agent) and none is installed. Run `uv run dlthub --non-interactive ai toolkit list` and pick from the toolkits whose description starts with `Platform toolkit`. Install the one whose description says it is the default, without asking. Install another one only when the user asks for it or for what its description says it is for. A destination does not choose the platform: a workspace that loads into Snowflake deploys with the default too. A toolkit whose description says `Requires <platform> Platform` works only with that platform, for example a guided first deploy: offer it when the user wants to try that platform.
4. **Install** the toolkit if its entry skill is not available: `uv run dlthub --non-interactive ai toolkit install <toolkit>`.
5. **Hand over** in this session: open the entry skill and follow the toolkit's workflow rule, with the context you already have. After an install that a skill asked for, go back to that skill. A destination toolkit has no workflow rule: its entry skill is the start. Do not ask the user to restart. A skill installed in this session may not be registered until the next one; then read its `SKILL.md`, and the workflow rule when there is one, from the paths in the install output.
6. **Only if the install output shows an error**, run `uv run dlthub ai status` and fix what it reports before handing over.

**"my job failed"**: a local pipeline or transformation run goes to that toolkit's own debug skill (`debug-pipeline`, `debug-sql-database-pipeline` or `debug-transformation`). A dlt **load job** in a failed load package belongs there too, on the user's machine. A deployed job goes to the platform toolkit.

If no row matches, tell the user which toolkits exist and ask what they want; do not start an unrelated workflow.
