---
name: debug-dbt-run
description: "Use when a dbt project run with dltHub's dbt runner (dlthub.dbt.run) fails, locally or in a job: DBTProcessingError, a dbt model that fails, dbt deps or seed that fails, a project that does not parse, an incremental model out of sync (IncrementalSchemaOutOfSyncError), a run that built the models but was not reported, for the cause and a fixed dbt project. Not for @dlt.hub.transformation functions (debug-transformation), writing new models (create-dbt-models) or a deployed job that fails before dbt starts."
argument-hint: "[pipeline-name]"
---

# Debug a dbt run

Find why `dlthub.dbt.run` failed and fix the dbt project, the run script or the environment. A transformation
written as `@dlt.hub.transformation` functions is the work of (`debug-transformation`).

The runner `dlthub.dbt.run` ships in the pre-release `dlthub` 0.33.1a0 and has no docs page yet. <!-- TODO: link its
docs page once it is published. -->

**Essential Reading**
- The runner's README, in the installed package: `dlthub/dbt/README.md` under the `site-packages` of the workspace
  venv. Its "When the run fails" section maps each failure to the step of the trace and the exception
- dbt's guide to debugging errors: https://docs.getdbt.com/guides/debug-errors
- Incremental models whose columns change: https://docs.getdbt.com/docs/build/incremental-models#what-if-the-columns-of-my-incremental-model-change
- Cross-database macros: https://docs.getdbt.com/reference/dbt-jinja-functions/cross-database-macros

The runner runs `dbt deps`, `dbt seed` and `dbt run` in a subprocess, reports the run as a run of the pipeline it
gets, and raises dbt's error after the report.

Parse `$ARGUMENTS`:
- `pipeline-name` (optional): the pipeline passed to `dlthub.dbt.run`. If omitted, find it in the run script or the
  job. If there are several, ask the user.

## Rules

- **Never call the dbt CLI**, also not to debug (`dbt debug`, `dbt compile`, `dbt show`): the project has no
  `profiles.yml`, dbt gets its profile from the dlt destination only inside `dlthub.dbt.run`.
- **Credentials stay with dlt.** Never print them or the `DLT__CREDENTIALS__*` environment of dbt, never write a
  `profiles.yml`. A connection or credentials error goes to `setup-secrets`.
- **Never execute SQL from `target/run/`.** It is the SQL that dbt ran, with its `create` and `insert`: it writes to
  the dataset. Reproduce with the `SELECT` in `target/compiled/` (section 4).
- **Reproduce on the destination where the run failed.** A warehouse error does not show on local DuckDB. Ask
  before you query a production destination.
- **STOP before a full refresh or a drop.** Name the models and what they lose, and get an explicit yes.
- **Do not guess the runner's behavior.** When neither this skill nor the runner's README answers a question about
  it, say so to the user.

## 1. Find the failure class

Read what the failed run already printed. Do not change the code to get the error: the run script of
(`create-dbt-models`) prints the trace and raises, a job prints the runner's error.

Route by the last exception of the traceback. Every `DBTProcessingError` has a `CalledProcessError` as its direct
cause: that one is not the failure.

| Last exception | Section |
|---|---|
| `MissingDependencyException`, `DbtJobConfigurationError`, an import error of `dlthub.dbt` | 2 |
| `DestinationConnectionError`: dlt connects to the destination before dbt runs | 2 |
| `DBTProcessingError`: "DBT command `deps`" or "DBT command `seed` could not be executed" | 3 |
| `DBTProcessingError` for `run`, and the trace has a failed extract step and no failed model | 3 |
| `CalledProcessError` | 3 |
| `DBTProcessingError` for `run`, and the trace lists failed models in its load step | 4 |
| `IncrementalSchemaOutOfSyncError` | 5 |
| `DbtRunReportFailed`, `DbtRunResultsMissing` | 6 |

The command names where dbt stopped, not why: `dbt seed` is the first command that parses the project and
connects with dbt's profile. Read dbt's message before you pick the cause. Look for it in this order:

1. **The output.** The failed step of the trace holds dbt's error, and one line `<unique_id>: <message>` per failed
   model.
2. **dbt's log**, `<dbt project>/logs/dbt.log` (or `dbt.log` in `DBT_LOG_PATH`). It has more than the trace: the
   SQL line that failed and, for a missing column, the columns dbt found. The runner makes dbt write it as JSON
   lines, and dbt appends every run to it. Read the errors and warnings of the newest invocation with a throwaway
   script in the system temp dir:

   ```python
   import json, sys

   events = [json.loads(line) for line in open(sys.argv[1]) if line.startswith("{")]
   newest = events[-1]["info"]["invocation_id"]
   for event in events:
       info = event["info"]
       if info["invocation_id"] == newest and info["level"] in ("warn", "error"):
           print(info["level"], info["msg"])
   ```

3. **The target folder** of the dbt project, `target/` unless `--target-path` in `run_params`, `DBT_TARGET_PATH`
   or `target-path` in `dbt_project.yml` moves it:
   - `run_results.json`: status and message of each node of `dbt run`. The runner deletes it before each run: it is
     missing when dbt stopped before it ran a model.
   - `compiled/<project>/models/.../<model>.sql`: the `SELECT` of each model that dbt compiled. dbt does not
     delete the files of earlier runs: a model that this run skipped or could not compile keeps an old file.

A deployed job leaves `logs/` and `target/` on the machine that ran it. Its run log and trace are the evidence:
reproduce the failure on this machine, on the destination of the job's profile.

## 2. The runner can't start

dbt did not run. The fix is in the environment or the run script.

| Error | Cause | Fix |
|---|---|---|
| `uv add "dlthub[dbt]..."` fails building `pydantic-core` | the workspace runs Python 3.14: the `dbt` extra pins `pydantic<2.12`, which has no wheel for it | Python 3.13 or lower, see (`create-dbt-models`) step 3 |
| `MissingDependencyException` naming `dlthub[dbt]` | `dbt-core` is not installed | `uv add "dlthub[dbt]==0.33.1a0" dbt-<adapter>`, see (`create-dbt-models`) step 3 |
| `ModuleNotFoundError: No module named 'dlthub.dbt'` | `dlthub` is older than 0.33.1a0: a `dlthub[dbt]` without a pin resolves to the stable 0.33.0 | pin `dlthub[dbt]==0.33.1a0`, see (`create-dbt-models`) step 3 |
| `MissingDependencyException` about the versions of `dlthub` and `dlt` | `dlt[hub]` accepts only the `dlthub` of its own minor version | `dlt[hub]` 1.33 for `dlthub` 0.33.1a0 |
| `No dbt_project.yml found in dbt project dir` | `project_dir` is relative to the workspace directory, not to the working directory of the process | fix `project_dir` in the call or in `[dbt_job]` of the config |
| `source_dataset ... is not on the destination of the pipeline` | dbt reads and writes with one connection | the same named destination for both; on DuckDB the same destination object, see (`create-dbt-models`) step 7 |
| `has no destination`, `dbt needs a SQL destination` | the pipeline passed to the runner | a pipeline with a SQL destination |
| `dbt must write manifest.json and run_results.json` | `--no-write-json` in `run_params` or `DBT_WRITE_JSON` turned off | remove both |
| `DestinationConnectionError` with DuckDB's `Could not set lock on file` | another process holds the database file: an MCP server, a notebook, a dashboard, another run. The message names its PID | ask the user to close it, then run again |
| `DestinationConnectionError` with another reason | the destination's credentials in the active profile, or the network | (`setup-secrets`) |

## 3. dbt stopped before any model ran

No model was built. Pick the cause from dbt's message, not from the command:

| dbt's message | Cause | Fix |
|---|---|---|
| a package or version not found in `deps` | `packages.yml` | a package and version that exist; `deps` needs network access |
| `Parsing Error` in a `.yml` file, `Compilation Error` with `depends on a node named ... which was not found` | the project does not parse | fix the file that dbt names |
| `Credentials in profile ... invalid` followed by `Could not find adapter type <name>` | no dbt adapter for the destination, not the credentials | `uv add dbt-<adapter>` |
| another connection or authentication error | the destination's credentials in the active profile | (`setup-secrets`) |
| `Compilation Error in seed <name>` or `Database Error in seed <name>` | a seed CSV that does not load, for example `Row 2 has 3 values, but Table only has 2 columns` | fix the CSV, or set `column_types` of the seed |
| `CalledProcessError` as the last exception | the dbt subprocess died: its stderr is in the trace | out of memory, or a dbt 2 (Fusion) install: the runner supports dbt 1.x only. Run with `uv run`, so dbt runs in the workspace's environment |

When the destination has a destination toolkit, it knows that destination's connection and permission errors:
offer it when it is not installed (`dlthub-router`).

## 4. A model failed

1. **Name the failed models** from the trace or `run_results.json` (status `error`). Models with status `skipped`
   depend on a failed model: they are not errors of their own.
2. **Read the compiled SQL** in `target/compiled/<project>/models/.../<model>.sql`. With a `Compilation Error` the
   model failed while dbt compiled it: its file is missing or from an earlier run, and dbt's message names the Jinja
   error.
3. **Reproduce** the error with the compiled `SELECT`, unchanged, on the destination where it failed. Use the sql
   client of the dataset: `dataset("...")` parses the SQL again with SQLGlot, which can hide or change a dialect
   error. A throwaway script in the system temp dir:

   ```python
   import dlt

   dataset = dlt.dataset("<destination>", "<target_dataset>")
   with dataset.sql_client as client:
       print(client.execute_sql(sql))
   ```

   To find the failing part, run the CTEs of the query one at a time.
4. **Fix the model** in the dbt project, never in `target/`.

| dbt's message | Cause | Fix |
|---|---|---|
| `Compilation Error` with `Required var ... not found` | a var with no value | the runner sets only `source_dataset_name`, `destination_dataset_name` and `load_id`; give others a default, or set them in `[dbt_package_runner]` as `package_additional_vars` ((`run-transformations-in-jobs`), step 1) |
| `Compilation Error` with `'<name>' is undefined` | a macro or Jinja name that does not exist | fix the name in the model, or add the macro or package |
| a column not found (`Referenced column`, `invalid identifier`) | dlt normalizes names (snake_case, nested fields as `parent__child`), or dlt has not seen a value for the column yet and did not create it | take the names from the dlt schema of the source table (`dataset.<table>.schema()`); ask the user about a column that does not exist yet |
| a table or relation does not exist | the source reads another dataset than the run passes, dlt has not created the table yet (a nested table appears only with data), or the source pipeline changed | `schema: "{{ var('source_dataset_name') }}"` in `_sources.yml` and the `source_dataset` of the run; after a pipeline change, resync the sources with (`connect-dbt-project`) |
| a function that does not exist, a syntax error on the warehouse only | SQL of another dialect | dbt's cross-database macros |
| a conversion or cast error | a source column holds other values than the model expects | cast and clean in the staging model |
| a merge that matches a target row more than once | duplicate `unique_key` values in an incremental batch | deduplicate in the model before the merge |
| permission denied in the target dataset | the destination user cannot create in that dataset | tell the user; the rights are theirs to grant |

A nested table of dlt joins its parent on `_dlt_parent_id` = parent `_dlt_id`, not on a business key.

When the destination has a destination toolkit, it knows that destination's identifiers, types and SQL errors: offer
it when it is not installed (`dlthub-router`).

## 5. Incremental model out of sync

dbt raises this only for an incremental model with `on_schema_change: fail`, when its columns no longer match the
table. The runner never rebuilds the model by itself: that would drop the history the table holds. With dbt's default
`ignore` nothing fails, and new columns are not added: check the model when columns are missing from its table.

Name the model and show the user the options. **STOP** and get an explicit yes for the one they choose:

| Option | What it does | What is lost |
|---|---|---|
| `on_schema_change: append_new_columns` | adds the new columns; older rows have NULL in them | nothing; removed columns stay in the table |
| `on_schema_change: sync_all_columns` | adds the new columns and removes the old ones | the data of the removed columns |
| one run with `run_params=["--select", "<model>", "--full-refresh"]` | rebuilds the table from its sources | rows that the sources no longer hold |

A microbatch model rebuilds batch by batch: from its `begin` config, or over the interval that the run passes. In a
chain of jobs, the refresh of a dbt job is described in (`run-transformations-in-jobs`), step 5.

## 6. dbt built the models, the report failed

- **`DbtRunReportFailed`**: dbt finished and built the models, and the run could not be reported. The reason is in
  the message: the trace could not be built, or not be sent to dltHub. The models in the dataset are current. Tell
  the user, and do not run dbt again only for the report: it rebuilds the tables and runs the incremental models
  again.
- **A warning `Could not store the dlt schema`** does not fail the run: the models are built, but `dlt.dataset()`
  cannot read them and `_dlt_loads` has no row for the run. Usually the destination user cannot create
  `_dlt_version` and `_dlt_loads` in the dataset. Ask the user for the rights, or set `store_schema = false`.
- **A warning `Relations that the dbt run completed were not found in dataset`** does not fail the run: the named
  models are built, but they have no columns in the dlt schema and no row count. dbt quoted their names
  (`quoting: identifier: true`, or a name not in snake_case such as `DimCustomer` on Postgres). Rename them in
  snake_case and remove the quoting, see the naming rule of (`create-dbt-models`).
- **`DbtRunResultsMissing`**: dbt finished without an error and wrote no `run_results.json` in the target folder.
  Check that the target folder is where the runner looks (section 1). If it is, the cause is not known: say so to the
  user.

## 7. After the fix

1. **Run the fixed model and the models behind it** first: `run_params=["--select", "<model>+"]` in the run script.
   `run_params` in the code wins over `[dbt_job.<pipeline>]` in the config. A job runs with
   `uv run dlthub local run <job>`.
2. **Remove the temporary `run_params`** and run the whole project.
3. **Validate** with (`create-dbt-models`) step 9. The declared dbt tests did not run: say so to the user.
4. **A failure of a deployed job**: to deploy the fix, use `prepare-deployment`, then run the job once.
