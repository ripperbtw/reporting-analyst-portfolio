# Project 02 — Automated CRM Reporting

**SQL · SQLite · Power BI · DAX**

A SQLite reporting layer and an interactive Power BI report on the public
Kaggle CRM Sales Opportunities dataset. SQL prepares the reporting mart; six
DAX measures turn it into a month-sliced Sales Overview page.

**Quick navigation:** [Dashboard preview](#visual-preview) · [SQL reporting results](output/report.md) · [Power BI project](bi/crm-sales-dashboard/CRM%20Sales%20Dashboard.pbip) · [SQL queries](queries/) · [Output files](#output-files) · [Methodology](#methodology) · [Tests](#tests) · [Portfolio overview](../README.md)

## Project Overview

This is the reporting-layer build for the CRM data. A normalized SQLite view
is the single cleaning and KPI layer. Eight SQL queries produce monthly,
weekly, office, product, manager and sector reports; a 6,711-row closed-deal
mart feeds a Power BI Project with six DAX measures and an interactive page.
The Power BI layer is a real PBIP (TMDL semantic model + PBIR report), not a
screenshot or static image.

## Business Problem

The same CRM pipeline needs consistent answers about revenue, win rate and
performance by office, product and manager. Repeating those definitions in
separate spreadsheets makes numbers difficult to trust or maintain.

The SQL layer puts the definitions in one place. Power BI then gives a
business user a single view to select a month and explore the result without
changing a workbook.

## Visual Preview

![Power BI CRM Sales Performance dashboard for December 2017, showing revenue and win-rate KPI cards, a ten-month revenue trend, regional office and product bar charts, and a manager performance table](bi/dashboard-preview.png)

*Sales Overview page, default month `2017-12`.*

Technical views: [Power BI report notes](bi/README.md) · [SQL output report](output/report.md) · [BI data mart](bi/data/opportunities.csv)

## Dataset and Scope

- **Source:** [CRM + Sales + Opportunities](https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities) by Mursaleen Ameer (`innocentmfa`), Apache License 2.0. Raw CSVs are unmodified in [`../data/raw/`](../data/raw/); see [data notes](../data/README.md).
- **Coverage:** 8,800 opportunities; 6,711 closed (4,238 Won, 2,473 Lost); 2,089 open. Closed-deal KPIs cover the close-date window 2017-03-01 to 2017-12-31.
- **BI mart:** [`bi/data/opportunities.csv`](bi/data/opportunities.csv) contains 6,711 closed opportunities and 14 columns exported from `v_opportunities`.
- **Scope:** SQLite via Python's standard library for the SQL layer; Power BI Desktop for the PBIP report. In production the BI model would connect to a warehouse view; here a CSV mart is used so the project opens without a database server.

## Methodology

### SQL transformation and reporting

[`schema.sql`](schema.sql) defines the raw tables and `v_opportunities`.
The view normalizes `GTXPro` to `GTX Pro`, labels missing accounts `Unknown`,
joins manager and regional office from `sales_teams`, and derives
`won_revenue`, `cycle_days` and `close_month`. It retains raw and cleaned forms
(`product_raw` / `product` and `account_raw` / `account`) for auditability.

- **Won revenue:** `close_value` for Won deals only.
- **Win rate:** Won / (Won + Lost); open opportunities are excluded.
- **Average deal size:** won revenue / won deals.
- **Sales cycle:** close date minus engage date, averaged over won deals.

[`build_database.py`](build_database.py) loads the raw CSVs into SQLite.
[`run_reports.py`](run_reports.py) runs the eight SQL files in
[`queries/`](queries/):

| Query | Output |
|---|---|
| [`monthly_kpis.sql`](queries/monthly_kpis.sql) | Monthly revenue, deal counts, win rate, average deal and month-over-month movement |
| [`weekly_kpis.sql`](queries/weekly_kpis.sql) | 43 full Monday–Sunday weeks and the revenue reconciliation |
| [`office_summary.sql`](queries/office_summary.sql) | Regional-office performance for a selected month |
| [`product_summary.sql`](queries/product_summary.sql) | Product revenue, share, deals, win rate and average deal |
| [`manager_summary.sql`](queries/manager_summary.sql) | Manager revenue, deals, win rate and average deal |
| [`sector_summary.sql`](queries/sector_summary.sql) | Account-sector performance |
| [`open_pipeline.sql`](queries/open_pipeline.sql) | Open-stage counts and missing-account visibility |
| [`data_quality_checks.sql`](queries/data_quality_checks.sql) | Source, normalization and integrity checks |

SQL techniques demonstrated: CTEs, joins, conditional aggregation, `CASE`,
window functions (`LAG`, `AVG OVER`, `COUNT OVER`, `SUM OVER`), date arithmetic,
views and data-quality checks.

The run writes CSV results, [`output/report.md`](output/report.md) and
[`output/validation.json`](output/validation.json). `export_bi_data.py` then
exports the SQL view to the closed-deal BI mart.

### Power BI semantic model and report

- **Model:** one `Opportunities` table (14 columns, 6,711 rows) and six DAX
  measures in [`measures.dax`](bi/measures.dax): `Won Revenue`, `Won Deals`,
  `Lost Deals`, `Win Rate`, `Avg Deal Size` and `Closed Deals`.
- **Report page:** `Sales Overview` — four KPI cards, a month dropdown slicer,
  a monthly revenue column chart, regional-office and product bar charts, and
  a manager performance table.
- **Interaction:** the slicer defaults to `2017-12` and filters the cards and
  selected-month visuals. The monthly trend uses a `NoFilter` visual interaction
  so it always shows all ten months of 2017.
- **Opening the report:** after cloning, run
  `python sql-reporting/export_bi_data.py` once. This writes the mart and runs
  [`bi/set_data_folder.py`](bi/set_data_folder.py), which sets the model's
  `DataFolder` to your local checkout because Power BI's file connector needs
  an absolute path. If the mart already exists, run
  `python sql-reporting/bi/set_data_folder.py` alone. The committed TMDL contains
  a neutral placeholder, not a personal path.

See [Power BI report notes](bi/README.md) for the model and visual details, and
[design notes](../docs/design-notes.md) for the shared visual system.

## Workflow

```mermaid
flowchart LR
    A["Raw CRM CSVs<br/>8,800 opportunities"] --> B["SQLite<br/>schema + v_opportunities"]
    B --> C["8 SQL reporting queries<br/>CSV outputs + validation"]
    C --> D["BI mart<br/>6,711 closed deals"]
    D --> E["Power BI model<br/>6 DAX measures"]
    E --> F["Sales Overview<br/>month slicer · default 2017-12"]
    classDef data fill:#EFF6FF,stroke:#1D4ED8,color:#1E3A8A,stroke-width:1.5px;
    classDef stage fill:#FFFFFF,stroke:#1D4ED8,color:#1E3A8A,stroke-width:1.5px;
    classDef finish fill:#1D4ED8,stroke:#1E3A8A,color:#FFFFFF,stroke-width:1.5px;
    class A data;
    class B,C,D,E stage;
    class F finish;
    linkStyle default stroke:#1D4ED8,stroke-width:1.5px;
```

## Key Results

| Measure | Value |
|---|---:|
| Opportunities | 8,800 |
| Closed (Won + Lost) | 6,711 |
| Won / Lost | 4,238 / 2,473 |
| Open | 2,089 |
| 2017 won revenue | $10,005,534.00 |
| 2017 win rate | 63.2% |
| 2017 average deal size | $2,360.91 |
| 2017 average won sales cycle | 51.8 days |
| December 2017 won revenue | $1,131,573.00 |
| December 2017 won deals | 511 |
| December 2017 win rate | 78.5% |
| December 2017 average deal size | $2,214.43 |
| 43 full weeks — revenue | $9,839,871.00 |
| Days outside full weeks — revenue | $165,663.00 |
| Reconciliation difference | **$0.00** |

The default December slice reports **$1,131,573** from **511** won deals at a
**78.5%** win rate. For the full year, revenue and win rate both move sharply
by close month; the dataset has no targets or budgets, so the report compares
actuals month over month rather than plan versus actual.

## Data Quality and Validation

The checks are reproducible in [`output/data_quality_checks.csv`](output/data_quality_checks.csv)
and described in [`output/report.md`](output/report.md).

- **Integrity:** 0 duplicate `opportunity_id` values; 0 missing sales agents;
  0 missing accounts on closed deals; 0 Won deals with a missing close date or
  non-positive close value; 0 Lost deals with positive value; 0 closed deals
  with close date before engage date or outside 2017.
- **Product normalization:** 1,480 rows use the label `GTXPro`, which is not in
  the product master. The reporting view maps it to `GTX Pro` (729 won deals;
  $3,510,578 of won revenue).
- **Missing fields:** 1,425 opportunities have no account; all are open.
  Missing accounts are shown as `Unknown` for pipeline views; closed-deal
  revenue is fully attributable. 500 records miss `engage_date`, all
  Prospecting; 2,089 open records miss close date and value. These are expected
  by stage and excluded from closed-deal KPIs.
- **Totals:** 43 full weeks plus five days outside full weeks reconcile to the
  2017 total: $9,839,871 + $165,663 = $10,005,534, difference **$0.00**.
- **Cross-check:** `run_reports.py` validates the SQL outputs and the Excel
  workbook is tested against the SQL results.

## Output Files

| File | Contents |
|---|---|
| [`output/report.md`](output/report.md) | Full narrative: headline numbers, monthly, office, product, manager, sector, weekly reconciliation, open pipeline, quality checks |
| [`output/monthly_kpis.csv`](output/monthly_kpis.csv) | Ten monthly KPI rows |
| [`output/weekly_kpis.csv`](output/weekly_kpis.csv) | Weekly revenue and counts |
| [`output/office_summary_2017-12.csv`](output/office_summary_2017-12.csv) | Office summary for December 2017 |
| [`output/product_summary_2017-12.csv`](output/product_summary_2017-12.csv) | Product summary for December 2017 |
| [`output/manager_summary_2017-12.csv`](output/manager_summary_2017-12.csv) | Manager summary for December 2017 |
| [`output/sector_summary_2017-12.csv`](output/sector_summary_2017-12.csv) | Sector summary for December 2017 |
| [`output/open_pipeline.csv`](output/open_pipeline.csv) | Open opportunities by stage |
| [`output/data_quality_checks.csv`](output/data_quality_checks.csv) | Reproducible quality checks |
| [`output/validation.json`](output/validation.json) | Machine-readable validation results |
| [`bi/data/opportunities.csv`](bi/data/opportunities.csv) | 6,711-row closed-deal BI mart |
| [`bi/dashboard-preview.png`](bi/dashboard-preview.png) | Power BI page preview |
| [`bi/crm-sales-dashboard/CRM Sales Dashboard.pbip`](bi/crm-sales-dashboard/CRM%20Sales%20Dashboard.pbip) | Editable Power BI Project |

## How to Run

From the repository root:

```bash
python -m pip install -r requirements.txt
python sql-reporting/build_database.py
python sql-reporting/run_reports.py
python sql-reporting/export_bi_data.py
```

Only the Python standard library is required for the SQL part.
`build_database.py` creates `reporting.db` from the raw CSVs and `schema.sql`;
`run_reports.py` runs every query and writes the outputs plus the report.
`export_bi_data.py` rebuilds the SQLite database, exports the closed-deal BI
mart and sets the model's `DataFolder` to your local checkout.

To view the dashboard, open
[`CRM Sales Dashboard.pbip`](bi/crm-sales-dashboard/CRM%20Sales%20Dashboard.pbip)
in **Power BI Desktop** and click **Refresh** if data is not loaded. If you
only need to repoint the model, run
`python sql-reporting/bi/set_data_folder.py`. No database server is needed.

## Tests

From the repository root:

```bash
python -m unittest tests.test_sql_reports tests.test_bi_project -v
```

The **7 SQL tests** in [`tests/test_sql_reports.py`](../tests/test_sql_reports.py)
cover source counts, full-year metrics, monthly KPIs, 43-week reconciliation,
data-quality counts, December slices and normalization. The **6 BI tests** in
[`tests/test_bi_project.py`](../tests/test_bi_project.py) check the mart,
TMDL model, DAX measures, report visuals, default month, trend interaction and
design palette. The Excel suite cross-checks the SQL outputs. In total the
portfolio has **31 tests**; see [Reproducibility](../README.md#reproducibility).

## Limitations

- The dataset describes a fictional company, is limited to 2017 and contains
  no targets, budgets, costs or margin. The report is descriptive; it does not
  claim profitability or forecast future performance.
- Power BI connects to a CSV mart exported from SQL rather than a live
  warehouse. Refresh order is SQL build, export, then Power BI refresh.
- The deliverable is a local PBIP project in Power BI Desktop; it is not a
  published Power BI Service report. Service publishing, scheduled refresh and
  security configuration are outside this project's scope.
- The month slicer intentionally leaves the monthly trend unfiltered so the
  full-year pattern remains visible, and the trend is limited to the ten months
  present in the source.
- The source has missing fields for open opportunities only; they are handled
  explicitly and never included in won-revenue calculations.

## License and Data Sources

- **Data:** [CRM + Sales + Opportunities](https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities)
  by Mursaleen Ameer (`innocentmfa`), **Apache License 2.0**. Raw files are
  unmodified. See [`../data/README.md`](../data/README.md),
  [`../data/LICENSE-APACHE-2.0.txt`](../data/LICENSE-APACHE-2.0.txt) and
  [`../data/NOTICE.md`](../data/NOTICE.md).
- **Code and documentation in this repository:** MIT; see
  [`../LICENSE`](../LICENSE).
