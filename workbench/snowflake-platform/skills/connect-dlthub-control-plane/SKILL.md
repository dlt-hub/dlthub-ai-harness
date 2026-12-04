---
name: connect-dlthub-control-plane
description: "Use when the user asks about the dltHub organization, workspace deployments, workspace ids, what dltHub sees of their Snowflake account, or the status page of the dltHub app, for the link between a workspace on Snowflake and the dltHub control plane, and what leaves Snowflake through it. Not for what each data residency level gives the jobs (setup-snowflake-workspace)."
argument-hint: "[environment]"
---

# The dltHub control plane

The dltHub app is a Snowflake Native App. It is the link between a Snowflake account and a dltHub organization: the
jobs and the commands talk to the app, and the app talks to the control plane. Snowflake roles decide who may use
it. Your data never leaves Snowflake through it.

**Reference**: the README of the app, on its page in Snowsight: § Data residency options, § Status page and
§ Access. In the repository it is `apps/dlthub_app/README.md`

Parse `$ARGUMENTS`: the environment, optional.

## 1. Show the link of this workspace

```sh
uv run dlthub snowflake info                        # the environment of the active profile, else prod
uv run dlthub snowflake info --environment <name>   # another environment
```

The MCP tool `snowflake_info` shows the same and takes an `environment` argument. The **dltHub** section shows:
- **Organization** and **Organization ID**: the dltHub organization that the app is connected to.
- **Remote workspace** and **Remote workspace ID**: the workspace deployment of this environment. Each environment
  of a workspace has a workspace deployment of its own: `github_actions` for `prod`, `github_actions-ci` for `ci`.
- **dltHub app**: the name of the app in the account.

The ids are in `.dlt/config.toml` after the first deploy (`[runtime] organization_id`,
`[workspace.environment.<env>] workspace_id`). Committed, they keep CI and other users on the same workspace deployments.

## 2. Show the status page

In Snowsight, open the app (`DLTHUB_ON_SNOWPARK_CONTAINER_SERVICES`) under the apps of the account. Its status page
shows whether the app is connected, the organization, and the connected workspace deployments with their environment, the last job run and the
job runs of the last 7 days. Roles with the application roles `ADMIN` or `WORKSPACE_DEPLOYER` can open it. Snowsight
asks for a warehouse to run it.

## 3. Explain what is shared

Tell the user the data residency option of the app, from its README. Without the README, it is Isolated: today the
app works in no other option. The compute, the data and the code run in the
account in every option; each level adds to the one before it:
- **Isolated, Snowflake only**: nothing leaves Snowflake;
- **Level 1, control plane**: the jobs, their triggers and schedules, the job runs with their status;
- **Level 2, observability**: the traces of the pipeline runs and, as an option, the logs;
- **Level 3, agentic context**: the code and the configs;
- **Level 4, dual deployment**: access to selected data.

Up to level 3, user data is never shared. **Only the Isolated level is available today**, and no setting selects
another one. What each level gives the jobs is in (`setup-snowflake-workspace`), **What runs on Snowflake today**.

## 4. Say what the app does not do yet

This version of the app is a **mock**:
- it works in the **isolated** option (Snowflake only), without a real trusted link;
- it is connected to a placeholder organization and keeps the job runs in this account only;
- a job run gets no interval, so a job that declares `freshness` does not run: deploy refuses it, and a runner
  that gets one logs `dlt cannot check freshness when the dltHub control plane is not connected` and the job run
  is `cancelled` (`deploy-snowflake-workspace`, step 1);
- the run authorization is not signed, and the app sends no billing events.

Do not log in to the dltHub platform to work around it, and do not promise features of a later version.
