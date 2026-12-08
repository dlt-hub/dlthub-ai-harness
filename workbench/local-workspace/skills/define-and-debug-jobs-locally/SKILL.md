---
name: define-and-debug-jobs-locally
description: "Use when the user wants to make a pipeline, a transformation, a notebook or other work (table maintenance) a job, give a job triggers (cron, interval, a follow-up after another job) or auto-refresh, list jobs in __deployment__.py, or debug a job with dlthub local run, for job declarations and local runs. Not for a job that should run remotely, on a schedule or in production (prepare-deployment)."
---

# Define jobs and debug them on this machine

**Read first**
- Job decorators and the deployment module: https://dlthub.com/docs/hub/pipeline-operations/deployments.md#jobs-and-deployments
- Triggers, intervals, freshness and the refresh cascade: https://dlthub.com/docs/hub/pipeline-operations/triggers.md
- Options and settings of a job: https://dlthub.com/docs/hub/pipeline-operations/job-configuration.md
- `dlthub local run`: https://dlthub.com/docs/hub/command-line-interface.md#dlthub-local-run

The docs have the decorators, the triggers and their examples. This skill says what to decide, what to check and
what a local run does not do.

A **job** is a function or a module that the deployment module, `__deployment__.py`, lists. Once deployed, it runs in
the remote workspace, and its triggers decide when. A **job ref** is `jobs.<module>.<name>`. A bare name works when
it is unambiguous.

**Handed over from another toolkit?** The pipeline scripts and their destination are in the session already: start
step 1 with them.

## Blockers

- **A local run is not a remote run.** `dlthub local run` starts one job at once on this machine. It deploys
  nothing, waits for no trigger, starts no follow-up job and checks no freshness. A request for a remote run,
  a schedule or production goes to (`prepare-deployment`).
- **A refresh run needs a yes.** It drops or truncates data at the destination.
- **A remote profile needs a yes**, as the workspace rule says. So does `dlthub local clean`: it removes the state
  and the data of a profile.

## 1. Make the code a job

Pick the kind of job (`from dlt.hub import run`):

- **A load is a `@run.pipeline` job with one pipeline in it.** The decorator binds the job to that pipeline:
  `pipeline run <pipeline>` finds the job, and a refresh run reloads this load and no other. Two loads are two jobs.
- **Data quality is the exception.** Checks run in the job of the pipeline that they check, and their results go
  to its dataset. When the user wants the data quality pipeline explicit, give it a `@run.pipeline` job of its own
  and call that function at the end of the load job. Both pipelines use the same named destination and dataset.
  The checks themselves are the work of the **data-quality** toolkit.
- **A transformation is a `@run.pipeline` job** on the function that runs it, like a load.
- **A dbt project is a `@run.pipeline` job** on the pipeline that runs it with `dlthub.dbt.run`: one project,
  one pipeline, one job, named like its pipeline. It needs the dbt adapter of each destination it runs on. Name
  the pipeline, and so the job, and the target dataset in snake_case, like the dbt project and its models: the
  naming rule of the (`create-dbt-models`) skill of the **transformations** toolkit.
- **Other work is a `@run.job`**: table maintenance such as compaction or vacuum of Delta tables, an export,
  a notification. Start it after the load with a follow-up trigger. When it only reads, declare read data access
  (`configure-job-profiles`, step 3).
- **A notebook, a dashboard or an MCP server** is a module that the deployment module imports, or a
  `@run.interactive` function.

Then:

1. Create the pipeline at the module level when other jobs, notebooks or checks read its dataset: they import it
   and call `pipeline.dataset()`. A job run activates its profile before it imports the module, so the pipeline
   still runs with the profile of the job run. Otherwise create it inside the job.
2. Make a value that changes per profile or per job run a job argument with `dlt.config.value`, for example
   `limit: int = dlt.config.value`. Set it in `[jobs.<module>]` of the config file of each profile.
3. Keep the `if __name__ == "__main__":` block when the user runs the file with `uv run python`. The job does not
   need it.

## 2. Give the job its triggers

Ask when the job should run and what it waits for. Triggers go in the decorator, for example
`@run.pipeline("my_pipeline", trigger="0 0 * * *")`. A job without a trigger runs only when someone starts it.
The docs have the [trigger types](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#basic-triggers),
[follow-up triggers](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#follow-up-triggers),
[intervals](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#scheduler-driven-intervals) and
[freshness checks](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#freshness-checks).

Tags (`expose={"tags": [...]}`) are selectors, not dependencies: a trigger of the selector `tag:ingest` starts
every job that carries the tag at once, a producer and its consumer alike, so the consumer can run before the
producer has loaded. Chain a consumer on its producer with a follow-up trigger (`producer.success`) and give the
tag to the producer only, or to jobs that do not depend on each other.

## 3. Turn on auto-refresh

A refresh run asks a job to reload its data. Without `auto_refresh_pipeline_mode` it reloads nothing. Set the mode
once for all jobs, `drop_sources` for example, or on one job. [refresh-runs.md](refresh-runs.md) has the modes,
where to set them and which jobs a refresh reaches.

## 4. Define the deployment module

Import the jobs in `__deployment__.py` and list them in `__all__`. The first line of the module docstring
describes the deployment. Docs:
[the deployment module](https://dlthub.com/docs/hub/pipeline-operations/deployments.md#the-deployment-module) and
[options of module jobs](https://dlthub.com/docs/hub/pipeline-operations/job-configuration.md#options-of-module-jobs).

Done when `dlthub local info` lists every job with its triggers, and `dlthub local run <job> --dry-run` resolves
each one. Repeat this step when more pipelines or notebooks join the workspace.

## 5. Debug the jobs with local runs

Run each job once from the project root, with the active profile (`dev` by default).

```sh
dlthub local run <job>                        # job ref, bare name or selector
dlthub local run <job> -c limit=10            # a setting for this job run only (repeat -c)
dlthub local run <job> --start <ISO 8601> --end <ISO 8601>   # the interval of an interval job
dlthub local run <job> --refresh              # send the refresh signal
dlthub local run <job> --dry-run              # resolve the job, do not run it
dlthub local run <file>.py                    # a file that __deployment__.py does not list
dlthub local pipeline run <pipeline>          # the job of a pipeline
dlthub local serve <job>                      # an interactive job
```

With `--non-interactive`, a selector that matches more than one job fails with exit code `255`. Name the job ref,
or add `--job-ref <job ref>`.

**Read the result**:
- The banner shows the job ref, the trigger, the profile and the run id. Check the profile first.
- The exit code comes from the job: `0` when it succeeds, `1` when it raises. `255` means that the job did not
  start: `dlthub` failed to resolve it or to import `__deployment__.py`. The output then lists the jobs it knows.
- Pipeline state is in `.dlt/state/<profile>/`. Data loaded to DuckDB is in `.dlt/data/<profile>/`.

**Debug a failed local run**:
1. Run again with `--debug` for the full stack trace, or `-v` for the plan of the job run.
2. Inspect the pipeline that the job ran: `dlthub local pipeline trace <pipeline>`, `dlthub local pipeline
   failed-jobs <pipeline>`, `dlthub local pipeline info <pipeline>`.
3. Find the cause:

| Symptom | Cause | Fix |
|---|---|---|
| the job is not found (exit code `255`) | `__all__` does not list it, or `__deployment__.py` fails to import | list the job, fix the import, check with `--dry-run` |
| the job runs with the wrong destination or credentials | wrong active profile | check the banner, use `--profile` |
| `ConfigFieldMissingException` for a job argument | no value in `[jobs.<module>]` of the active profile | set it in the config file of the profile, or pass `-c` |
| missing credentials | the secrets file of the active profile has no value | (`setup-secrets`) |
| a job does not find the table that another pipeline loaded | both pipelines name `duckdb`, so each one has a database file of its own | give them one named destination |
| a dbt job fails (`DBTProcessingError` or another runner error in the output) | a model, the dbt project or its adapter | the (`debug-dbt-run`) skill of the **transformations** toolkit, with the job and the failing model |

4. To start from a clean state, ask the user first. Then run `dlthub local clean`.

Done when each job ran once and its banner shows the profile that you expect.

## Handovers

- Tests for the jobs → (`test-jobs-locally`).
- Which profile a job runs with, and its data access → (`configure-job-profiles`).
- A remote run, a schedule or production → (`prepare-deployment`): it checks that the workspace is ready and hands
  over to the platform toolkit.
