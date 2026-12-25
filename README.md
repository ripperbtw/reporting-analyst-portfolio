# Reporting, BI & Data Quality Portfolio

Three independent analytics projects: two reporting builds on a public Kaggle
CRM dataset and one synthetic payment-reconciliation audit.

![CRM Sales Dashboard — Excel](excel-report/dashboard-preview.png)

## Projects

| Project | Method | What it shows |
|---|---|---|
| [CRM Sales Dashboard](excel-report/README.md) | **Excel + Power Query + PivotTables** | Power Query cleans six source queries; 8 PivotTables, 3 PivotCharts and a month slicer drive the dashboard, monthly, weekly and quality views |
| [CRM Sales Reporting](sql-reporting/README.md) | **SQL + Power BI** | SQLite view and 8 SQL queries prepare the reporting mart; a Power BI Project with TMDL model, 6 DAX measures and an interactive `Sales Overview` page presents it |
| [Payment Reconciliation & Data Quality Audit](reconciliation-audit/README.md) | **SQL + Python + SQLite** | Eight SQL steps reconcile a provider export to internal billing, explain the gap, measure exposure and produce a ranked exception action queue |

![Power BI dashboard](sql-reporting/bi/dashboard-preview.png)

![Payment reconciliation audit](reconciliation-audit/dashboard-preview.png)

## Key numbers

- **8,800** opportunities: **6,711** closed (4,238 Won / 2,473 Lost) and **2,089** open.
- 2017 won revenue: **$10,005,534**; win rate **63.2%**; average deal size **$2,360.91**.
- December 2017: **$1,131,573** won revenue, **511** won deals, **78.5%** win rate, average deal **$2,214.43**.
- Weekly reconciliation: 43 full weeks + 5 days outside full weeks = full-year revenue, difference **$0**.
- The Excel workbook has 6 Power Query definitions, 8 PivotTables and 3 charts. The Power BI page has 10 visuals and a working month slicer; the default selection is `2017-12`.
- Reconciliation audit: **732** order keys, **654** exact matches, **30** one-day timing differences inside tolerance, **48** exceptions. Net provider excess after ordinary deduplication: **$6,499.71**; estimated correction exposure: **$33,724.55**.

## Design notes — how I prefer reports to look

I find reports easier to read when the layout stays quiet:

- **White background, one blue accent.** Royal blue `#1D4ED8` marks titles, headers, bars and selected values; dark royal `#1E3A8A` carries important numbers. Everything else is white, pale blue or muted grey.
- **No decorative underlines.** Section headings rely on colour, weight and spacing instead of lines. Table borders are kept minimal; fills separate areas.
- **Keep a gradient where it helps.** Weekly Won revenue uses a soft royal-blue gradient data bar. Its scale is capped at 900,000 so the longest bar uses less than half the cell and the right-aligned number stays readable. The gradient is a cue for magnitude, not decoration.
- **Light hierarchy.** Small blue labels sit above large numbers; card backgrounds are pale `#EFF6FF`, not white with heavy outlines. Chart axes are small and grey, series are a single blue, and gridlines are quiet.
- **Few numbers, well placed.** KPI cards show the main result; detail lives in monthly, weekly, manager or SQL tables. Values are right-aligned and use one decimal convention.
- **Show the month once.** Excel uses a month slicer at the top right; Power BI uses a dropdown slicer. In both, the month filter drives the cards and selected-month views while the monthly trend still shows the full year.

### How that is implemented

- **Excel:** white sheets, no heading underlines or bottom rules; royal-blue headings; pale blue KPI label bands and alternating `#F7FAFF` rows; header fills in `#1D4ED8`. The weekly `Won revenue` range carries the only gradient data bar. Pivot headers and chart titles use the same palette. Formatting code lives in [excel-report/build_power_query_workbook.py](excel-report/build_power_query_workbook.py).
- **Power BI:** white page, pale blue KPI cards, royal-blue bars and table header, dark-blue card values, no borders or shadows, muted grey axis labels hidden where direct labels are used. Month slicer defaults to December and has `NoFilter` interaction with the monthly trend. Formatting is stored in the PBIR visual files.
- **Reconciliation scorecard:** white canvas, pale-blue KPI cards, royal-blue gradient bars and no decorative rules. The preview is generated from `reconciliation-audit/output/metrics.json` by `reconciliation-audit/src/render_dashboard.py`.
- **Resume:** same palette; heading rules and underlines removed.

## Data

Source for the two CRM projects: **CRM + Sales + Opportunities** by Mursaleen Ameer (`innocentmfa`) on Kaggle — <https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities>.

License: **Apache License 2.0**. Raw files are stored unmodified in `data/raw/`. The Kaggle page describes a fictional company's CRM. See [data/README.md](data/README.md) for provenance, fields and quality notes.

The reconciliation audit uses a separate, deterministic **synthetic** dataset; no real customer or payment data is involved. See [reconciliation-audit/data/README.md](reconciliation-audit/data/README.md) for schema and provenance.

## Run and verify

```bash
python -m pip install -r requirements.txt
python sql-reporting/build_database.py
python sql-reporting/run_reports.py
python sql-reporting/export_bi_data.py
python reconciliation-audit/src/generate_data.py
python reconciliation-audit/src/run_reconciliation.py
python reconciliation-audit/src/render_dashboard.py
python -m unittest discover -s tests -p "test_*.py" -v
```

Rebuilding the Excel workbook requires Windows with Microsoft Excel 2021 or newer:

```bash
python excel-report/build_power_query_workbook.py
```

`export_bi_data.py` also sets the Power BI model's `DataFolder` to your local checkout, because Power BI's file connector needs an absolute path. Then open [CRM Sales Dashboard.pbip](sql-reporting/bi/crm-sales-dashboard/CRM%20Sales%20Dashboard.pbip) in Power BI Desktop and click **Refresh** if data is not shown yet. The Excel workbook finds `data/raw` automatically from its saved location — no path edit is needed.

## Structure

```text
data/          raw Kaggle files, source metadata, license, data notes
excel-report/  Power Query + PivotTable workbook, builder, previews, README
sql-reporting/ SQLite schema, queries, outputs, SQL → Power BI project
reconciliation-audit/  Synthetic provider-vs-ledger SQL reconciliation and action queue
tests/         SQL, Excel package, BI project and reconciliation checks
```

## License

Code and written materials: MIT. CRM dataset: Apache License 2.0 (see `data/LICENSE-APACHE-2.0.txt` and `data/NOTICE.md`). The synthetic reconciliation data is original to this repository and released under the same MIT terms as the code.
