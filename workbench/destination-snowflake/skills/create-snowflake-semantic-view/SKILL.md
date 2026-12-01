---
name: create-snowflake-semantic-view
description: "Use when the CDM tables are loaded into Snowflake and the user wants Cortex Analyst, Snowflake Intelligence or an agent to answer questions on the model, or the model changed and the view must follow, for a Snowflake semantic view from the taxonomy, the ontology and the CDM, deployed and validated. Not before the CDM exists, and not for dynamic tables (create-snowflake-dynamic-tables)."
argument-hint: "[cdm-name]"
---

# Create a Snowflake semantic view

One **semantic view** over the CDM tables of one topic: business names, synonyms, relationships, facts, dimensions
and metrics. Cortex Analyst uses it to turn questions into SQL.

**Read first**: [semantic-view-rules.md](semantic-view-rules.md) at step 2. It has how each part of the model
becomes a part of the view, the Snowflake rules that the docs do not all say, and a complete view.

**Reference**: [CREATE SEMANTIC VIEW](https://docs.snowflake.com/en/sql-reference/sql/create-semantic-view)

**Inputs**, in `.dlthub/ontology/<cdm-name>/`:
- `taxonomy.json`: the concepts, their synonyms (`references`) and use cases. `_name` is the CDM name and the dataset;
- `ontology.ison` and `ontology.md`: the entities, their descriptions, relationships, assumptions and gaps;
- `CDM.dbml`: the tables, keys, refs and measure notes;
- `destination-context.md`, when there is one: the questions (Scope), the definitions (Terms), the corrections
  (Rules) and the metrics that people compute (`collect-snowflake-context`).

When one of the first three is missing, run the transformations skills first.

## Blockers

- **The view adds no meaning.** Every name, synonym and description comes from the taxonomy, the ontology and
  Business Ontology. Every table, key and relationship comes from the CDM. Never invent a metric that no question
  or definition asks for.
- **The whole model, not the questions that you know.** A view that is cut to five questions fails the sixth one.
  Leave something out only when the user chooses it, and record the choice as a comment in the DDL.
- **Two stops**: the design (step 3) and every later change (step 6) wait for the user's yes.

## 1. Find the target and check it

The CDM tables are in the schema of the dataset `_name`, in the database of the Snowflake destination. They can be
tables of a dlt transformation or dynamic tables. Check them and the privileges of the role:

```sql
SELECT table_name, row_count FROM <DB>.INFORMATION_SCHEMA.TABLES
WHERE table_schema = '<SCHEMA>' ORDER BY table_name;
SHOW GRANTS ON SCHEMA <DB>.<SCHEMA>;
```

- Every CDM table must exist and have rows. Empty tables: run the transformation into Snowflake first.
- The role needs `CREATE SEMANTIC VIEW` on the schema and `SELECT` on the tables.

Propose the name `<cdm-name>_SV` in the same schema, and confirm it.

## 2. Design the view

By the rules of [semantic-view-rules.md](semantic-view-rules.md):

1. **Logical tables**: one for each CDM table, with the business name, the synonyms and the description.
2. **Relationships**: one for each CDM `ref`.
3. **Facts and dimensions**: every CDM column except keys and lineage columns.
4. **Metrics**: from the questions and the definitions of `destination-context.md` and the Business Ontology
   formulas. When a definition has two readings, define both and say in the comment which one is the default.
5. **Instructions for Cortex** (`AI_SQL_GENERATION`): from the assumptions and gaps of the ontology and the Rules
   of `destination-context.md`.

Ask the user whether to add `AI_VERIFIED_QUERIES`, and warn them: Cortex then replays those queries for those
questions, so the test questions do not test the view any more.

## 3. Confirm the design

Show the logical tables, the relationships, the facts, the dimensions and the metrics, each metric with its
definition. **STOP** and wait for an explicit yes.

## 4. Write and deploy

Write the DDL to `.dlthub/ontology/<cdm-name>/snowflake_semantic_view.sql`. It is the source of truth: commit it.
Run it with the SQL tool of Cortex Code, or with the Snowflake CLI on the connection of the destination (ask for its
name):

```sh
snow sql -c <connection> -f .dlthub/ontology/<cdm-name>/snowflake_semantic_view.sql
snow sql -c <connection> -q "DESCRIBE SEMANTIC VIEW <DB>.<SCHEMA>.<VIEW>"
```

On an error, read the message, fix the DDL and deploy again. Record each Snowflake limit that you hit as a comment
in the DDL, so that the next change keeps the workaround.

## 5. Validate against the CDM

For each question of `destination-context.md`, or each use case of `taxonomy.json` when there is no such file:

1. query the view:
   `SELECT * FROM SEMANTIC_VIEW(<DB>.<SCHEMA>.<VIEW> METRICS orders.revenue DIMENSIONS customers.segment);`
2. answer the same question with plain SQL on the CDM tables;
3. compare. Every answer must match.

`SHOW SEMANTIC DIMENSIONS IN <view> FOR METRIC <metric>;` lists the dimensions that a metric can be cut by. Show the
user a table: question, semantic view, CDM, match. A mismatch is a bug in the view or in a definition: fix it and
deploy again.

Done when every question matches.

## 6. Keep in sync

Run this step when the CDM, the ontology or `destination-context.md` changed, or when the user asks whether the view
is in sync.

1. Compare the deployed view with the file: `SELECT GET_DDL('SEMANTIC_VIEW', '<DB>.<SCHEMA>.<VIEW>');`.
2. Compare the file with the model: tables, columns and refs of the CDM, and questions, terms and rules of
   `destination-context.md`, that are new or gone.
3. Show every difference and the change that you propose. **STOP** for a yes, then deploy (step 4) and validate
   again (step 5).

## Handovers

- **Questions in plain English**, as Cortex Analyst asks them: the bundled `$query-semantic-view` skill of Cortex
  Code, in other agents (`delegate-to-cortex-code`).
- **An agent on the view**: the bundled skills of Cortex Code create one. When an agent misreads a question, fix it
  with an `AI_SQL_GENERATION` rule in the view, not with verified queries.
- **Business Ontology**: the bundled `$business-ontology` skill can import the terms of the view. It writes governed,
  shared terms: only after the user's explicit yes.
- The view reads the CDM tables live, so it needs no job.
