# Transformations workflow

## Workflow Entry
**ALWAYS** start with (`annotate-sources`).

## Core workflow
1. (`annotate-sources`)
2. (`create-ontology`)
3. (`generate-cdm`)
4. (`create-transformation`)

## Extend and harden
(`create-incremental-transformation`), (`run-transformations-in-jobs`), (`debug-transformation`)

## Handover to other toolkits

### Incoming (to transformations)

- From **data-exploration** — the profiled tables, natural key candidates and data quality observations of the exploration session carry into `annotate-sources`. Re-confirm each one with the user.
- From **data-quality** — the failing tables and check results are known: `annotate-sources` focuses on those tables.
