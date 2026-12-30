# Contributing

This guide is for the dltHub team only. We do not accept outside contributions to the harness.

## Branches

- `devel` is where all work goes. Open feature PRs against `devel`.
- `production` is the release branch: dlt 1.33.0 and later install the toolkits from it. A release
  merges `devel` into `production`.
- `master` is the branch that dlt older than 1.33.0 installs from, so it stays the default branch on
  GitHub. Do not change the default branch.
- `master` is locked: nobody merges into it, `devel` included. Updating it needs a temporary bypass
  of its ruleset.

## Versions

The dlthub CLI and Claude Code update a toolkit only when `version` goes up. If a PR changes any file under `workbench/<toolkit>/`, bump the semver in `workbench/<toolkit>/.claude-plugin/plugin.json`.

The marketplace (`.claude-plugin/marketplace.json`) lists only the launcher, `dlthub-setup`. A change to the launcher bumps its marketplace entry too, to the same version. The `Version check` workflow fails the PR (naming the toolkit) if a version is not higher than on the base branch, or if the launcher's two versions differ. Check locally with `python3 .github/scripts/version_check.py origin/devel`.

## Release flow

Releases are manual, by one owner.

1. Check the pins of the launcher: `setup-dlthub-workspace` and its README run `uvx --with dlt==X.Y.Z dlthub-init@X.Y.Z` with the latest `dlt` and `dlthub-init` on PyPI. If one is older, update both files in a PR to `devel` that bumps the launcher, and merge it first.
2. Open a PR `devel` -> `production` and merge it with a merge commit, the only method the `production` ruleset allows. Versions were already bumped in the feature PRs; bump any that are missing.
3. Tag the merge commit on `production`: `git tag vX.Y.Z && git push origin vX.Y.Z`.
4. The `Release` workflow creates the GitHub release with auto-generated notes.
5. Run the checklist below.

## Hotfix flow

1. Branch `hotfix/<name>` from `production`, fix, bump the version of the affected toolkit.
2. PR to `production`, merge, then release as above (tag, checklist).
3. Merge `production` back into `devel` with a PR, so the fix and version bump are not lost.

The fix reaches users of dlt older than 1.33.0 only if `master` is updated, which needs a bypass of its ruleset.

## After a release

Users get the latest commit on the branch their channel reads, not the tag. The tag marks the release and holds the notes. Each channel picks up the new code differently:

| Channel | Reads from | How users get the update |
|---|---|---|
| Claude Code | `master` (default branch) | The marketplace lists only `dlthub-setup`. `master` is locked, so a release reaches these users only when `master` is updated through a bypass, or when they added the marketplace at `#production`. Auto-update is off for third-party marketplaces: users run `/plugin marketplace update dlthub-ai-harness`, then `/plugin update dlthub-setup`, or turn on auto-update in `/plugin` > **Marketplaces**. It updates only if its `version` changed. |
| `dlthub ai` CLI | `production` on dlt 1.33.0 and later, `master` before | Every toolkit, read from `workbench/`. Users run the install or update command again. |
| Cursor | the repo, after a re-index | We request a re-index (checklist). |
| OpenAI / Codex directory | the ZIP we upload | We upload a new ZIP, which OpenAI reviews again. |
| skills.sh | `master` (default branch) | `npx skills add` offers the skills of the plugins that the marketplace lists, so only `setup-dlthub-workspace`; the dev skills under `.claude/skills/` are `metadata.internal`. Like Claude Code, it gets a release only when `master` is updated. Users run `npx skills add` again. |

So a merge to `production` is the release for the `dlthub ai` CLI, and a toolkit without a version bump does not reach its users. The channels that read `master` keep the launcher at the version on `master`.

A user can add the marketplace at a ref: `#production` follows the releases, a tag stays on one release, for example:

```
/plugin marketplace add https://github.com/dlt-hub/dlthub-ai-harness.git#production
/plugin marketplace add https://github.com/dlt-hub/dlthub-ai-harness.git#v0.2.0
```

## Release checklist

- [ ] Version check is green; every changed toolkit has a bumped version in `plugin.json` (the launcher also in `marketplace.json`)
- [ ] Tag `vX.Y.Z` pushed
- [ ] GitHub release exists with notes
- [ ] Request a Cursor re-index
- [ ] Upload the OpenAI ZIP
- [ ] Announce the release

## Submit to directories

We submit only the launcher, `workbench/dlthub-setup`. It has a README, its own Apache-2.0 `LICENSE`, no hooks and no MCP server. The setup adds `dlt-workspace-mcp` to the project, and the README describes it: declared in the plugin, it would start in every project. The toolkit plugins are deprecated and are not submitted.

**Anthropic directory.** [Submission guide](https://claude.com/docs/plugins/submit), [pre-submission checklist](https://claude.com/docs/plugins/pre-submission-checklist).

1. Run `claude plugin validate ./workbench/dlthub-setup`. It checks only the format, not the directory rules.
2. Open the [developer portal](https://claude.ai/directory/manage), select **Submit new**, then **Plugin bundle**. Your GitHub account must be connected on claude.ai.
3. Set the source: repository `dlt-hub/dlthub-ai-harness`, plugin path `workbench/dlthub-setup`, the release tag.
4. Run the portal's **Validate**, then fill in the listing, data handling and compliance steps.

Each plugin folder is one submission. Raise `version` on every release, or users keep the cached copy. In claude.ai chat, hooks and local MCP servers are ignored; they load in Cowork and Claude Code.

**OpenAI / Codex directory.** [Submission guide](https://developers.openai.com/plugins/deploy/submission). Run `make codex-zip` and upload `dist/dlthub-setup-codex.zip`. The build fails when the launcher breaks a directory rule. Every change to metadata or skills needs a new ZIP.

**Cursor Marketplace.** [Publisher terms](https://cursor.com/marketplace-publisher-terms). Submit the repository link at https://cursor.com/marketplace/publish.

- Plugins are free. A publisher must not charge users.
- Open-source parts must use a permissive license, such as MIT, BSD or Apache-2.0.
- Cursor reviews every update. After a change, we request a re-index (see the release checklist).
