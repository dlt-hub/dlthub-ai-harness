# dltHub AI harness: Git & GitHub

Rules for git and GitHub CLI usage in this repo, for any coding agent. They override the agent's
defaults where they differ. `CONTRIBUTING.md` has the branches, versions and releases for humans.

## Commit messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
{type}: short imperative subject
# or, when one area is in focus
{type}({scope}): short imperative subject
```

- **One line, nothing else.** A commit message is its subject line: no body, no blank line, no
  bullets. If one line cannot say it, the commit is too big: split it.
- **Short.** Aim for 50 characters, never more than 72. Name the change, not every part of it.
- **Types** (lowercase): `feat`, `fix`, `docs`, `test`, plus `refactor`, `chore` and `build` for
  non-functional changes.
- **Scope** is optional: a toolkit (`dlthub-platform`, `init`), or an area (`validator`, `evals`,
  `tools`, `marketplace`). Comma-separate multiple.
- **Subject is lowercase, imperative, no trailing period.**
- **No emojis.**
- **No footers.** No `Co-Authored-By` lines, no "Generated with ..." trailers. Treat the agent as a
  dev tool, not a co-author. This overrides the agent's default.
- **No references to the task, ticket or caller** ("as discussed", "per review feedback") unless the
  user asks.
- **A merge commit** is one line too: `Merge origin/devel into <branch>`. Conflict resolutions go in
  the PR description, not in the merge commit.

Format (HEREDOC):

```
git commit -m "$(cat <<'EOF'
fix(validator): read toolkits from workbench folders
EOF
)"
```

## Cleaning up before a squash-merge

GitHub hides everything after the first line in the commit list, and squashing several commits
with long messages floods the merge commit. **When squash-merging, clean the squash message down
to a single Conventional-Commit subject line.** Never let `Co-Authored-By` / "Generated with"
lines survive into the merge.

## When to commit

- **Only when the user explicitly asks.** Finishing a task is not a trigger; "looks good" is not a
  trigger. Wait for an explicit "commit this" / "make a commit".
- `git add -A` is fine, but NEVER stage anything secret-looking (`.env`, `*secrets.toml`,
  credentials, `.claude/settings.local.json`).

## Branches

- `devel` is where all work goes. Feature PRs target `devel`.
- `production` is the release branch: dlt 1.33.0 and later install the toolkits from it. A release
  merges `devel` into `production`.
- `master` is the GitHub default branch, which dlt older than 1.33.0 installs from. It is locked:
  never target it, never merge into it, and never change the repository's default branch.
- Don't create branches unless asked. Don't switch the branch a worktree is on without asking.

## Pull requests

- Feature PRs **target `devel`**. Agents may **NEVER** merge to `production` or `master`.
- **Very short, concise descriptions**, clear to someone without prior context. Open with what changes for the
  user or the agent in the toolkits: a skill or rule that behaves differently, a skill added or removed. Then the
  technical details, only those a reviewer needs.
- **Creating a PR requires the branch to be pushed already.** If `gh pr create` would need a push,
  stop and ask the user to push.
- Confirm the title and body with the user before running `gh pr create` or `gh pr edit`.

## Hard rules for the coding agent (never without an explicit ask)

- **Don't push.** No `git push`/`git push -u`. The user pushes.
- **Don't merge PRs.** No `gh pr merge`, no auto-merge.
- **Don't force-push, ever.** If history needs rewriting, describe it and let the user do it.
- **Don't `--amend` pushed commits**, and never use `--no-verify` or skip hooks/signing.
- **Don't touch `production` or `master`**: `production` is the release branch (`devel → production`
  on release day), and `master` is locked for dlt older than 1.33.0.
- **`/release` is the one exception.** When the user calls it, the agent pushes, merges pull requests and merges
  `devel` into `production` as `.claude/skills/release/SKILL.md` says. Never start it on your own.

## Safe read-only commands (no confirmation needed)

- `git status`, `git diff`, `git log`, `git show`, `git branch`, `git remote -v`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`, `gh issue view`, `gh api` for GET
  requests

## Quick checklist before any git/gh action

1. Push, merge, force-push, or amend of a pushed commit? → **Stop**, the user does this.
2. New commit? → Did the user explicitly ask? If no, **stop**.
3. Is the message one `type:` / `type(scope):` line, lowercase, at most 72 characters? If no,
   rewrite.
4. Is it free of a body, footers (no `Co-Authored-By`, no "Generated with") and emojis? If no,
   trim.
5. Squash-merging? → Clean the squash message to a single subject line.
