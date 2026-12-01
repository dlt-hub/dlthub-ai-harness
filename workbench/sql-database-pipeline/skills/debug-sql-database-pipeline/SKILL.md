---
name: debug-sql-database-pipeline
description: "Use when a SQL database pipeline run failed or loaded the wrong data: failed load jobs, connection refused, a driver or SQLAlchemy dialect error, wrong database credentials, a table that arrived empty, for the cause found from the trace and the database connection, and its fix."
argument-hint: "[pipeline-name] [issue]"
---

# Debug a SQL database dlt pipeline

**Essential Reading:** 
- https://dlthub.com/docs/dlt-ecosystem/verified-sources/sql_database/troubleshooting
- https://dlthub.com/docs/dlt-ecosystem/verified-sources/sql_database/advanced

Parse `$ARGUMENTS`:
- `pipeline-name` (optional): the dlt pipeline name. If omitted, infer from session context. If ambiguous, ask the user and stop.
- `hints` (optional, after `--`): specific issue to investigate

## Before debugging: increase verbosity

Always do this first before any pipeline debugging:

**IMPORTANT:** Note the current values before changing them so you can restore exactly what you changed — only revert what YOU modified.

1. **Set log level to INFO** in `.dlt/config.toml`:
   ```toml
   [runtime]
   log_level = "INFO"
   ```

2. **Add progress logging** to the `dlt.pipeline()` call:
   ```python
   pipeline = dlt.pipeline(..., progress="log")
   ```
   NOTE: `progress` goes on `dlt.pipeline()`, **not** on `pipeline.run()` — that argument does not exist on `run()`.

This shows SQL queries being executed, rows fetched, reflection steps, and normalize/load progress.

## Run the pipeline

```
uv run python <source>_pipeline.py
```

### Common exceptions and what they mean

| Exception | Cause |
|---|---|
| `ConfigFieldMissingException` | A credentials field is missing or misnamed in `secrets.toml` — check the section name and field names exactly |
| `OperationalError` / `Can't connect` | Wrong host, port, or credentials; DB not reachable from this network |
| `ModuleNotFoundError: No module named 'sqlalchemy'` | Run `uv add "dlt[sql_database]"` |
| `ModuleNotFoundError: No module named 'pymysql'` | Install the dialect driver, e.g. `uv add pymysql` |
| `MissingDependencyException: numpy required` | The pyarrow backend also needs numpy: `uv add numpy` |
| `NoSuchTableError` | Table name or schema is wrong — check spelling and schema parameter |
| `PipelineStepFailed` at extract | Check the full traceback; usually a connection or reflection error |

### Pipeline loads 0 rows

- Check that the table name matches exactly (case-sensitive on some databases)
- If using `schema=`, verify the schema name is correct
- Run `DESCRIBE <table>` or `SELECT COUNT(*) FROM <table>` directly against the DB to confirm data exists

### Pipeline appears stuck / runs too long

Large tables with no `add_limit()` can take a long time — check `progress="log"` output to confirm rows are flowing. If truly stuck:

- The DB may be throttling or has a slow full-scan — add a `WHERE` clause via `query_adapter_callback`
- Try `chunk_size=100` to reduce memory pressure and confirm rows are trickling through
- To isolate which table is slow in a multi-table pipeline, load one table at a time:
  ```python
  source = sql_database(table_names=["orders", "users"])
  pipeline.run(source.with_resources("orders").add_limit(1))
  ```

**Check that `table_names` is set on the source, not filtered via `.with_resources()`.**

`sql_database()` without `table_names` reflects the entire schema before filtering — slow on large databases. Always pass the tables you need upfront:

```python
# good — reflects only these two tables
source = sql_database(table_names=["family", "clan"])

# slow — reflects all tables in the schema first, then filters
source = sql_database().with_resources("family", "clan")
```

**Check the backend — this is the most common cause of slow pipelines.**

The default `sqlalchemy` backend fetches rows one at a time through Python objects. Switch to a faster backend:

Use `pyarrow` (~15x faster end to end on flat tables in a local benchmark; needs `numpy`). Use `connectorx` only if the table fits in RAM. For trade-offs, see "Faster backend" in `optimize-sql-performance`.

Apply by passing `backend=` to `sql_table` or `sql_database`:
```python
source = sql_database(table_names=["orders"], backend="pyarrow")
# or
source = sql_database(table_names=["orders"], backend="connectorx")
```

Ref: https://dlthub.com/docs/dlt-ecosystem/verified-sources/sql_database/configuration#configuring-the-backend

### Incremental loading stops picking up new data

Check the logs for `"Bind incremental on <resource_name>"` to confirm the incremental was bound to the table. The stored cursor, the filter metrics and a missing cursor column are in `incremental-loading.md` of `troubleshoot-pipeline-run`.
Ref: https://dlthub.com/docs/general-usage/incremental/troubleshooting.md


## Post-mortem debugging

Inspect the last pipeline run:

```
uv run dlthub -vv local pipeline trace <pipeline_name>
```

Shows credentials resolution, step timing, and failures.

## Load packages
Each pipeline run generated one or more load packages. Use trace tool to find their ids.

```
uv run dlthub -v local pipeline load-package <pipeline_name>             # most recent package
uv run dlthub -v local pipeline load-package <pipeline_name> <load_id>   # specific package
uv run dlthub local pipeline load-package <pipeline_name> <load_id> job <pattern>   # full error history of matching jobs, across retries
```
Shows package state, per-job details (table, file type, size, timing), and **error messages for failed jobs**, including jobs pending a retry. With `-v` also shows the tables and columns created at the destination.

**A failed load job stays pending.** Since dlt 1.30, a job that fails on load is queued for retry, its package stays pending and the run raises `LoadClientJobTerminalRetry`. Read the job with `load-package` above. To recover a package that cannot load (retry, fail a job, abort), see `failed-loads.md` of `troubleshoot-pipeline-run`.

```
uv run dlthub local pipeline failed-jobs <pipeline_name>
```
Scans completed packages for failed jobs and displays error messages from the destination. It does not list a job that is pending a retry.

### Inspecting raw load files

A pipeline's working directory is `.dlt/state/<profile>/pipelines/<pipeline_name>/`. The profile is `dev` unless another one is pinned (`uv run dlthub profile info`). Completed packages are stored under `load/loaded/<load_id>/`, with job files in `completed_jobs/` and `failed_jobs/` subdirectories.

File format depends on the destination:

| Format | Default for | File extension |
|---|---|---|
| INSERT VALUES | duckdb, postgres, redshift, mssql | `.insert_values.gz` |
| JSONL | bigquery, snowflake, filesystem | `.jsonl.gz` |
| Parquet | motherduck, databricks, athena (also supported by duckdb, bigquery, snowflake, filesystem) | `.parquet` |
| CSV | none (supported by filesystem, postgres, snowflake) | `.csv.gz` |

With the `pyarrow`, `pandas` or `connectorx` backend, the rows are Arrow tables or data frames: dlt writes them as parquet for a destination that loads parquet natively (for example duckdb, bigquery, snowflake, filesystem). Ref: https://dlthub.com/docs/dlt-ecosystem/verified-sources/arrow-pandas#destinations-that-support-parquet-natively-for-direct-loading

Inspect gzipped files with `zcat`:
```
zcat .dlt/state/<profile>/pipelines/<pipeline_name>/load/loaded/<load_id>/completed_jobs/<file>.gz
```
Useful for verifying data transformations and debugging destination errors.

## Clean up after debugging

Before moving on, revert all debugging settings YOU introduced:

- [ ] `.dlt/config.toml` — restore `log_level` to its previous value (or remove if you added it)
- [ ] Pipeline script — remove `progress="log"` from `dlt.pipeline()` if you added it. Remove `.add_limit(N)` if you added it for debugging.

Do NOT remove settings the user had before you started.

## Next steps

- **Load successful** → use `validate-sql-database-data` to inspect schema and data, or hand over to `explore-data` (`data-exploration` toolkit) to jump straight into charts and analysis
- **Config/secrets missing** → revisit `create-sql-database-pipeline` — "Set up config and secrets" section
- **No pipeline exists yet** → use `create-sql-database-pipeline` to scaffold one first
- **The load fails on the destination** (credentials, types, names) and the destination has a destination toolkit → the known failures of its connection skill; offer the toolkit when it is not installed (`dlthub-router`)
