# Transformations workflow

## Workflow Entry
**ALWAYS** start with (`annotate-sources`).

## Core workflow
1. (`annotate-sources`)
2. (`create-ontology`)
3. (`generate-cdm`)
4. Build the CDM tables with one engine:
   - (`create-transformation`) — `@dlt.hub.transformation` functions in a dlt pipeline (default)
   - (`create-dbt-models`) — a dbt project run with `dlthub.dbt.run`, when the user wants dbt

## Extend and harden
(`create-incremental-transformation`), (`run-transformations-in-jobs`), (`debug-transformation`)

dbt engine: debug-dbt-run (planned) for a failed `dlthub.dbt.run`

## Handover to other toolkits
- **data-exploration** — from (`create-dbt-models`) when the models are validated and the user wants to explore or visualise them; pass on the destination and the target dataset
- **data-quality** — from (`create-dbt-models`) when the user wants checks on the models; pass on the destination, the target dataset and that the declared dbt tests did not run
