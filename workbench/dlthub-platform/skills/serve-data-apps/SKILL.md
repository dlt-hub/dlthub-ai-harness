---
name: serve-data-apps
description: "Use when a notebook, a dashboard, a Streamlit app or an MCP server should run on the dltHub platform: serve a marimo notebook remotely, share it with a public link, open the workspace dashboard, or an interactive job stops after a few minutes, for interactive jobs of a deployed workspace. Not for batch jobs (deploy-workspace) or a notebook on this machine (define-and-debug-jobs-locally)."
argument-hint: "[job-or-file] [environment]"
---

# Serve data apps on the dltHub platform

A notebook, a dashboard or an MCP server is an **interactive job**: the platform starts it on request and serves
it over HTTP to the members of the workspace deployment.

**Reference**: [Build a marimo notebook](https://dlthub.com/docs/hub/data-apps/build-marimo-notebook.md) ·
[Build a Streamlit dashboard](https://dlthub.com/docs/hub/cookbook/build-streamlit-dashboard.md) ·
[Options of module jobs](https://dlthub.com/docs/hub/pipeline-operations/job-configuration.md#options-of-module-jobs) ·
[Limit the data access of jobs](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#limit-the-data-access-of-jobs)

Parse `$ARGUMENTS`: `job-or-file` (optional) and `environment` (optional). Add `--environment <name>` to every
remote command when it is not the default one, and name the environment and its workspace deployment in what you
tell the user (`uv run dlthub workspace info`).

**Handed over from another toolkit?** The notebook file and the pipeline whose dataset it reads are in the session
already: start at step 1 with them.

## Blockers

- **The workspace is connected and deployed once**: (`setup-remote-workspace`), (`deploy-workspace`).
- **A public link is public.** Anyone who has it sees the app and its data. Get an explicit yes before step 5.
- **An interactive job run ends after 15 minutes.** The platform does not extend it. Work that takes longer, or
  that must run on a schedule, is a batch job.

## 1. Make the app a job

- **A module**: a marimo notebook (a module with `app = marimo.App()`), a Streamlit app or a FastMCP server. Import
  the module in the deployment module and list its name in `__all__`. dlt detects what it is.
- **A function**: `@run.interactive`, with `interface="rest_api"` or `interface="mcp"` for a service.
- Options of a module job are variables in the module: `__require__` (dependency groups, a profile) and
  `__access__`.

`uv run dlthub -v local info` lists the job as `interactive service`.

The app's packages are dependencies of the workspace: `uv add marimo`, `uv add streamlit`, and every library that
the app imports for its charts.

## 2. Read the dataset from its pipeline

A job run on the platform has no local pipeline state. So the app takes the dataset from the pipeline that loads
it: it imports the pipeline from its module, or creates a pipeline with the same name, **destination** and
**dataset_name**, and calls `pipeline.dataset()`. An app that uses `dlt.attach()` fails there.
Docs: [access a dataset from another script, job or notebook](https://dlthub.com/docs/general-usage/dataset-access/dataset.md#access-a-dataset-from-another-script-job-or-notebook).

## 3. Give it credentials that only read

An interactive job declares read data access and gets the default read profile of its environment: `access` in
`prod`. Until `access` has settings files, the job runs with `prod`, and every deployment warns:

```txt
WARNING: profile `access` has no settings files: 2 jobs (`jobs.sales_notebook`, `jobs.workspace.dashboard`) that declare read data access run with `prod` (write data access).
```

Offer read-only credentials for `access`: (`configure-job-profiles`), step 3. An app that writes declares it with
`__access__ = {"data": ["read", "write"]}`: ask the user first.

## 4. Serve it

```sh
uv run dlthub local serve <job-or-file>     # on this machine first, with the active profile
uv run dlthub serve <job>                   # deploys, starts the app remotely, prints its URL
```

- The remote banner shows `profile`, `workspace` and `environment`. Then it prints the URL of the app in the web
  app. Give the URL to the user: opening a browser from here may not work.
- `uv run dlthub serve <job> -f` follows the logs until the app stops.
- `uv run dlthub job runs list --running` shows the app and how much of its 15 minutes is used.
  `uv run dlthub job cancel <job>` stops it.
- A failed start → (`debug-workspace-deployment`).

## 5. Share it with a public link

**STOP**: say what the app shows and that the link needs no login. Get an explicit yes.

```sh
uv run dlthub job publish <job>       # prints the public link
uv run dlthub job unpublish <job>     # deletes it
```

- Pass the **job name** (`sales_notebook`), not the file. With `sales_notebook.py` the command fails with
  `job 'jobs.sales_notebook.py' not found`.
- The link stays until `job unpublish`. The user needs the owner or developer role.

## 6. The workspace dashboard

`uv run dlthub dashboard` opens the workspace dashboard of the environment in the web app, and deploys the default
one when there is none. It is a notebook that shows the pipelines of the environment, their schemas, data and
traces. It deploys with the default environment only: another environment gets it with `deploy_dashboard = true`
in its section of `.dlt/config.toml`
([docs](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#choose-the-deployment-module-of-an-environment)).

## Handovers

- Read-only credentials for the apps → (`configure-job-profiles`), step 3.
- The app fails or shows no data → (`debug-workspace-deployment`).
- The data of the app looks wrong → (`daily-workspace-health`).
