# Inspect the run

Read this when you need more than the traceback: the step that failed, rows and files per step, which config value
was used and where it came from, the error of a load job, or the files dlt sent to the destination. It also has the
settings that make a run log more.

Ref: https://dlthub.com/docs/hub/command-line-interface.md

## Increase verbosity

1. Log level in `.dlt/config.toml` (the default is `WARNING`):
   ```toml
   [runtime]
   log_level="INFO"
   ```
2. Progress logging on the `dlt.pipeline()` call. `pipeline.run()` has no `progress` argument. With `psutil` installed
   it also logs CPU and memory:
   ```python
   pipeline = dlt.pipeline(..., progress="log")
   ```
3. For a source that makes HTTP requests through dlt's `requests` helper or `RESTClient`, show the error response body
   (hidden by default):
   ```toml
   [runtime]
   http_show_error_body = true
   ```

Revert what you added when you are done ("Clean up" in SKILL.md).

## Inspect the last run

Use the `dlt-workspace-mcp` tools first when they are available. These are the CLI equivalents. `-v` / `-vv` belong to
`dlthub` itself, so put them right after it:

```
uv run dlthub local pipeline list                                         # pipelines of the active profile
uv run dlthub -vv local pipeline trace <pipeline_name>                    # config/secret resolution, step timing and counts, the failure
uv run dlthub local pipeline trace <pipeline_name> metrics                # files, rows and sizes per step (--steps extract normalize load)
uv run dlthub -v local pipeline info <pipeline_name>                      # dataset, destination, schemas, resources, pending packages and their load ids, state
uv run dlthub -v local pipeline load-package <pipeline_name> <load_id>    # jobs by state, including jobs pending a retry; tables created
uv run dlthub local pipeline load-package <pipeline_name> <load_id> job <pattern>   # full error history of matching jobs, across retries
uv run dlthub local pipeline load-package <pipeline_name> <load_id> row-counts      # rows written per table for this load id
uv run dlthub local pipeline failed-jobs <pipeline_name>                  # failed jobs of completed packages only
```

Without `<load_id>`, `load-package` shows the most recent package.

**A failed load job stays pending.** Since dlt 1.30, a job that fails on load is queued for retry and its package stays
pending, so `failed-jobs` does not list it. Read it with `load-package <pipeline_name> <load_id>` and its `job` action.
The most likely cause of a failed job is the data in its file.

The trace shows which config keys were looked up and where each value came from. Read it when a value resolves to the
wrong thing, not only when it is missing. The dashboard (`uv run dlthub local pipeline show <pipeline_name>`) shows the
same under **Resolved Config Values**.

## Raw load files

A pipeline's working directory is `.dlt/state/<profile>/pipelines/<pipeline_name>/`. Completed packages are under
`load/loaded/<load_id>/`, with job files in `completed_jobs/` and `failed_jobs/` (`[load] delete_completed_jobs=true`
removes them). Each retry writes its error to the package's `.exceptions` folder, and the first line says
`retry: terminal` or `retry: transient`. Gzipped files read with `zcat <file>.gz`. Use them to check what dlt actually
sent to the destination.
