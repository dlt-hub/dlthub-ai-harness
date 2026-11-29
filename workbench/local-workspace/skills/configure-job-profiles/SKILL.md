---
name: configure-job-profiles
description: "Use when pipelines and jobs need different credentials, settings or data access: DuckDB locally and a warehouse in production, read-only or no data access for a notebook or an agent job, a job with credentials of its own, for the decision which profile each job runs with. Not for adding or switching a profile (setup-profiles) or another environment such as staging (setup-environment)."
---

# Profiles for jobs

**Read first**: [how a job gets its profile](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#how-a-job-gets-its-profile)
and [how to use profiles and environments](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#how-to-use-profiles-and-environments).
They have the files and the code. This skill says what to decide and what to ask. The operations on profiles are in
(`setup-profiles`).

## Blockers

- A remote profile needs a yes, as the workspace rule says.
- **NEVER** give an agent job write data access. Work that needs production write credentials is a pipeline or a
  plain job.
- **STOP** and show the plan before you change code, settings or `.dlt/.workspace`.

## 1. Look first

- `dlthub profile list`: the profiles of each environment, the default of each data access, and which profiles have
  settings files.
- `dlthub local info --show-manifest --profile prod`, after a yes for `prod`: the manifest of the environment `prod`.
  Each job in it has the profile that a deployment gives it, and dlt warns about each job that gets more data access
  than it declares. For another environment, name one of its profiles. A strict environment fails here and names
  the profile to add. Docs: [check which profile each job gets](https://dlthub.com/docs/hub/pipeline-operations/profiles.md#check-which-profile-each-job-gets).

Say which profile each job gets, and which jobs the warnings name.

## 2. Split dev and production

Ask where the data loads in production. Then:

1. Name the destination in every pipeline and notebook, so each profile can say what the name means. When a pipeline
   names a destination type, propose the change first.
2. Keep what the user develops on in `dev`. Define the production destination in `prod`. When it has a destination
   toolkit, use it for the connection, and offer it when it is not installed (`dlthub-router`).
3. Move what differs between the profiles, a load limit for example, from the code to the settings of each profile.

Done when `uv run python <skill folder>/check_destination.py prod <destination> [dataset_name]` prints
`Connection OK` ([check_destination.py](check_destination.py)). It connects and writes nothing.

## 3. Limit data access

Ask who may read production data, and whether a job only reads. Decide for each job:

- a notebook or a dashboard: `access`, with read-only credentials
- a batch job that only reads: read data access declared on the job, so it gets `access` and not `prod`
- an agent job: no data access, so it holds no data credentials. Read data access only when it must read data
- a job that must not share `access`: a profile of its own, declared on the job

The user makes the role or the token read-only at the destination. dlt never checks what a credential can do.

Done when the manifest command of step 1 prints no warning about data access.

## Handovers

- Tests on the `tests` profile: (`test-jobs-locally`).
- Another environment, staging for example, with profiles and jobs of its own: (`setup-environment`).
- Who reads production data, and a strict environment: (`harden-workspace`).
- Deploy, and work with the remote workspace: the platform toolkit.
