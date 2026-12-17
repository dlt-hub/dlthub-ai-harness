---
name: admin-upgrade-context-runner
description: "Use when a new version of the SPCS Context Runner is out or a command refuses the dltHub app: upgrade the dltHub app in Snowflake, ALTER APPLICATION UPGRADE, its core version or state version, an app too old or too new for dlthub-snowflake, an upgrade that failed, a new dlthub-snowflake release and its base image, for the upgrade of the app and the steps after it that the status asks for. Not for the first install (admin-init-context-runner)."
argument-hint: "[admin-connection] [environment]"
---

# Upgrade the SPCS Context Runner

Snowflake upgrades the dltHub app when dltHub releases a new version on its listing, and the owner can start the
upgrade at once. An upgrade is often backward compatible: the workspaces keep their `dlthub-snowflake`, their images
and their jobs. Only the app upgrade is always done. Every later step runs **only when the status or a command asks
for it**.

**Reference**: [versions.md](versions.md) (the versions, who upgrades what, upgrades that need a new install, base
images) · [Upgrade an app as a consumer](https://docs.snowflake.com/en/developer-guide/native-apps/ui-consumer-upgrade)

Parse `$ARGUMENTS`: `admin-connection` (optional), the Snowflake connection of the admin. `environment` (optional),
the environment to check besides the ones that the app keeps.

## Blockers

- **The app comes from its listing.** Snowflake refuses `ALTER APPLICATION … UPGRADE` for an app in development
  mode. The status shows where the app comes from.
- **No downgrade.** An app does not go back to an earlier version of its tables ([versions.md](versions.md)).
- **Do only what the status or a command asks for.** Do not upgrade `dlthub-snowflake`, set up an environment again
  or ask the developers to deploy again just in case.

## 1. Take the status

```sh
uv run dlthub snowflake admin status --connection <admin> [--app <app>] [<env>]   # reads, changes nothing
```

It shows the version of the app and its upgrade, the core version with the range of the local `dlthub-snowflake`,
and which side to upgrade when the core version is out of range ([versions.md](versions.md)).

## 2. Upgrade the app

Snowflake upgrades the app by itself when dltHub sets the release directive of a new version. The owner of the app
can start it now.

**STOP**: the upgrade replaces the code of the app and migrates its tables. Pick a time when no job runs, and get an
explicit yes.

```sql
ALTER APPLICATION <app> UPGRADE;   -- as the owner: to the version of the release directive of the listing
```

Then follow it with `DESCRIBE APPLICATION <app>;` until `upgrade_state` is `COMPLETE`. A failed upgrade names its
cause in `upgrade_failure_reason`. Tables that the new version refuses: [versions.md](versions.md).

## 3. Take the status again

- The core version is in range: the workspaces keep working. Go to step 7, unless the developers move to a new
  `dlthub-snowflake` (step 5).
- The status says to upgrade `dlthub-snowflake`: the app is newer than the plugin. Step 4.
- The app's access to dltHub is not approved, and the status names `admin connect`: the new version asks for other
  hosts. A linked app needs the approval again: step 5 of (`admin-link-and-set-data-residency`).

## 4. Upgrade dlthub-snowflake, only when the status says so

```sh
uv sync --upgrade-package dlthub-snowflake   # where the admin commands run
```

Every workspace command refuses the app until its workspace has a `dlthub-snowflake` in range. Tell the developers to
run the same command in each workspace and to commit `uv.lock`. Then step 5.

## 5. Push the base image of a new dlthub-snowflake, only for a new version

A workspace image derives from the base image of its `dlthub-snowflake` version, so a deploy with a new version
needs that base image in each environment. Run the commands with the same version as the developers.

**STOP**: show the environments and get a yes.

```sh
# once per environment: keeps the settings that the app stores, pushes dlthub-base:<version> with docker
uv run dlthub snowflake admin environment add <env> --connection <admin> [--app <app>] --status
```

## 6. Deploy again, only when something fails

When a command or a job run of a workspace fails after the upgrade, the developers deploy the workspace again
(`deploy-snowflake-workspace`). The job runs of a deployment that works need nothing.

## 7. Check and hand over

- Take the status: the new version, the upgrade complete, the core version in range, and no more Next steps.
- Tell the developers what changed for them: nothing, a new `dlthub-snowflake` (step 4), or a deploy (step 6).

## Handovers

- Tables that need a new install → [versions.md](versions.md), then `uninstall.md` of (`admin-init-context-runner`)
  and its setup.
- A new approval of the app's access to dltHub → (`admin-link-and-set-data-residency`).
- A developer deploys again → (`deploy-snowflake-workspace`).
