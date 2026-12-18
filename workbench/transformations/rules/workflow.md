# Transformations workflow

## Workflow Entry
**ALWAYS** start with (`annotate-sources`). A dbt project in this repo that the user wants to run on dltHub starts at (`connect-dbt-project`) instead.

## Core workflow
1. (`annotate-sources`)
2. (`create-ontology`)
3. (`generate-cdm`)
4. Build the CDM tables with one engine:
   - (`create-transformation`) — `@dlt.hub.transformation` functions in a dlt pipeline (default)
   - (`create-dbt-models`) — a dbt project run with `dlthub.dbt.run`, when the user wants dbt

## Extend and harden
(`create-incremental-transformation`), (`create-incremental-dbt-models`), (`run-transformations-in-jobs`), (`debug-transformation`), (`debug-dbt-run`), (`connect-dbt-project`) to resync the sources of a dbt project after a source pipeline changed

## Handover to other toolkits

### Incoming (to transformations)
- From the debug skill of the platform toolkit, or a failed local job run, to (`debug-dbt-run`) — the job, the run, its log lines and the failing model are known: start from them. `logs/` and `target/` of a deployed run are not on this machine: reproduce the failure here, on the destination of the job's profile.

### Outgoing (from transformations)
- **data-exploration** — from (`create-dbt-models`) when the models are validated and the user wants to explore or visualise them; pass on the destination and the target dataset
- **data-quality** — from (`create-dbt-models`) or (`connect-dbt-project`) when the user wants checks on the models; pass on the destination, the target dataset and that the declared dbt tests did not run
