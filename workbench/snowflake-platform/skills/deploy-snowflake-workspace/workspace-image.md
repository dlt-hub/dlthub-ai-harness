# The workspace image

Read this when a job needs more than Python packages in its image (system packages, certificates, an SSH client
for a bastion host), when the image is built outside deploy, or when CI deploys the workspace.

**Reference**: [Image registry and repository](https://docs.snowflake.com/en/developer-guide/snowpark-container-services/working-with-registry-repository)

## What goes in and what never does

- **In**: the base image, the requirements that `uv.lock` pins, the workspace files that `.gitignore` does not
  exclude, and the config files of the environment. Its tag is a hash of its content, so the same code makes the
  same image.
- **Never**: a secrets file and the `.git` folder. Deploy pushes the secrets as Snowflake secrets instead.
- The config files are readable in the image, and every role that can read the image repository can pull it. A
  value that must stay private goes into a secrets file.
- By default, the workspace images of an environment share its repository: every deploying role of the environment
  can pull every image and push any tag. The admin can give a workspace a repository of its own.

## The base image and the plugin version

The base image `dlthub-base:<version>` holds dlt, `dlthub-snowflake` and the runner of the job services. Its tag is
the version of `dlthub-snowflake`, and the admin pushes one per version to each environment. A workspace builds on
the base image of the `dlthub-snowflake` that its lock pins. After an upgrade of `dlthub-snowflake`, deploy needs the
base image of the new version: the admin pushes it (`admin-upgrade-context-runner`). A new base image makes a new
workspace image.

## How deploy builds it

- Deploy builds with `docker buildx build` (buildx 0.26 or later) and pushes with a session token of the deploy
  connection. Only the build and the push get the token. The docker logins of the user do not change.
- Compute pools run `linux/amd64`. On an arm64 machine the build needs emulation: Docker Desktop has it, and on a
  Linux CI runner `docker/setup-qemu-action` adds it.
- `deploy --show-dockerfile` and `deploy --show-requirements` print what deploy builds, without a connection.

## Customize the Dockerfile

The image builds on `.dlthub/snowflake/deploy/Dockerfile`. The first deploy, or dry run, creates it from a template,
and deploy never overwrites it. Every environment uses it. Deploy declares `DLTHUB_BASE_IMAGE` and adds the
requirements and the workspace files to the last stage. Keep `FROM ${DLTHUB_BASE_IMAGE}` in that stage.

A database behind a bastion host needs an SSH client and the known host keys:

```dockerfile
FROM ${DLTHUB_BASE_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends openssh-client \
    && rm -rf /var/lib/apt/lists/*
COPY ssh/known_hosts /etc/ssh/ssh_known_hosts
```

- Keep keys out of the image: the job reads them from its secrets (`setup-secrets`).
- The bastion host on port 22 needs egress of its own: [job-instance.md](job-instance.md).
- **STOP**: show the change of the Dockerfile and get a yes. Commit the file.

## Build the image yourself

Eject the build context, build and push the image with your own tools, then deploy the image:

```sh
uv run dlthub snowflake deploy --eject ../image   # a new directory outside the workspace; prints the image to push
# build ../image for linux/amd64 and push it as the image that --eject printed
uv run dlthub snowflake deploy --image <tag>      # builds and pushes nothing
```

- The build context has the same files as the image, and no secrets file. Its `Dockerfile` pins the base image by
  its digest and uses `RUN --mount`, so the build needs BuildKit (`docker buildx`).
- `--image` takes a tag in the repository that `--eject` printed, or a full reference with a tag or a digest.
  Deploy only checks that the registry has the image, never what is in it: build it from the files that `--eject`
  wrote for the same workspace and environment. `run <job> --image <tag>` works the same way.

## Deploy from CI

- **Identity.** CI deploys as a service user that holds the deploying role, with a key pair or, as below, with OIDC.
  For production, no person holds that role. Whoever can change the code that CI deploys has the rights of the
  role: protect that branch as you protect the role.
- **Secrets.** CI writes the secrets files of the environment from its secret store before deploy, and deploy pushes
  them.
- **Ids.** CI reads the ids of the workspace deployment from the committed `.dlt/config.toml`.
- **Connection.** Deploy does not use the temporary connection (`-x`) of the Snowflake CLI. Name the deploy
  connection with `connection_name` in `[snowflake.deploy]`.

In GitHub Actions, with an image built by the runner:

```yaml
permissions:
  id-token: write
  contents: read
steps:
  - uses: actions/checkout@v4
  - uses: astral-sh/setup-uv@v6
  - uses: snowflakedb/snowflake-actions@v3
    with:
      use-oidc: true
  - run: uv run dlthub snowflake deploy --eject ${{ runner.temp }}/image
  - env:
      SNOWFLAKE_ACCOUNT: ${{ secrets.SNOWFLAKE_ACCOUNT }}
    run: snow spcs image-registry login -x
  - uses: docker/setup-buildx-action@v3
  - uses: docker/build-push-action@v6
    with:
      context: ${{ runner.temp }}/image
      platforms: linux/amd64
      provenance: false   # one plain image manifest, as deploy pushes
      sbom: false
      push: true
      tags: <repository url>/<image name>:${{ github.sha }}
  - run: uv run dlthub snowflake deploy --image ${{ github.sha }}
```

A runner with docker can deploy with a plain `deploy` instead: it builds and pushes the image itself.
