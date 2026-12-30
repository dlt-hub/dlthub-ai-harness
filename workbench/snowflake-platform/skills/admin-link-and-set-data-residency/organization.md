# The dltHub organization, its key and the maximum data residency

Read this when the admin decides how much may leave the account, links the app to a dltHub organization, replaces
the key, approves the app's access to dltHub, or lowers the maximum.

**Reference**: [API keys](https://dlthub.com/docs/hub/platform-capabilities/settings.md#api-keys) ·
[organization roles](https://dlthub.com/docs/hub/platform-capabilities/users-and-roles.md#organization-roles) ·
[application configuration](https://docs.snowflake.com/en/developer-guide/native-apps/app-configuration) ·
[approve app specifications](https://docs.snowflake.com/en/developer-guide/native-apps/ui-consumer-app-spec)

## The maximum and the level of each workspace

The data residency levels are `isolated`, `control_plane` and `observability`. What leaves the account at each
level, and what dltHub gives back: `data-residency.md` of (`connect-to-dlthub`).

- The **maximum data residency** belongs to the app: the configuration `DATA_RESIDENCY`, **Maximum data residency**
  in Snowsight. It is `isolated` until an admin sets it.
- Each **workspace** states its own level when it deploys, `isolated` when it states none. The app refuses a level
  above the maximum. So a development workspace can run at `control_plane` while `prod` stays `isolated`.
- The admin decides the maximum. The developers decide the level of each workspace, up to it.

## The link: one organization per app, for good

From `control_plane` up, the app needs the link: until then, it connects no workspace and starts no job run at
that level. The link ties the app to the organization of the key, once. The app keeps that organization: another
organization needs a new install of the app (`uninstall.md` of (`admin-init-context-runner`)). Several
organizations in one account need several apps (`roles.md` of (`admin-init-context-runner`)).

The organization must have its region chosen in the dltHub web app first: the region decides its data plane.

## The key

- **Whose.** A user API key (`dlt_u_…`) of an owner of the organization. The link and every later check confirm
  that the user of the key is an owner. The app acts at dltHub as that user, not as the Snowflake role that called
  it. A workspace API key (`dlt_sa_…`) belongs to one workspace with the role Developer or Viewer, never owner, so
  it cannot link.
- **Where it lives.** In the app's sensitive configuration `ORG_KEY`, **dltHub organization key** in Snowsight. Only
  the owner of the app and a role with its application role `ADMIN` set it. Snowflake redacts the value from the
  query history, and no role reads it back: only the procedures of the app read it.
- **How it gets there.** The admin pastes it in Snowsight. Or the admin runs `admin connect` in their own terminal,
  which asks for it without echo. Never as a command option or an environment variable: the shell history and the
  child processes keep those. Never with `snow sql --debug`, which prints the statement.
- **Expiry.** A user API key expires after 90 days by default and 365 days at most. dltHub shows it only once.
- **The check.** A linked app checks the key with dltHub at most once a day, when a job run starts, at every level,
  `isolated` too. When dltHub refuses the key, because it expired, was deleted or its user is no longer an owner, no
  job run starts until the admin replaces it. At `isolated`, a job run starts when dltHub does not answer.
- **Rotation.** Before the key expires, an owner of the same organization creates a new one. The admin replaces it
  in Snowsight (**Update**), then runs `admin connect`, which checks that the new key belongs to the linked
  organization. `admin connect --replace-key`, in the admin's own terminal, does both.

## The app's access to dltHub

The app reaches dltHub through its own integration, `<app>_EAI`, which allows only the dltHub API host on port 443.
It serves only the procedures of the app, never a job. Snowflake opens it only after an admin approves the app's
specification `DLTHUB_EGRESS`, the list of its hosts.

- The link approves the specification when it is not approved: `admin connect`, and `admin init` when it links.
  The approval needs `MANAGE APPLICATION SPECIFICATIONS` (`roles.md` of (`admin-init-context-runner`)).
- In production, a security admin reviews the hosts before the approval.
- A new version of the app with other hosts needs a new approval. Until then, the app cannot reach dltHub.
- At `isolated` without a key, the app does not call dltHub and needs no approval.

## The data plane integrations and their grants

At `observability`, dlt in each job service sends its traces to the data plane of the organization. The job
services reach it through the data plane integration of their environment, `DLTHUB_<ENV>_DATAPLANE`. Its rule
`DATAPLANE` in the environment schema allows the data plane host and nothing else, with no secret.

- `admin connect` creates it for every environment that the app keeps, and sets its host again on every run. An
  environment that an admin sets up later on a linked app gets it with its setup.
- Deploy at `observability` adds it to every job service, and stops when the deploying role does not see it.
- `admin connect` grants nothing: after the first link, every role needs its grant again (`grants.md` of
  (`admin-add-environment-and-grants`)). An `admin init` that links grants it with the other objects.

## Lowering the maximum

Set the maximum alone with `admin configure DATA_RESIDENCY <level>`, or in Snowsight. A maximum above `isolated`
works only on a linked app. After a lower maximum, the job runs of a workspace above it do not start until the
workspace deploys at the new level or lower. Tell the developers before the change.
