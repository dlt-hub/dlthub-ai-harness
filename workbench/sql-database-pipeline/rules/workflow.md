# SQL database pipeline

## Workflow Entry
**ALWAYS** start with (`find-sql-database-source`).

## Core workflow
1. (`find-sql-database-source`)
2. (`create-sql-database-pipeline`)
3. (`debug-sql-database-pipeline`)
4. (`validate-sql-database-data`)

## Extend and harden
(`adjust-table`), (`add-table`), (`view-sql-database-data`), (`optimize-sql-performance`)

Rows filtered or columns changed before the load (`query_adapter_callback`, `table_adapter_callback`, `add_map`): "Add transformation callbacks" in (`create-sql-database-pipeline`).
