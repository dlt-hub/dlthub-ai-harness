---
name: setup-remote-workspace
description: "Use when the dltHub platform needs its setup: the user is not logged in, the workspace is not connected to a remote workspace, a dlthub command or the dlthub_* MCP tools are missing, or a command prints 'To connect or create a workspace', for the login and the connected default environment. Not for a second environment (add-environment-to-dlthub) or the readiness check (prepare-deployment)."
argument-hint: "[remote-workspace-name]"
---

# Set up the remote workspace

Connect the local workspace to the dltHub platform. At the end, `uv run dlthub workspace info` shows the workspace
deployment of the default environment without an error.

**Reference**: [Workspace setup](https://dlthub.com/docs/hub/pipeline-operations/workspace-setup.md) ·
[What is a workspace](https://dlthub.com/docs/hub/pipeline-operations/what-is-a-workspace.md) ·
[Users and roles](https://dlthub.com/docs/hub/platform-capabilities/users-and-roles.md)

Parse `$ARGUMENTS`: `remote-workspace-name` (optional), the name of the remote workspace to create or connect.

**Handed over from another toolkit?** What it built is in the session already: the pipeline, its destination and
dataset, the transformation scripts or the notebook. Carry them into these checks without discovering them again.

## Blockers

- **This skill connects the default environment only**, `prod` in a new workspace. A second one, staging for
  example, is (`add-environment-to-dlthub`).
- **Run no other remote command before step 5.** In an environment that is not connected, `deploy`, `run` and
  `job` pick or create a remote workspace by themselves.
- **Never ask for a token or an API key in the chat.** The user logs in. An API key is for CI:
  [Connect from CI](https://dlthub.com/docs/hub/pipeline-operations/workspace-setup.md#connect-from-ci).

## 1. Check that the workspace can deploy

A quick check, not the full one. Fix nothing here: each row names where it is fixed.

```sh
uv run dlthub -v local info                                 # the jobs of the deployment module, with their triggers
uv run dlthub local info --show-manifest --profile prod     # the manifest that a deployment to prod has
```

| Check | It fails when | Go to |
|---|---|---|
| a Python project | `pyproject.toml` or `uv.lock` is missing: the platform installs from them | the dltHub workspace rule, under **setup** |
| workspace mode | `.dlt/.workspace` is missing, or `uv run dlthub --version` fails | the same rule: `uvx dlthub-init@latest` |
| a deployment module | `local info` prints `no deployment module found (create __deployment__.py)` | (`prepare-deployment`) |
| the module imports | `local info` prints `dlt failed to generate the manifest`, and the second command exits with `255` | (`define-and-debug-jobs-locally`), step 4 |
| the jobs are there | `local info` lists only `dashboard (workspace)`, or misses a job that the user expects | (`define-and-debug-jobs-locally`), steps 1 and 4 |
| the profiles | the second command warns that `access` has no settings files, or the user never set up `prod` | (`prepare-deployment`), steps 2 and 3 |

`local info` exits with `0` even when the module does not import: read its output, not its exit code.

When the user did not run (`prepare-deployment`) yet, say so and run it first: it also checks a local run of each
job and that the scripts are safe for production.

## 2. Check the dltHub client

```sh
uv run dlthub deploy --help
```

- `invalid choice: 'deploy'`: the client is missing. Add it with `uv add dlthub-client`.
- The help lists `--profile` and no `--environment`: the client is too old for environments. Upgrade it with
  `uv lock --upgrade-package dlthub-client`, then `uv sync`. Environments also need dlt 1.33.0 or later.

## 3. Check the MCP tools

The `dlthub_*` tools read jobs, job runs, logs, telemetry and variables of the remote workspace. The health and
debug skills need them: the CLI has no command for telemetry.

- You have `dlthub_get_workspace` among your tools: done.
- You do not: `uv run dlthub ai toolkit info dlthub-platform` shows the feature groups that the server
  `dlt-workspace-mcp` must serve (`+dlthub.jobs, +dlthub.logs, +dlthub.config, +dlthub.telemetry,
  +dlthub.restore_pipeline`). Add them again with `uv run dlthub ai toolkit install dlthub-platform --overwrite`.
  Then ask the user to reconnect the server or to restart the session: the tools load only then.
- `uv run dlthub ai status` does not report missing feature groups.

## 4. Log in

Check first, with a command that never waits for a browser:

```sh
uv run dlthub --non-interactive login --device
```

- `Already logged in as <email>`: done.
- Else it prints a URL, a code and a `dlthub login --resume <device code>` command, and returns. Show the URL
  and the code to the user. When they confirm that they logged in, run the `--resume` command.
- The user can also run `uv run dlthub login` in their own terminal: it opens the browser.

A remote command without a login starts the login by itself and can wait for the browser. So always check here
first.

## 5. Connect the default environment

```sh
uv run dlthub profile list            # each environment: `remote workspace <name>, not connected` or its id
uv run dlthub workspace list          # the remote workspaces of the user, with organization and role
```

Ask the user which remote workspace to connect, or whether to create one. Propose the name of the local workspace.
The user needs the owner or developer role there to deploy.

```sh
uv run dlthub --non-interactive workspace connect <name> --create      # a new remote workspace
uv run dlthub --non-interactive workspace connect <workspace id>       # an existing one
```

- The user belongs to several organizations: the command prints one `Select:` and one `Create:` line for each
  organization and stops. Ask which organization, then add `--org-id <id>`. Every environment of the workspace
  then deploys to this organization.
- The command writes `[runtime] organization_id` and `[workspace.environment.prod] workspace_id` to
  `.dlt/config.toml`. Commit the file: CI and other users then work with the same workspace deployment.
- A workspace from before dlt 1.33.0 keeps its id under `[runtime]`:
  [what to do](https://dlthub.com/docs/hub/pipeline-operations/workspace-setup.md#workspaces-connected-before-dlt-1330).

**STOP** when `profile list` already shows an id for the environment and the user wants another remote workspace:
the jobs deployed under the present connection are deactivated and their triggers stop. Get an explicit yes.

## 6. Check the connection

```sh
uv run dlthub workspace info
```

It shows `Workspace`, `Environment`, `Organization` and the `Workspace URL`, then the jobs that a deployment would
add. Tell the user the environment and the workspace deployment, for example "`prod` deploys to `ingest`".

## Handovers

- The workspace is connected → deploy and run the jobs with (`deploy-workspace`).
- A second environment → (`add-environment-to-dlthub`).
