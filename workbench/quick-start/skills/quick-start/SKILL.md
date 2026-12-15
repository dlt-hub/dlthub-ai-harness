---
name: quick-start
description: "Use when the user wants a guided tour or a demo of the harness end to end, from ingestion to a dashboard: 'show me a demo', 'take me through the full workflow', 'walk me through ingestion to visualization', 'give me a quick start', 'I want to try everything end-to-end', for a guided path through the toolkits at the depth the user picks. Not for what is available or where to start (dlthub-router)."
argument-hint: "[data-source] [path]"
---

# Quick Start

Guide the user from zero to a deployed, production-ready pipeline in a few prompts. The first runs load a sample: one
page into a fresh dataset. The path removes the sample before anything deploys (`adjust-endpoint`, then
`prepare-deployment`), so the deployed pipeline loads all the data.

**Reference**: [the toolkits of the development cycle](https://dlthub.com/docs/hub/ai-harness/toolkits.md#the-development-cycle)

Parse `$ARGUMENTS`:
- `data-source` (optional): what the user wants to extract data from
- `path` (optional): one of `production` (default), `discover`, `inspect`, `cdm`

## Step 1 — Check workspace status

Run `uv run dlthub ai status`.

- If everything is set up: continue to Step 2.
- If prerequisites are missing (no workspace, MCP not connected, missing dependencies): briefly tell the user what is missing in one line, then set it up **in place**.
  - **Preferred — run `uvx dlthub-init@latest` yourself.** It is non-interactive and AI-aware, so an agent can run it directly — **this is also how you set up a clean new dlthub project** (`uvx dlthub-init@latest <dir>` scaffolds into a new directory). It scaffolds a dlthub workspace with AI support, collision-safe, in one step.
  - **Fallback (if `dlthub-init` is unavailable or errors)** — run `uvx --from dlt@latest dlthub init --agent`: it creates the workspace, adds its dependencies and sets up AI support for this agent.

  Wait for completion, then re-check status before continuing to Step 2.

## Step 2 — Present capability index and ask one question

If `$ARGUMENTS` already has both source and path, skip to Step 3.

If the user has mentioned an existing pipeline (has data already loaded), route directly:
- wants to explore or visualize → invoke `explore-data`
- wants to model or transform → invoke `annotate-sources`
- wants to deploy → invoke `prepare-deployment`

Otherwise, show the capability table and depth menu, then ask: **"What do you want to extract data from?"**

```
INGEST     → REST API pipelines (find-source → create → debug → harden → validate)
EXPLORE    → Marimo dashboards (explore-data → build-notebook)
TRANSFORM  → Canonical data model — Kimball (annotate-sources → create-ontology → generate-cdm → create-transformation)
DEPLOY     → run the jobs on a schedule, with the platform toolkit of your platform

Pick a depth (default is Production):
  [1] Production  — ingest + harden + validate + deploy + visualize  ← default
  [2] Full CDM    — ingest + harden + validate + model + transform + deploy + visualize (~8 steps)
  [3] Inspect     — ingest + harden + validate + visualize (no deploy)
  [4] Discover    — ingest (demo only, leaves dev artifacts; explicit opt-in)

What do you want to extract data from?
```

**Default routing rule**: if the user answers with just a source name, or names a source without picking a depth, route to **Production**. Pick another path **only** if the user explicitly names it (e.g. "just a quick demo", "discover path", "skip deploy", "I just want to see the data", "no need to deploy", "Full CDM").

## Step 3 — Confirm path and hand off

Announce the step sequence for the chosen path, then invoke `find-source` with the source name.

| Path | Sequence |
|---|---|
| **Production** (default) | find-source → create-rest-api-pipeline → debug-pipeline → **adjust-endpoint** → validate-data → deploy (platform toolkit) → explore-data → build-notebook |
| Full CDM | find-source → create-rest-api-pipeline → debug-pipeline → **adjust-endpoint** → validate-data → annotate-sources → create-ontology → generate-cdm → create-transformation → deploy (platform toolkit) → explore-data → build-notebook |
| Inspect | find-source → create-rest-api-pipeline → debug-pipeline → **adjust-endpoint** → validate-data → explore-data → build-notebook |
| Discover (demo only) | find-source → create-rest-api-pipeline → debug-pipeline → explore-data → build-notebook |

**deploy (platform toolkit)** starts at `prepare-deployment` and goes on with the workflow of the platform toolkit, to the first job run. When no platform toolkit is installed, `prepare-deployment` asks the router for one: it installs the default platform toolkit, unless the user asks for another one.

**Why every non-Discover path includes `adjust-endpoint`**: `create-rest-api-pipeline` sets two debug settings for fast iteration: `dev_mode=True` (a fresh dataset on every run) and `.add_limit(1)` (one page). It loads one endpoint, with no explicit paginator and no incremental loading. `adjust-endpoint` sets the paginators, removes `.add_limit()` and adds incremental loading, before validation and exploration. `dev_mode=True` stays for `validate-data`: `prepare-deployment` removes it before deploy. Skipping `adjust-endpoint` deploys a sample loader, not a real pipeline.

Announce the path name and sequence to orient the user, then immediately invoke `find-source` with the source name as its argument. The path name is for user expectations only — it does NOT change `find-source`'s behaviour. Downstream toolkit `workflow.md` rules handle subsequent steps.

**Production path hardening checklist** (the skills named below do it; state it when you announce the path so the user knows the sample run will get hardened):
- `adjust-endpoint`: set an explicit paginator on every resource (e.g. `header_link` for GitHub, `json_link` / `offset` / `page_number` elsewhere), then remove `.add_limit(1)`
- `adjust-endpoint`: add incremental loading on resources that support it
- `prepare-deployment`: remove `dev_mode=True` and any dev limit left in the code

## What NOT to do

- Do not re-explain downstream skills after handing off
- Do not run `dlthub pipeline init` or create any files yourself
- Do not ask more than one question before routing
- Do not re-invoke this skill after handing off to `find-source`
