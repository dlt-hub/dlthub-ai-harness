---
name: commit
description: "Use when the user asks to commit changes in this repo: stage them and write a single-line Conventional-Commit message that follows the repo's git rules."
argument-hint: "[-- <optional subject hint or scope>]"
metadata:
  internal: true
---

# Commit

Create a commit that follows `.claude/rules/git-github.md`. Invoke as `/commit`, or use these
steps whenever you are about to commit.

Parse `$ARGUMENTS`: anything after `--` is an optional hint (a subject, a scope, or "only the
validator files"): guidance, not the literal message.

## Steps

### 1. Inspect

```
git status
git diff --staged
git diff
```

Decide what belongs in the commit. If nothing is staged, stage the relevant changes with
`git add <paths>` (or `git add -A` when everything belongs together). **NEVER stage
secret-looking files** (`.env`, `*secrets.toml`, credentials, `.claude/settings.local.json`).

### 2. Compose the message

Apply `.claude/rules/git-github.md`:

- **One line only**: `{type}: subject` or `{type}({scope}): subject`, lowercase, imperative, no
  trailing period, at most 72 characters. Types: `feat`, `fix`, `docs`, `test`, `refactor`,
  `chore`, `build`.
- **No body.** If one line cannot say it, split the commit.
- **No footers**: no `Co-Authored-By`, no "Generated with ..." trailers.
- **No emojis** anywhere in the message.

### 3. Commit

```
git commit -m "$(cat <<'EOF'
fix(validator): read toolkits from workbench folders
EOF
)"
```

### 4. Confirm

```
git log -1 --format=%B
```

Verify it is a single Conventional-Commit line with no body and no footers. **Do not push and
do not amend pushed commits** unless the user explicitly asks.
