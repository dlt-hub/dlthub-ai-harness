# Data quality workflow

## Workflow Entry
**ALWAYS** start with (`setup-data-quality`). A check that failed in a run, or a question about stored results, goes straight to (`review-data-quality`).

## Core workflow
Develop checks against the real data, then make them permanent:

1. (`setup-data-quality`)
2. (`define-data-quality-checks`)
3. (`run-data-quality`)

## Extend and harden
(`review-data-quality`). When the check is wrong and not the data, go back to (`define-data-quality-checks`) with the failing check and its rows.
