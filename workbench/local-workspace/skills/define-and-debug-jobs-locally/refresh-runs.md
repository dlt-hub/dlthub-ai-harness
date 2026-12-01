# Refresh runs

**Read first**: [refresh cascade](https://dlthub.com/docs/hub/pipeline-operations/triggers.md#refresh-cascade)
has the refresh signal and the policies of `refresh_propagation`. This file has what the docs lack: the setting
that reloads the pipelines, and which jobs a refresh reaches.

A **refresh run** carries the refresh signal: a request to reload the data of the job.
`dlthub local run <job> --refresh` starts one on this machine. It drops or truncates data at the destination, so
ask the user first, and never start one with a remote profile without a yes.

## Reload the pipelines of the job

Without a setting the signal reloads nothing: the job only gets `run_context["refresh"]`.
`auto_refresh_pipeline_mode` sets a refresh mode on every pipeline that the job runs, in refresh runs only:

| Mode | What a refresh run does to each pipeline |
|---|---|
| `drop_sources` | drops the tables and the state of every source in the run and resets their schemas |
| `drop_resources` | drops the tables and the state of the resources in the run, keeps the state of the source |
| `drop_data` | truncates the tables of the resources in the run and resets their state, keeps the schema |

Set it in the shared config file, for all jobs or for one:

```toml
[jobs]                        # every job
auto_refresh_pipeline_mode = "drop_sources"

[jobs.<module>.<job>]         # one job, by its job ref
auto_refresh_pipeline_mode = "drop_data"
```

- The same argument on the decorator wins over the config. An explicit `refresh=` on `dlt.pipeline()` wins over
  both.
- A refresh run keeps the results of earlier data quality checks.
- dlt warns about a job that sets the mode together with `refresh_propagation="block"`: block stops its refresh
  runs.
- It needs dlt 1.30.1a0 or later, for local and for remote runs.

## Which jobs a refresh reaches

In the remote workspace the refresh goes on from the job that got it to the jobs that declare
`freshness=[<job>.is_fresh]` on it, then to the jobs that declare freshness on those. A job with
`refresh_propagation="block"` is left out, with everything behind it.

- A job that only follows with `trigger=<job>.success` gets no refresh. When it must reload together with the
  job before it, give it a freshness check on that job.
- A local run sends the signal only to the job that you name: run each job of the chain with `--refresh`.
