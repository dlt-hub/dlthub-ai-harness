# Size, variables and egress of a job

Read this when a job needs more CPU or memory, a GPU, environment variables or egress to a host outside Snowflake.
Each change needs the user's yes and a deploy.

A job sets what its job service runs with in `require.instance` of its decorator:

```python
@run.pipeline(
    ingest_orders_pipeline,
    require={
        "instance": {
            "size": "medium",                    # CPU and memory of the container
            "env": {"LOG_FORMAT": "json"},       # environment variables, text only
            "integration": "ORDERS_API_ACCESS",  # an external access integration of the job's own
        }
    },
)
def load_orders() -> None: ...
```

The dltHub app stores `require.instance` with the job. A change takes effect at the next deploy.

## Sizes, the compute pool and cost

| `size` | CPU | Memory |
|---|---|---|
| `xsmall` (the default) | 0.5 | 1 GiB |
| `small` | 1 | 2 GiB |
| `medium` | 2 | 4 GiB |
| `large` | 4 | 8 GiB |

- `resources` sets exact values, as Snowflake takes them: `{"cpu": 2, "memory": "6Gi"}`. Each key replaces that
  value of the size. `"nvidia.com/gpu": 1` asks for a GPU.
- Each environment has one compute pool, and a job service runs on one node of it. The setup creates the pool with
  the smallest instance family, `CPU_X64_XS`: 1 vCPU and 6 GiB per node. `xsmall` fits, and `small` asks for all of
  its CPU. `medium`, `large` and a GPU need a pool of a larger family, and the admin owns the pool
  (`admin-add-environment-and-grants`). `SHOW COMPUTE POOL INSTANCE FAMILIES` lists the families of the account.
- The pool bills per node while it runs. It adds nodes, up to its maximum, while job services wait for room, and
  suspends 5 minutes after the last one ends. A larger size fits fewer job runs on a node and costs more credits.
- Start with the default. Raise the size one step when a job run is killed for memory
  (`maintain-snowflake-jobs`).

## Environment variables

- `env` sets environment variables of the job, for example a dlt setting such as `NORMALIZE__WORKERS`. Any name
  works, and every value is a fixed text. A value from the dlt configuration of the job is not supported.
- The app stores the values with the job, and from `control_plane` up dltHub does too. A secret never goes here: it
  goes to the secrets file of the profile (`setup-secrets`).
- A variable that dltHub sets for every job keeps dltHub's value.
- `RUNTIME__DLTHUB_DSN` sends the telemetry of dlt to the user's own address. At `observability`, dltHub's address
  replaces it.

## How integrations add up

A job service reaches a host outside Snowflake only through an external access integration. It gets them in this
order, and each one only adds hosts: none takes away a host that another one allows.

| Order | Integration | Who controls its hosts |
|---|---|---|
| 1 | the integration of the environment | the admin. As the setup creates it: every host on port 443 |
| 2 | the data plane integration, at `observability` | the admin: the data plane host of the organization |
| 3 | the workspace's own: `workspace_integration`, or the one that deploy makes from `egress_hosts` | the admin, or the deploying role |
| 4 | the job's own: `require.instance.integration` | the admin |

So the integration of the environment is the least egress that every job gets. Plain HTTP (port 80) is not open by
default.

## Choosing egress

As the setup creates it, the integration of the environment lets a job send any data that its role reads to any
host on port 443. A host on another port (a database on 5432, a bastion host on 22), or an environment whose rule
the admin narrowed, needs integration 3 or 4. Ask the user for the hosts and the ports, and who should control
them:

```toml
[snowflake.deploy]
egress_hosts = ["db.example.com:5432"]        # deploy writes the rule and its integration
# workspace_integration = "ANALYTICS_EGRESS"  # or: an admin's integration, used as it is
```

- **`egress_hosts`**, for every job of the workspace: quick, and the hosts live in the code. The deploying role owns
  the rule, so it limits mistakes and the packages of the jobs, not the role. It allows no secret.
- **`workspace_integration`**, for every job of the workspace: the admin owns the rule, and the deploying role
  cannot add hosts. It can allow the secrets of the workspace, when the integration of the environment does not.
- **The job's own integration**, for the hosts of one job: the admin creates it and grants it to the deploying role.
  The name is an unquoted Snowflake identifier.

A workspace takes one of `egress_hosts` and `workspace_integration`, never both.

**STOP**: show the setting and get a yes before you write it.

## What needs an admin

- a pool of a larger family, for `medium`, `large` or a GPU;
- the job's own integration, or a `workspace_integration`, created and granted to the deploying role;
- the first `egress_hosts` of a workspace, when the deploying role has no `CREATE INTEGRATION`: deploy stops and
  prints the SQL for the admin;
- a narrower rule for the environment.

The admin runs (`admin-add-environment-and-grants`). `integrations.md` there has how the admin creates an
integration.
