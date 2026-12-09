# Phase 8 structured analytics

Open Workspaces, choose an analyst-enabled workspace and use **Sales analytics**. Try **Daily gross sales**, **Weekly orders**, **Units by product**, or **Gross sales by category**. The existing monthly summary continues to show one row per observed month.

The API accepts a question at POST /api/v1/workspaces/{space}/analytics. A local question grammar selects the metric, grouping, and approved source. It can correct one unambiguous misspelling. The PostgreSQL query must match an approved SQLGlot syntax tree. The receipts view joins payments to orders. The items view joins order lines to orders, products and categories. Amounts use integer cents. Run the README migration and bootstrap steps on existing installations and restart the API to load its separate analytics login.

The reader executes in a repeatable-read, read-only transaction with a three-second statement timeout. Both views enforce workspace and actor permissions. Results with more than 500 groups are rejected. Transient connection or serialization failures get one retry. The API reconciles grouped values against an independent aggregate on the same view and snapshot. Each response includes its source query, query fingerprint, execution timestamp and chart mapping.

The panel shows bars with exact values, population summaries, latest observed period change, and outliers using inclusive quartiles and 1.5 times the interquartile range. Pearson correlation uses the actual observation dates. Summaries use the entire observed population. Empty periods are omitted and period comparisons do not adjust for partial periods. Confidence intervals are omitted because the inputs are a complete dataset with no sampling model. Queries cover the full workspace date range. Additional subject areas, filters and unrestricted natural-language questions require extending the catalog.

## Local verification

March and April gross sales matched the committed small-42 fixture at 4,845,310 and 4,116,486 cents. Grouping by day produced 56 groups with the same total. Weekly order counts produced 10 groups and 2,352 orders. Units by product produced 24 groups and 2,352 units. The local Next.js proxy served these analyses and the workspace page returned HTTP 200.

The backend suite passed all 23 tests. Ruff lint and formatting, strict mypy, the web check and the production Next.js build passed. Browser interaction was not manually verified.
