---
name: setup-environment
description: "Use when the user wants to declare or add a staging, test or ci environment next to prod in .dlt/.workspace, asks which environments exist or where a command deploys, other jobs, settings or a deployment module in one environment, a remote run in another one, or an environment 'is strict about access and has no profile with this data access', for an environment and its profiles declared on this machine. Not for connecting or deploying it (the installed platform toolkit), the profiles of one environment (setup-profiles) or the profile of a job (configure-job-profiles)."
---

# Set up an environment

**Read first**, in https://dlthub.com/docs/hub/pipeline-operations/profiles.md:
- [how environments work](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#how-environments-work) and
  [select an environment](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#select-an-environment)
- [create a staging environment](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#create-a-staging-environment-with-its-own-workspace-deployment):
  the whole way, with the files and the code
- [declare profiles and environments](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#declare-profiles-and-environments)
- [choose the deployment module of an environment](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#choose-the-deployment-module-of-an-environment)

An **environment** is what the workspace deploys to. The remote workspace holds one workspace deployment for each
environment, with its own jobs, job runs and credentials. The remote profiles of an environment deploy with it, and
one of them is the default of each data access. A new workspace has one environment, `prod`, and it is the default.
Local profiles belong to no environment.

## Blockers

- **Propose, then declare.** With `--non-interactive`, `dlthub profile add-environment` and `dlthub profile add` do
  not ask. Show what you will declare and which files it creates, and get a yes first.
- **Keep `prod`.** Never rename or remove the environment `prod` or its profiles.
- **A remote profile needs a yes**, as the workspace rule says. Every profile of an environment is a remote one.
- **Credentials of one environment never go into another.** Each profile gets credentials of its own. Never copy
  the secrets of `prod`.

## 1. Look first

`dlthub profile list` shows each environment: whether it is strict, its deployment module, its profiles, the
default of each data access, and which profiles have settings files.

## 2. Ask what the environment is for

A review on small data, CI for pull requests, a second production. Ask which jobs run in it, where its data loads
and who may read that data. An environment is for another workspace deployment. Other credentials for local runs
are a local profile (`setup-profiles`).

## 3. Declare the environment and its profiles

1. `dlthub profile add-environment <name>` declares it with one profile, `<name>-write`, and creates the settings
   files of that profile.
2. The new environment is strict: a deployment fails on a job whose data access no profile gives. Add a profile
   for each other data access that its jobs declare: `dlthub profile add <name>-read --access read --environment
   <name>` for notebooks, dashboards and jobs that only read, `--access none` for agent jobs without data access.

Done when `dlthub profile list` shows the environment with a default profile for each data access of its jobs.

## 4. Give each profile its settings

Credentials go to the secrets file of each profile through (`setup-secrets`), with that file as `path`. What
differs from production, a load limit for example, goes to `[jobs.<module>]` in the config file of the write
profile. The shared config and secrets files deploy with every environment: keep there only what is the same
everywhere.

## 5. Vary what deploys

The docs show two ways:

- **Read the environment in the deployment module.** `dlt.current.workspace().environment` is the name of the
  environment, and `None` on a local profile. Use it to add or leave out jobs, or to pick the profile that a job
  declares.
- **Give the environment a deployment module of its own**: `deployment_module` under
  `[workspace.environment.<name>]` in the shared config file. Use it when most jobs of the environment differ.

A job that declares a profile needs one of the same environment: a deployment refuses a profile of another
environment and a local profile. Only the default environment deploys the workspace dashboard, unless the section
of another one sets `deploy_dashboard = true`.

## 6. Check before a deployment

`dlthub local info --show-manifest --profile <name>-write` prints the manifest of the environment: `environment:`
names it, and each job has the profile that a deployment gives it. The command fails on a job that gets no profile
and names the profile to add.

Done when the manifest has the jobs and the profiles that you expect.

## 7. Remote run or read with another environment

A command that deploys or works with the remote workspace, its jobs, job runs and logs, takes `--environment <name>`
after the command: `deploy --environment <name>`, `job run <job> --environment <name>`. An MCP tool that works
with the remote workspace takes the `environment` argument. Without it, dlt takes the environment of the active profile when
that profile is a remote one, then the default environment.

- Name the environment on each call, and leave the active profile as it is.
- A local run takes a profile, not an environment: `dlthub local run <job> --profile <name>-write` runs the job on
  this machine with the credentials of the environment.

## Handovers

- The remote workspace: where a deployment lands, how its workspace deployment is named, and remote runs → the
  platform toolkit.
- The profiles of one environment: add one, select one, settings files → (`setup-profiles`).
- Which profile a job runs with, and its data access → (`configure-job-profiles`).
- A strict `prod` → (`harden-workspace`).
