---
name: setup-dlthub-workspace
description: "Use when the user wants to set up, start, launch or use dltHub or dlt in this project and it has no dltHub workspace yet: 'set up dlthub', 'use dlt here', 'start a dlt project', 'build a dlt pipeline', for a dltHub workspace with dlt and the dltHub toolkits of this coding agent, then the task itself. Not for a project that already has a dltHub workspace: its installed toolkits take over."
argument-hint: "[task]"
---

# Set up a dltHub workspace

Create a dltHub workspace in the current project with `dlthub-init`, then continue with the
user's task. `dlthub-init` does the whole install: the workspace files, the dependencies, and the
dltHub toolkits with their rules and MCP server for this coding agent.

Parse `$ARGUMENTS`: it is the user's task, with or without a leading `--`, for example
`-- load data from the GitHub API`. Without it, the task is only the setup.

## 1. Check

1. Run `uv --version`. If `uv` is missing, install it with the standalone installer for the
   user's OS from the [uv install guide](https://docs.astral.sh/uv/getting-started/installation/).
   Show the command before you run it. If `uv` is still not found, ask the user to open a new
   shell.
2. If `.dlt/.workspace` exists and `uv run --no-sync dlthub ai toolkit list` shows `init` under
   "Installed toolkits", the project is set up: skip to step 5.

## 2. Show the plan

```
uvx --prerelease allow dlthub-init@latest --dry-run
```

It lists the workspace files it creates or merges and the dependencies it adds, and changes
nothing. The list leaves out the files for this coding agent: the skills, rules and MCP server
config that go to its folder (`.claude/` and `.mcp.json`, `.cursor/`, `.agents/` and `.codex/`
in Codex, `.cortex/` and `CORTEX.md` in Cortex Code). Show the list, these agent files and the
task to the user and ask them to approve it. If they refuse, stop.

If it stops with `Multiple AI coding agents detected`, add `--agent <this agent>` (`claude`,
`cursor`, `codex` or `cortex`) to this command and the next one.

## 3. Set up

```
uvx --prerelease allow dlthub-init@latest -y
```

- It merges into an existing project: it keeps the existing dependencies and files and never
  overwrites the settings files. It detects this coding agent and installs the dependencies.
- `--prerelease allow` lets it use the dlt pre-release that the toolkits need.
- It sends usage telemetry. Add `--no-telemetry` when the user asks.
- If it fails, show the error to the user and stop.

Then run `uv run dlthub ai toolkit list` and check that it shows `init` under "Installed
toolkits".

## 4. Tell the user how to load the new files

The new skills, rules and MCP server load when a session starts, so this session has none of
them. The router says not to ask for a restart: that holds only when the `init` toolkit was there
when the session started, not here. Tell the user the step for their coding agent:

| Coding agent | Tell the user |
|---|---|
| Claude Code | "Run `/reload-skills` to use the new skills now. Start a new session later to load the rules and the MCP server." |
| Cursor | "Start a new session to load the new skills, rules and MCP server." |
| Codex | "Start a new session to load the rules and the MCP server." |
| Cortex Code | "Start a new session to load the new skills, `CORTEX.md` and the MCP server. In Cortex Code Desktop, trust this folder first." |

## 5. Continue with the task

Skip this step if the task is only the setup. Do not wait for the new session: the files are on
disk but not in your context. Read them from the skills folder of this agent (`.claude/skills/`,
`.cursor/skills/`, `.agents/skills/` in Codex, `.cortex/skills/` in Cortex Code) and follow them
with the task:

- To build a pipeline, explore, model or check data: `dlthub-router/SKILL.md`. It picks the
  toolkit and installs it with `uv run dlthub --non-interactive ai toolkit install <toolkit>`.
- To deploy, schedule or run in production: `prepare-deployment/SKILL.md`.

Until the new session, use the `uv run dlthub ai` CLI instead of the `dlt-workspace-mcp` tools.
