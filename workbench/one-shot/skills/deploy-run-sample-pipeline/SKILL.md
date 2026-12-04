---
name: deploy-run-sample-pipeline
description: "Use when the user finished uvx dlthub-start and wants to deploy the onboarding pipeline: 'deploy the pipeline', 'deploy the pre-built pipeline', 'do the onboarding task', 'finish onboarding', for the pre-shipped Jaffle Shop sample running on dltHub, with its onboarding notebook open. Not for a pipeline of the user's own (prepare-deployment)."
argument-hint: ""
---

# Deploy and run the sample pipeline

Deploy the sample workspace that `uvx dlthub-start` created to the dltHub platform, run its pipeline and open its
onboarding notebook. `pipeline.py` loads the Jaffle Shop sample API into `playground`, a destination that the dltHub
platform manages: no credentials needed, for onboarding only.

**References**: [Deployments](https://dlthub.com/docs/hub/pipeline-operations/deployments) ·
[dlthub CLI](https://dlthub.com/docs/hub/command-line-interface.md) ·
[marimo notebooks on dltHub](https://dlthub.com/docs/hub/data-apps/build-marimo-notebook.md)

Do not use when `pipeline.py` and `__deployment__.py` are not in the project root: this is not the sample workspace.

If the user wants to build their own pipeline, recommend they finish the sample first: the last section shows where
it starts.

**Assumption:** `dlthub-start` created the workspace, logged the user in to dltHub and connected the playground
workspace. Steps 1–2 are done.

## Anti-patterns

- **Opening the notebook before the run succeeded.** Wait until `dlthub run` ends and check that it succeeded.
- **Treating Step 4 as optional.** Opening the notebook is the last onboarding step, not an extra.
- **Running a command in the background.** The run streams its logs and prints its URL. In the background its
  output mixes with the output of other commands or is lost.

## Orientation

Print this to the user before doing anything else:

- [x] **Created the sample dltHub workspace and installed its dependencies**
- [x] **Logged in to dltHub and connected the playground workspace**
- [ ] **Deploy and run the sample pipeline**
- [ ] **Open the onboarding notebook**

## Step 3 — Deploy and run

Print to the user: `Let's continue your onboarding journey.`

Print to the user: `- [ ] Deploy and run the sample pipeline`

1. Deploy the workspace, then summarize which jobs were created or updated:

   ```bash
   uv run dlthub deploy
   ```

2. Start the onboarding notebook, so it is ready when the data is:

   ```bash
   uv run .scripts/serve_headless.py jobs.onboarding_success
   ```

   It returns when the notebook serves and prints its URL. It opens no browser. If the script fails, run
   `uv run dlthub serve jobs.onboarding_success` instead.

3. Print to the user: `Running your pipeline. Your data is loading into a dltHub-hosted playground destination — zero setup and no credentials needed, but it's limited to playground/onboarding use, not production.`

   Run the pipeline in the foreground and wait until it ends:

   ```bash
   uv run dlthub run load_sample_shop -f
   ```

   `-f` streams the logs until the run ends. Before the logs, the command prints a `run_url`, the run on the dltHub
   platform. When the run succeeded, print to the user:

   You can also view this run on the platform:
   <run_url>

   Print the URL on its own line as plain text — not in backticks, not as a markdown link — so it renders as a
   clickable link.

If a step fails, show the error to the user and find it here:

| Error | Cause | Fix |
|-------|-------|-----|
| Not logged in, or the login expired | No valid dltHub login on this machine | `uv run dlthub login`, then repeat the step |
| No remote workspace connected | The playground workspace is not connected | `uv run dlthub workspace connect playground`, then repeat the step |
| Workspace connection error | Connected to the wrong workspace | `uv run dlthub workspace list` shows each workspace's name and ID. Pick the **personal** playground workspace from `dlthub-start`, not a shared organization workspace, and connect it: `uv run dlthub workspace connect <workspace_id>` |
| `Trial period has ended` | The plan expired | Contact support@dlthub.com |
| The run failed | An error in the job run | `uv run dlthub job logs load_sample_shop` and show the error lines |
| The notebook did not start | An error in the notebook job | `uv run dlthub job logs onboarding_success` and show the error lines |

Print to the user: `- [x] Deploy and run the sample pipeline`

## Step 4 — Open the onboarding notebook

Print to the user: `- [ ] Open the onboarding notebook`

```bash
uv run .scripts/show_notebook.py jobs.onboarding_success
```

It opens the notebook in the dltHub web app and prints its URL. Give the URL to the user too: opening a browser from
here may not work. If the script fails, run `uv run dlthub job show jobs.onboarding_success` instead.

The platform stops a notebook after 15 minutes. If the page says the notebook is not running, repeat Step 3.2.

Print to the user: `- [x] Open the onboarding notebook`

## Onboarding complete — what's next?

After Step 4 completes, immediately print to the user:

> "Onboarding complete! Your data lives in the dltHub-hosted playground destination — when you build your own pipeline, you'll choose a real destination of your own. To build it, click **Next step** in the onboarding notebook: dltHub onboarding sets up your own workspace and lets you pick the pipeline you want to build."
