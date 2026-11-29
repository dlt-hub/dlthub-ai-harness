# Performance tuning workflow

## Workflow Entry
**ALWAYS** start with (`optimize-performance`).

## Core workflow
1. (`optimize-performance`) — find the slow stage, change one lever at a time, measure again. Scale the runner last: only for deployed jobs, and never without the user's explicit yes.

## Handover to other toolkits

### Incoming (to performance)

- From a pipeline toolkit's optimize skill (`optimize-rest-api-performance`, `optimize-sql-performance`, `optimize-filesystem-performance`) — the symptom and the source-specific levers already applied are known: tune the stages on top of them, and do not undo them.
