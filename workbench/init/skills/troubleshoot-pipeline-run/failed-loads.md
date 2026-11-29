# Failed loads

Read this when a load step failed and running again did not clear it: a package stays pending, a job can never load,
a package was partially loaded, or local state no longer matches the destination. It holds the recovery steps in the
order to try them.

Ref: https://dlthub.com/docs/running-in-production/running.md

## Recover a failed load

Escalate in this order and do not skip a step:

1. **Read the failures** ([inspect-the-run.md](inspect-the-run.md)) and fix the cause in code, config or credentials.
2. **Run again.** `run()` first normalizes and loads the pending packages, and then exits without extracting new data.
   Jobs that completed are never run again, so a retry is safe even for a partially loaded package. Run once more to
   extract new data. To load the pending packages without running the script: `dlt.attach("<pipeline_name>").load()`.
3. **Fail the jobs that can never load**, for example a file with bad data, then run again:
   ```
   uv run dlthub local pipeline load-package <pipeline_name> <load_id> fail-job <job_id>
   ```
   A job that a crash interrupted cannot be failed this way: run again, or abort.
4. **Abort the pending packages:**
   ```
   uv run dlthub local pipeline abort-packages <pipeline_name>
   ```
   It marks the oldest pending package as aborted and moves its unfinished jobs to `failed_jobs`. It deletes the other
   pending packages, extracted ones included. Local state and schemas go back to where they were before the package,
   so incremental cursors rewind. Data the aborted package already loaded stays in the destination (see **Partially
   loaded package** below). `drop-pending-packages` is a deprecated alias of this command.
5. **Sync with the destination** when local state no longer matches it, for example after the pipeline ran on another
   machine or the working directory was lost:
   ```
   uv run dlthub local pipeline sync <pipeline_name>
   ```
   `sync` deletes the local working directory (pending packages, unsynced state, schemas) and restores it from the
   destination. The destination is left as it is. Do not use it to clear pending packages: abort does that.
6. **Drop resources (last resort)**, only when wrong tables or schema were already loaded:
   ```
   uv run dlthub --non-interactive -y local pipeline drop <pipeline_name> <resource>
   ```
   - `drop` deletes the destination tables and resets their state, which forces a full reload of those resources.
     `--state-only` resets the state and keeps the tables.
   - Resources are exact names, or a regex with the `re:` prefix. Prefer named resources. Use `--drop-all` only after
     the user confirms it explicitly.
   - `drop` asks `[y/N]`, and `-y` answers yes for you. Before you pass it, confirm the pipeline name, destination,
     dataset and the resources to drop with the user.

## Partially loaded package

`PipelineStepFailed` warns when a package was partially loaded. To check, run
`load-package <pipeline_name> <load_id> row-counts`. If the destination has rows for the `load_id` but the package is
not in `_dlt_loads`, the load did not finish.
- **Run again** (step 2): this is always the safest fix.
- **`merge` and `replace` tables**: do not delete rows by hand. Abort and run again.
- **`append` tables**: the rows of the failed load can be deleted by `_dlt_load_id`, nested tables first. The procedure
  is in running.md. Ask the user before you delete anything from the destination.
