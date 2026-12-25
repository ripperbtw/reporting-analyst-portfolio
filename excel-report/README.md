# Project 03 — Sales & KPI Dashboard

**Excel 2021 · Power Query · PivotTables · PivotCharts**

An Excel dashboard that turns the public Kaggle CRM Sales Opportunities dataset
into a refreshable, month-sliced view of won revenue, win rate, deal size and
team performance.

**Quick navigation:** [Dashboard preview](#visual-preview) · [Workbook](crm-sales-dashboard.xlsx) · [Key results](#key-results) · [Methodology](#methodology) · [Data quality](#data-quality-and-validation) · [Output files](#output-files) · [How to run](#how-to-run) · [Tests](#tests) · [Portfolio overview](../README.md)

## Project Overview

The workbook is the spreadsheet-side reporting build for the portfolio. Power
Query loads and cleans the source CSVs, PivotTables calculate the KPIs, and
PivotCharts, a month slicer and a months table present the results. The
committed workbook is already refreshed and contains cached values.

## Business Problem

A sales manager with an opportunity-level CRM export cannot answer basic
performance questions quickly: how much did we win, how did close rates move,
and which offices, products or managers are ahead? The answer must use
consistent definitions and survive a refresh without manual copy-and-paste.

This dashboard creates one reviewed Excel view for those questions. Its default
slice is **December 2017**; the monthly trend intentionally keeps all ten
months visible for context.

## Visual Preview

![Sales & KPI Dashboard preview for December 2017, with KPI cards, monthly revenue chart, regional office and product charts, and a manager performance table](dashboard-preview.png)

*Main dashboard — the month slicer is set to `2017-12`.*

More views: [Monthly performance table](monthly-preview.png) · [Weekly sales performance](weekly-preview.png) · [Data quality and normalization checks](data-quality-preview.png)

## Dataset and Scope

- **Source:** [CRM + Sales + Opportunities](https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities) by Mursaleen Ameer (`innocentmfa`), Apache License 2.0. The Kaggle dataset describes a fictional company and is stored unmodified in [`../data/raw/`](../data/raw/). See [data notes](../data/README.md).
- **Coverage:** 8,800 opportunities in `sales_pipeline.csv`; 6,711 are closed (4,238 Won, 2,473 Lost) and 2,089 are open.
- **Reporting window:** 2017-03-01 to 2017-12-31. Won revenue is the sum of `close_value` for Won deals; open and Lost deals are excluded from revenue.
- **Scope:** Microsoft Excel 2021 or newer on Windows for rebuilding with COM automation. The workbook is a local desktop deliverable, not a published Excel Online report.

## Methodology

### Power Query — preparation and derived tables

- Loads the four source tables `sales_pipeline.csv`, `accounts.csv`,
  `products.csv` and `sales_teams.csv`; `data_dictionary.csv` is reference only.
- Promotes headers, sets data types and joins team attributes and product
  series to the pipeline.
- Normalizes the invalid product label `GTXPro` → `GTX Pro`.
- Adds `account_filled`, `cycle_days`, `close_month`, `won_revenue`,
  `won_deal`, `lost_deal`, `closed_deal`, `week_start` and `full_week`.
- Builds `ClosedOpportunities` (6,711 closed deals) and `WeeklyData` (closed
  deals in complete Monday–Sunday weeks), each with a readable `week_label`.

The data folder is a one-cell table, **Parameters!A2**. Its value is a formula
that derives `../data/raw` from the saved workbook's own location. Keep the
workbook in `excel-report/` inside the repository; no path editing is needed.
Click **Data → Refresh All** after opening.

### PivotTables, charts and interaction

| PivotTable | Source query | Purpose |
|---|---|---|
| `pvtMonthly` | ClosedOpportunities | Monthly KPI table with grand total |
| `pvtWeekly` | WeeklyData | 43 full weeks with grand total |
| `pvtTrend` | ClosedOpportunities | Monthly won revenue for the 2017 trend chart |
| `pvtKPI` | ClosedOpportunities | Base totals for the four dashboard KPI cards |
| `pvtOffice` | ClosedOpportunities | Regional-office chart |
| `pvtProduct` | ClosedOpportunities | Product chart |
| `pvtManager` / `pvtManagerDash` | ClosedOpportunities | Manager detail and dashboard table |

That is **8 PivotTables, 3 PivotCharts and one month slicer**. The slicer
controls `pvtKPI`, `pvtOffice`, `pvtProduct` and `pvtManagerDash`. `pvtTrend`
shares a separate PivotCache so the monthly trend always shows all ten months.
Win rate and average deal size are formulas beside the PivotTable totals. The
default slicer selection is **2017-12**.

### Design

White background, one royal-blue accent (`#1D4ED8`), pale-blue card fills and
no decorative underlines. The weekly Won revenue cells keep a soft blue
gradient data bar with its scale capped at 900,000 so the right-aligned
numbers stay readable. The complete visual system is documented in
[design notes](../docs/design-notes.md).

## Workflow

```mermaid
flowchart LR
    A["Raw CSVs<br/>4 source tables"] --> B["Power Query<br/>6 queries"]
    B --> C["Reporting tables<br/>ClosedOpportunities · WeeklyData"]
    C --> D["8 PivotTables<br/>3 PivotCharts"]
    D --> E["Dashboard<br/>month slicer · default 2017-12"]
    classDef data fill:#EFF6FF,stroke:#1D4ED8,color:#1E3A8A,stroke-width:1.5px;
    classDef stage fill:#FFFFFF,stroke:#1D4ED8,color:#1E3A8A,stroke-width:1.5px;
    classDef finish fill:#1D4ED8,stroke:#1E3A8A,color:#FFFFFF,stroke-width:1.5px;
    class A data;
    class B,C,D stage;
    class E finish;
    linkStyle default stroke:#1D4ED8,stroke-width:1.5px;
```

## Key Results

| Measure | Full year 2017 | Default slice: December 2017 |
|---|---:|---:|
| Won revenue | **$10,005,534.00** | **$1,131,573.00** |
| Won deals | 4,238 | 511 |
| Win rate | 63.2% | 78.5% |
| Average deal size | $2,360.91 | $2,214.43 |

The dataset contains **8,800** opportunities, **6,711** of them closed and
**2,089** open. The weekly view sums **43 full weeks** to $9,839,871.00;
the remaining days contribute $165,663.00 and bring the total to
$10,005,534.00 — a reconciliation difference of **$0.00**.

## Data Quality and Validation

The `Data_Quality` sheet documents checks on the raw data; the raw CSVs are
never edited.

- **Label normalization:** 1,480 `GTXPro` rows are normalized to `GTX Pro`
  (729 won deals; $3,510,578 of won revenue).
- **Missing accounts:** 1,425 rows have no account, all open opportunities
  (1,088 Engaging and 337 Prospecting); closed deals have a complete account.
  Missing accounts are shown as `Unknown` in pipeline views.
- **Open-stage fields:** 500 records miss `engage_date`, all Prospecting; 2,089
  open records miss close date and value. These are expected for their stage
  and excluded from closed-deal KPIs.
- **Integrity:** 0 duplicate `opportunity_id` values; 0 missing accounts among
  closed deals; 0 Won deals with a missing close date or non-positive value;
  0 Lost deals with a positive value.
- **Control total:** full-week revenue plus days outside full weeks equals the
  annual won revenue with a **$0.00** difference.

See the [data quality preview](data-quality-preview.png) and the
[CSV checks written by the SQL build](../sql-reporting/output/data_quality_checks.csv).

## Output Files

| File | Purpose |
|---|---|
| [`crm-sales-dashboard.xlsx`](crm-sales-dashboard.xlsx) | Refreshed workbook with Power Query, PivotTables, charts, slicer, monthly, weekly and quality views |
| [`dashboard-preview.png`](dashboard-preview.png) | Main dashboard for December 2017 |
| [`monthly-preview.png`](monthly-preview.png) | Monthly performance table for all ten months |
| [`weekly-preview.png`](weekly-preview.png) | 43 complete weeks with the revenue data bar |
| [`data-quality-preview.png`](data-quality-preview.png) | Snapshot of raw-data checks and normalization |
| [`build_power_query_workbook.py`](build_power_query_workbook.py) | Builder that creates the refreshed workbook |

## How to Run

Requires Windows, Microsoft Excel 2021 or newer, and the packages in
[`../requirements.txt`](../requirements.txt). From the repository root:

```bash
python -m pip install -r requirements.txt
python excel-report/build_power_query_workbook.py
```

If you are already inside `excel-report/`, the equivalent local commands are
`python -m pip install -r ..\requirements.txt` and
`python build_power_query_workbook.py`.

The builder uses Excel COM automation so the saved workbook contains real
Power Query definitions, PivotCaches, PivotTables, a slicer and PivotCharts.
The committed workbook is already refreshed. For viewing only, open
[`crm-sales-dashboard.xlsx`](crm-sales-dashboard.xlsx) in Excel and use
**Data → Refresh All** if needed.

## Tests

From the repository root:

```bash
python -m unittest tests.test_excel_workbook -v
```

The **7 Excel tests** in [`tests/test_excel_workbook.py`](../tests/test_excel_workbook.py)
check the workbook package and key views, Power Query/Pivot/slicer parts,
formula and ratio links, monthly and weekly PivotTable values, the data-quality
sheet, the default dashboard month and parity with SQL results. The full
portfolio suite has 31 tests; see [Reproducibility](../README.md#reproducibility).

## Limitations

- The dataset describes a fictional company and covers closed deals from one
  reporting period. Without targets or budgets, the report describes actuals
  and month-over-month movement, not plan versus actual.
- Full workbook regeneration depends on Windows and Excel 2021 or newer because
  it uses Excel COM automation. The committed workbook opens without a rebuild.
- The monthly trend chart is deliberately outside the slicer interaction; it
  always shows all ten months, while the cards and selected-month views change.
- Excel is a local desktop deliverable. Sharing or scheduled refresh would
  require a separate publishing setup not included here.

## License and Data Sources

- **Data:** [CRM + Sales + Opportunities](https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities)
  by Mursaleen Ameer (`innocentmfa`), **Apache License 2.0**. Source files are
  unmodified. See [`../data/README.md`](../data/README.md),
  [`../data/LICENSE-APACHE-2.0.txt`](../data/LICENSE-APACHE-2.0.txt) and
  [`../data/NOTICE.md`](../data/NOTICE.md).
- **Code and documentation in this repository:** MIT; see
  [`../LICENSE`](../LICENSE).
