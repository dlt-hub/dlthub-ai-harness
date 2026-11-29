---
name: test-jobs-locally
description: "Use when the user wants tests or a CI check for pipelines and jobs: pytest on the tests profile, a job run end to end, a dry run of every job in __deployment__.py, a test of an agent job, for tests that run on this machine and in CI and never touch dev or production data. Not for debugging one job by hand (define-and-debug-jobs-locally)."
---

# Test jobs on this machine

**Read first**
- [Run tests on the `tests` profile](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#run-tests-on-the-tests-profile):
  the settings of `tests`, the `conftest.py` hook that makes it the active profile, and the commands that inspect
  a failed test.
- [Test agent jobs](https://dlthub.com/docs/hub/agents.md#test-agent-jobs).

## Blockers

- **Tests never run with a remote profile.** They run on `tests`, a local profile with state and data folders of
  its own, so they never touch the pipelines on `dev`.
- **No production credentials in tests.** Point the destinations of the jobs at DuckDB. Give a source that calls
  an API a small `limit`, or mock the HTTP calls.

## 1. Prepare the `tests` profile

1. Give `tests` its settings files (`setup-profiles`, step 3) and define the destinations of the jobs in its config
   file, as the docs show.
2. Keep the job runs small: set the job arguments in `[jobs.<module>]` of `tests.config.toml`, for example
   `limit = 10`.
3. Add the `pytest_sessionstart` hook of the docs to the `conftest.py` of the tests folder, for example
   `tests/conftest.py`, and the fixture that empties the folders of `tests` before each test
   ([test-patterns.md](test-patterns.md)).
4. A pipeline created at the module level outlives that cleanup: reset it with `pipeline.drop()` in a fixture of the
   test module.

## 2. Pick the tests

| Test | How | Checks |
|---|---|---|
| the job | call the job function, with arguments or with the settings of `tests` | the loaded data |
| the job run | `dlthub --non-interactive local run <job> --profile tests -c key=value` in a subprocess | the exit code and the loaded data |
| the deployment module | `dlthub local run <job> --dry-run` for each name in `__all__` | every job resolves |
| an agent job | `await` the job, then read `<job>.last_job_result`, as the docs show | the agent output and the job result |

Write at least one test for each job, and one dry run for each job of the deployment module.
[test-patterns.md](test-patterns.md) has the examples that the docs lack.

- A call in a test gives the job its settings from `[jobs.<module>]`, but not `run_context`. If the job reads
  `run_context`, pass it yourself.
- Check the data with the dataset of the job's pipeline, for example the row count of a table. Import the pipeline
  when its module creates it. Otherwise create the same pipeline: the same name, destination and dataset name.

## 3. Run and debug the tests

Run all tests from the project root: `uv run pytest tests`. If `pytest` is missing, add it to the dev dependencies.
DuckDB needs no credentials, so the tests also run in CI. When a test fails, inspect the pipeline that it ran with
`--profile tests`, as the docs show.

Done when the tests pass, with one test and one dry run for each job.

## Handovers

- A job that fails outside the tests → (`define-and-debug-jobs-locally`), step 5.
- Settings files of `tests` → (`setup-profiles`).
