# Incremental loading

Read this when an incremental resource stops picking up new data, extracts everything on every run, skips or repeats
rows between runs, or fails on its cursor: `IncrementalCursorPathMissing`, `IncrementalCursorPathHasValueNone`,
`IncrementalCursorInvalidCoercion`, `IncrementalPrimaryKeyMissing`.

Ref: https://dlthub.com/docs/general-usage/incremental/troubleshooting.md

## Incremental loading stops picking up new data

Check the stored cursor with `uv run dlthub -v local pipeline info <pipeline_name>`. Look for `last_value` in the
resource state and verify it moves between runs. Also look in the logs for `Bind incremental on <resource_name>`, which
confirms the incremental was bound. A pipeline that runs remotely has stale local state: restore it first (section 1 of
SKILL.md). Then check:

- **Same pipeline between runs.** `pipeline_name`, `destination` and `dataset_name` match the earlier runs, and the
  profile is the same.
- **No reset settings.** `dev_mode` is off and no `refresh` is set.
- **`write_disposition="replace"` resets the resource state on every run.** The cursor then restarts from
  `initial_value`.
- **An `end_value` makes the run a backfill** that does not update the stored cursor.
- **The cursor does not advance until the package is fully loaded.** This is intended: a failed load does not skip
  data. A pending package keeps the cursor where it was until the next run loads it.
- **Recovery rewinds the cursor.** `abort-packages` puts the state back to where it was before the package, and
  `drop --state-only` resets it to `initial_value` ([failed-loads.md](failed-loads.md)).

## Read what the incremental filtered

In the extract metrics (`pipeline.last_trace.last_extract_info.metrics`, or
`uv run dlthub local pipeline trace <pipeline_name> metrics`), a resource with an incremental carries `incremental`
rows next to its own `items_count`:

| Metric | What it counts |
|---|---|
| `unfiltered_items_count` | items the resource yielded, before the cursor filter |
| `items_count` of the resource | items left after the filter |
| `final_unique_hashes_count` | rows on the cursor's last value, kept to deduplicate the next run |

- **Most items filtered on every run**: the source returns everything and the filter runs on this side, a full extract
  each time. Pass `incremental.last_value` to the source, for example as an API parameter or in the `WHERE` of the
  query.
- **Nothing filtered and the same rows every run**: the cursor does not advance. See the section above.
- **Everything filtered, 0 rows loaded**: the stored `last_value`, or an `initial_value` on the first run, is ahead of
  every record the source returned.
- **A large `final_unique_hashes_count`**: many rows share the last cursor value and are read again on every run. Use a
  finer cursor, for example a timestamp instead of a date.

## The cursor path or the primary key is missing

`IncrementalCursorPathMissing` and `IncrementalPrimaryKeyMissing` name the path that was not found, never the name the
records carry. The fix needs that name. Look in this order and stop at the first place that has it:

1. **The trace of the failed run.** The exception is stored with its attributes, and `item` is the record that failed,
   with all its fields: `uv run dlthub -vv local pipeline trace <pipeline_name>`, or the pipeline run trace of a remote
   run.
2. **A log** of the failed run or of an earlier one: a printed record, a schema or column listing, a `SELECT` list.
3. **Other code on the same endpoint or table**: another resource's `cursor_path`, `primary_key` or `columns`, a
   transformation's `select`, a dlt schema under `.dlthub/schemas/` (an exported one under `.dlthub/schemas/export/`).
4. **A comment, a docstring or a README.** This is what an author believed. Confirm it against one of the above before
   you rely on it.

When none of them has the name, read a record from the source or its API reference. Never pick a name by its meaning:
`created_at` is as much a guess as `updated_at` was.

- **Cursor paths and primary keys use the source names**, before the naming convention: `createdAt`, not `created_at`.
  The schema and the destination hold the normalized names.
- **`IncrementalCursorPathHasValueNone`**: the path exists and holds `None`. Construct the incremental with
  `on_cursor_value_missing="include"` or `"exclude"` when such rows are expected.
- **`IncrementalCursorInvalidCoercion`**: a cursor value cannot be compared with the stored one, for example a string
  against a datetime. Make the source yield one type, or set `initial_value` to the type the records carry.

## Rows repeat or go missing between runs

- **Incremental loading does not deduplicate across runs.** Use `write_disposition="merge"` with a `primary_key`
  ([duplicates-and-merge.md](duplicates-and-merge.md)).
- **Late or back-dated rows** arrive with a cursor value behind `last_value` and are filtered out. Re-read a trailing
  window with `lag`: https://dlthub.com/docs/general-usage/incremental/lag.md
- **`row_order`** stops the extract at the first cursor value out of range. A source that does not return records in
  the declared order loses the rows after that point: https://dlthub.com/docs/general-usage/incremental/cursor.md
