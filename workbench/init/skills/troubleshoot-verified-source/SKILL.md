---
name: troubleshoot-verified-source
description: "Use when a pipeline built on a verified source fails or loads wrong or missing data: an exception from the code in the source folder, a resource that returns no rows, throttling or paging errors of its API, or the user asks if a problem of the source is known, for the cause from the maintenance notes of the source and its fix. Not for a failure in normalize or load (troubleshoot-pipeline-run)."
argument-hint: "[pipeline-name] [issue]"
---

# Troubleshoot a verified source

**Read first**
- The docs page of the source: setup, credentials, resources and arguments. `<source>/README.md` links it in its
  first lines.
- The maintenance notes in `<source>/README.md`. **Maintenance & Troubleshooting** (**Operations** in older copies)
  lists limits, quirks, failures and their workarounds.
- The notes of the newest version, upstream: `https://raw.githubusercontent.com/dlt-hub/verified-sources/master/sources/<source>/README.md`

A verified source is code in its own `<source>/` folder, recorded in `.dlt/.sources`. Its notes come before its code:
most failures are a known limit of the system that it reads, a wrong argument, or a bug that a newer version fixed.

Parse `$ARGUMENTS`: `pipeline-name` and, after `--`, the `issue`. Both are optional. Ask when the pipeline is not
clear from the session.

## Blockers

- **Do not patch `<source>/` before steps 2 to 4.** A modification has to be merged at every later update of the
  source, and the fix may exist already.
- **A drop, a reload or a `refresh` needs a yes.** So does a remote profile.
- **Post nothing upstream.** Draft the issue, and the user files it.

## 1. Place the failure

- **The copy.** `uv run dlthub local info` lists it under `Installed verified sources:` with its version, which
  `<source>/version.py` holds. A copy that shows a commit and a date in place of a version has no maintenance
  notes: use the notes upstream and the docs page.
- **The step and the resource.** `uv run dlthub local pipeline trace <pipeline_name>` names both. Then read the
  traceback:
  - a frame in `<source>/` → the source, or the system that it reads: steps 2 to 4
  - an exception before the run starts, such as an unexpected argument or a missing config value → step 3
  - normalize or load → (`troubleshoot-pipeline-run`)
- **Wrong or missing data without an exception.** Note the resource, its arguments and the rows that the user expects.

(`troubleshoot-pipeline-run`) says how to raise the log level and how to read the last run.

## 2. Search the maintenance notes

Search **Maintenance & Troubleshooting** for the exception, the error message, the resource, the argument and the
backend. Apply the workaround in the pipeline script or the config, not in `<source>/`.

## 3. Check the usage against the docs page

Check the arguments and their defaults, the config sections, and the rights that the credentials need in the system
that the source reads. A wrong argument or a missing config key is a common cause. Credentials go through
(`setup-secrets`).

## 4. Check whether a newer version has the fix

`uv run dlthub --non-interactive pipeline update -l <source>` says whether a newer version is out:

- `(update available)`: read the **Changelog** upstream, the entries above the installed version. When a **fixed**
  bullet matches, propose the update with (`create-and-update-verified-source`).
- `(not in repository)`: the source was removed or renamed upstream. Tell the user.

## 5. Check the copy for modifications

Run `git diff -- <source>/` and `git log -- <source>/`, or ask the user. A modification can be the cause.

To run the source without the modifications, get a yes and commit the workspace first. Then
`uv run dlthub --non-interactive pipeline update <source> --reinstall --branch <last_commit_sha>` puts the files
back as init copied them. `last_commit_sha` of the source is in `.dlt/.sources`. Files that the user added stay.
`git restore <source>/` brings the modifications back.

## 6. No cause found

Then it is a bug of the source, or the system that it reads changed.

- Reproduce it with one resource and a small limit.
- Work around it in the pipeline script: another argument, a filter, fewer resources.
- Draft an issue for https://github.com/dlt-hub/verified-sources with the version, the traceback and the
  reproduction. Leave out credentials and the user's data.

Done when the run loads, and the user knows what fixed it and whether an update of the source is still due.

## Handovers

- A failure in normalize or load, a pending package or a missing column → (`troubleshoot-pipeline-run`).
- The backend changed (`python` ↔ `pyarrow`) on a pipeline that already loaded data → (`troubleshoot-pipeline-run`),
  **Switching between Python objects and Arrow** in its `schema-and-types.md`.
- An update of the source → (`create-and-update-verified-source`).
- Credentials → (`setup-secrets`).
