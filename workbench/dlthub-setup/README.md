# dltHub Setup

dltHub Setup is the entry point to the dltHub AI harness. It sets up a dltHub workspace in your project, then installs the toolkit for your task. A toolkit gives your coding assistant the skills, rules and MCP server for one kind of data work, for example a REST API pipeline.

Works in Claude Code, Cursor and Codex.

## What it does

The plugin has one skill, `setup-dlthub-workspace`. The skill:

1. Installs `uv` if it is missing.
2. Runs `uvx --with dlt==1.33.0 dlthub-init@0.4.0 --dry-run` and shows you what it will create or change. You approve it.
3. Runs `uvx --with dlt==1.33.0 dlthub-init@0.4.0 -y`, which creates the workspace, installs dlt and the dltHub toolkits for your coding assistant, and installs the dependencies.
4. Continues with your task: `dlthub-router` installs the toolkit for it with `dlthub ai toolkit install`.

All toolkits come from the `dlthub` CLI, so your project gets one copy of each toolkit.

## What it runs and downloads

The plugin holds only instructions. It has no hooks, no MCP server and no code of its own. The skill asks you to approve its plan, then runs these commands in your project:

- If `uv` is missing, the skill installs it with the standalone installer from the [uv install guide](https://docs.astral.sh/uv/getting-started/installation/). The installer comes from astral.sh.
- `uvx --with dlt==1.33.0 dlthub-init@0.4.0` downloads `dlthub-init` 0.4.0 and dlt 1.33.0 from PyPI, pinned in the skill. It writes `.dlt/`, the dependency file (`pyproject.toml`, merged when it exists) and `.gitignore`, and installs the dependencies from PyPI with `uv sync`. It sends usage telemetry. To turn it off, ask the skill to add `--no-telemetry`.
- It downloads the toolkits from the `dlt-hub/dlthub-ai-harness` repository on GitHub and writes their skills, rules and MCP server config to your coding assistant's folder, for example `.claude/` and `.mcp.json`. In Cortex Code it also adds the MCP server to `~/.snowflake/cortex/mcp.json`.
- `dlthub ai toolkit install` downloads the toolkit for your task from the same repository.

The skill reads files in your project folder to check what is installed. It does not upload them.

## The workspace MCP server

The dltHub workspace has its own MCP server, `dlt-workspace-mcp`. It is part of the workspace, not of the plugin:

- The setup adds it to the MCP config of your coding assistant, for example `.mcp.json` in Claude Code, after you approve the plan. The skill names it in the plan.
- It runs `uv run dlthub ai mcp --stdio` in the workspace, with the workspace's own `dlt`. It needs the workspace, so the plugin does not declare it: declared in the plugin, it would start in every project.
- Your coding assistant may ask you to approve the servers of a project's MCP config before it starts them. Claude Code does.
- It lets your coding assistant inspect pipelines and their data, manage secrets without showing their values, and list the dltHub toolkits.

## How to use it

In Claude Code 2.1.275 or later, install the plugin in one step:

```
/plugin install dlthub-setup --marketplace dlt-hub/dlthub-ai-harness
```

In older versions, add the marketplace first:

```
/plugin marketplace add dlt-hub/dlthub-ai-harness
/plugin install dlthub-setup@dlthub-ai-harness
```

After the install, say what you want to do with dlt, for example:

- "Set up dlthub"
- "Use dlt to load data from the Stripe API into DuckDB"
- "Build a dlt pipeline from my Postgres database"

You can also run the skill directly and pass your task after `--`:
`/setup-dlthub-workspace -- load data from the Stripe API into DuckDB`.

After the install, reload or restart your coding assistant to load the new skills, rules and MCP server. The skill tells you the step for your assistant.

## Requirements

- macOS, Linux or Windows.
- Internet access to install `uv` and the `dlt` Python package.
- A project folder. The skill works in an empty folder and in an existing project, whose `pyproject.toml` it merges into.

## Documentation and support

- Documentation: https://dlthub.com/docs/hub/ai-harness/introduction
- Support: https://dlthub.com/contact
- Privacy policy: https://dlthub.com/privacy-policy
- Terms: https://dlthub.com/terms

## License

This plugin is licensed under the Apache License 2.0. See `LICENSE`.
