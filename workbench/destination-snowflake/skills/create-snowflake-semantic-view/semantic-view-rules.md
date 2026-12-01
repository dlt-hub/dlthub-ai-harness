# From the model to a semantic view

Read this at step 2 of `create-snowflake-semantic-view`.

## How each part of the model becomes a part of the view

**Logical tables**, one for each CDM table:
- **alias**: the business name of the ontology entity, plural, in snake case: `Order` becomes `orders`;
- **PRIMARY KEY**: the surrogate key of the CDM table;
- **WITH SYNONYMS**: the `references` of the concept in `taxonomy.json`, the Business Ontology synonyms, and the
  everyday words of the ontology description;
- **COMMENT**: the description of the ontology entity, or the Business Ontology definition when there is one.

**Relationships**, one for each CDM `ref`, named `<from>_to_<to>`.

**Facts and dimensions**, from the CDM columns of each logical table:
- skip surrogate keys, `source_id`, `source_pipeline` and the `_dlt_*` columns;
- **facts**: the numeric measures (the CDM notes say additive or non-additive), and row values that the questions
  need, for example `orders.net_amount AS orders.amount - orders.discount`;
- **dimensions**: the descriptive attributes and the dates, with the date parts that the questions use;
- business names without `_sk` and source suffixes, synonyms where the questions use other words, a short comment.

**Metrics**:
- a base metric goes on the table that owns the rows: `orders.revenue AS SUM(orders.net_amount)`;
- a ratio across tables is a derived metric without a table prefix:
  `average_order_value AS orders.revenue / NULLIF(orders.order_count, 0)`;
- a snapshot measure, a balance or a stock level, uses `NON ADDITIVE BY` its date dimension.

**Instructions for Cortex** (`AI_SQL_GENERATION`): the currency, the fiscal calendar, sentinel rows such as
`UNKNOWN`, the default reading of an ambiguous metric, how "this quarter" is computed.

## Snowflake rules

From the [validation rules](https://docs.snowflake.com/en/user-guide/views-semantic/validation-rules) of Snowflake
and from views that failed to deploy. The docs do not say all of them.

- **No self-references.** A logical table cannot reference itself (employee to manager). Declare a second logical
  table over the same physical table (`sales_reps` and `managers` over `DIM_EMPLOYEE`) and relate the two.
- **Relationships are many-to-one or one-to-one.** The referenced columns must be the `PRIMARY KEY` or a `UNIQUE`
  key of the referenced logical table.
- **Several paths between two tables: each metric names its path.** Two relationships may join the same two tables,
  for example a flight to its departure and its arrival airport. A metric then picks one with `USING`:
  `flights.departure_count USING (flight_departure_airport) AS flights.flight_count`. The relationship starts at the
  table of the metric, and a derived metric cannot have `USING`. A metric without it fails with `Multi-path
  relationship` when it is queried with a dimension of the other table, and the two tables cannot use each other's
  facts and dimensions. See [multiple relationship paths](https://docs.snowflake.com/en/user-guide/views-semantic/sql#specifying-the-relationship-for-a-metric-when-multiple-relationship-paths-exist).
  Two simpler options: for dates in several roles (ordered, shipped, paid), define date dimensions on the fact from
  its own date columns (`DATE_TRUNC('quarter', orders.shipped_at)`); or give a dimension that two paths reach a
  second logical table with a role name.
- **Granularity.** A fact or a dimension can use columns of the tables that it points to. A value from the "many"
  side needs an aggregate.
- **Roll-ups use defined names.** A roll-up across tables (`orders.line_count AS COUNT(order_lines.line_id)`) must
  use facts or dimensions that the view defines, not raw columns.
- **New names for changed values.** When an expression changes a column, give the fact or the dimension its own
  name. A boolean stage column gets its own dimension (`stages.is_won AS stages.stage_is_won`), and facts on a
  related table can then use it.
- **Dates relative to today** (`DATEDIFF('day', orders.ordered_at, CURRENT_DATE())`) work as dimensions and in
  `WHERE`.
- **Clause order**: `TABLES`, `RELATIONSHIPS`, `FACTS`, `DIMENSIONS`, `METRICS`, then `COMMENT`,
  `AI_SQL_GENERATION`, `AI_VERIFIED_QUERIES`. A clause out of order fails to compile.

## A complete view

It deploys as written, on tables with these columns:

```sql
-- sales_model: orders, customers, sales reps and their managers
CREATE OR REPLACE SEMANTIC VIEW ANALYTICS.SALES_MODEL.SALES_MODEL_SV
  TABLES (
    orders AS ANALYTICS.SALES_MODEL.FACT_ORDER PRIMARY KEY (order_sk)
      WITH SYNONYMS ('sales', 'purchases') COMMENT = 'One order placed by a customer.',
    customers AS ANALYTICS.SALES_MODEL.DIM_CUSTOMER PRIMARY KEY (customer_sk)
      WITH SYNONYMS ('account', 'client') COMMENT = 'A company that buys from us.',
    sales_reps AS ANALYTICS.SALES_MODEL.DIM_EMPLOYEE PRIMARY KEY (employee_sk)
      COMMENT = 'The employee who owns the order.',
    -- a second logical table over DIM_EMPLOYEE: no self-reference
    managers AS ANALYTICS.SALES_MODEL.DIM_EMPLOYEE PRIMARY KEY (employee_sk)
      COMMENT = 'The manager of a sales rep.'
  )
  RELATIONSHIPS (
    orders_to_customers AS orders (customer_sk) REFERENCES customers,
    orders_to_sales_reps AS orders (sales_rep_employee_sk) REFERENCES sales_reps,
    sales_reps_to_managers AS sales_reps (manager_employee_sk) REFERENCES managers
  )
  FACTS (
    orders.net_amount AS orders.amount - orders.discount COMMENT = 'Order amount after discounts.'
  )
  DIMENSIONS (
    orders.order_month AS DATE_TRUNC('month', orders.ordered_at) COMMENT = 'Month the order was placed.',
    customers.segment AS customers.customer_segment WITH SYNONYMS ('tier'),
    sales_reps.rep_name AS sales_reps.full_name,
    managers.manager_name AS managers.full_name
  )
  METRICS (
    orders.revenue AS SUM(orders.net_amount) WITH SYNONYMS ('sales', 'turnover')
      COMMENT = 'Net revenue after discounts. The default meaning of revenue.',
    orders.order_count AS COUNT(orders.order_sk),
    average_order_value AS orders.revenue / NULLIF(orders.order_count, 0)
  )
  COMMENT = 'Sales orders by customer, rep and manager.'
  AI_SQL_GENERATION 'Amounts are in EUR. The fiscal year is the calendar year. Exclude customers with segment
''Unknown''.';
```
