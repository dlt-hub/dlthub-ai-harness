---
name: size-job-instance
description: "Use when a job on the dltHub platform runs out of memory, is killed, hangs at its memory limit or hits its timeout, or the user asks for a bigger instance, more CPU or memory, a longer timeout, or what a bigger size costs in budget, for the instance size and the timeout of one job, with the budget math. Not for tuning the pipeline itself or a failure that is not about resources (debug-workspace-deployment)."
argument-hint: "[job-name] [environment]"
---

# Size the instance of a job

A bigger instance is not a tuning lever. It is a recurring cost: each size doubles vCPU, memory and the multiplier
that a job run charges against the run-time budget of the organization. One hour on `large` spends four hours of
budget, on every job run. Reach for it only when you have measured that the machine, not the pipeline, is the
limit.

**Reference**: [Instance size](https://dlthub.com/docs/hub/pipeline-operations/job-configuration.md#instance-size)
(the sizes and their multipliers: read them there, never quote them from memory) ·
[Execution constraints](https://dlthub.com/docs/hub/pipeline-operations/job-configuration.md#execution-constraints) ·
the **performance** toolkit → `optimize-performance`

Parse `$ARGUMENTS`: `job-name` (optional) and `environment` (optional). Add `--environment <name>` to every remote
command when it is not the default one.

## Blockers

- **Never change `require.instance.size` or `execute.timeout` without the user's explicit yes.** Not when the job
  is killed, not when it times out, not when the user said "just make it work". Diagnose and propose.
- **One yes covers one change to one job.** Ask again for the next size, another job or a later session.
- **Never bundle the change** into a deployment with other edits.
- **Tune first.** Steps 1 to 3 of `optimize-performance` are done and measured again. When they are not, hand over
  there with what you know.

## 1. Ask, with the budget math in the question

> "`ingest_orders` runs ~50 min a day on `small` (1×): ~25 charged hours a month. Its peak memory is 3.8 of 4 GiB
> and it was killed twice. On `medium` (2×) that is ~50 charged hours a month at the same duration. Shall I apply
> it?"

Say what the multiplier buys: a change that does not roughly halve the duration of a job run costs more budget for the same
work. That is worth it for a job that is killed, rarely for "a bit faster". Then wait for the yes.

## 2. Check that it is the instance

Go up only when all five hold. A check that you cannot answer with a number means the tuning is not finished.

1. **The bottleneck is known and its levers are applied.** `optimize-performance` named the stage, set its levers
   and measured again. The bottleneck is still the same stage.
2. **The number comes from the job run.** Peak memory or CPU from the `progress="log"` line (it needs `psutil`),
   read from `uv run dlthub job logs <job>`. That line is sampled, so a low reading proves nothing: for memory,
   the kill itself and a peak that you sample yourself are the signals to trust.
3. **The number is at the limit of the size.** Memory: the job run ends with `exit code: 137` and an out-of-memory
   note, with `exit code: 247` after a silent stall, or it hangs with memory at the limit and no progress lines.
   Judge by the cgroup figure, not by RSS: RSS overstates what is charged once a destination that maps memory
   (DuckDB) loads. CPU: the CPU line is near 100% with `[normalize] workers` already at the vCPU count.
4. **The extra hardware can be used.** CPU: `[normalize] workers` 1 to 2 gave a real gain. No gain means that the
   limit is elsewhere. Memory: you know the requirement, measured on a machine like the runner. A laptop understates
   it, and a step that holds several copies of the data needs several times its size.
5. **The cheap fixes are done.** `buffer_max_items` lowered, file rotation set, the destination capped,
   `[load] workers` sized so that workers times file size fits, staging on blob storage for the disk.

## 3. Signals that a bigger instance does not help

| What you see | Why not | Do instead |
|---|---|---|
| `OSError: [Errno 28] No space left on device` | the disk is the same on every size | "Out of memory → Disk" in `optimize-performance` |
| extract waits on the network, pagination or a rate limit | CPU and memory do not make the source faster | "Extract is slow" in `optimize-performance` |
| load waits on the destination | the limit is the destination | "Load is slow" in `optimize-performance` |
| the job stops at its time limit, and memory is not at the limit | it was not short of resources | propose a longer `execute={"timeout": "6h"}`: it also needs a yes |
| the job hangs, memory at the limit, no exit code | this is memory, and a longer timeout only burns budget | cancel it and tune: "Out of memory" in `optimize-performance` |
| the job completes far below the limit | memory is not the constraint | diagnose again |
| normalize is slow and extract wrote one file | one file cannot be split across cores | rotate the extract files: `[sources.data_writer] file_max_items` |

## 4. Apply one size, with the lever that uses it

Only with the yes of step 1. The size alone changes nothing: `[normalize] workers` stays at its default.

- Memory is the limit: one size up, and keep the memory levers in place.
- CPU is the limit: one size up, and `[normalize] workers` raised to the new vCPU count in the same change.

```python
from dlt.hub import run

@run.pipeline(my_pipeline, require={"instance": {"size": "medium"}})
def heavy_sync():
    ...
```

`require` is a decorator argument only. Deploy it alone: (`deploy-workspace`), step 6.

## 5. Check that the spend pays off

- Read `uv run dlthub job logs <job>` of the next job run: the peak memory fits now, or the stage is faster in
  proportion to the extra vCPU.
- Check the size that the job run got, from inside it: memory with `psutil.virtual_memory().total` or the cgroup
  `memory.limit_in_bytes`, CPU with the cgroup quota (`cpu.cfs_quota_us` by `cpu.cfs_period_us`, or `cpu.max`).
  Never use `cpu_count()`: it shows the same number on every size.
- The runner has no peak file. To know the peak, sample `memory.usage_in_bytes` and RSS from a thread once a
  second and keep both maxima.
- When the change did not help, propose to go back to the smaller size: the multiplier buys nothing. A job that
  is killed on the bigger size too needs less work in one step (split it, avoid the copies), not the next size.

## Handovers

- The pipeline is not tuned yet → the **performance** toolkit → `optimize-performance`.
- The failure is not about resources → (`debug-workspace-deployment`).
