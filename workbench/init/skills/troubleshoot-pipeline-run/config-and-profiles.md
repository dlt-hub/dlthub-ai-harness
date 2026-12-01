# Config, secrets and profiles

Read this when a value is missing or the wrong one is used, the run loads into another destination or dataset than
expected, a credential is rejected although it looks set, or the pipeline's state is not where you look for it
(`CannotRestorePipelineException`, a pipeline missing from `local pipeline list`).

Refs:
- Config and secret resolution: https://dlthub.com/docs/general-usage/credentials/setup.md
- Profiles (which config, secrets and state a run uses): https://dlthub.com/docs/hub/pipeline-operations/profiles.md

## Config or secret not found, or the wrong value is used

- **Read the exception message.** It lists the keys in the order they were looked up, most specific first (with the
  pipeline name prefix), and for each key it checks environment variables first, then `secrets.toml`. Put the value at
  one of the listed keys → `setup-secrets`. Never read `secrets.toml`.
- **Secrets are not read from `config.toml`.** A secret stored there is not found.
- **Environment variables override the TOML files.** A stale `SOURCES__...` or `DESTINATION__...` variable wins over a
  value you edit. Check variable names only, never print their values.
- **Source sections follow the Python module** where the source is defined: `sources.<module>.<function>.<key>`, then
  `sources.<module>.<key>`, then `sources.<key>`. Renaming or moving the module changes the section.
- **The profile** can override the value: see **Wrong destination, credentials or state** below.
- **To see which value was used and where it came from**, read the trace ([inspect-the-run.md](inspect-the-run.md)).

## Wrong destination, credentials or state

Config, secrets and pipeline state are per **profile**, and a run uses the active one, `dev` by default. A pipeline
that ran under `dev` is not listed under `prod`. Plain `python` runs use the active profile too.

To check:
```
uv run dlthub profile info                 # the active profile, its data access and settings files
uv run dlthub -v local info                # every file location the active profile reads settings from
```

To run on another profile, or to fix the settings files of one, use the (`setup-profiles`) skill.

## `CannotRestorePipelineException` from `dlt.attach`

The active profile has no state for this pipeline: another profile is active, the script ran from another folder, or
the pipeline never ran.
- **To read the data**, create the same pipeline instead
  (`dlt.pipeline("<name>", destination=..., dataset_name=...).dataset()`): it needs no local state.
- **To resume the run**, check the profile (above) and run from the project root.
