---
name: admin-link-and-set-data-residency
description: "Use when an admin links the dltHub app in Snowflake to the dltHub organization or changes what may leave the account: the API key of the organization, admin connect, the approval of DLTHUB_EGRESS, the maximum data residency (control_plane, observability), traces to dltHub, a key that expires, a deploy that says the app has no key or links no organization, for the link, the maximum and the grants of the data plane. Not for the level of one workspace (connect-to-dlthub)."
argument-hint: "[admin-connection] [level]"
---

# Link the dltHub app and set the maximum data residency

The admin links the dltHub app to the dltHub organization with the API key of an owner, sets the **maximum data
residency** of the app, and grants the data plane integration of each environment. Each workspace then picks its own
level up to the maximum: a development workspace can run at `control_plane` while `prod` stays `isolated`.

**Reference**: [organization.md](organization.md) (the maximum, the link, the key, the app's access to dltHub, the
data plane) · `data-residency.md` of (`connect-to-dlthub`) (what leaves the account at each level) ·
[API keys](https://dlthub.com/docs/hub/platform-capabilities/settings.md#api-keys) ·
[Application configuration](https://docs.snowflake.com/en/developer-guide/native-apps/app-configuration)

Parse `$ARGUMENTS`: `admin-connection` (optional), the Snowflake connection of the admin. `level` (optional), the
maximum that the admin asks for: `isolated`, `control_plane` or `observability`.

## Blockers

- **The app is set up.** The status shows `prod` set up in the app. On a new install, put the key into the app
  (steps 3 and 4), then (`admin-init-context-runner`) links and sets up in one run.
- **Never ask for the key, never pass it as an argument, never write it to a file or an environment variable.** The
  admin puts it into the app in Snowsight (step 4).
- **A higher maximum lets more leave the account.** Never raise it without the admin's explicit yes.
- **An app links one organization for good.** Another organization needs a new install of the app.

## 1. Take the status

```sh
uv run dlthub snowflake admin status --connection <admin> [--app <app>]   # reads, changes nothing
```

| The app has | Go to |
|---|---|
| no key | step 2 |
| a key, and links no organization | step 2, then step 5 |
| the link, and the admin changes only the maximum | step 2, then **The maximum alone** in step 5 |
| the link, and the key expires soon | steps 3 and 4 with a new key, then step 5 |

## 2. Pick the maximum with the admin

Show the admin what leaves the account at each level, and what dltHub gives back (`data-residency.md` of
(`connect-to-dlthub`)). At `isolated`, no data and no job runs leave the account, but a linked app still checks its
key with dltHub at most once a day ([organization.md](organization.md)).

**STOP**: get an explicit yes for the level.

## 3. Create the API key

The app calls dltHub with a **user API key** (`dlt_u_…`) of an **owner** of the dltHub organization
([organization roles](https://dlthub.com/docs/hub/platform-capabilities/users-and-roles.md#organization-roles)).
Tell the owner:
- in the dltHub web app, open the user menu in the sidebar, then the user settings, **API keys**, and create a key;
- pick its expiry: 365 days at most. Copy the key right away: dltHub shows it only once. Note the date to replace
  it ([organization.md](organization.md)).

## 4. Put the key into the app

The admin, in Snowsight, as the owner of the app or a role with its application role `ADMIN`:
1. in the navigation menu, select **Apps**, then the app;
2. open the **Configurations** tab. At **dltHub organization key**, select **Review**, or **Update** for a new key;
3. paste the key into **Value** and select **Save**.

Done when the status shows the key set. An admin who prefers a terminal runs `admin connect` in their own terminal
instead: it asks for the key without echo.

## 5. Link and set the maximum

```sh
# writes the SQL with a placeholder for the key: no connection, no change
uv run dlthub snowflake admin connect --connection <admin> [--app <app>] --data-residency <level> --dry-run
```

**STOP**: show the SQL and what it changes. Get an explicit yes. Then run it without `--dry-run`. With the key in
the app, it asks for nothing:
1. approves the app's access to dltHub, the specification `DLTHUB_EGRESS`, when it is not approved;
2. links the organization of the key, once. A later run only checks the key;
3. creates the data plane integration `DLTHUB_<ENV>_DATAPLANE` of every environment, or sets its host again;
4. sets the maximum, only after the link: when the link fails, the maximum stays.

A failed step prints the cause and what to do: show it to the admin, then run the command again.

**The maximum alone, on a linked app**: `admin configure DATA_RESIDENCY <level>`, or the configuration
**Maximum data residency** of the app in Snowsight. Before the admin lowers it, tell the developers
([organization.md](organization.md)).

## 6. Grant the data plane integrations

`admin connect` grants nothing. At `observability`, deploy stops when the deploying role does not see the data
plane integration of its environment. The status cannot tell which roles have it. For every environment and every
role that deploys there:

```sh
uv run dlthub snowflake admin grant <env> --connection <admin> [--app <app>] \
  --deployer-role <role> [--deployer-role <role>]
```

It grants the objects of the environment again, now with `USAGE` on the data plane integration. Run it as
`ACCOUNTADMIN`, the default role of the admin commands.

## 7. Check and hand over

- Take the status: it shows the maximum, the key and the link, and its Next steps propose nothing more.
- In Snowsight, the status page of the app shows the organization.
- Tell the developers the maximum. Each one raises the level of a workspace and deploys again.
- Tell the admin to replace the key before it expires: steps 3 and 4 with **Update**, then `admin connect`.

## Handovers

- The developers raise their level and deploy → (`connect-to-dlthub`).
- Another environment of a linked app gets its data plane integration at its setup →
  (`admin-add-environment-and-grants`).
- The status names an upgrade of the app or of `dlthub-snowflake` → (`admin-upgrade-context-runner`).
