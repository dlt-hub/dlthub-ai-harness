---
name: release
description: "Release a branch of this repo to production: PR to devel, squash-merge, PR from devel to production, merge, and a tag when asked. Runs only when the user calls /release."
argument-hint: "[branch] [-- tag vX.Y.Z]"
disable-model-invocation: true
metadata:
  internal: true
---

# Release

The user calls `/release` to ship a branch to `production`. It is the only time an agent pushes, merges pull
requests and merges into `production`: `.claude/rules/git-github.md` forbids all three otherwise. Never start it on
your own. Branches, versions and the release checklist for humans: `CONTRIBUTING.md`.

Parse `$ARGUMENTS`: the branch, else the current one, and `tag vX.Y.Z` when the user wants a GitHub release.

## 1. Prepare the branch

- `git fetch origin`. When `origin/devel` has commits that the branch lacks, merge it into the branch
  (`Merge origin/devel into <branch>`). Never rebase a pushed branch, never force-push. In a version conflict, keep
  the higher version.
- `make validate-toolkits` and `python3 .github/scripts/version_check.py origin/devel`: every changed toolkit has a
  higher version.
- Commit what is not committed with (`commit`): one line each, one commit per concern.

## 2. Pull request to devel

```sh
git push -u origin <branch>
gh pr create --base devel --head <branch> --title "<commit subject>" --body "<short description>"
gh pr checks <pr> --watch
gh pr merge <pr> --squash --admin --subject "<commit subject> (#<pr>)" --body ""
```

- The description is short: what changes for the user or the agent first (`git-github.md`, Pull requests).
- Merge only after every check passed. `no checks reported` on a pull request with conflicts means that GitHub ran
  nothing: `gh pr view <pr> --json mergeable` says `CONFLICTING`, and step 1 merges `origin/devel` again.

## 3. Pull request from devel to production

```sh
git fetch origin && git log --oneline origin/production..origin/devel
gh pr list --base production --state open
```

- An open pull request from `devel` already carries the new commits: use it. Else
  `gh pr create --base production --head devel`, titled `Release: <what changes>`, with a description that names
  the pull requests it brings.
- After the checks: `gh pr merge <pr> --merge --admin --subject "Merge devel into production (#<pr>)" --body ""`.
  Never squash into `production`: its ruleset allows merge commits only, and a squash cuts it from the history of
  `devel`.
- Done when `git log --oneline origin/production..origin/devel` is empty.

## 4. Tag, only when asked

```sh
git fetch --tags origin && git tag --sort=-creatordate | head -1
git tag vX.Y.Z <merge commit on production> && git push origin vX.Y.Z
gh run list --workflow=release.yml --limit 1
```

- A patch for fixes in one toolkit, a minor for new skills or toolkits.
- The `Release` workflow creates the GitHub release with its notes.
- When `dlthub-setup` changed: the release checklist of `CONTRIBUTING.md` (Cursor re-index, OpenAI ZIP).

## Never

- `master`: it stays locked.
- A merge before the checks passed, or into `production` outside this skill.

## Report

The pull requests with their merge commits, the tag and the release URL, and every step skipped.
