# Reporting, BI & Data Quality Portfolio

**From raw data to a clear, checked business answer.**

I'm Albert Namsaraev, a Business Management student at Harbin Institute of
Technology. These three projects show how I work from source data to a usable
report: clean the inputs, define the measure, test the totals and explain what
the result means.

**Stack:** Excel · Power Query · SQL · SQLite · Power BI · DAX · Python<br>
**Open to:** internships in business analysis, reporting, data quality and operations.

## Start Here

| I want to see | Go straight to |
|---|---|
| Excel dashboard | [Excel Dashboard Preview](excel-report/dashboard-preview.png) · [Excel Workbook](excel-report/crm-sales-dashboard.xlsx) |
| SQL reporting | [SQL Reporting Results](sql-reporting/output/report.md) |
| Power BI report | [Power BI Dashboard Preview](sql-reporting/bi/dashboard-preview.png) |
| Reconciliation audit | [Payment Reconciliation Dashboard](reconciliation-audit/dashboard-preview.png) · [Executive Audit Report](reconciliation-audit/output/report.md) |
| Implementation details | [Technical Documentation](#technical-overview) · [design notes](docs/design-notes.md) · [project READMEs](#featured-projects) |

**Recommended paths:** start with the dashboard previews for the result, then
open the executive report for the reasoning, or go directly to the project
README for method, outputs and reproduction steps.

**Standalone project repositories:** [CRM Sales Dashboard — Excel](https://github.com/ripperbtw/excel-crm-sales-dashboard) · [CRM Sales Reporting — SQL + Power BI](https://github.com/ripperbtw/crm-sales-reporting-powerbi) · [Payment Reconciliation & Data Quality Audit](https://github.com/ripperbtw/payment-reconciliation-audit)

## Featured Projects

### 01 · CRM Sales Dashboard
**Excel · Power Query · PivotTables · PivotCharts**

**Business problem.** Sales managers need a reliable monthly view of won
revenue, win rate and team performance without rebuilding reports from raw
exports.

**Solution.** A refreshable Excel 2021 workbook on the public Kaggle CRM Sales
Opportunities dataset. Six Power Query queries clean and join the source
tables; eight PivotTables, three PivotCharts and a month slicer drive a
one-page dashboard.

**Main result.** **$10,005,534** won revenue for 2017 at a **63.2%** win rate;
the weekly view reconciles to the annual total with a **$0** difference.

[Project README](excel-report/README.md) · [Dashboard preview](excel-report/dashboard-preview.png) · [Excel workbook](excel-report/crm-sales-dashboard.xlsx)

[![Excel CRM Sales Dashboard for December 2017, with KPI cards, monthly revenue chart, office and product charts, and manager table](excel-report/dashboard-preview.png)](excel-report/dashboard-preview.png)

### 02 · CRM Sales Reporting
**SQL · SQLite · Power BI · DAX**

**Business problem.** The same CRM data needs a repeatable reporting layer and
a management view that lets users explore results without editing a workbook.

**Solution.** A SQLite view and eight SQL queries produce monthly, weekly,
office, product, manager and sector reports. A 6,711-row data mart feeds a
Power BI Project with six DAX measures and an interactive Sales Overview page.

**Main result.** The default **December 2017** view reports **$1,131,573** in
won revenue from **511** won deals at a **78.5%** win rate; the full-year
revenue matches the Excel build.

[Project README](sql-reporting/README.md) · [Power BI dashboard preview](sql-reporting/bi/dashboard-preview.png) · [SQL reporting results](sql-reporting/output/report.md) · [Power BI project](sql-reporting/bi/crm-sales-dashboard/CRM%20Sales%20Dashboard.pbip)

[![Power BI CRM Sales Performance dashboard for December 2017, with revenue and win-rate KPI cards, monthly trend, regional office and product charts, and manager table](sql-reporting/bi/dashboard-preview.png)](sql-reporting/bi/dashboard-preview.png)

### 03 · Payment Reconciliation & Data Quality Audit
**SQL · Python · SQLite**

**Business problem.** Finance needs to know where provider receipts and
internal billing disagree, why the numbers differ, how much is at stake, and
which records require attention first.

**Solution.** A deterministic synthetic dataset and an eight-step SQLite
reconciliation. SQL views and window functions classify missing records,
duplicates, amount, currency and date exceptions; the result is a financial
exposure view and a ranked action queue. Python generates the data, runs the
checks, writes the report and renders the scorecard.

**Main result.** Of **732** order keys, **654** matched exactly and **30**
were within one-day tolerance. **48** need review; estimated correction
exposure is **$33,724.55**, with a **$6,499.71** net provider excess after
cleanup.

[Project README](reconciliation-audit/README.md) · [Reconciliation dashboard](reconciliation-audit/dashboard-preview.png) · [Executive audit report](reconciliation-audit/output/report.md) · [Exception action queue](reconciliation-audit/output/exception_action_queue.csv)

[![Royal-blue payment reconciliation scorecard with 732 orders, 48 exceptions, $33,724.55 estimated exposure and a ranked bar chart of exception types](reconciliation-audit/dashboard-preview.png)](reconciliation-audit/dashboard-preview.png)

## Portfolio Results

| Project | Headline result | Control check |
|---|---|---|
| CRM Sales Dashboard | **$10,005,534** won revenue · **63.2%** win rate in 2017 | Full weeks plus outside days equal annual revenue: **$0.00** difference |
| CRM Sales Reporting | Default December view: **$1,131,573** revenue · **511** won deals · **78.5%** win rate | **6,711** closed opportunities in the BI mart; full-year total agrees with Excel |
| Payment Reconciliation | **48 of 732** orders need review · **$33,724.55** estimated exposure | **654** exact matches + **30** one-day timing differences; **11** project tests |

## Technical Overview

The portfolio moves from preparation through analysis to a report someone can
act on:

- **Prepare:** Power Query cleans, joins and derives fields for Excel; a
  normalized SQLite view is the single transformation layer for SQL and Power
  BI; the reconciliation audit uses a deterministic Python data generator.
- **Analyse and model:** SQL joins, CTEs, conditional aggregation, window
  functions and views in the CRM and reconciliation work; six explicit DAX
  measures over the BI data mart.
- **Report:** PivotTables, PivotCharts and a month slicer in Excel; an
  interactive PBIP report in Power BI; a scorecard, exception queue and written
  audit in the reconciliation project.
- **Assure:** documented normalization and quality checks, a $0 weekly
  reconciliation, explicit amount/date/currency rules, and **31 automated
  tests** across Excel, SQL, Power BI and reconciliation.
- **Explain:** every project opens with its business question and closes with
  outputs, limitations and the result in plain language. All deliverables
  follow one restrained royal-blue design system; see
  [design notes](docs/design-notes.md).

## Project Structure

```text
reporting-analyst-portfolio/
├── README.md
├── data/
│   └── raw/                         # original Kaggle CRM CSVs (5 files)
├── excel-report/                    # Project 01 — Excel dashboard
│   ├── crm-sales-dashboard.xlsx
│   ├── build_power_query_workbook.py
│   └── *-preview.png
├── sql-reporting/                   # Project 02 — SQL reporting + Power BI
│   ├── schema.sql · build_database.py · run_reports.py · export_bi_data.py
│   ├── queries/                     # 8 SQL reporting queries
│   ├── output/                      # CSVs, report.md, validation.json
│   └── bi/                          # PBIP project, data mart, preview, notes
├── reconciliation-audit/            # Project 03 — payment reconciliation
│   ├── data/                        # synthetic raw CSVs and generation manifest
│   ├── sql/                         # schema, views and 8 analysis queries
│   ├── src/                         # generator, SQLite builder, runner, renderer
│   ├── output/                      # audit report, metrics and evidence CSVs
│   └── dashboard-preview.png
├── tests/                           # 4 test modules · 31 tests
├── docs/design-notes.md             # Royal Blue visual system
├── requirements.txt
└── LICENSE
```

## Reproducibility

From the repository root:

```bash
python -m pip install -r requirements.txt

# Project 02 — SQL reporting, BI mart and tests
python sql-reporting/build_database.py
python sql-reporting/run_reports.py
python sql-reporting/export_bi_data.py

# Project 03 — synthetic data, reconciliation, report and scorecard
python reconciliation-audit/src/generate_data.py
python reconciliation-audit/src/run_reconciliation.py
python reconciliation-audit/src/render_dashboard.py

# All 31 tests
python -m unittest discover -s tests -p "test_*.py" -v
```

**Power BI:** `export_bi_data.py` also sets the model's `DataFolder` to your
local checkout, because Power BI's file connector needs an absolute path.
Then open `sql-reporting/bi/crm-sales-dashboard/CRM Sales Dashboard.pbip` in
Power BI Desktop and click **Refresh** if the data is not shown yet. The
project is an editable TMDL + PBIR project, not a static image.

**Excel:** rebuilding `excel-report/crm-sales-dashboard.xlsx` requires Windows
with Microsoft Excel 2021 or newer. The committed workbook is already refreshed
and its Power Query source finds `data/raw` from the workbook's own location;
no path edit is needed.

```bash
python excel-report/build_power_query_workbook.py
```

The SQL reporting layer uses the Python standard library; the scorecard
renderer uses Pillow from `requirements.txt`. SQLite database files are
generated locally and ignored by Git.

## Data & License

- **Projects 01 and 02:** [CRM + Sales + Opportunities](https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities) by Mursaleen Ameer (`innocentmfa`), Apache License 2.0. Raw files are unmodified in [`data/raw/`](data/raw/); see [data notes](data/README.md) for provenance and quality findings.
- **Project 03:** synthetic payment data generated by [`generate_data.py`](reconciliation-audit/src/generate_data.py); no real customer or payment records. The dataset is released under the repository's MIT terms; see [reconciliation data notes](reconciliation-audit/data/README.md).
- **Code and written materials:** MIT — see [LICENSE](LICENSE). The Kaggle dataset retains its own [Apache License 2.0](data/LICENSE-APACHE-2.0.txt).
