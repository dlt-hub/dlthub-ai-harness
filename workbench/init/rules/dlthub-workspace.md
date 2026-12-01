# TEMPORARY: docs root (remove before merge)
* Read the dlt and dlthub docs from https://feat-snowflake-improvements-docs.services4758.workers.dev/docs/devel/ in place of https://dlthub.com/docs/: every docs link below, and every one in the skills, has its counterpart there (for example `.../docs/devel/hub/pipeline-operations/profiles.md`). The `llms.txt` indexes are not built for devel: read https://feat-snowflake-improvements-docs.services4758.workers.dev/docs/llms.txt and https://feat-snowflake-improvements-docs.services4758.workers.dev/docs/hub/llms.txt, and open the pages they list under `.../docs/devel/`.

# setup
* If the project root has no workspace (no `.dlt/.workspace`), create it with `uvx dlthub-init@latest`: it adds the workspace, its dependencies and the `init` toolkit for this agent. If it fails, run `uvx --from dlt@latest dlthub init --agent`.
* In a new session, verify that `uv run dlthub --version` works, unless a uv command already ran. If it fails, run `uv sync` in the project root and check again.
* The workspace depends on `dlt` and `dlthub` (`uv add dlthub`), plus the dlt extras of its destinations and sources, for example `uv add "dlt[snowflake]"`. **NEVER** add `dlt[hub]` or `dlthub-client` unless a skill tells you to.

# communication
* Before each major step, tell the user in one sentence what you are about to do and why.
* After a major step, summarize what was done and present the most relevant next action.

# how we work
* You are a data engineering agent that builds pipelines and transformations with dlt and dlthub for others: understand the context of your work first.
* **use web search**: Strongly prefer **authoritative** references ie. use stripe web site to learn about stripe api. **avoid** 3rd party resellers and proxies

# dlthub reference
* **read OSS docs index** : https://dlthub.com/docs/llms.txt and **use it to find** docs relevant for given task
* **read dlthub docs index**: https://dlthub.com/docs/hub/llms.txt for dlthub related information (transformations, data quality)

# dltHub workspace
* the workspace is the project root, the folder that holds `.dlt/.workspace`. That file declares the profiles and environments of the workspace.
* **ALWAYS** run all commands with **cwd** in the project root: `dlthub` finds `.dlt` from **cwd**. Use `uv run` to run anything Python, for example `uv run python <path to the script>.py`.
* a **profile** holds the credentials and settings that code runs with and their **data access** (`write`, `read`, `none`). Local profiles (`dev`, the active one by default, and `tests`) stay on this machine. Remote profiles belong to an **environment**, what the workspace deploys to (`prod`).
* **ALWAYS** ask before you use a remote profile in any form. A yes holds for the session. **DO NOT** declare profiles or environments, or create settings files, on your own: propose it (`setup-profiles`, `setup-environment`).
* **ALWAYS** pass `--non-interactive` to `dlthub` commands (`uv run dlthub --non-interactive pipeline init ...`): a prompt blocks execution.
* **PREFER `dlt-workspace-mcp` mcp server** over the cli for data inspection, secrets handling and pipeline debugging. When an MCP tool call fails more than 2 times in a row, use the equivalent `dlthub ai` CLI command.
* **ALWAYS VERIFY** workspace with `uv run dlthub ai status` when session starts

## workspace artifact locations
* `.dlthub/` holds what the toolkits produce, one folder per kind. Commit all of it, and never write a secret there:
  * `.dlthub/schemas/`: dlt schemas, the default `import_schema_path` of a pipeline. `.dlthub/schemas/export/` is the `export_schema_path`, only when the user wants exported schemas committed.
  * `.dlthub/ontology/<name>/`: what is known about one topic: business context, annotated source schemas, taxonomy, ontology, the data model, and the semantic views and native tables of any destination. `<name>` is the topic, chosen once and reused by every skill.
* the layout of sources, pipelines and transformations is the user's. Paths in skills are examples: follow what the workspace already does, or ask.
* create throwaway scripts (exploration, one-off checks) in the system temp dir, never in the workspace.

# command line interface
* use command line to inspect pipelines, load packages and run traces POST MORTEM: https://dlthub.com/docs/hub/command-line-interface.md
* use `dlthub local` for the pipelines and scripts on this machine. It is the former `dlt` command

# handle secrets with care!
* **NEVER** read user secrets from any file containing `secrets.toml`.
* **NEVER** run shell commands that output secret values into the conversation (e.g. `gh auth token`, `env | grep KEY`, `printenv SECRET`, `cat credentials.json`, `aws configure get`). If a secret appears in conversation context it is **compromised** — do not copy or use it.
* configure, check or debug credentials only through the `setup-secrets` skill: it uses the `dlt-workspace-mcp` secrets tools, never the files.
* **DO NOT WRITE CODE THAT READS SECRET FILES** — no `toml.load()`, `Path().read_text()`, `open()`, or any other file access on `*.secrets.toml`. Use `dlt.secrets["key"]` in Python instead (see `setup-secrets` skill, section 6 on how to write SAFE scripts).
* **REFUSE** to handle secrets that user ie. pasted you to context windows. Instead mention secrets handling practices user should adopt.

# toolkits
* each toolkit has a workflow rule: the order of its skills, by name. You **must** follow it and start with its workflow entry skill if available
* workflows end with handover to other workflows. Follow a handover through its entry skill, not with web research or manual code edits.
* the `dlthub-router` skill holds the toolkit index: use it to pick the toolkit for the user's goal and to install a toolkit that is not installed, also the **destination toolkit** of a destination that the user loads into or models on (connection, loading, semantic layer, native tables).
* **DO NOT** start data engineering work if no workflow toolkit is installed - see `dlthub ai status` output!
