# Data exploration workflow

Quick dashboards to inspect pipeline data, not deep data modeling or ontology building.

## Workflow Entry
**ALWAYS** start with (`explore-data`).

## Core workflow
1. (`explore-data`) — one chart at a time, planned in `.dlthub/explorations/<pipeline>/analysis_plan.md`
2. (`build-notebook`)
3. **Iterate** — offer another chart or stop. On yes, (`explore-data`) again: it appends the chart to the plan. About 10 charts at most.

## Handover to other toolkits

### Outgoing (from data-exploration)

- **rest-api-pipeline** — when `explore-data` found a data gap (recorded under `## Data Gaps` in the plan) and the user wants the pipeline fixed: a missing column or concept → `new-endpoint`, data that looks truncated or stale → `adjust-endpoint`, a new source → `find-source`. Carry the gap.
