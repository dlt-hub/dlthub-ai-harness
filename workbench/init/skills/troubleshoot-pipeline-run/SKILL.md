---
name: troubleshoot-pipeline-run
description: "Use when a dlt pipeline run fails or loads the wrong data and no debug skill for its source is installed: an exception in extract, normalize or load, failed load jobs, a pending load package, 0 rows loaded, ModuleNotFoundError, 'database is locked', for the failing step found from the trace and the load packages. Not for a failure inside a verified source (troubleshoot-verified-source)."
argument-hint: "[pipeline-name] [issue]"
---

# Troubleshoot a pipeline run

**Essential Reading**
- Failed loads, pending and partially loaded packages: https://dlthub.com/docs/running-in-production/running.md
- Config and secret resolution: https://dlthub.com/docs/general-usage/credentials/setup.md
- Profiles (which config, secrets and state a run uses): https://dlthub.com/docs/hub/pipeline-operations/profiles.md

Troubleshooting that holds for any pipeline in a dltHub workspace, whatever the source. A guide made for the source, the destination or the platform toolkit goes deeper, so use it when one is installed:

- A verified source → `troubleshoot-verified-source`
- REST API source → `debug-pipeline` (**rest-api-pipeline**)
- SQL database source → `debug-sql-database-pipeline` (**sql-database-pipeline**)
- Transformations → `debug-transformation` (**transformations**)
- Slow, or out of memory → `optimize-performance` (**performance**)
- A destination with a destination toolkit → the known failures of its connection skill
- A remote run of the pipeline → the debug skill of the platform toolkit

This file holds the triage and the four most common cases. The other cases are in the files beside it, listed in
section 4: read the one that matches.

Parse `$ARGUMENTS`:
- `pipeline-name` (optional): the dlt pipeline name. If omitted, infer it from the session or from `dlt.pipeline(pipeline_name=...)` in the script. If ambiguous, ask the user and stop.
- `issue` (optional, after `--`): what went wrong

## 1. Before you change anything

- **The project must be a dltHub workspace**: `.dlt/.workspace` exists in the project root. If it does not, stop: this skill does not troubleshoot plain dlt (OSS) projects. Tell the user and offer the in-place workspace setup (`uvx dlthub-init@latest`).
- **Run from the project root.** dlt looks for `.dlt/.workspace` in the current working directory only, not in parent folders. For example, with a script in `pipelines/my_pipeline.py`, run `uv run python pipelines/my_pipeline.py`, not `cd pipelines && python my_pipeline.py`. Run from another folder, the workspace is not found: `dlt.pipeline()` runs without the profile, config, secrets and state of the workspace, and the `dlthub` CLI fails with `invalid choice: 'local'`.
- **Check the workspace**: `uv run dlthub ai status`. If the `dlt-workspace-mcp` tools fail, this tells you why.
- **Check the profile**: `uv run dlthub profile info`. The profile decides which config, secrets and state the run uses ([config-and-profiles.md](config-and-profiles.md)).
- **Did the pipeline run somewhere else?** A pipeline that runs remotely or on another machine has stale or no
  local state. Restore it from the destination into the profile it ran with before you read its state, trace or
  cursors: `uv run dlthub local pipeline sync <pipeline_name> --destination <destination> --dataset-name <dataset>
  --profile <profile>` ([failed-loads.md](failed-loads.md), step 5). Never run it on a read-only profile.
- **Is the source a verified source?** It has its own folder created by `dlthub pipeline init`, and `uv run dlthub local info` lists it under `Installed verified sources:`. Start with `troubleshoot-verified-source`: the notes of the source come before this skill.
- **Note the current values** in `.dlt/config.toml` and the pipeline script. You change the user's files while debugging, and at the end you restore only what YOU changed.
- **No destructive operations without user consent, no destructive operations on remote (non local) profiles** - Always confirm with the user or ask user to do for example: pipeline refresh or database table/column drop/alter.

## 2. Find the failing step

Read the trace of the last run first: `uv run dlthub -vv local pipeline trace <pipeline_name>`. It names the failed
step, the exception chain, and which config keys were looked up. For a failed load job, read its error with
`uv run dlthub local pipeline load-package <pipeline_name> <load_id> job <pattern>`. The other commands, and the settings
that make a run log more, are in [inspect-the-run.md](inspect-the-run.md).

A run goes through three steps, and the failing step tells you where to look:

| Step | What it does | Where the error usually comes from |
|---|---|---|
| extract | runs the source and resource code, writes items to files | **your code** or the source system: connection, auth, a bug in a resource or transform function |
| normalize | infers the schema, unnests nested data into child tables, writes load files | data that does not fit the schema, or a schema contract |
| load | creates tables and loads the files into the destination | destination credentials, permissions, type conversion on the destination, bad data in a load file |

Extract and normalize do not change the destination. A failure there is fixed in code or config, and the next run starts clean. A load failure may leave a pending or partially loaded package (section 3).

**Terminal or transient?** A terminal error does not go away on retry: missing config, most HTTP `4xx`, a missing table, bad data in a job file. A transient one may: a timeout or a dropped connection. Fix the cause of a terminal error before you retry. Recurrence is the test: the same error in the runs before and after this one is not transient.

Common exceptions:

| Exception | Meaning | Where to go |
|---|---|---|
| `ConfigFieldMissingException` | a config value or secret was not found. The message lists every key that was looked up | **Config or secret not found** below |
| `PipelineStepFailed` | a step failed. `.step` names it, and the cause is the inner exception at the bottom of the traceback | the cause; for a load failure, **A load failed** below |
| `LoadClientJobTerminalRetry` | a load job failed with a terminal error. The job is queued for retry and its package stays pending | **A load failed** below |
| `LoadClientJobRetry` | a job failed transiently more than `[load] raise_on_max_retries` times (default `5`). The package stays pending | check that the destination is reachable, then run again: the next run resumes the package |
| a destination error when dlt adds a column: NOT NULL, NULL values, `Adding columns with constraints not yet supported` (DuckDB) | dlt adds a NOT NULL column to a table that already has data | [schema-and-types.md](schema-and-types.md) |
| `DataValidationError` | a schema contract rejected data. Its attributes name the table, the column and the contract mode | fix the data, or change the contract: https://dlthub.com/docs/general-usage/schema-contracts.md |
| `IncrementalCursorPathMissing`, `IncrementalCursorPathHasValueNone`, `IncrementalCursorInvalidCoercion`, `IncrementalPrimaryKeyMissing` | the incremental cursor or primary key does not fit the records | [incremental-loading.md](incremental-loading.md) |
| `ModuleNotFoundError` / `MissingDependencyException` | a source, destination or reader needs an extra. Destination packages are imported when `run()` connects to the destination, before extract | install what the message names, e.g. `uv add "dlt[<extra>]"` or the driver package |
| import error that reports a wrong `dlthub` plugin version | `dlthub` does not match the dlt version | install the `dlthub` version that the error names, e.g. `uv add "dlthub>=<version>"`, or upgrade `dlt` |
| `CannotRestorePipelineException` from `dlt.attach` | the active profile has no state for this pipeline | [config-and-profiles.md](config-and-profiles.md) |
| `DestinationTerminalException` containing `database is locked` (DuckDB) | another process holds the DuckDB file: the dashboard, another run, a notebook | close the other process, then run again |

## 3. Common cases

### Config or secret not found
- **Read the exception message.** It lists the keys in the order they were looked up, most specific first, and for each key it checks environment variables first, then `secrets.toml`. Put the value at one of the listed keys → `setup-secrets`. Never read `secrets.toml`.
- **Secrets are not read from `config.toml`.** A secret stored there is not found.
- **Environment variables override the TOML files.** A stale `SOURCES__...` or `DESTINATION__...` variable wins over a value you edit. Check variable names only, never print their values.
- **The profile decides which settings files are read.** `uv run dlthub profile info` shows the active one.

Source sections, the wrong value being used, the wrong destination and missing state: [config-and-profiles.md](config-and-profiles.md).

### A load failed and its package is pending
- **A failed load job stays pending.** Since dlt 1.30 it is queued for retry, its package stays pending and the run raises `LoadClientJobTerminalRetry`. `failed-jobs` does not list it.
- **Read the job error** with `load-package <pipeline_name> <load_id> job <pattern>`. The most likely cause is the data in its file.
- **Fix the cause, then run again.** `run()` first loads the pending packages and exits without extracting new data. Jobs that completed are never run again, so this is safe even for a partially loaded package. Run once more to extract new data.

A job that can never load, a package that stays pending, a partially loaded package or state that no longer matches the destination: [failed-loads.md](failed-loads.md), in the order it gives.

### The run succeeds but no rows arrive
- **Pending packages ran first.** `run()` loaded packages left by an earlier run and exited without extracting, and the log warns about it. Run again.
- **The resource yielded nothing.** Read the extract counts in the trace (`trace <pipeline_name> metrics`), or call the resource on its own and print what it yields.
- **A limit cut the data.** `.add_limit(N)` counts yields, which for most sources are pages, not rows. Use `.add_limit(N, count_rows=True)` to count rows.
- **An incremental cursor or a filter excluded everything** → [incremental-loading.md](incremental-loading.md).
- **A schema contract with `discard_row` or `discard_value`** drops data without an error.
- **You are looking at another dataset.**
  - With `dev_mode=True`, every run writes to a new dataset with a datetime suffix.
  - `dataset_name` defaults to `<pipeline_name>_dataset`, and `pipeline_name` defaults to the script's file name. Renaming the script starts a new pipeline, with new state and a new dataset.
- **Another pipeline writes the same dataset or table.** A table that looks wrong may come from it: check which pipelines load into the dataset.
- **Data fetched in the body of a `@dlt.source` function** runs when the source is created, outside error handling and metrics. Fetch data in resources.

### Columns and types
- **All-NULL columns are not created.** dlt cannot infer a type from NULLs. The column appears once a non-NULL value arrives, or right away with a type hint: `columns={"amount": {"data_type": "decimal", "nullable": True}}`.
- **Existing columns never change.** A type or hint added after the first load does not apply to a table that exists. While developing, reload: `dev_mode=True`, or `refresh="drop_resources"`.
- **Variant columns `<column>__v_<type>`**: a value did not fit the type dlt took from the first values. Fix the type in the resource or with a column hint.
- **A load fails adding a NOT NULL column** to a table with rows: dlt's own columns after a switch to `merge` or between Python objects and Arrow, or your column with `nullable: False`.

The fixes for NOT NULL columns, switching to or from Arrow, timestamps detected in text, nested tables and renamed columns: [schema-and-types.md](schema-and-types.md).

## 4. Other cases

Read the file that matches what you see. Each one is complete on its own.

| File | Read it when |
|---|---|
| [inspect-the-run.md](inspect-the-run.md) | you need more than the traceback: every `dlthub local pipeline` command (trace, metrics, info, load-package, failed-jobs), the log level, progress and HTTP error body settings, and the raw load files |
| [failed-loads.md](failed-loads.md) | running again did not clear a failed load: fail a job that can never load, abort pending packages, sync with the destination, drop resources, clean up a partially loaded package |
| [config-and-profiles.md](config-and-profiles.md) | a value is missing or the wrong one is used, the source section after a module rename, the run went to another destination or profile, `CannotRestorePipelineException` |
| [schema-and-types.md](schema-and-types.md) | a column, type, table or name is not what you expected: all-NULL and hinted columns, NOT NULL columns on tables with rows, Python objects ↔ Arrow, variant columns, timestamp detection, nested tables, naming |
| [incremental-loading.md](incremental-loading.md) | the cursor does not advance, every run extracts everything, rows repeat or go missing between runs, or a cursor path, its value or the primary key is missing from the records |
| [duplicates-and-merge.md](duplicates-and-merge.md) | duplicate rows, rows missing after a `merge`, `upsert` and `delete-insert` with duplicate keys, two runs of one pipeline at once |
| [slow-or-stuck.md](slow-or-stuck.md) | a run is slow, goes quiet, hangs in normalize, or is killed or fills the disk |

## 5. Clean up

Revert the debugging settings YOU introduced, and keep anything the user had before:
- [ ] `.dlt/config.toml`: restore `log_level`. Remove `http_show_error_body` and `[extract] next_item_mode` if you added them.
- [ ] Pipeline script: remove `progress="log"`, `.add_limit(N)` and `refresh=` if you added them.
- [ ] `dev_mode=True`: remove it before the pipeline loads real data. It writes every run to a new dataset.

## Next steps

- **Load works** → validate the data with the toolkit that built the pipeline, or hand off to **data-exploration**.
- **Credentials or config missing** → `setup-secrets`.
- **The source is a verified source** → `troubleshoot-verified-source`.
- **The failure is specific to the source or destination** → that toolkit's debug skill (list at the top). If it is not installed, use `dlthub-router` to install it.
- **A remote run of the pipeline** → the debug skill of the platform toolkit. If none is installed, use `dlthub-router`.
