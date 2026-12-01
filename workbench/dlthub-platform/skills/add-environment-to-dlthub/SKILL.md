---
name: add-environment-to-dlthub
description: "Use when a workspace on the dltHub platform should deploy there once more: connect or deploy a staging, test or ci environment next to prod with a workspace deployment of its own, its variables are missing there, or a deploy to it stops with 'To connect or create a workspace', for a second environment that is connected and deployed. Not for declaring an environment and its profiles (setup-environment) or the default environment (setup-remote-workspace)."
argument-hint: "[environment]"
---

# Add an environment on the dltHub platform

An **environment** is what the workspace deploys to. On the dltHub platform each environment has a workspace
deployment of its own, with its own jobs, job runs, variables, members and alerts. `prod` and `staging` share only
the code.

**Reference**: (`setup-environment`) ·
[Create a staging environment](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#create-a-staging-environment-with-its-own-workspace-deployment) ·
[One workspace deployment for each environment](https://dlthub.com/docs/hub/pipeline-operations/workspace-setup.md#one-workspace-deployment-for-each-environment)

Parse `$ARGUMENTS`: `environment`, the name of the new environment. Ask when it is missing. The examples use
`staging`.

## Blockers

- **The default environment deploys already**: `uv run dlthub profile list` shows an id for it. Else start with
  (`setup-remote-workspace`).
- **Name the environment on every command** of this skill: `--environment staging`. Never make a profile of the
  new environment the active profile to select it: a plain `deploy` in a later session then goes there.
- **A new environment is strict about access**: a job that needs read data access does not deploy until the
  environment has a profile with read data access and settings files.

## 1. Agree on what the environment is for

Ask what the second deployment does: review changes on small data (staging), deploy on each merge (ci), or run
tests against real services (test). Ask which jobs deploy there, and with which data and credentials.

## 2. Declare the environment and its profiles

Use (`setup-environment`), steps 3 to 6: it declares the environment with its default write profile
(`staging-write`), adds a profile with read data access when notebooks or other jobs that only read deploy there
(`staging-read`), fills the settings files and checks the manifest. Its step 5 varies which jobs deploy.

The workspace dashboard deploys with the default environment only, unless the environment sets `deploy_dashboard`.

## 3. Connect the environment

```sh
uv run dlthub profile list      # environment staging: `remote workspace <workspace>-staging, not connected`
```

The workspace deployment is named after the workspace and the environment. For another name, set `name` under
`[workspace.environment.staging]` in `.dlt/config.toml` first.

**STOP**: show the name and the organization, and get a yes. Then:

```sh
uv run dlthub --non-interactive workspace connect <workspace>-staging --create --environment staging
```

- It prints `Connected to workspace: <name> (<organization>) <id> in environment staging` and writes
  `[workspace.environment.staging] workspace_id` to `.dlt/config.toml`. Commit the file.
- Do not skip this step. A first `deploy --environment staging` connects only when it can ask: without a terminal
  it prints `To connect or create a workspace` and stops.
- To connect a workspace deployment that exists, pass its id in place of the name and `--create`.

## 4. Deploy to the environment

```sh
uv run dlthub deploy --environment staging --dry-run
```

Read the plan with the user as (`deploy-workspace`), step 2, says. In a strict environment the command fails when
a job gets no profile, and its message names the profile to add. Then follow (`deploy-workspace`), steps 3 to 5,
with `--environment staging` on every command.

## 5. Set what belongs to the workspace deployment

Nothing of this comes over from `prod`:
- **Variables**: set them again, (`maintain-dlthub-jobs`), step 6, with `--environment staging`.
- **Members and their roles**, and **alerts**: the user sets them in the web app.
  `uv run dlthub show --environment staging` opens it.

## 6. Work with the environment

```sh
uv run dlthub job list --environment staging
uv run dlthub workspace info --environment staging     # `Environment: staging` and its workspace deployment
```

- The `dlthub_*` tools take `environment: "staging"`.
- A local run with the credentials of the environment takes a profile, after a yes:
  `uv run dlthub local run <job> --profile staging-write`.
- CI deploys with an API key and the ids from `.dlt/config.toml`:
  [Connect from CI](https://dlthub.com/docs/hub/pipeline-operations/workspace-setup.md#connect-from-ci).

## Handovers

- Daily work in the environment → (`maintain-dlthub-jobs`) with the environment as its argument.
- Which jobs deploy there, a deployment module of its own → (`setup-environment`), step 5.
