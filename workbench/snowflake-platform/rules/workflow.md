# Deploy to Snowflake with the SPCS Context Runner

The platform toolkit of this workspace is `snowflake-platform`: each batch job is a Snowflake task, each job run is a
job service on a compute pool, and the dltHub app in the account registers the job runs.

- **The skills need `dlthub-snowflake` in the workspace environment** (`uv pip show dlthub-snowflake`). Without it,
  do not use them: tell the user that dltHub on Snowflake is in Private Preview, available after contacting dltHub,
  and stop.
- The workspace is in a clone of the `dlthub-on-snowflake-starter` repository. When its `README.md` or `docs/` are
  missing, the skills and `--help` of the commands are enough.
- A request to deploy, run or schedule jobs on Snowflake goes to the skills below, not to `dlthub-router`. Install
  nothing for it.
- The platform commands that other skills write without a prefix (`deploy`, `job run`, `job logs`) are
  `dlthub snowflake` commands: `uv run dlthub snowflake --help`.
- Deploy writes its records to `.dlthub/snowflake/deploy/<environment>/`.

## Workflow Entry
**ALWAYS** start with (`prepare-deployment`). On Snowflake its production destination and `prod` profile come from
(`setup-snowflake-data-connection`), after (`setup-snowflake-workspace`).

## Core workflow
1. (`prepare-deployment`)
2. (`setup-snowflake-workspace`)
3. (`setup-snowflake-data-connection`)
4. (`deploy-snowflake-workspace`)
5. (`maintain-snowflake-jobs`)

## Extend and harden
(`add-environment-to-snowflake`), (`connect-dlthub-control-plane`), (`admin-install-spcs-context-runner`)

## Limits today
- **Only batch jobs run on Snowflake.** Notebooks, dashboards, apps and MCP servers are not deployed.
- **Only the Isolated residency level.** Nothing leaves Snowflake. Schedules and follow-up jobs work. A job run
  gets no interval, and a job that declares `freshness` does not run.

## Ask first
Schedules, timeouts, the compute pool and the jobs warehouse spend credits on every job run. Never add, change or
remove them without the user's explicit yes.
