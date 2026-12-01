# Advanced Deployment Patterns

Follow-up jobs, intervals and freshness checks are in the docs:
https://dlthub.com/docs/hub/pipeline-operations/triggers.md. The kinds of jobs (`@run.job`, `@run.interactive`)
are in the (`define-and-debug-jobs-locally`) skill (local-workspace toolkit), refresh runs in its
`refresh-runs.md`.

## Background agents

An installed agent definition becomes a job by naming it:

```python
from dlt.hub import run

inspector = run.agent(
    "dlthub-platform:job-inspector",
    # `ingest` is a tag this workspace puts on its own jobs
    trigger="job.fail:tag:ingest",
)
```

The job is named after the definition (`job_inspector`), and every argument overrides the
matching `defaults` in the `AGENT.md`. `access`, `tools`, `skills` and `rules` replace the lists
of the `AGENT.md` as a whole: pass every axis and every skill the agent still needs, or leave the
argument out to keep the definition's list. Docs:
https://dlthub.com/docs/hub/agents.md#customize-an-existing-agent

An agent folder can ship an `agent.py`, which dlt runs around the loop of a job that references
the agent: `validate_input(inputs)` before it and `validate_output(output)` after it. A decorated
function owns its own run and the module never reaches it. The inspector's
`agent.py` writes every run id and job ref in its summary as a link to its web UI page, labelled
with the run number. The reference fails when
`<agent folder>/dlthub/agents/dlthub-platform/job-inspector/` is missing (`.claude/`, `.cursor/`,
`.agents/` or `.cortex/`), which means the toolkit is not installed in the workspace.

**An agent job never gets `prod`.** Declare no profile on it, and keep `write` out of `access.data` in its agent
definition. The deployment then gives it `no-access`, the profile without data access, or `access` when it declares
`data: read`. Another environment needs a profile without data access of its own:
`dlthub profile add <env>-none --access none --environment <env>`. The agent's `access` block decides which tools the
model is offered; the profile decides which credentials the job process holds. Work that needs production write
credentials belongs in a pipeline or a plain job that a person wrote.

### Let the inspector read pipeline data

As shipped, `job-inspector` reads run records, logs, job definitions, telemetry and the workspace code, and no data.
It lists the tools that restore a pipeline and read its state and rows, and they serve nothing until the agent job
grants `data: read`. Grant it when a failure often turns on what the destination holds: a cursor that stopped, a
pending package, a table's schema. The inspector then restores the failed run's pipeline on its own profile and reads
it, never writes.

Pass `access` to the agent job. It replaces the whole block of the definition, so name every axis:

```python
from dlt.hub import run

inspector = run.agent(
    "dlthub-platform:job-inspector",
    trigger="job.fail:tag:ingest",
    access={"local": ["read"], "context": ["read"], "data": ["read"]},
)
```

The definition keeps its system prompt, its output and its `agent.py`, so the summary keeps its links. `data: read`
puts the job on the `access` profile: give `access` settings files with read-only credentials for the destination
first (`configure-job-profiles`). Without them the job falls back to `prod` and deploy only warns.

### Model and credentials

A shipped definition names no model, so the workspace sets one for every agent job it runs. Ask
the user which way they keep it: in the settings files, or as workspace variables. Use one, not
both: a key in both places makes local and deployed runs use different keys.

**In the settings files.** The model and its key are configuration, in the `[agent]` section that
every agent job reads (`[jobs.<section>.<job>.agent]` for one job):

```toml
# .dlt/config.toml
[agent]
model = "anthropic:claude-sonnet-5"
# Azure: model = "azure:<deployment name>", with api_url and api_version beside it
```

```toml
# .dlt/secrets.toml
[agent]
api_key = "<paste-your-api-key-here>"
```

- Write the key as a placeholder with (`setup-secrets`) and let the user paste it into the file.
  Never put the key in a command, an `export` or a tool call, and never read it back.
- Use the shared `.dlt/secrets.toml`, not a profile's file: an agent job without `data` runs on
  `no-access`, which reads only the shared files. The shared files deploy with every environment,
  and a local run reads the same key.
- `model`, `api_key`, `api_url` and `api_version` are one set: set the model and its key together.

**As workspace variables**, often more convenient for a person: set once from a terminal, and every
agent job of the workspace deployment gets them. They override the settings files on the runner:

| Variable | Anthropic | Azure OpenAI |
|---|---|---|
| `AGENT__MODEL` | `anthropic:claude-sonnet-5` | `azure:<deployment name>` |
| `AGENT__API_KEY` | the Anthropic key | the Azure key |
| `AGENT__API_URL` | unset | `https://<resource>.openai.azure.com` |
| `AGENT__API_VERSION` | unset | the api-version your deployment serves |

```bash
dlthub variable set AGENT__MODEL --value 'anthropic:claude-sonnet-5' --plain --workspace
dlthub variable set AGENT__API_KEY --secret --workspace   # the user runs it and types the key
```

- You may run the plain ones. The secret one is the user's: give them the command, never pipe or
  pass the key yourself. Without `--value` it prompts, so the key stays out of the shell history.
- A local run gets the plain variables, not the secret ones. For a local run the user exports
  `AGENT__API_KEY` in their own terminal; you never do.

Pick a model at least as capable as Claude Sonnet 5: `anthropic:claude-sonnet-5` (`sonnet`),
`openai:gpt-5.4-mini` (`gpt-mini`), `google:gemini-3.5-flash` (`gemini`), or your own Azure
deployment. Step up to `opus`, `gpt` or `gemini-pro` when a smaller model falls short.
`run.agent` takes `model=` too, and configuration outranks it, so keep the model in
`.dlt/config.toml` and leave it out of the deployment code.

Reference: https://dlthub.com/docs/hub/agents/agent-definitions.md#model-and-credentials

The options of a job, dependency groups, timeouts, instance size and timezone, are in the docs:
https://dlthub.com/docs/hub/pipeline-operations/job-configuration.md. A change of instance size or timeout needs
the user's yes: (`size-job-instance`).
