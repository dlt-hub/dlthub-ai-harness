---
name: create-transformation
description: "Use when the user wants the code that fills their data model: SQL or ibis transformations from the source tables into the CDM tables, run as a dlt pipeline, for a dlthub transformation script that loads the CDM tables. Not for dbt models (create-dbt-models)."
argument-hint: "[pipeline-name]"
---

# Create transformation

Write `@dlt.hub.transformation` functions that map annotated source tables to CDM entities, using SQL-first with optional ibis.

**Requires:**
- `.dlthub/ontology/<cdm-name>/taxonomy.json` — confirmed table→concept mappings and natural keys; read `_name` from this file to determine `<cdm-name>`
- `.dlthub/ontology/<cdm-name>/<pipeline_name>.dbml` — annotated source schemas
- `.dlthub/ontology/<cdm-name>/CDM.dbml` — target CDM schema

If any are missing, run the preceding skills first.

The `_name` value from `taxonomy.json` is also the name and the `dataset_name` of the transformation pipeline — do not re-derive it.

Parse `$ARGUMENTS`:
- `pipeline-name`: the dlt pipeline to transform from (e.g. `hubspot_crm_pipeline`)
- If omitted, check `taxonomy.json` for contributing pipelines and ask user which to target

## Steps

### 1. Install dependencies

**Determine destination** — if the destination is not already known from prior context (prior conversation), ask the user which destination they are using before proceeding.

**Destination toolkit** — when the destination has a destination toolkit, it can also build this model in the destination's own way: tables that the destination refreshes on its own, views, a semantic layer. Offer it next to the dlt transformations of this skill, and install it when the user wants it (`dlthub-router`). It reads the same files of `.dlthub/ontology/<cdm-name>/`.

**Destination context** — when the folder holds a `destination-context.md` (what the destination knows about the business, kept by a destination toolkit), read it before you write SQL. Take the joins from its keys and joins, and apply its rules as filters, in place of a question to the user. When you change a transformation that exists, let the destination toolkit check the file for drift first.

SQL transformations (the default, step 5) need only `dlthub`. Install an ibis backend only when a transformation uses ibis:

| Destination    | Command                              |
|----------------|--------------------------------------|
| DuckDB         | `uv add "ibis-framework[duckdb]"`    |
| PostgreSQL     | `uv add "ibis-framework[postgres]"`  |
| Snowflake      | `uv add "ibis-framework[snowflake]"` |
| BigQuery       | `uv add "ibis-framework[bigquery]"`  |
| *Some backend* | `uv add ibis-framework[<backend>]`     |

`dlthub` is already a dependency of this workspace. If it is missing, add it:

```
uv add dlthub
```

**NEVER** add `dlt[hub]`: it installs `dlthub-client`.

### 2. Read inputs

Read in parallel:
- `.dlthub/ontology/<cdm-name>/<pipeline_name>.dbml` — annotated source columns and their concept mappings (one file per pipeline)
- `.dlthub/ontology/<cdm-name>/taxonomy.json` — table mappings and natural keys
- `.dlthub/ontology/<cdm-name>/CDM.dbml` — CDM entity definitions and column specs

### 3. Get actual source schema

Prefer relation schema from dlt dataset objects (not `get_table_schema` MCP tool) for actual column types.
The MCP tool may include untyped/null-only columns that were never materialized in the destination.

```python
import dlt

pipeline = dlt.pipeline("<pipeline_name>", destination="<destination>", dataset_name="<dataset_name>")
dataset = pipeline.dataset()
relation = dataset.<table_name>
schema = relation.schema()  # authoritative column list
```

Cross-check the annotated columns in `.dlthub/ontology/<cdm-name>/<pipeline_name>.dbml` against the schema from `relation.schema()`. Note any discrepancies.

### 4. Plan transformation order

**Always run dimensions before facts** — facts join on dimension surrogate keys.

Build an execution order:
1. All conformed dimensions (shared across multiple facts)
2. Non-conformed dimensions
3. Fact tables (after all their dimension FKs exist)

**Do not self-reference transformation outputs while building facts (default).**
By default, fact SQL must be derived from source-side tables/logic (or explicit stage resources), not from newly produced `dim_*` output tables.
This avoids cyclic/incompatible behavior across runs and destinations.

Allowed exception:
- If the user explicitly requests output-to-output dependencies and the destination semantics are confirmed to support that pattern, document it in the plan before writing SQL.

**Define a key type contract before writing any SQL.**
Pick one key type for this pipeline (`text` or `bigint`) and apply it consistently to:
- all surrogate/foreign key casts in SQL or ibis
- every corresponding `columns=` schema hint

Do not mix key representations (`INT64` vs `STRING`) for related keys across dimensions/facts.
If source systems disagree on key type, normalize to the chosen contract in staging/CTEs first.

### 5. Write transformation functions

One `@dlt.hub.transformation` function per CDM entity. Wrap all in a `@dlt.source`.

**Dataset binding is required when yielding from `@dlt.source`.**
When a transformation resource is returned/yielded from a source, pass the dataset argument explicitly (for example `yield dim_person(source_dataset)`). Not binding datasets can raise `IncompatibleDatasetsException`.

```python
@dlt.source
def hubspot_activity_schema(source_dataset: dlt.Dataset):
    # Correct: dataset is explicitly bound
    yield dim_company(source_dataset)
    yield fact_activity(source_dataset)

@dlt.hub.transformation
def dim_company(dataset: dlt.Dataset):
    yield dataset("SELECT company_id, name FROM hubspot__companies")
```

**Default to SQL transformation logic** — pass a SQL string directly to `dataset()` (see "Writing your queries in SQL" in https://dlthub.com/docs/hub/transformations.md).
Use SQL first because it is easier for users to review, generally more reliable for LLM generation, and dlthub can transpile dialect differences when needed.

```python
@dlt.hub.transformation
def dim_person(dataset: dlt.Dataset):
    yield dataset("SELECT email, first_name, last_name FROM hubspot__contacts ORDER BY email")
```

If a relation variable is already available (for example `slack_dataset`), treat it as a callable dataset relation and pass SQL directly:

```python
@dlt.hub.transformation
def dim_users(dataset: dlt.Dataset):
    yield dataset("SELECT user_id, email, created_at FROM users")
```

**Write all transformation SQL in ANSI-standard SQL.** This ensures transformations are portable across destinations without modification. dlthub uses SQLGlot to transpile queries, but transpilation can only bridge dialect gaps when the input SQL uses constructs that have mappings across dialects. ANSI SQL is the baseline that all supported destinations understand.

Concretely:
- Use `CAST(x AS type)` not `x::type`
- Use `COALESCE(a, b)` not `IFNULL(a, b)`
- Use standard type names: `VARCHAR`, `BIGINT`, `BOOLEAN`, `TIMESTAMP`
- Use `CASE WHEN` for conditional logic
- Use standard aggregates: `SUM`, `AVG`, `COUNT`, `MIN`, `MAX`

When a transformation genuinely requires a dialect-specific function with no ANSI equivalent (e.g., `EPOCH_MS`, `STRFTIME`, array operations), pass `query_dialect` to `dataset()` so dlthub knows how to transpile it.

**Cross-dataset SQL must use fully qualified source references.**
When writing into `<target_dataset>` from a different source dataset, unqualified table names may resolve against the target dataset and fail with "table not found". For BigQuery, always use ``project.dataset.table`` for source-side refs.

```python
@dlt.hub.transformation
def fact_activity(dataset: dlt.Dataset):
    yield dataset(
        """
        SELECT a.id, a.activity_type, a.created_at
        FROM `my_project.source_dataset_name.activities` AS a
        """
    )
```

**Association key check is mandatory before FK logic.**
For nested association tables, verify join lineage first: association table `_dlt_parent_id` joins to parent row `_dlt_id` (not to parent business keys like `id`).
Do this verification before writing any JOIN used to derive foreign keys.

**ibis remains supported as an option** when SQL becomes too verbose for a specific step (complex programmatic expression building, reusable expression fragments, or existing ibis-heavy codebases). If ibis is chosen, keep everything lazy and never fall back to pandas.

Minimal ibis example (single-table transform), adapted from dlt docs:

```python
@dlt.hub.transformation
def dim_person(dataset: dlt.Dataset):
    contacts = dataset.table("hubspot__contacts").to_ibis()
    yield contacts.select("email", "first_name", "last_name").order_by("email").limit(1000)
```

For more complex ibis patterns (joins, aggregations, unions, `row_number`, window functions, etc.) see the [ibis Table expression API](https://ibis-project.org/reference/expression-tables).

**ibis requires a SQL-capable destination** (BigQuery, Snowflake, DuckDB with file-based access, etc.). If the user requests DuckDB as destination, check whether ibis can connect to it in the context — if not, keep SQL-first transformations or switch to a destination that supports the desired ibis workflow.

**Decorator (default pattern):**
```python
@dlt.hub.transformation(
    write_disposition="replace",
)
def dim_person(dataset: dlt.Dataset):
    ...
```

> For scheduled or high-volume pipelines, use the `create-incremental-transformation` skill to switch `replace` → incremental so only new/changed rows are processed on each run.

**Cross-source transformations:** use SQL-first where possible by selecting from available datasets in SQL; use ibis connections only when cross-dataset SQL composition is not practical in the current environment.

If ibis is needed for cross-source composition, initialise connections **before** the CDM pipeline starts — see the [ibis Table expression API](https://ibis-project.org/reference/expression-tables) for join, union, and window function patterns.

**`columns=` hint — REQUIRED for any column that may be NULL on first run, and for any computed or derived column:**
```python
@dlt.hub.transformation(
    write_disposition="replace",
    columns={
        "company_sk":   {"data_type": "text",     "nullable": False},
        "email_hash":   {"data_type": "text",     "nullable": True},  # md5()
        "month_bucket": {"data_type": "text",     "nullable": True},  # strftime()
        "event_count":  {"data_type": "bigint",   "nullable": True},  # COUNT() alias
    },
)
def dim_person(dataset: dlt.Dataset):
    ...
```

`columns=` `data_type` values for keys must match the key type contract selected in Step 4.

When to add `columns=`:
- **Any computed or derived column** — scan the SELECT list: every `md5()`, `strftime()`, `TRY_CAST`, `CASE WHEN`, aggregate alias (`COUNT(*) AS event_count`), or function chain needs a hint. These are visible directly in the SQL.
- Any column from a LEFT JOIN (lookup may return NULL)
- Any cast from string to typed value where source may be empty
- Any column that was NULL-only in a prior run

Without a cast or a `columns=` hint, a column whose data type dlt cannot derive is **not loaded**: dlt logs a warning and the run succeeds without it ([Schema evolution](https://dlthub.com/docs/hub/transformations.md#schema-evolution)).

**Do NOT use `execute_sql_query` for cloud destinations** — use dlthub transformations with SQL-first (or ibis when explicitly selected).

### 6. Write the script

Output file: `transformations/<cdm-name>_to_cdm.py` by default. If the workspace keeps its code elsewhere, follow that layout or ask the user.

`<cdm-name>` is `_name` from `taxonomy.json`, a snake_case name (`<cdm_name>` in the code below). It names the CDM pipeline, its dataset and the script. Do not derive another name.

Structure:
```python
import dlt


@dlt.source
def <cdm_name>_to_cdm(dataset: dlt.Dataset):
    # dimensions first
    yield dim_person(dataset)
    yield dim_company(dataset)
    yield dim_event(dataset)
    # facts after
    yield fact_event_attendance(dataset)


@dlt.hub.transformation(write_disposition="replace")
def dim_person(dataset: dlt.Dataset):
    ...

# ... remaining functions


def run_<cdm_name>() -> None:
    # the source pipeline: imported from its module (`from <module> import pipeline`) when one creates it,
    # otherwise the same pipeline created again. Its dataset reads the schemas from the destination
    source_pipeline = dlt.pipeline(
        "<source_pipeline_name>", destination="<destination>", dataset_name="<source_dataset_name>"
    )
    # the CDM goes into a dataset of its own on the same destination
    cdm_pipeline = dlt.pipeline("<cdm_name>", destination="<destination>", dataset_name="<cdm_name>")
    print(cdm_pipeline.run(<cdm_name>_to_cdm(source_pipeline.dataset())))


if __name__ == "__main__":
    run_<cdm_name>()
```

- **Take the source dataset from the source pipeline.** Import the source pipeline when a module creates it at the module level. Otherwise create the same pipeline, as above: the same name, destination and dataset name. Either way no local state is needed, so the script runs on a deployment and on another machine, and a deployment can declare `run_<cdm_name>()` as a job without changes.
- **`<destination>` is the destination the source pipeline loads to**, written the same way (for example the named destination `warehouse` that `configure-job-profiles` sets up). On DuckDB this matters: a named destination keeps one database file (`<destination name>.duckdb`) for every pipeline, while the plain `duckdb` destination gives each pipeline its own file named after the pipeline. A CDM pipeline whose name equals its dataset then fails with `Ambiguous reference to catalog or schema`.
- **`dlt.attach()` comes last**: it needs the local state of the source pipeline in the active profile, which a deployment and another machine do not have. Use it only for a pipeline that ran earlier in the same job run.
- With several sources, create one source pipeline per source and pass each `.dataset()` to the transformations that need it.

### 7. Get feedback before running

Show a summary of:
- Output tables being created
- Source tables used per output table
- Any columns added with explicit type hints and why
- Any source columns skipped and why

Ask user to confirm before running the transformation.

### 8. Run

Run the script from the project root, so dlt finds the workspace (`.dlt/`), for example:

```bash
uv run python transformations/<cdm-name>_to_cdm.py
```

Never change the working directory inside the script.

If the run fails, read the error before deciding where to go — do not proceed to step 9:

- **SQL syntax error, unsupported function, dialect error** → (`debug-transformation`) skill
- **Pipeline state error, stale packages, schema drift, connection error** → the debug skill of the source pipeline's toolkit: `debug-pipeline` in **rest-api-pipeline**, or `debug-sql-database-pipeline` in **sql-database-pipeline**

### 9. Validate output

After a successful run, verify the transformation produced the expected result using the MCP tools:

- `list_tables` — confirm all CDM tables are present in the target dataset
- `get_row_counts` — verify counts are non-zero and plausible relative to source table sizes
- `get_table_schema` — confirm column names and types match the CDM spec
- `preview_table` — inspect a sample of rows for unexpected NULLs, wrong grain, or type mismatches

**What to check:**
- All expected CDM tables exist (no silent skip due to empty resource)
- Row counts are non-zero and plausible relative to source table sizes
- Surrogate key columns are populated (not all NULL)
- Foreign keys in fact tables resolve to values present in dimension tables
- No unexpected duplicate rows (grain violation)
- Computed columns (`md5`, date buckets, etc.) are present and non-NULL where expected

If any check fails, go to the (`debug-transformation`) skill.

If all checks pass, ask the user what they'd like to do next:

```
Transformation validated successfully. What would you like to do next?
  1. Explore and visualise the CDM output → data-exploration toolkit
  2. Process only new rows, or run it as a job after its ingestion → create-incremental-transformation, run-transformations-in-jobs
  3. Deploy and schedule this transformation → prepare-deployment
  4. A semantic layer on the CDM tables → the destination toolkit of the destination, when it has one
```

## Update after the destination context changed

`create-ontology` or `generate-cdm` hands over a list of changes of `destination-context.md`. Change only the transformations that read a table, a join or a filter of the list. Show the user each change, wait for confirmation, then run and validate the changed transformations as above. The destination toolkit then brings its own objects on the model in sync.

## Output

- `transformations/<cdm-name>_to_cdm.py` (by default) — dlthub transformation script; the CDM tables load into dataset `<cdm-name>`
