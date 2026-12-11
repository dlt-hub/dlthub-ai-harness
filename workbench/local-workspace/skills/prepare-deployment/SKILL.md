---
name: prepare-deployment
description: "Use when the user wants to deploy or schedule pipelines, jobs or notebooks, run a job remotely or in production, or check that the workspace is ready for a first deployment, for the readiness check before a platform toolkit deploys, with the production destination, such as MotherDuck, and the prod profile. Not for declaring or debugging a job (define-and-debug-jobs-locally)."
---

# Prepare a deployment

Every deployment starts here, whatever the platform: check that the workspace is ready, fix what is missing, then
the platform toolkit deploys. A local run (`define-and-debug-jobs-locally`) debugs a job. A remote run needs
a deployment first.

**Reference**: https://dlthub.com/docs/hub/pipeline-operations/profiles.md |
https://dlthub.com/docs/hub/pipeline-operations/deployments.md

## 0. A platform toolkit is installed

The platform toolkit decides how the workspace deploys, and its rule changes some steps below, for example how the
`prod` profile is made. When none is installed, ask the user which platform to deploy to first. List the toolkits
whose description starts with `Platform toolkit` (`uv run dlthub --non-interactive ai toolkit list`). Skip the
question only when the user named the platform in this request. The destination, the coding agent and the repository
do not name the platform: a workspace that loads into Snowflake can deploy to any platform. Then install the toolkit
of the platform with the `dlthub-router` skill, and come back here.

## 1. Check that the workspace is ready

Run `dlthub local info`: it lists the jobs of `__deployment__.py` and their triggers. Go through the checks. Fix each
one that fails with the skill named, then come back.

| Check | When it fails |
|---|---|
| every pipeline, transformation, dbt project or notebook that should deploy is a job listed in `__deployment__.py` | (`define-and-debug-jobs-locally`), steps 1 and 4 |
| jobs that should run on their own have triggers; jobs whose data a refresh run must reload have auto-refresh | (`define-and-debug-jobs-locally`), steps 2 and 3 |
| each job ran once with `dlthub local run` and succeeded | (`define-and-debug-jobs-locally`), step 5 |
| the scripts are safe for production (below) | fix them here |
| the `prod` profile has a production destination and its credentials | steps 2 and 3, unless the rule of the platform toolkit names its own step |

**Safe for production**:
1. No `dev_mode=True` in `dlt.pipeline()`: it drops and recreates the dataset on every run.
2. No dev limits left in code: `.add_limit(N)`, `limit=N`, fixed test date ranges. Remove them, or move them into the
   config of the `dev` profile (`[jobs.<module>]` in `.dlt/dev.config.toml`).
3. `write_disposition` is what the user wants in production: `merge` or `append` for incremental loads, `replace`
   only for full refreshes.
4. Every package that the jobs import is in `pyproject.toml` and `uv.lock`: a deployment installs only those.
   A dbt job also needs `dlthub[dbt]==0.33.1a0` and the dbt adapter of each destination it runs on: dbt loads an
   adapter by name, so no import shows it. Pin the exact version: the stable `dlthub` 0.33.0 has no `dlthub.dbt`,
   and `dlt[hub]` 1.33 accepts only `dlthub` 0.33.x. The runner's docs are its README in the installed package,
   `dlthub/dbt/README.md` under the `site-packages` of the workspace venv.
5. Transformations: when the production destination differs from dev, check the SQL dialect of each
   transformation job first, with the skill of its engine in the **transformations** toolkit. A job that runs
   `@dlt.hub.transformation` functions: (`debug-transformation`). A job that calls `dlthub.dbt.run`:
   (`debug-dbt-run`). A workspace with both runs both. Tell the engine from the job's code. Syntax that works on
   DuckDB may fail on BigQuery, Snowflake or Postgres.
6. dbt projects: no dev-only limits in models or vars (move them into the config of the `dev` profile), no
   `--full-refresh` in the run parameters, and `target/`, `logs/` and `dbt_packages/` in `.gitignore`. Model and
   column names are in snake_case and nothing sets `quoting`: the naming rule of the (`create-dbt-models`) skill of
   the **transformations** toolkit. Dev often runs on DuckDB and prod on Snowflake or Postgres. There unquoted
   names fold (to upper case on Snowflake, as dlt's own tables do), and the runner does not find a name that dbt
   quoted in another case: that model gets no columns in the dlt schema and no row count.

**STOP**: show what fails and the plan, and get a yes before you edit code.

## 2. Pick the production destination

Offer to set up a production destination. If user is using `duckdb`, explain why ingested data will not survive to
be visible by notebooks: a deployed job runs on a runner whose local storage is lost after the job run. For the same
reason a dbt job or a transformation job cannot read what another job loaded: chained jobs need a shared warehouse.

1. If user is using `duckdb` — offer to set up **MotherDuck** as the production destination.
2. `dlt` supports most major warehouses, data lakes and pure filesystems.
3. When the production destination has a destination toolkit, use it for the connection and the destination's own
   setup, and offer it when it is not installed (`dlthub-router`).

## 3. Configure the `prod` profile

Use the (`configure-job-profiles`) skill, step 2: the existing dev destination stays in `dev`, the production
destination and its credentials go to `prod`, and the code stays the same. Its step 3 covers the jobs that only
read.

- Change the `destination` of every script that you deploy, notebooks included, to the named destination.
- Offer to run the pipeline locally to confirm the settings. It runs on the **dev** destination.
- Make sure that no placeholder values remain in the secrets of `prod`.

**STOP** before making changes. Show your **plan** and get approval from the user.

## Next

The workspace is ready. Continue with the workflow of the platform toolkit: it deploys the jobs and runs them in
production.
