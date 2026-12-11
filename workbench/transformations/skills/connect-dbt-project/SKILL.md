---
name: connect-dbt-project
description: "Use when the user has a dbt project in this repo that already runs on dlt-loaded data and wants it to run on dltHub with dltHub's dbt runner (dlthub.dbt.run) instead of the dbt CLI, cron, Airflow or dbt Cloud, or when a dlt pipeline changed and the project's sources.yml no longer matches the loaded tables, for a project that runs with the pipeline's credentials and sources that read the pipeline's datasets. Not for new dbt models (create-dbt-models), adding, changing or testing the models of an existing project (dbt's own skills), a dbt project in another repo, incremental or microbatch models (create-incremental-dbt-models), or writing and deploying the job (run-transformations-in-jobs, prepare-deployment)."
argument-hint: "[dbt-project-dir]"
---

# Connect a dbt project

Run the user's dbt project with `dlthub.dbt.run`, on the destination and the credentials of the dlt pipelines that load its sources, with the fewest changes. Keep its sources in step with those pipelines. The models stay the user's: this skill does not rewrite them.

Two modes:
- **connect** — the project does not run with `dlthub.dbt.run` yet: steps 1 to 8.
- **resync** — it runs with it, and a source pipeline gained, changed or dropped tables or columns: see "Resync". A project built by (`create-dbt-models`) uses it too.

**Read first**
- The runner: `dlthub.dbt.run` ships in the pre-release `dlthub` 0.33.1a0 and has no docs page yet. Read its README in the installed package, `dlthub/dbt/README.md` under the `site-packages` of the workspace venv, section "Use an existing dbt project". TODO: link its docs page once it is published.
- How dlt runs dbt: https://dlthub.com/docs/dlt-ecosystem/transformations/dbt
- dbt sources: https://docs.getdbt.com/docs/build/sources
- dbt custom schemas: https://docs.getdbt.com/docs/build/custom-schemas
- dbt project variables: https://docs.getdbt.com/docs/build/project-variables

**Use only `dlthub.dbt.run`**, never `dlt.dbt.package`, dlt's older way to run dbt that the dbt page of the dlt docs shows.

Parse `$ARGUMENTS`:
- `dbt-project-dir` (optional): the folder with `dbt_project.yml`. Found in step 0 when omitted.

## Rules

- **The project is in this repo.** The repo is what is deployed. A project in another repo is out of scope: say so and stop.
- **Never call the dbt CLI** (`dbt deps`, `dbt parse`, `dbt compile`, `dbt run`, `dbt test`). dbt gets its profile and credentials only inside `dlthub.dbt.run`.
- **Credentials stay with dlt.** The project's `profiles.yml` holds credentials: read only its settings (type, schema, threads, location, query tags), never `password`, `token`, `keyfile*`, `private_key*` or `client_secret`. Missing or failing destination credentials: use `setup-secrets`.
- **Every change to the project needs a yes.** Show the diff before writing. Change model SQL only for a real incompatibility with the destination, listed with the error that forced it.
- **Never write a dataset that the project's current deployment writes** (its dbt CLI, cron, Airflow or dbt Cloud runs), in any profile. The runner writes only the datasets planned in step 2; a resync writes those of the profile the user picks.
- **Do not guess the runner's behavior.** When neither this skill nor the runner's README answers a question, ask the user.
- **dbt's agent skills.** When dbt Labs' agent skills are installed ([dbt-agent-skills](https://github.com/dbt-labs/dbt-agent-skills)), follow `using-dbt-for-analytics-engineering` for dbt conventions, but not their instructions to run the dbt CLI.

## Steps

### 0. Find the project and the mode

```
git ls-files '*dbt_project.yml' ':!:**/dbt_packages/**'
```

- **None tracked, but one on disk** (`find . -name dbt_project.yml -not -path '*/dbt_packages/*' -not -path '*/.venv/*'`) — it is deployed only once it is committed: tell the user, and continue.
- **None at all** — there is no project to connect. For new dbt models use (`create-dbt-models`).
- **The user names a project outside the repo** — stop (see "Rules").
- **Several** — ask which one. One project per run of this skill.

**The mode:** search the repo's Python files for `dlthub.dbt.run` with this `project_dir`.
- **Found** — the project is connected. **Resync** when its sources no longer match the loaded tables (a pipeline changed, a model fails on a missing table or column).
- **Not found** — **connect**, also when a pipeline changed: step 3 aligns the sources.
- **Unclear** (`project_dir` is built at run time, or the call is in a job you cannot read) — read the call, or ask.

### 1. Inventory the project (read only)

Fill this table for the user. Each row is a place where the project depends on how it ran before.

| Read | Where | What it means with the runner |
|---|---|---|
| dbt version | the `dbt-core` version in the workspace lock file; `require-dbt-version` in `dbt_project.yml` is a range it must fit | 1.9 or later, below 2. Older: dbt's `upgrading-dbt` skill where installed, otherwise ask the user to upgrade. dbt 2 or Fusion: stop |
| adapter and packages | the dependencies, `packages.yml` | the adapter of each destination goes into the workspace (step 4). `dbt deps` runs on every run: packages need network access |
| source schemas | `schema:`, `database:` and `identifier:` of every `sources:` block, in any YAML file of the project | a hard-coded schema is read as it is, whatever dataset the run passes (step 3) |
| custom schemas | `+schema` and `+database` in `dbt_project.yml`, `schema=` and `database=` in configs, `generate_schema_name` and `generate_database_name` in `macros/` | each one is a dataset of its own (step 2) |
| `profiles.yml` | the project folder, `~/.dbt/`, `profile:` in `dbt_project.yml` | not used: dbt connects as the pipeline. List what is lost: threads, query tags, session settings |
| target checks | `target.name` in macros and models | the runner's target name is always `analytics`: a check for `prod` takes its other branch |
| vars and environment | `var(` and `env_var(` without a default | a missing value fails the project before any model runs (step 3) |
| materializations | snapshots, seeds, incremental models and their `on_schema_change` | snapshots are not built; seeds load on every run; with `on_schema_change: fail`, changed columns fail the run until one run with `--full-refresh` |
| tests | `data_tests:`, `tests:`, `tests/` | not run: count them by kind. Step 7 checks `unique` and `not_null` with queries of its own |
| hooks and selectors | `on-run-start`, `on-run-end`, `selectors.yml` | a hook or a default selector that reads the target behaves differently |
| raw data | the dlt pipelines (`list_pipelines` MCP tool, the pipeline scripts), the user | which pipeline loads each source. All sources must be on one destination: dbt runs with one connection |

Done when the user has three lists: works as is, needs a change (and which), not supported (and what is lost).

### 2. Plan the datasets — STOP for approval

- **Ask for the destination and the target dataset.** Do not take them from a profile on your own: the dev profile may configure only the production warehouse.
- **The target dataset** is the `dataset_name` of the pipeline the run is reported as. dbt gets it as the target schema.
- **Custom schemas stay.** dbt's default `generate_schema_name` writes `+schema: marts` to `<target dataset>_marts`. A run is reported for one dataset: set `output_datasets` to the dataset of the marts. Models in other datasets are built, but get no row count and are not in the dlt schema of the run: list them for the user.
- **Where dev runs:** on DuckDB only when the models already run there (add `dbt-duckdb`). Otherwise on the warehouse, in dev datasets with a prefix the user agrees to.
- **Know where every model writes before the first run.** Read how each model's schema and database resolve: a custom `generate_schema_name` or `generate_database_name`, `+schema`, `+database`, `alias`, and hooks that write tables. A prefix on the target dataset does not move a model whose macro or config hard-codes its schema or database. When a model's dataset is unclear, stop and settle it with the user.

Show the datasets of each profile and what is lost from `profiles.yml`. Wait for the user's yes.

### 3. Point the sources at the dlt datasets

Both modes use this step.

Sources can be declared in any YAML file of the project: `grep -rl '^sources:' <dbt dir> --include='*.yml' --include='*.yaml'`.

**A source that already reads the right dlt dataset stays as it is:** its `schema:`, `database:` and `identifier:` resolve, in every profile, to the dataset and tables that the dlt pipeline loads. Every other `schema:` of a `sources:` block reads a var, with the old schema name as the default, so that the project's other runs keep reading what they read today:
- **One source dataset:** `schema: "{{ var('source_dataset_name', '<old schema>') }}"`. The run passes the dataset as `source_dataset` (step 5).
- **Several:** one var per source:

  ```yaml
  sources:
    - name: hubspot
      schema: "{{ var('hubspot_dataset', 'hubspot') }}"
  ```

  `dlthub.dbt.run` has no argument for dbt vars. Set the values of each profile in its config, under `[dbt_package_runner]`:

  ```toml
  [dbt_package_runner]
  package_additional_vars = { hubspot_dataset = "hubspot_raw", stripe_dataset = "stripe_raw" }
  ```

- Never set or override `source_dataset_name`, `destination_dataset_name` or `load_id` (in `package_additional_vars`, `vars:` of `dbt_project.yml`, or as the name of a var of your own): the runner sets them.
- List the new vars in the report: the project's other runs (dbt CLI, cron, dbt Cloud) read their defaults until they pass them.

**Compare each source with the dlt schema** of the dataset it reads:

```python
import dlt

dataset = dlt.dataset("<destination>", "<source dataset>")
print(dataset.row_counts().df())
print(dataset.schema.tables["<table_name>"]["columns"])  # the dlt schema: columns with their nullable and unique hints
```

| Found | Do |
|---|---|
| a table in the dlt schema that is not in the source | **resync:** add it, except `_dlt_*` tables. **connect:** list it in the report only; no model reads it yet. Add no tests: the runner does not run `dbt test` |
| a column that is not in the source | add it only where the source already lists its columns |
| a table or column in the source that the dlt schema does not have | keep it and flag it in the report, with the models that read it |
| a source table named differently than dlt names it (dlt uses snake_case, nested tables as `parent__child`) | keep the source name the models use and set `identifier:` to dlt's name |
| the user's entries: descriptions, tests, `freshness`, `meta` | keep them |

Find the models that read a table in `<dbt dir>/target/manifest.json`: the `child_map` entry of `source.<project>.<source>.<table>`. Every dbt run writes it, the runner's too, so it can be older than the project. Without a manifest, `grep -rn "source('<source>', '<table>')" <dbt dir>/models`, and say that the list may miss models (double quotes, a call in a macro).

Show the diff of the source files and the models each change touches. Wait for the user's yes, then write.

### 4. Install the dependencies

Install as in (`create-dbt-models`) step 3: the pinned `dlthub[dbt]==0.33.1a0`, the dbt adapter of every destination the project runs on, `target/`, `logs/` and `dbt_packages/` of the project in `.gitignore`, and read the lock diff.

### 5. Write the run script — STOP for approval

Output file: `transformations/<project_name>_dbt.py` by default; follow the workspace's layout if it has one. Name the pipeline in snake_case, like the job that will run it.

```python
import dlt
import dlthub.dbt

DESTINATION = "<destination>"
# at the module level, so that a job can run the same pipeline
dbt_pipeline = dlt.pipeline("<project_name>_dbt", destination=DESTINATION, dataset_name="<target_dataset>")


def run_<project_name>_dbt() -> None:
    outcome = dlthub.dbt.run(
        dbt_pipeline,
        project_dir="<dbt_project_dir>",
        # one source dataset; with several, leave it out and set the vars of step 3
        source_dataset=dlt.dataset(DESTINATION, "<source_dataset_name>"),
        # only when the project has custom schemas: the dataset of the marts (step 2)
        output_datasets=["<marts_dataset>"],
        raise_on_error=False,
        count_rows=True,  # most adapters report no row counts, DuckDB's none at all
    )
    print(outcome.trace)
    if not outcome.succeeded:
        raise outcome.error


if __name__ == "__main__":
    run_<project_name>_dbt()
```

On DuckDB, pass the same destination object to the pipeline and to `dlt.dataset`, as in (`create-dbt-models`) step 7.

Show the script and the datasets it writes. Wait for the user's yes.

### 6. Run locally

```
uv run python transformations/<project_name>_dbt.py
```

- **A failed run:** find the cause with (`debug-dbt-run`), then come back here. A model that the destination rejects gets the smallest change that keeps other targets as they were (dbt's [cross-database macros](https://docs.getdbt.com/reference/dbt-jinja-functions/cross-database-macros)), listed with its error, after a yes. When the destination has a destination toolkit, ask it about the dialect.
- **Incremental models:** run a second time. They take their merge path only on the second run.
- **A missed source:** `grep -rn "<old source schema>" <dbt dir>/target/compiled`. A hit is a source that still reads the old schema: back to step 3.

Report per model: status, execution time and rows (from `outcome.results` and the trace).

### 7. Validate with `dlt.dataset()`

```python
models = dlt.dataset("<destination>", "<reported dataset>", schema="dbt_<project name>")
print(models.row_counts().df())
# manual check of a declared unique test (dbt's unique test skips nulls)
print(models("select <key>, count(*) as n from <model> where <key> is not null group by <key> having count(*) > 1").df())
# manual check of a declared not_null test
print(models("select count(*) as n from <model> where <column> is null").df())
```

Check:
- every model of the run exists in its planned dataset, except ephemeral models: they have no table
- a manual check for every declared `unique` and `not_null` test on a model of the reported dataset: no rows, or zero. A test with a `where` config gets the same filter; one whose config a query cannot match is only approximated: say which
- counts are plausible against the source tables
- `_dlt_loads` of the reported dataset has a row for the run

**Tell the user clearly that no dbt test ran.** `dlthub.dbt.run` runs `dbt deps`, `dbt seed` and `dbt run`: no tests, no snapshots. The manual checks are queries, not the declared tests. Give the count of each kind of declared test and say which ones a manual check covered.

**Offer `_dlt_load_id` once.** It tells which run wrote a row, as for tables that dlt loads, and it changes every model. With a yes, add it as in (`create-dbt-models`) step 6.

### 8. Report and next steps

```
Run:      <pipeline>: <status>, <duration>; <n> models built, <f> failed
Datasets: <reported dataset> (<models>); load jobs only: <dataset> (<models>)
Changes:  <file>: <change>, <reason>
Vars:     <var>: <default>, set per profile in package_additional_vars
Lost:     <profiles.yml setting>: <effect>
Tests:    dbt tests executed: 0; manual checks: <k>; declared tests not checked: <n>
Not run:  <s> snapshots
```

Then ask the user what to do next:

```
The dbt project runs with dlthub.dbt.run. What would you like to do next?
  1. Run it as a job after the ingestion, in a chain → run-transformations-in-jobs
  2. Deploy it → prepare-deployment
  3. Explore and visualise the models → data-exploration toolkit
  4. Data quality checks on the models (the dbt tests did not run) → data-quality toolkit
```

For a chain, use (`run-transformations-in-jobs`): the job runs `dbt_pipeline` of the run script.

## Resync

1. **Step 3** for the changed sources.
2. **Run only what reads them:** pass `run_params=["--select", "@source:<source>"]` to `dlthub.dbt.run` for this run, then remove it. `@` also builds the parents of the models that read the source, so that their `ref`s exist in the dataset of this profile. A flagged table that a model still reads fails that model: report it. Changing the model is the user's, or dbt's skills'.
3. **Step 7** for the models of this run.
4. **Report:** the tables and columns added, the ones flagged, and the models each one touches.

## Output

- the project's source YAML files: schemas from vars where they did not already read the dlt datasets, in step with the dlt schema
- `transformations/<project_name>_dbt.py` (by default): runs the project with `dlthub.dbt.run`
- `dlthub[dbt]==0.33.1a0` and the dbt adapters in `pyproject.toml`
- with several source datasets: `package_additional_vars` in the config of each profile
- the report of step 8, or of "Resync"
