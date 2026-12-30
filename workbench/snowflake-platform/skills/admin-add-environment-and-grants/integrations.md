# Integrations of a job service

Read this when the admin wants to limit the egress of the jobs, a developer needs egress that the environment does
not give, a deploy printed the SQL of an integration for an admin, or a workspace needs its secrets through an
integration of its own.

**Reference**: [network rule](https://docs.snowflake.com/en/sql-reference/sql/create-network-rule) ·
[external access integration](https://docs.snowflake.com/en/sql-reference/sql/create-external-access-integration) ·
[egress](https://docs.snowflake.com/en/developer-guide/snowpark-container-services/service-network-communications)

## Default egress and its risk

A container on Snowflake has no access to the internet. A job service reaches a host only through an external
access integration that allows it. The environment integration, as the setup creates it, allows every host on port
443 and every secret. Snowflake does not inspect the traffic. So a job can send any data that its role can read to
any host. This fits one team that trusts its jobs and their packages. For sensitive data, limit the egress.

The app's own integration, `<app>_EAI`, serves only the procedures of the app, never a job
(`organization.md` of (`admin-link-and-set-data-residency`)).

## How the integrations of a job service stack

| Order | Integration | One per | Made by | Allows |
|---|---|---|---|---|
| 1 | `DLTHUB_<ENV>_ACCESS`, the environment integration | environment | the setup of the environment | every host on port 443 and every secret, as the setup creates it. One that the admin named stays as the admin made it |
| 2 | `DLTHUB_<ENV>_DATAPLANE`, the data plane integration | environment | the link, and the setup of a linked app | the data plane host of the dltHub organization, no secret. Only for a workspace at `observability` |
| 3 | `workspace_integration` of `[snowflake.deploy]` | workspace | an admin | the admin's rules and secrets |
| 3 | the integration of `egress_hosts` | workspace | deploy | the hosts of `egress_hosts`, no secret |
| 4 | `require.instance.integration` of a job | job | an admin | the admin's rules |

- A job service gets them in this order. An integration only allows hosts: each one adds egress, and none takes a
  host away that another one allows. So the environment integration is the minimum egress of every job.
- A workspace has at most one integration 3. With both settings, its configuration does not resolve.
- The secrets function of a workspace reads the secrets through the integrations 1 and 3 only.

## Limit the egress of an environment

1. Narrow the rule `EGRESS` in the environment schema to the hosts that every job of the environment needs. The admin
   owns the rule. A new setup of the environment keeps the hosts of a rule that exists.
2. Give each workspace or job that needs more hosts an integration of its own (below).
3. In production, no role but the admin holds `CREATE INTEGRATION` or owns a rule that an integration uses.

## `workspace_integration` or `egress_hosts`

The difference is who controls the hosts.
- **`workspace_integration`**: the admin creates the integration and its rule, and grants `USAGE` on it. The
  deploying role cannot change its hosts. It can also allow secrets.
- **`egress_hosts`**: the developer lists the hosts, and deploy writes them into a rule in the workspace schema on
  every deploy. Deploy creates the integration on that rule when the role does not see it, which needs
  `CREATE INTEGRATION` on the account. Without that privilege, deploy prints the SQL for an admin. The deploying role
  owns the rule, so the rule limits mistakes and the packages of the jobs, not the role. It allows no secret.

## Create an integration

As a role that may create both objects, with names that the admin picks:

```sql
CREATE NETWORK RULE <database>.<schema>.<RULE>
  TYPE = HOST_PORT MODE = EGRESS VALUE_LIST = ('<host>:<port>');
CREATE EXTERNAL ACCESS INTEGRATION <NAME>
  ALLOWED_NETWORK_RULES = (<database>.<schema>.<RULE>)
  ALLOWED_AUTHENTICATION_SECRETS = none          -- or (<secret>, ...) or all, for a workspace with secrets
  ENABLED = TRUE;
GRANT USAGE ON INTEGRATION <NAME> TO ROLE <deploying role>;
```

- **Hosts and ports.** A host without a port gets 443. `0.0.0.0` allows every host, and Snowflake takes it only with
  the ports 443 and 80.
- **Where the rule lives.** In a schema that the admin owns, for example the environment schema
  `<database>.DLTHUB_ENV_<ENV>`. In a schema that the deploying role owns, that role could change the hosts.
- **Privileges.** `CREATE NETWORK RULE` on the schema: `ACCOUNTADMIN`, `SECURITYADMIN` and the owner of the schema
  have it by default. `CREATE INTEGRATION` on the account, which only `ACCOUNTADMIN` has by default, or
  `CREATE EXTERNAL ACCESS INTEGRATION`, which allows only this kind of integration. The role that creates the
  integration must have the owner role of each rule in its role hierarchy.
- **Secrets.** A `workspace_integration` lets the secrets function read only the secrets that
  `ALLOWED_AUTHENTICATION_SECRETS` names, or `all`. Allowing a secret gives no access by itself: the role also needs
  `READ` on the secret. It matters when the environment integration allows no secret.

## Give the name to the developer

- For every job of a workspace: `workspace_integration = "<NAME>"` under `[snowflake.deploy]`.
- For one job: its `require.instance.integration`.

Deploy checks that the deploying role sees the integration, and uses it as it is. Snowflake shows a role only the
integrations that it has a privilege on, so a missing grant looks like a missing integration.
