# Deploy to Snowflake with the SPCS Context Runner

The platform toolkit of this workspace is `snowflake-platform`: each batch job is a Snowflake task, each job run is a
job service on a compute pool, and the dltHub app in the account registers the job runs.

- **The skills need `dlthub-snowflake` in the workspace environment** (`uv pip show dlthub-snowflake`). Without it,
  do not use them: tell the user that dltHub on Snowflake is in Private Preview, available after contacting dltHub,
  and stop.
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
(`add-environment-to-snowflake`), (`connect-to-dlthub`)

## Admin workflow
An account admin runs these skills with an admin connection. A developer never does: an error that names an admin
becomes a message for the admin.
1. (`admin-init-context-runner`), then the developers set up and deploy: (`setup-snowflake-workspace`) …
   (`deploy-snowflake-workspace`).
2. For dltHub orchestration or observability: (`admin-link-and-set-data-residency`), then the developers raise
   their level with (`connect-to-dlthub`) and deploy again.
3. More environments, roles and integrations, at any time: (`admin-add-environment-and-grants`).
4. On a new release: (`admin-upgrade-context-runner`).

## Limits today
- **Only batch jobs run on Snowflake.** Notebooks, dashboards, apps and MCP servers are not deployed.
- **The data residency level of each workspace decides what leaves Snowflake and what dltHub gives**, up to the
  maximum that the admin sets for the app. At `isolated`, the default, a job run gets no interval and no freshness
  check.

## Ask first
Schedules, timeouts, the compute pool and the jobs warehouse spend credits on every job run. Never add, change or
remove them without the user's explicit yes. A higher data residency level lets more leave Snowflake: never raise
it without the user's explicit yes.
