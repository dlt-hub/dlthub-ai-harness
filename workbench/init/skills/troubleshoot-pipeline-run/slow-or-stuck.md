# Slow, stuck or out of memory

Read this when a run takes far longer than expected, goes quiet, hangs in normalize, is killed for memory or fills the
disk. Tuning itself belongs to the **performance** toolkit.

Ref: https://dlthub.com/docs/reference/performance.md

## Slow, looks stuck, or runs out of memory

- **A long run may just be a large dataset.** Watch the progress log (`progress="log"`,
  [inspect-the-run.md](inspect-the-run.md)): new items keep arriving on a big run, while a stuck one repeats the same
  work or goes quiet.
- **Cap the work while you develop**: add `.add_limit(N)` to the resource.
- **To find which resource is slow** in a multi-resource pipeline, extract one at a time:
  ```toml
  [extract]
  next_item_mode = "fifo"
  ```
- **Silence may be HTTP retries.** Sources that use dlt's `requests` helper or `RESTClient` retry `429`, `5xx` and
  timeouts with exponential backoff, by default 5 attempts with waits of up to 300 s, and they honor `Retry-After`.
- **Normalize hangs with `[normalize] workers` above 1** on Linux: set `[normalize] start_method="spawn"`.
- **After Ctrl-C** the load step waits for the running jobs to finish. A second Ctrl-C stops it.
- **For tuning**, or a run that is killed or fills the disk, hand off to **performance** → `optimize-performance`.
