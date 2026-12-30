# dltHub Setup

dltHub Setup is the entry point to the dltHub AI harness. It sets up a dltHub workspace in your project, then installs the toolkit for your task. A toolkit gives your coding assistant the skills, rules and MCP server for one kind of data work, for example a REST API pipeline.

Works in Claude Code, Cursor and Codex.

## What it runs

The plugin has one skill, `setup-dlthub-workspace`, and no hooks, MCP server or code of its own. The skill shows you its plan and runs nothing until you approve it:

1. If `uv` is missing, it installs it from the [uv install guide](https://docs.astral.sh/uv/getting-started/installation/).
2. It runs `uvx --with dlt==1.33.0 dlthub-init@0.4.0`, with versions pinned. It downloads `dlthub-init` and dlt from PyPI, writes `.dlt/`, `pyproject.toml` (merged when it exists) and `.gitignore`, and installs the dependencies with `uv sync`. It sends usage telemetry; ask the skill to add `--no-telemetry` to turn it off.
3. It downloads the `init` toolkit from this repository on GitHub, with its skills, rules and the workspace MCP server.
4. It continues with your task and installs the toolkit for it with `dlthub ai toolkit install`.

The skill reads files in your project to check what is installed. It does not upload them.

**The workspace MCP server**, `dlt-workspace-mcp`, is part of the dltHub workspace, not of the plugin. It needs the workspace, so the plugin does not declare it: declared in the plugin, it would start in every project. The setup adds it to the MCP config of your coding assistant, for example `.mcp.json` in Claude Code. It lets your coding assistant inspect pipelines and their data, manage secrets without showing their values, and list the dltHub toolkits. Your coding assistant may ask you to approve it before it starts.

## How to use it

In Claude Code 2.1.275 or later:

```
/plugin install dlthub-setup --marketplace dlt-hub/dlthub-ai-harness
```

In older versions:

```
/plugin marketplace add dlt-hub/dlthub-ai-harness
/plugin install dlthub-setup@dlthub-ai-harness
```

Then say what you want to do with dlt, for example "Set up dlthub" or "Use dlt to load data from the Stripe API into DuckDB". You can also run `/setup-dlthub-workspace -- <task>`. After the setup, reload your coding assistant as the skill tells you.

## Requirements

- macOS, Linux or Windows, with internet access.
- A project folder: empty, or an existing project.

## Documentation and support

Documentation: https://dlthub.com/docs/hub/ai-harness/introduction · Support: https://dlthub.com/contact · Privacy: https://dlthub.com/privacy-policy · Terms: https://dlthub.com/terms

## License

Apache License 2.0. See `LICENSE`.
