---
name: collect-snowflake-context
description: "Use when a pipeline or a data model is about to be built or updated on Snowflake, or the user asks what Snowflake already knows about a topic or whether that changed: Business Ontology terms, Cortex Sense contexts, existing tables and copies of the data, how people join and filter them, for destination-context.md, a frozen state of what Snowflake knows, and its drift check. Read only."
argument-hint: "[intent] [name]"
---

# Collect the Snowflake context and check it for drift

`.dlthub/ontology/<name>/destination-context.md` is a frozen state of what Snowflake knows about the business of one
topic: the governed terms, the corrections of the team, the tables that exist and how people query them. The skills
that build the model read it before they ask the user. Two jobs:

- **Collect** (steps 1 to 6): the topic has no file yet.
- **Check drift** (step 7): the file exists. Ask Snowflake again and compare.

The SQL of every step is in [evidence-sql.md](evidence-sql.md).

**Reference**: [Business Ontology](https://docs.snowflake.com/en/user-guide/cortex-code/bundled-skills#business-ontology)
(a private preview) · [the `ACCESS_HISTORY` view](https://docs.snowflake.com/en/sql-reference/account-usage/access_history)

## Blockers

- **Read only.** Never create or change terms, Cortex Sense contexts, comments or grants here.
- **Only what Snowflake says.** Every entry of the file names its source. No decision of the user, no gap and no
  plan goes into the file, and you never invent business logic.
- **No credentials, roles, warehouses, row counts or read counts in the file.** Counts change every day and are not
  knowledge. Tell the user those in the session.
- **STOP when the data exists already** (step 4), before any pipeline code.

## 1. Fix the scope

The scope is what you ask Snowflake. Take it from the user's prompt and `$ARGUMENTS`, from the skill that called
you, or from the Scope of an existing file:

- the **topic** and its **name**, the folder in `.dlthub/ontology/`. Reuse the folder of the topic when it exists.
  From `annotate-sources`, the name is its CDM folder name;
- the **questions** that the result must answer, 3 to 5, in the user's own words;
- the **terms** and metrics in those questions, for example "active customer" or "net revenue".

Ask the user once, in one message, only for missing questions and for a term that they take for granted. Do not
ask about tables, schemas or tools: the next steps find them.

## 2. Check which sources answer

Three sources: Business Ontology, Cortex Sense and the query history. Run the check of each one. A source that
fails or returns nothing is out: note it for the Scope and go on. When none answers, say so, write the file with its
Scope only, and return.

## 3. Look up every question and every term

Each one on its own, not the topic only:
1. **Business Ontology**: the terms whose name, synonyms or description match, case-insensitive. Keep the name, the
   domain, the description, the formula and the synonyms.
2. **Cortex Sense**: the `cortex_sense` tool of Cortex Code, or the SQL function. Keep the tables, the terms, the
   example queries, and every correction in its own words: a correction is a standing rule of the team.

## 4. Find the tables that hold the data

1. By term: `cortex search object "<term>" --types=table,view,semantic-view -c <connection>`.
2. By name: the tables that a new pipeline will create.
3. Count the reads of each match in the last 30 days, and give each planned table a verdict:
   - **CLEAR**: no copy outside the target schema;
   - **WARN**: copies exist, each read 50 times or fewer;
   - **CONFLICT**: a copy outside the target is read more than 50 times. Others use this data already.

**STOP on WARN or CONFLICT.** Show the copies, their schema and their reads, and ask: reuse the existing table,
load anyway, or load something else.

Every match goes to the Tables section of the file, without its reads. The verdict and the user's answer go to the
skill that called you.

## 5. Learn from how people query the tables

Pick the seed tables: at most 3, the ones with the most reads that overlap with the questions. Confirm them with the
user. For each one collect the usage of the last 60 days, without your own queries, and read from it:

- the **grain**: one row per what;
- the **joins**: to which table, on which keys;
- the **filters** that most queries apply, for example `status <> 'test'`;
- the **metrics**: the aggregates that people compute;
- **example queries**: the frequent query shapes, cleaned, matched to the questions.

Keep a fact only when the queries of several users show it.

## 6. Write the file

One entry per fact, with a name and its source in brackets, sorted by name in each section. Two states of the file
then compare entry by entry.

**Copy, do not rephrase.** A definition, a formula, a correction and a comment go into the file word for word, also
when Snowflake cuts a long description. An entry that you rephrase shows up as drift at the next check. Leave out
only a sentence of a comment that holds nothing but counts or dates.

```markdown
# <topic>: what Snowflake knows

## Scope
- collected: <date>
- sources: Business Ontology: yes. Cortex Sense: no context. Query history: QUERY_HISTORY only
- questions: 1. <question> 2. <question>
- terms: <term>, <term>
- searched for copies: <the terms and table names of step 4>
- tables: <DB.SCHEMA.TABLE>, <DB.SCHEMA.TABLE>

## Terms
- <term> (<domain>): <definition>. Formula: <formula>. Synonyms: <synonyms> [Business Ontology]

## Rules
- <correction, as the team stated it> [Cortex Sense]
- <DB.SCHEMA.TABLE>: `status <> 'test'` [queries]

## Tables
- <DB.SCHEMA.TABLE>: <what it holds>. Grain: one row per <what>. Columns: <the columns that people read> [queries]

## Keys and joins
- <DB.SCHEMA.A> to <DB.SCHEMA.B>: `a.customer_id = b.id` [queries]

## Metrics
- <name>: `SUM(amount) / NULLIF(COUNT(*), 0)` on <DB.SCHEMA.TABLE> [queries]

## Example queries
- "<question>": <cleaned SQL> [queries]
```

Show the file to the user in short form and get a yes. Then tell the skill that called you, in the session and not
in the file: for each question what is missing (a definition, the data, a query), and the user's decision on
existing copies.

## 7. Check for drift

Run it before the ontology or the transformations of the topic are updated, and when the user asks whether Snowflake
still says the same.

1. Read the Scope of the file: its questions, terms, tables and sources are the recipe.
2. Ask Snowflake again: steps 2 to 5 with exactly that scope. Keep the answer in the session and leave the file.
3. Compare the answer with the file, entry by entry: **added**, **removed**, **changed** (a definition, a formula,
   a synonym, a key, a filter, a column, a metric). A source that answered then and does not answer now is one
   finding. It does not remove the entries of that source. Match as loosely as the file did: a term that the
   collection left out is not added because you would match it now. When an entry differs only in its wording,
   read the source again before you call it a change.
4. No difference: say so and leave the file as it is.
5. A difference: show the user what changed in Snowflake since the date of the file. After a yes, write the new
   state and the new date to the file, so that git shows the change, and hand over the list of changes.

A new question or term of the model is not drift. Add it to the Scope, look it up (steps 3 to 5) and add what you
find.

## Handovers

- **A new pipeline** (`find-source`): go on with the fields and the history that the questions need, and with the
  user's decision on existing copies.
- **A new model** (`annotate-sources`): it reads the file before it asks the user.
- **After a drift**, the list of changes goes down the chain, and each skill changes only what the list touches:
  `annotate-sources` (terms, synonyms, keys) → `create-ontology` (joins, attribute names, rules) → `generate-cdm`
  (only when a key, a grain or a measure changed) → `create-transformation` (the code). Then the keep in sync step of
  (`create-snowflake-semantic-view`) and (`create-snowflake-dynamic-tables`).
- **A source that this agent cannot reach**, for example the `cortex_sense` tool outside Cortex Code →
  (`delegate-to-cortex-code`).
