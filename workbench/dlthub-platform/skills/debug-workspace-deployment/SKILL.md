---
name: debug-workspace-deployment
description: "Use when a job that is deployed on the dltHub platform failed, hangs or loaded wrong data, a remote run stops with an error, or the user wants the logs of a job run, for the cause of one failure, found from the job run, its log and the trace of its pipeline run. Not for the daily status of the workspace (daily-workspace-health) or stopping and starting jobs (maintain-dlthub-jobs)."
argument-hint: "[job-or-run-id] [environment]"
---

# Debug a workspace deployment

**Reference**: https://dlthub.com/docs/hub/pipeline-operations/monitoring.md (pipeline health, logs, failure diagnosis)

Parse `$ARGUMENTS`: `job-or-run-id` (optional) and `environment` (optional).

**The environment.** A failure belongs to one environment. Every command below takes `--environment <name>` and
every `dlthub_*` tool an `environment` argument: without it, a call reads the environment of the active profile
when that profile is a remote one, else `prod`. `uv run dlthub workspace info` shows which one. Name the
environment and its workspace deployment in what you report.

Use the `dlthub_*` MCP tools when they are available, else the CLI. [workspace-tasks-reference.md](workspace-tasks-reference.md) lists both
per task, and the profile or environment each command runs with. CLI commands accept job names or **selectors**
(fnmatch patterns).

## Step 1: Find the job and the failed run

```bash
uv run dlthub job list                              # all jobs
uv run dlthub job list "tag:ingest"                 # jobs tagged "ingest"
uv run dlthub job info <name>                       # details for one job
uv run dlthub job runs list [name_or_selector]      # runs for matching jobs
uv run dlthub job runs info <name> [run#]           # status, timing and interval of one run
```

MCP: `dlthub_list_job_runs {"job_ref": "<job ref>"}`, then `dlthub_get_job_run` for one run. The listing already
carries the pipelines each run executed and their row counts.

## Step 2: Read the failure log

```bash
uv run dlthub job logs <name_or_selector>           # latest run
uv run dlthub job runs logs <name> [run#]           # specific run
uv run dlthub job logs <name> -f                    # stream in real-time
```

MCP: `dlthub_get_job_run_logs` returns the last lines: raise `max_lines` when the traceback is cut at the top.
`dlthub_grep_job_run_logs` finds the exact line you quote, with its line number. A run that is still going has no
stored log yet: follow it with `uv run dlthub job logs <name> -f`.

A log line is tagged `[setup]` while the platform builds the image of the job run, and `[user]` once the job runs.

The answer is usually in the log. Read it whole once, then work through it:

- **Start at the earliest error.** Logs cascade, so the final traceback is usually a consequence of something further up. Find the first line that is genuinely wrong and work from there.
- **A failure in `[setup]` is not in the job's code.** `error: No solution found when resolving dependencies`, and then `Runner failed with exit code: -1` three times: the pinned dependencies do not resolve with what the platform installs for its launcher. The lines after the error name the package. `uv run dlthub deploy --show-requirements` shows both sides (`groups` and `launcher_requirements`). Pin the named package in `pyproject.toml`, run `uv lock` and deploy.
- **Tell the job's code apart from the platform's.** A traceback inside the workspace's own modules is a bug in the job. A traceback inside the runner, or in a call to the control plane after the job's work printed its completion, comes from the platform.
- **Open the workspace source file the traceback names.** A frame like `sources/github.py:42` points at a file in the workspace repo you have checked out, so open it with `Read` or `Grep`. The resource definition sits there and declares the cursor path, merge key, selector and write disposition. Read it before naming the fix, so the fix gives the setting and its new value. The field names the records actually carry are not in the file; they are in the dlt trace of the failed run. `incremental-loading.md` of (`troubleshoot-pipeline-run`) says where else to look for a missing cursor path or key.
- **Follow a missing input back to its producer.** A missing table, an empty load or a downstream quality failure says the job that produces the data did not deliver. Find the producer in the deployment module by the dataset or table, and read its latest run before concluding; the run in front of you only reports the symptom.
  - **A producer that is paused, never ran, or whose latest run failed never delivered**, whatever the consumer raised: `SchemaNotFoundError` on the producer's pipeline, `default_schema_name` of `None` after `sync_destination()`, a table not found. The fix is the producer. A consumer launched by a tag or by hand while its producer was down has the same cause.
  - **A producer with a completed run** points at configuration: compare `[destination.<name>]` (type, location, project, dataset) in `.dlt/config.toml` and the profile's config with the producer's run record. A dataset "not found in location", or a table missing from a dataset a completed run loaded, means the two point at different places.
- **Check the neighbouring runs before calling a failure intermittent.** Recurrence is the test. `uv run dlthub job runs list <name_or_selector>` shows the runs before and after this one. If they are clean, the failure is a one-off. If you did not look, you do not know. `dlthub_list_pipelines {"pipeline_name": "<name>", "days": 7}` gives the failures and the success ratio of the week.
- **A job that did not run at all may have been skipped.** A start that a freshness check stops leaves no job run. Started by hand it prints `The runtime skipped the job because one or more upstream freshness checks failed` with the upstream job and the reason: the fix is the upstream job (`schedule-batch-jobs`).
- **A dbt job** (its code calls `dlthub.dbt.run`, or the log names a runner error such as `DBTProcessingError`):
  - **Platform-level failures stay here:** a `[setup]` failure (often a missing or conflicting dbt adapter), a missing secret of the job's profile, or a source dataset that its producer did not deliver (the producer rule above).
  - **Everything inside dbt goes to** the (`debug-dbt-run`) skill of the **transformations** toolkit. Hand over the environment, the job, the run number, the log lines and the failing model.
  - **So does the warning `Relations that the dbt run completed were not found in dataset`**: the job run completes, but the models it names have no columns in the dlt schema and no row count. Their names are quoted or not in snake_case.
- **Read the job definition when config looks suspect.** Profile, trigger, dependency groups and the arguments the job takes are all in it: see Step 3.

### Find the failed pipeline step

The log names the job's failure. For a pipeline job, the trace names the step and its exception chain:

1. `dlthub_list_pipeline_runs {"job_run_id": "<job run id>"}`: the pipeline runs of the job run and their status.
2. `dlthub_get_pipeline_run_trace` of the failed one, at the default `detail`. Narrow `step` (`extract`, `normalize`,
   `load`) before you raise `max_chars`. A `load` failure rarely needs the `extract` metrics.
3. `dlthub_get_pipeline_run` for a partial load: some load packages are complete and others are not.

For a dbt job, read the step and the exception together. A failed `extract` step with `DBTProcessingError` means dbt stopped before it ran a model: in `dbt deps`, `dbt seed`, or a project that does not compile. A failed `extract` step with `DbtJobConfigurationError` is a wrong argument or config of `dlthub.dbt.run`, and with `DbtRunReportFailed` dbt built the models and only the report failed. A failed `load` step lists each model that failed, with dbt's message (`DBTProcessingError`, or `IncrementalSchemaOutOfSyncError` for an incremental model whose columns changed). The runner's README in the installed package (`dlthub/dbt/README.md` under `site-packages`) has the full table.

An agent job's structured output comes back from `dlthub_get_job_run_result` or `uv run dlthub job runs result <run id>`, and is also written to the end of its run log under a `Result` banner; `workspace-tasks-reference.md` says how to read both.

The `job-inspector` agent (`dlthub/agents/job-inspector/AGENT.md`) runs this same method unattended after a job fails, with this skill and (`troubleshoot-pipeline-run`) loaded on demand. Its definition adds the classification and evidence it reports and when to stop investigating and write its output.

## Step 3: Read the job definition

```bash
uv run dlthub deploy --dry-run                      # what a deployment of the local code would change
uv run dlthub deploy --show-manifest                # the full manifest as YAML
uv run dlthub deploy --show-requirements            # what the platform installs for the job runs
```

Common causes when the log points at configuration:

- **Missing dependencies** in `pyproject.toml`: all packages must be declared, not just installed locally.
- **`dlthub[dbt]` or the dbt adapter missing for the destination of the job's profile**: (`prepare-deployment`), item 4 of "Safe for production". dbt never reads a `profiles.yml` in a job: it connects with the destination and credentials of the job's pipeline.
- **Another dlt version than on this machine**: the `[setup]` lines of the log show what was installed (`+ dlt==...`). Without `uv.lock` the platform installs the latest release of every dependency that is not pinned. Run `uv lock` and deploy.
- **Secrets not configured for the profile of the job**: a job runs with the profile that the deployment gave it, in its environment. The run record names it, `prod` for example: ask the user to check its secrets file, `.dlt/prod.secrets.toml`. Never open it yourself.
- **A variable not set in the scope the run used**: `dlthub_list_variables` lists the names per scope, one per profile
  plus the workspace scope every profile inherits. A secret comes back as a name only.
- **A profile the job names is not defined**: `dlthub_get_configuration_files` lists the profiles of the uploaded
  configuration.
- **`dev_mode=True` left in**: drops and recreates the dataset on every run.
- **Wrong destination credentials**: the `prod` profile may point at a different destination than `dev`. When the
  destination has a destination toolkit, its connection skill has the ways to connect and the known failures.
- **Job timeout**: a batch job run stops after 120 minutes by default, an interactive one after 15. A longer
  `execute={"timeout": ...}` spends budget: propose it, never apply it without a yes (`size-job-instance`).
- **Killed, or hanging at its memory limit**: `exit code: 137` or `247`, or no progress lines: (`size-job-instance`).
- **A dataset "not found in location", or a region mismatch**: where data lives is a data-residency decision for a
  person with authority over the data. Name the two regions the evidence shows, and say that the dltHub processing
  location has to be the data's region. Never move a dataset, create it in another region or change `location` to
  make the job pass.

## Step 4: After you know the cause

Report the cause with its evidence: the environment, the job, the run number and the log line or the trace step.
Then, after the user agrees:

- **Stop a job run that should not continue** → (`maintain-dlthub-jobs`), step 4.
- **A fix in the code or in a trigger** → (`define-and-debug-jobs-locally`), then deploy and run the job once:
  `uv run dlthub run <job> -f` (`deploy-workspace`, step 6).
- **A fix in a dbt model** → (`debug-dbt-run`) of the **transformations** toolkit, then deploy and run the job
  once.
- **A changed secret or variable** → (`maintain-dlthub-jobs`), step 6. It needs no deployment.
- **Wrong data is loaded and must be loaded again** → a refresh run, only after the user confirms: it drops or
  truncates production data, and it reaches other jobs (`schedule-batch-jobs`, step 5).

## Access production data (read only)

1. Find the right profile for data access: **access** if it is configured (list profiles), otherwise **prod** if it is configured. If neither is present, ask the user which profile to use.
2. Confirm the profile with the user. A remote profile needs a yes, as the workspace rule says.
3. **Restore the pipeline into that profile.** The local state of a pipeline that runs on the platform is stale or
   missing:
   - MCP: `dlthub_restore_pipeline {"pipeline_name": "<name>", "profile": "<profile>"}`, or
     `dlthub_restore_pipeline_from_job_run` for a pipeline a job run executed;
   - CLI: `uv run dlthub local pipeline sync <name> --destination <destination> --dataset-name <dataset> --profile <profile>`;
   - restore again for newer state. A restore replaces the local state of the pipeline in that profile.
4. Read on that profile: name it on each command (`--profile`) and each MCP call (`profile`), and leave the active
   profile as it is (`setup-profiles`).
5. **Read only.** Never run or load the restored pipeline from this machine. On `access` dlt does not stop a write
   (only the role in the destination does), and on `prod` it writes production data.
