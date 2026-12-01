---
name: create-and-update-verified-source
description: "Use when the user asks which verified sources exist, wants to add one, asks if a newer version is out or wants to update one, `pipeline init` says 'is already in your project', or `pipeline update` reports a CONFLICT with the newest version, for an added source and an update that keeps modifications and incremental loading. Not for a source that fails on a run (troubleshoot-verified-source)."
argument-hint: "[source] [destination]"
---

# Add and update a verified source

**Read first**
- Verified sources and their docs pages: https://dlthub.com/docs/dlt-ecosystem/verified-sources.md
- Update verified source: https://dlthub.com/docs/hub/ingestion/init.md#update-verified-source
- `dlthub pipeline init` and `dlthub pipeline update`:
  https://dlthub.com/docs/hub/command-line-interface.md#dlthub-pipeline-init
- The docs page of the source, and the maintenance notes in `<source>/README.md`: its **Changelog** is the upgrade
  log, **Maintenance & Troubleshooting** has the limits and quirks.

A verified source is code that init copies into the workspace: a `<source>/` folder, an example script and a record
in `.dlt/.sources`. The copy is the user's code. An upgrade of dlt does not change it.

Two words for two steps. You **update** verified source to get the newest version of its files. When its version
changed, you then **upgrade** each pipeline by the **Upgrade** lines of the Changelog.

Parse `$ARGUMENTS`: `source` and `destination`, both optional. Ask for what is missing.

## Blockers

- **An update needs a yes.** It rewrites the source code, and the upgrade can change tables and restart loads. Show
  the answers of step 4 first.
- **A way back first.** Ask the user to commit the workspace before an update: `git diff -- <source>/` then shows
  what the update changed and what dlt merged, and `git restore` takes it back. Without git, copy `<source>/` and
  `.dlt/.sources` aside.
- **Never lose modifications.** `--on-conflict keep-incoming` and `--reinstall` drop what the user changed in the
  source. Run them only after a yes, and only when the way back holds the files. Do not edit `.dlt/.sources`.
- **A modification in `<source>/` has a price.** dlt merges it with the incoming changes at every update. Where
  both changed the same lines, the file is a conflict that you merge by hand (step 6). Prefer the pipeline script.
  When the user wants the change in the source, the README says where to extend it, or propose a pull request to
  https://github.com/dlt-hub/verified-sources.

## 1. List the sources

- **What you can add**: `uv run dlthub --non-interactive pipeline init --list-sources` lists the core sources and
  the verified sources, the ones with a version first. `[needs update: dlt>=...]` marks a source that needs a newer
  dlt. `[installed 1.1.0, update available]` marks one that is in the workspace. Single file templates have their
  own list: `--list-init-templates`.
- **What is in the workspace**: `uv run dlthub local info` prints `Installed verified sources:` with the version of
  each source, or its commit and date when the source has no version. The `get_workspace_info` tool returns the
  same list as `verified_sources`.

## 2. Add a source

1. The source is in the workspace already (step 1)? Do not add it again: init fails with `is already in your
   project`. Go to step 3.
2. Confirm the destination. Run `uv run dlthub --non-interactive pipeline init <source> <destination>` from the
   project root and install the dependencies that it prints.
3. Read the docs page of the source in full and follow it like a skill: setup, credentials, resources, arguments.
   `<source>/README.md` links it in its first lines. Then read **Maintenance & Troubleshooting** in the README.
4. Trim `<source>_pipeline.py` to the resources that the user wants. Credentials go through (`setup-secrets`).

Done when the script runs on `dev` with a small limit and loads rows.

## 3. Check whether a newer version is out

```sh
uv run dlthub --non-interactive pipeline update -l <source>     # without a name: every source in the workspace
```

```text
jira: 1.1.0 -> 2.0.0 (update available)
pipedrive: 9b50d8d (2025-06-25) -> 7733301 (2026-11-23) (update available)
chess: 756edaa (2024-02-14) (up to date)
```

- A source with a version has a newer version only when the version differs. A source without a version is compared
  file by file, and the list shows the commit of the verified sources repository that it was copied from.
- `(not in repository)`: the source was removed or renamed upstream. There is nothing to update.
- The command fetches the verified sources repository into the `repos` folder of the global dlt folder
  (`global_dir` of `get_workspace_info`). The **Changelog** of the newest version is then in
  `<global_dir>/repos/verified-sources/sources/<source>/README.md`. Upstream it is
  `https://raw.githubusercontent.com/dlt-hub/verified-sources/master/sources/<source>/README.md`.

Update when a Changelog entry above the installed version fixes the user's problem or adds what they ask for. A
newer version alone is not a reason. A copy without a version, of a source that has one now, is older than its
first numbered version: the **Upgrade** line of that version says how to reload.

## 4. Decide whether the upgrade is safe

Read three things:

- **The upgrade log.** The **Upgrade** line and the **breaking** bullets of every version between the installed one
  and the newest one, and the dlt version that the newest one requires.
- **The workspace code.** Every script, job, transformation and notebook that imports the source: the functions,
  arguments and resources that they use, and the config sections of the source.
- **The pipelines that run it.** For each one: where it runs (locally or remotely, profile, environment), its
  incremental cursors, the tables and columns that it loaded, and pending packages. A pipeline that runs remotely
  has no state on this machine: restore it first with `pipeline sync`, and ask before you use its remote profile.
  (`troubleshoot-pipeline-run`) has the restore in its section 1 and in step 5 of its `failed-loads.md`, and the
  commands that read the state in its `inspect-the-run.md`.

Then answer for each pipeline:

1. **Does incremental loading continue?** The Upgrade line says whether the state carries over. A renamed resource,
   a new cursor or a reload starts it again.
2. **Does the shape of the data change?** Tables or columns that are renamed, removed, retyped or moved into nested
   tables. Name what reads them: transformations, checks, notebooks, reports.
3. **Does the Python API change?** Functions, arguments, defaults, imports and config sections that the workspace
   code uses.

Show the user the three answers and the plan: the steps that the Upgrade lines require, in order, where each one
runs, and how to go back. Stop here without a yes.

## 5. Update

1. Check the way back (blockers). Do what the Upgrade lines require before the new code runs, for example abort
   pending packages.
2. Update the files of the source:

   ```sh
   uv run dlthub --non-interactive pipeline update <source> --on-conflict skip
   ```

   It changes only the files in `<source>/`: not the config, the secrets, the dependencies or the pipeline scripts.
   Read its output:
   - `Verified source <source> was updated from 1.1.0 to 2.0.0!`: go on. `is up to date.`: nothing changed.
   - `Following files you modified were MERGED with incoming changes`: these files have the user's modifications
     and the incoming changes. Review each one with `git diff`.
   - `changed only in formatting, comments or docstrings are REPLACED with the newest version`: run the formatter
     of the project on `<source>/` again, or propose to exclude the folder from it.
   - `CONFLICT with the newest version` and a non-zero exit code: no file changed. Go to step 6.
3. Install the dependencies that the command prints, with its `uv add '...'` line. When it warns that the source
   requires a newer dlt, upgrade dlt before the next run.
4. Add the config and the secrets that the Upgrade lines name. Secrets go through (`setup-secrets`).
5. Read `git diff -- <source>/` against your answers of step 4. A change of the data or the API that the Changelog
   did not name goes to the user before anything runs.
6. Change the workspace code for the new API.
7. Run on `dev` with a small limit. Compare the tables and columns with the ones before, and check that the cursors
   moved on from their old values.
8. Roll out as planned. A drop, a reload or a `refresh` on a remote profile needs the user's yes each time.

Done when each pipeline of step 4 ran once with the new code and the user saw what changed in the data.

## 6. Files that conflict

A conflict is a file that the user modified and that the newest version changed in the same lines, or deleted.
With `--on-conflict skip` no file changed yet. The output names the files, and the folder of the source in the
verified sources repository that dlt copies from:

```text
Following files of verified source jira CONFLICT with the newest version:
* CHANGED in the newest version and modified or deleted by you: jira/__init__.py
Unless you skip, following files are UPDATED: jira/README.md, jira/helpers/issues.py, jira/version.py
ERROR: dlt did not update verified source jira [...] Merge the incoming changes from
<repo>/sources/jira into your files, then run dlthub pipeline update jira again.
```

**STOP**: show the user the conflicting files and get one answer:

1. **Merge the incoming changes into these files** (propose this one), then resolve the update:

   ```sh
   uv run dlthub --non-interactive pipeline update <source> --on-conflict keep-current
   ```

   It keeps the merged files and updates all others. It still prints `did not get the incoming changes` for
   them: it does not see your merge.
2. **Drop the modifications of these files**: `uv run dlthub --non-interactive pipeline update <source>
   --on-conflict keep-incoming` replaces them with the newest version.
3. **Drop every modification**: `uv run dlthub --non-interactive pipeline update <source> --reinstall` replaces
   all files of the source with the newest version. Files that the user added stay.

Then go on with step 5.3.

**What you merge with.** `<repo>` is the clone of the verified sources repository, in the `repos` folder of the
global dlt folder. It has the newest version checked out and the full history. The commit that the source was
copied from is `last_commit_sha` of the source in `.dlt/.sources`:

```sh
git diff --no-index <file> <repo>/sources/<file>                          # your file against the newest version
git -C <repo> diff <last_commit_sha> HEAD -- sources/<file>               # the incoming changes alone
git -C <repo> show <last_commit_sha>:sources/<file> > <temp dir>/copied   # the file as init copied it
git merge-file <file> <temp dir>/copied <repo>/sources/<file>             # three-way merge into your file
```

- **Always name the resolution.** Without `--on-conflict` the command asks, and with `--non-interactive` it takes
  `keep-current`.
- **Run `keep-current` only after the merge.** It records the newest version in `.dlt/.sources`: no later update
  reports these files again.
- **Finish before a `pipeline init` or `pipeline update` with another `--branch`**: it checks out other files in
  `<repo>`.

## Handovers

- A run of the source fails or loads wrong data → (`troubleshoot-verified-source`).
- Credentials → (`setup-secrets`).
- Another profile or environment for a test run → (`setup-profiles`).
- No verified source fits → `dlthub-router` finds the toolkit that builds a pipeline for the source.
