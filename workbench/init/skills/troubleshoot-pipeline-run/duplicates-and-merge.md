# Duplicates and merge

Read this when a table holds the same row more than once, or rows are missing after a `merge` load, or a switch to
`merge` fails.

Ref: https://dlthub.com/docs/general-usage/merge-loading.md

## Duplicates, or rows missing after a merge

- **`merge` without `primary_key` or `merge_key`** falls back to `append`.
- **Incremental loading does not deduplicate.** Use `merge` with a `primary_key`
  ([incremental-loading.md](incremental-loading.md)).
- **`upsert` expects a unique `primary_key`**: with duplicate keys the result is not deterministic. `delete-insert`
  deduplicates by primary key but picks an arbitrary row, unless you set the `dedup_sort` column hint.
- **Switching an existing `append` table that has child tables to `merge` fails**: dlt adds a NOT NULL `_dlt_root_id`
  column. See **A load fails adding a NOT NULL column** in [schema-and-types.md](schema-and-types.md).
- **Do not run two instances of the same pipeline at the same time** on one machine. They share the working directory
  and the state.
