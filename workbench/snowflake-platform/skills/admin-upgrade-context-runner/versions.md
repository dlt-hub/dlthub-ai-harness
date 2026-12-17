# Versions of the dltHub app and of dlthub-snowflake

Read this when you plan an upgrade, when the status says that the app or `dlthub-snowflake` is too old, when an
upgrade of the app fails, or when the developers move to a new `dlthub-snowflake`.

**Reference**:
[Upgrade an app as a consumer](https://docs.snowflake.com/en/developer-guide/native-apps/ui-consumer-upgrade) ·
[Upgrades and app lifecycle](https://docs.snowflake.com/en/developer-guide/native-apps/consumer-guide-upgrades)

## Three versions

| Version | What it is | Who changes it |
|---|---|---|
| the version of the app, for example `V1 patch 2` | the version on the listing that Snowflake installed | dltHub releases it, Snowflake installs it |
| the core version | the interface of the app: its procedures, their arguments and their answers | a new version of the app |
| the state version | the layout of the app's tables | a new version of the app migrates it |

The version of `dlthub-snowflake` is a fourth one, on the side of the workspaces and the admin commands. It is also
the tag of its base image.

## Who upgrades what

Each version of `dlthub-snowflake` works with a range of core versions. Every workspace command refuses an app
outside the range, and the status says which side is too old:
- **the app is older**: the owner of the app upgrades it. The workspaces keep their `dlthub-snowflake`.
- **the app is newer**: `dlthub-snowflake` is upgraded where the admin commands run and in every workspace, with
  `uv sync --upgrade-package dlthub-snowflake`. Each workspace commits its `uv.lock`.

A new version of the app with the same core version needs nothing from the workspaces. Never upgrade both sides just
in case: the developers then also need a new base image in every environment.

## When Snowflake upgrades the app

Snowflake upgrades an app from a listing on its own when dltHub points the release directive of the listing to a
new version. The owner can start the upgrade at once, at a chosen time. An app in development mode does not upgrade
this way.

- The upgrade replaces the code of the app and migrates its tables. A job run in progress can fail during it: start
  it when no job runs.
- `DESCRIBE APPLICATION <app>;` shows where an upgrade is, and the reason of a failed attempt. Snowflake tries a
  failed upgrade again. When every attempt fails, the app keeps its version until the release directive points to
  another one.
- A new version that asks for other hosts needs a new approval of the app's access to dltHub
  (`organization.md` of (`admin-link-and-set-data-residency`)).

## No downgrade, and upgrades that need a new install

The setup script of the app runs at every install and upgrade. It migrates the tables of an earlier state version
one step at a time. Before it changes anything, it refuses two cases, and the app stays on its version:
- **tables too old to migrate**: drop the app and install it again. The new app has no job runs, environments,
  organization key or link. Take the status first and keep the names of the environments, their databases and
  roles: the new app needs them (`uninstall.md` of (`admin-init-context-runner`)).
- **tables of a later version**: an app never goes back to an earlier layout of its tables. Install the version of
  the app that the tables come from, or a later one. Ask dltHub which version is on the listing.

## Base images and versions of dlthub-snowflake

- A workspace image derives from the base image `dlthub-base:<version>` of the `dlthub-snowflake` version that
  deploys it. Each environment needs that base image in its image repository.
- The admin pushes it with `admin environment add <env>`, run with the same `dlthub-snowflake` version, once per
  environment. The run keeps the settings that the app stores.
- Base images of several versions can stay side by side, so workspaces of different versions deploy to one
  environment.
- An upgrade of the app alone needs no new base image.
