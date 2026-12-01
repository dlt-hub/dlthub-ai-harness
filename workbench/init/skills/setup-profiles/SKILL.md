---
name: setup-profiles
description: "Use when a task needs another profile than the active one, a profile has no settings files, or the user asks which profile is active, to run or inspect with tests or prod, or to add a profile, for work with the profiles of a workspace in the CLI and the MCP tools. Not for deciding which profile a job runs with (configure-job-profiles) or for another environment such as staging (setup-environment)."
---

# Profiles

**Read first**: https://dlthub.com/docs/hub/pipeline-operations/profiles.md. It explains profiles, data access and
environments. This skill says what to do and what to ask.

## Blockers

- **A remote profile needs a yes.** Ask before you use one in any form: as the active profile, with `--profile`, as
  `profile` of an MCP tool, or in a script. The yes for a profile holds for the rest of the session.
- **Propose, then declare.** With `--non-interactive`, `dlthub profile add` does not ask. Show what you will
  declare and which files it creates, and get a yes first.
- **Keep `prod`.** Never rename or remove the profiles `prod`, `access` and `no-access`.

## What a new workspace has

Five declared profiles (`dev` and `tests` are local; `prod`, `access` and `no-access` are in the environment `prod`),
no settings files for any of them, and `dev` as the active profile. Add only what the task needs.

An environment is what the workspace deploys to, and its remote profiles deploy with it. Another environment,
staging for example, is the work of (`setup-environment`).

## 1. Check what a run uses

`list_profiles`, or `dlthub profile list`, shows the declared profiles, which one is active and which have settings
files. When the active profile is a remote one that you did not set in this session, say so and ask before you run
anything: an active profile holds across sessions. `dlthub ai status` names the active profile and warns when it is
a remote one.

## 2. Local run or read with another profile

Name the profile on the call and leave the active profile as it is. The docs give the order in which dlt picks
a [profile](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#select-a-profile).

- a local command: `--profile <name>` after the command, for example
  `dlthub local pipeline trace <pipeline> --profile tests`
- an MCP tool: the `profile` argument

A remote profile works the same way, after a yes: `prod` or `access`, for example, to troubleshoot a remote run.
A remote run, or a read from the remote workspace, takes an environment and not a profile: (`setup-environment`),
step 7.

Make a profile active (`dlthub local profile use <name>`) only when the user asks for it. When the work is done, make
`dev` active again.

## 3. Give a profile its settings files

`dlthub profile add <name>` on a declared profile creates the settings files that are missing and changes nothing
else. Then put the credentials in its secrets file with (`setup-secrets`), with that file as `path`, and settings
such as `destination_type` in its config file. When the destination has a destination toolkit, its connection skill
sets it up; offer the toolkit when it is not installed (`dlthub-router`).

Done when `list_profiles` shows the profile as configured.

## 4. Add a profile

First check that a declared profile does not fit already: `access` for jobs that read, `no-access` for jobs without
data access. Add one only for a job that needs credentials of its own: `dlthub profile add <name> --access read`.
`--environment <env>` puts it in another environment, `--local` makes it a local profile.

Done when `dlthub profile list` shows it in the right environment with the right data access.

## 5. Change anything else

The default profile of a data access, a rename, a removal: edit `.dlt/.workspace` as
[edit the workspace file](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#edit-the-workspace-file) says.
Show the change first. Then run `dlthub profile list`: dlt validates the file and names what to fix.

## Handovers

- Which profile a job runs with, and the split between dev and production: (`configure-job-profiles`).
- Another environment, remote runs and the remote workspace: (`setup-environment`).
- Credentials: (`setup-secrets`).
