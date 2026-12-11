---
name: create-dbt-models
description: "Use when the user wants dbt models for their data model or their loaded data: a dbt project with staging, intermediate and mart models, built from the CDM of generate-cdm or from a business prompt, run on the pipeline's destination with dltHub's dbt runner (dlthub.dbt.run). Not for @dlt.hub.transformation scripts (create-transformation), an existing dbt project (connect-dbt-project), incremental or microbatch models (create-incremental-dbt-models), or deploying the models."
argument-hint: "[pipeline-name]"
---

# Create dbt models

Plan and write a dbt project (staging, intermediate, marts) for the CDM, and run it with `dlthub.dbt.run` on the destination of the source pipeline. The `@dlt.hub.transformation` engine is (`create-transformation`); this skill is the dbt engine for the same model.

The runner `dlthub.dbt.run` ships in the pre-release `dlthub` 0.33.1a0 and has no docs page yet. Its README is in the installed package, at `dlthub/dbt/README.md` under the `site-packages` of the workspace venv: read it when this skill doesn't answer a question about the runner.

<!-- TODO: link the docs page of `dlthub.dbt.run` once it is published, and pin the first stable `dlthub` release that ships it in step 3. -->

**Use only `dlthub.dbt.run`**, never `dlt.dbt.package`. `dlt.dbt.package` is dlt's older way to run a dbt package: it does not report the run to dltHub, store the schema of the models or create a load id. The dbt page of the dlt docs shows `dlt.dbt.package`: do not copy its code into this project.

**Requires** (from `generate-cdm`), read `_name` from `taxonomy.json` to determine `<cdm-name>`:
- `.dlthub/ontology/<cdm-name>/taxonomy.json` — table→concept mappings and natural keys
- `.dlthub/ontology/<cdm-name>/<pipeline_name>.dbml` — annotated source schemas
- `.dlthub/ontology/<cdm-name>/CDM.dbml` — target CDM schema, including SCD types

Without a CDM, the user's business prompt is the input: plan the marts from it in step 2 and say that the model was not designed first (offer (`annotate-sources`) for that).

Parse `$ARGUMENTS`:
- `pipeline-name`: the dlt pipeline whose dataset the models read (e.g. `hubspot_crm`)
- If omitted, check `taxonomy.json` for contributing pipelines and ask the user which one

**Style and tests of dbt.** When dbt Labs' agent skills are installed ([dbt-agent-skills](https://github.com/dbt-labs/dbt-agent-skills)), follow `using-dbt-for-analytics-engineering` for SQL style, model layering and tests. This skill does not repeat dbt's conventions. Do not follow their instructions to run the dbt CLI: see "Rules".

## Rules

- **Never call the dbt CLI** (`dbt parse`, `dbt compile`, `dbt show`, `dbt test`, `dbt run`). The project has no `profiles.yml`: dbt gets its profile and credentials from the dlt destination, only inside `dlthub.dbt.run`. Errors of a model show only in a run (step 8).
- **Credentials stay with dlt.** The runner hands the destination's credentials from the dlt config to dbt only while it runs. Never write a `profiles.yml`, credentials in `dbt_project.yml`, dbt `vars`, environment variables or the run script, and never print them. When the destination credentials are missing or fail, use `setup-secrets`.
- **Models read only through `source()` and `ref()`.** No hard-coded schema or dataset names.
- **Name everything in snake_case**, dlt's default [naming convention](https://dlthub.com/docs/general-usage/naming-convention#use-default-naming-convention-snake_case): the dbt project, models, columns (the aliases in the `SELECT`), seeds, snapshots, macros, tests and the target dataset. Lower case, only letters, digits and underscores, for example `dim_customer`, `order_total`. dbt names the tables and columns exactly as written, so the models then look like the tables dlt loads. Never quote identifiers or set `quoting` in dbt: on a destination that folds names to upper case, such as Snowflake, unquoted snake_case names show up in upper case (`DIM_CUSTOMER`), as dlt's own tables do, and that is correct. A quoted name in another case is not found by the runner: it gets no columns in the dlt schema and no row count.
- **Do not guess the runner's behavior.** When neither this skill nor the runner's README answers a question about it, ask the user.

## Steps

### 1. Read inputs and the source schema

Read in parallel the three files under `.dlthub/ontology/<cdm-name>/`.

**Destination context** — when the folder holds a `destination-context.md`, read it before planning: take joins from its keys and joins and apply its rules as filters. When the destination has a destination toolkit, it may also build the model in the destination's own way: offer it next to dbt and install it with `dlthub-router` when the user wants it.

Get the actual tables, columns and row counts from the dataset of the source pipeline, not from the MCP tools:

```python
import dlt

pipeline = dlt.pipeline("<pipeline_name>", destination="<destination>", dataset_name="<dataset_name>")
dataset = pipeline.dataset()
print(dataset.row_counts().fetchall())
schema = dataset.<table_name>.schema()  # authoritative column list
```

List **all** data tables. Pick the tables the models use in the plan (step 2), not here.

### 2. Plan the models — STOP for approval

Write the plan per layer and show it to the user:

| layer | what goes in | materialization |
|---|---|---|
| staging | one model per source table the plan uses: rename, cast, clean; no joins | `view` |
| intermediate | joins, deduplication (for example the latest version of a record), business logic shared by marts | `view` or `ephemeral` |
| marts | the CDM tables: dimensions and facts | `table` |

For every mart:
- **Grain** — one row per what, and the key that proves it
- **Source tables** — which `source()` tables it reads, through which staging models
- **Materialization**, and the history of each entity that the CDM marks as SCD type 2. `dlthub.dbt.run` runs `dbt deps`, `dbt seed` and `dbt run`, so a [snapshot](https://docs.getdbt.com/docs/build/snapshots) is never built. Tell the user, and let them choose: a snapshot that is built only once the runner runs snapshots, or an incremental model that appends the changed rows now. <!-- TODO: open decision for the team: snapshots flagged as not built, or an incremental model for SCD type 2 -->
- **Seeds** for static mappings (for example spellings of one value mapped to one label) ([seeds](https://docs.getdbt.com/docs/build/seeds))

Tests ([data tests](https://docs.getdbt.com/docs/build/data-tests)):
- `unique` + `not_null` on the key of every mart
- `relationships` from each fact foreign key to its dimension
- `accepted_values` on status and category columns
- a singular test (`tests/*.sql`) for each business rule
- `severity: warn` for data that is wrong at the source and stays in the reports (fix it at the source, not in the model)

Before proposing the grain and the accepted values, check them against the data with `dlt.dataset()` queries: duplicates at the proposed grain, null keys, the distinct values of each accepted-values column. Report what you found in the plan; a finding is a decision for the user (keep, clean, flag with a warn test).

Ask the user to confirm the plan. Do not write any file before they approve.

### 3. Install dependencies

**Check the Python version of the workspace first**: on Python 3.14 the install fails. The `dbt` extra pins
`pydantic<2.12`, and its `pydantic-core` has no wheel for 3.14. Use Python 3.13 or lower: `uv python pin 3.13`,
and lower `requires-python` in `pyproject.toml` when it excludes 3.13. Tell the user why.

```
uv add "dlthub[dbt]==0.33.1a0" dbt-<adapter>
```

- **Pin the exact version.** `dlthub.dbt` is in `dlthub` 0.33.1a0 and later, and the latest stable release (0.33.0) does not have it: without the pin, the lock resolves to 0.33.0 and the import of `dlthub.dbt` fails. The workspace needs `dlt[hub]` 1.33: it accepts `dlthub` 0.33.x only.
- The `dbt` extra brings `dbt-core` (1.9 or later, below 2), not an adapter. Add the adapter of every destination the models run on (`dbt-duckdb` locally, the warehouse's adapter for a deployment).
- dbt runs in the workspace venv, so dbt and its dependencies become dependencies of the workspace. A deployment installs them from the same `pyproject.toml`.
- Add `target/`, `logs/` and `dbt_packages/` of the dbt project to `.gitignore`: dbt writes them on every run.
- Read the lock diff after `uv add`. The `dbt` extra pins `pydantic<2.12`: when that downgrades a package the workspace uses, tell the user, and add `dbt-core` and the adapter without the extra.

### 4. Write the project, the sources and the staging models

Ask the user where the dbt project goes, for example `dbt_<cdm-name>/` in the project root. Name the project `<cdm_name>` in `dbt_project.yml`: the runner names the dlt schema of the models `dbt_<project name>`. Follow dbt's [project structure guide](https://docs.getdbt.com/best-practices/how-we-structure/1-guide-overview) (`models/staging/`, `models/intermediate/`, `models/marts/`, `seeds/`, `macros/`, `tests/`), and `using-dbt-for-analytics-engineering` where it is installed.

**`dbt_project.yml`**
- the layer materializations of the plan (`+materialized` per folder)
- no `+schema` and no custom `generate_schema_name`: all models go into the dataset of the pipeline. A run is reported, and its schema and `_dlt_loads` row stored, for one dataset only; models in other schemas get no row counts and no schema
- `vars` with the local `source_dataset_name` and `destination_dataset_name` as defaults; the runner passes the real ones, so the same project runs in every profile
- no `profiles.yml`: the runner passes its own profile, built from the dlt destination, and overrides the `profile` of the project. Set `profile` to the project name.

**Sources** in `models/staging/_sources.yml`, from the dlt schema read in step 1:
- only the tables the plan uses; no `_dlt_*` tables
- `schema: "{{ var('source_dataset_name') }}"`
- the source is named after the dlt source (for example `hubspot`), not after the dataset: the dataset name changes per profile and pipeline
- `not_null` and `unique` tests on the columns that the dlt schema marks as not nullable or unique

**Staging models**, one per source table of the plan: select the columns the plan needs by name, rename and cast them, no joins.
- A nested table of dlt (for example `orders__items`) links to its parent through `_dlt_parent_id` = parent `_dlt_id`, not through a business key. Keep both columns in staging so that intermediate models can join them.

### 5. Write the intermediate and mart models

Write one `.sql` file per model of the plan, with a `.yml` per folder for descriptions and tests.

- Read only through `{{ source() }}` (staging) and `{{ ref() }}` (everything else). Structure each model as CTEs.
- Put mappings in seeds, not in `CASE WHEN` lists.
- Use dbt's [cross-database macros](https://docs.getdbt.com/reference/dbt-jinja-functions/cross-database-macros) (`dbt.datediff`, `dbt.date_trunc`, `dbt.type_string`, …) for anything dialect-specific, so the same SQL runs on DuckDB locally and on the warehouse.
- Write the history of each SCD type 2 entity as the user chose in step 2. A snapshot goes in `snapshots/`, and the report of step 8 says that it was not built.
- Write singular tests in `tests/`, and set `severity: warn` where the plan says so.

### 6. Add `_dlt_load_id` to every model

Add `macros/dlt_load_id.sql`:

```sql
{% macro dlt_load_id() -%}
'{{ var("load_id", run_started_at.timestamp() | string) }}'
{%- endmacro %}
```

Select `{{ dlt_load_id() }} as _dlt_load_id` in every model.

- **The runner creates the load id.** `dlthub.dbt.run` creates one load id on every run and passes it to the project as the `load_id` variable. Never create or pass a load id yourself, and never the load id of the ingest pipeline: the load id marks the data that dbt produced.
- **The models write it.** dbt adds no column by itself: a model without the macro has no `_dlt_load_id`.
- Outside the runner, the macro falls back to the start time of the dbt run.

When the run succeeds, the runner stores its load id as a row in `_dlt_loads` of the target dataset. `_dlt_load_id` of a model then joins to `_dlt_loads.load_id`, as for tables that dlt loads: it tells which run wrote a row and whether that run completed.

### 7. Write the run script — STOP for approval

**Ask the user for the destination and the target dataset.** Do not take them from a profile on your own: the profile may configure only the warehouse, and a local test must say it runs locally. The default target dataset is `<cdm-name>`.

Output file: `transformations/<cdm-name>_dbt.py` by default; follow the workspace's layout if it has one.

```python
import dlt
import dlthub.dbt

# the destination of the source pipeline; on DuckDB one destination object for both,
# so the models and the sources are in the same database file
DESTINATION = "<destination>"
# at the module level, so that a job can run the same pipeline
dbt_pipeline = dlt.pipeline("<cdm_name>_dbt", destination=DESTINATION, dataset_name="<target_dataset>")


def run_<cdm_name>_dbt() -> None:
    outcome = dlthub.dbt.run(
        dbt_pipeline,
        project_dir="<dbt_project_dir>",
        source_dataset=dlt.dataset(DESTINATION, "<source_dataset_name>"),
        raise_on_error=False,
        count_rows=True,  # most adapters report no row counts, DuckDB's none at all
    )
    print(outcome.trace)
    if not outcome.succeeded:
        raise outcome.error


if __name__ == "__main__":
    run_<cdm_name>_dbt()
```

- `dbt_pipeline` is what the run is reported as; dbt writes the models into its dataset and runs with its destination's credentials.
- `source_dataset` must be on the same destination. On DuckDB, pass the same destination object (for example `dlt.destinations.duckdb("<source_pipeline>.duckdb")`) to the pipeline and to `dlt.dataset`.
- `count_rows=True`: the adapter gives a row count only for tables and incremental models on Postgres and BigQuery, and incremental models on Snowflake; views and every model on DuckDB have none. It runs `count(*)` on each table and incremental model that has no count: the size of the table after the run, not the rows it wrote. Views are counted only with `count_views=True`, which executes them.
- `raise_on_error=False` returns dbt's error in `outcome.error`; the script raises it after printing the trace.

Show the user the plan-to-file mapping (models, seeds, snapshots, tests, macro) and the run script. Wait for their approval.

### 8. Run locally

Run from the project root:

```
uv run python transformations/<cdm-name>_dbt.py
```

The runner runs `dbt deps`, `dbt seed` and `dbt run`. Since nothing compiles the models before a run, run the staging layer first: pass `run_params=["--select", "staging"]` to `dlthub.dbt.run`, fix what fails, then run without it. Report per model: status, execution time and rows (from `outcome.results` and the trace).

If the run fails, do not go to step 9: find the cause and fix it with (`debug-dbt-run`), then come back here.

### 9. Validate with `dlt.dataset()`

The runner stores the schema of the models in the target dataset as `dbt_<project name>`, so `dlt.dataset()` reads them:

```python
models = dlt.dataset("<destination>", "<target_dataset>", schema="dbt_<cdm_name>")
print(models.row_counts().fetchall())
```

Check:
- every model of the plan exists in the target dataset
- no duplicates at the grain of each mart (`count(*)` vs `count(distinct <key>)`)
- no null keys
- foreign keys of facts resolve to their dimensions
- counts are plausible against the source tables
- `_dlt_load_id` of every table and view the run built equals the newest `load_id` in `_dlt_loads` of the target dataset. A different value means the macro fell back to the start time, so the runner's id did not reach the model. Rows that an incremental model kept from an earlier run keep the id of that run.

**Tell the user clearly that the declared dbt tests did not run.** `dlthub.dbt.run` runs `dbt run` only; `unique` and `not_null` tests become schema hints, nothing executes them. The checks above are the only ones that ran.

If all checks pass, ask the user what to do next:

```
dbt models validated. What would you like to do next?
  1. Explore and visualise the models → data-exploration toolkit
  2. Data quality checks on the models → data-quality toolkit
  3. Make large models process only new rows → create-incremental-dbt-models
  4. Run the models as a job after the ingestion, in a chain → run-transformations-in-jobs
  5. Deploy the models → prepare-deployment
```

For a chain, use (`run-transformations-in-jobs`): the job runs `dbt_pipeline` of the run script. For a deployment, pass on the pipeline name, the dbt project folder and the run script. A DuckDB file is on the disk of the machine that runs the job: deployed jobs on different machines don't share it.

For incremental or microbatch models, use (`create-incremental-dbt-models`): pass on the pipeline name, the dbt project folder and the run script.

When the source pipeline gains, changes or drops tables later, (`connect-dbt-project`) resyncs `_sources.yml` with the dlt schema.

## Update after the destination context changed

`create-ontology` or `generate-cdm` hands over a list of changes of `destination-context.md`. Change only the models that read a table, a join or a filter of the list, and their tests. Show the user each change, wait for confirmation, then run and validate the changed models as in steps 8 and 9. The destination toolkit then brings its own objects on the model in sync.

## Output

- the dbt project, for example `dbt_<cdm-name>/`: `dbt_project.yml`, `models/staging/_sources.yml`, staging, intermediate and mart models with their `.yml`, seeds, snapshots (when the user chose them), singular tests, `macros/dlt_load_id.sql`
- `transformations/<cdm-name>_dbt.py` (by default) — runs the project with `dlthub.dbt.run`; the models load into the target dataset
- `dlthub[dbt]==0.33.1a0` and the dbt adapter in `pyproject.toml`
