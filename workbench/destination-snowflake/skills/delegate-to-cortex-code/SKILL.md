---
name: delegate-to-cortex-code
description: "Use when a Snowflake task needs the Snowflake internals and this agent is not Cortex Code: what the account holds (lineage, object history, who queries what), Cortex Sense, Business Ontology terms, questions to a semantic view through Cortex Analyst, the refresh history of dynamic tables, warehouse sizing, for a handover of the task to Cortex Code as a subagent (cortex exec)."
---

# Hand a Snowflake task to Cortex Code

Cortex Code (`cortex`) is Snowflake's coding agent. Here it runs as a subagent: it gets a brief, works with its own
tools and bundled skills, and you go on with its answer in this session.

## Blockers

- **You are Cortex Code? Skip this skill.** Do the task yourself, with your bundled skills and the SQL tool.
- **The handover needs a yes.** Say in one or two lines what goes to Cortex Code and why.
- **Read-only, unless the user allows writes for this task**: an object, a comment, a Business Ontology term.
- **Never read** a secrets file, `connections.toml` or a key file. Ask the user for the name of the connection.

## 1. Check what Cortex Code has

```sh
cortex --version
cortex mcp list
```

- No `cortex`: tell the user how to install it
  (https://docs.snowflake.com/en/user-guide/cortex-code/cortex-code-cli) and go on without the handover.
- `dlt-workspace-mcp` is in the list: Cortex Code can use the tools of the workspace. Not in the list: the brief
  names the `dlthub` commands instead.

## 2. Write the brief

Write it to a file in the system temp dir. Cortex Code sees nothing of this session, and the workspace may have no
`CORTEX.md` with the dltHub rules, so the brief carries all of it:

- **Task**: one paragraph, the outcome that you need.
- **Context**: the workspace path, the files to read (for example `CDM.dbml`, `ontology.md` and
  `destination-context.md` in `.dlthub/ontology/<name>/`), the database, schema and tables, and what this session
  found already.
- **Tools**: the bundled skill that fits, for example `$cortex-sense`, `$business-ontology` or
  `$query-semantic-view`. The tools of `dlt-workspace-mcp` that it may call, by name, or the `dlthub` commands.
- **Rules**:
  - never read a `secrets.toml` file, `connections.toml` or a key file;
  - run commands from the workspace root, Python with `uv run`, and `dlthub` with `--non-interactive`;
  - SQL only reads, unless the user allowed writes. Start every statement with its upper-case keyword (`SELECT`,
    `SHOW`, `DESCRIBE`): the permission rules match it;
  - write files only where the brief says.
- **Answer**: what to return, in markdown sections: the findings, the SQL that it ran or proposes, the files that it
  wrote, open questions.

## 3. Run it

```sh
cortex exec --file <brief> -c <connection> -w <workspace> \
  --allowed "read,skill,sql(SELECT:*),sql(SHOW:*),sql(DESCRIBE:*)" \
  --max-turns 30 --no-history -o <answer file>
```

`--allowed` blocks every tool call that it does not match. A rule is a tool type, alone or with a prefix:
`sql(SELECT:*)` allows the statements that start with `SELECT `, case-sensitive.

| The task needs | Add to `--allowed` |
|---|---|
| the tools of `dlt-workspace-mcp` | `mcp`. It allows every tool of every MCP server, also the ones that write secrets: name the tools in the brief |
| files written | `write,edit`. Without `edit`, Cortex Code cannot fix a file that it wrote |
| SQL that writes | `sql`, only after the user's yes |

- Never use `--bypass` without the user's yes.
- When the answer says that a tool was blocked, show the user which one and ask whether to allow it in a second run.
- A long task takes minutes: run it in the background when you can, and tell the user.

## 4. Use the answer

Read the answer file and check its claims against the files and the account where you can. Show the user a short
summary: what it found, what it changed, the SQL that it proposes. Then go on with the skill that needed the
handover. A write that Cortex Code proposes but did not run needs the user's yes, like any other write.
