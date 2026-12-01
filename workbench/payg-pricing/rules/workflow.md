# Estimate pay-as-you-go cost

## Workflow Entry
**ALWAYS** start with (`pricing-estimation`).

## Core workflow
1. (`pricing-estimation`)
2. (`pricing-estimation`), Step 6 — only on request

## Handover to other toolkits

### Outgoing (from payg-pricing)

- **dlthub-platform** → `size-job-instance` — the user picked a new instance size or timeout from the estimate: the job and the change are known. A new schedule is (`define-and-debug-jobs-locally`), step 2, then a deployment
- **performance** → `optimize-performance` — a cost option is "make runs shorter": the slow job and its run times are known, start from that job

References:
* **Instance size and budget multipliers**: https://dlthub.com/docs/hub/pipeline-operations/job-configuration#instance-size
* **Command line interface**: https://dlthub.com/docs/hub/command-line-interface.md
