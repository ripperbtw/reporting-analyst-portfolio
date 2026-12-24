# CRM Sales Reporting — SQL + Power BI

A SQLite reporting layer and Power BI dashboard built on the public Kaggle CRM Sales Opportunities dataset. SQL prepares the reporting mart and DAX measures turn it into an interactive dashboard.

**SQL report:** [output/report.md](output/report.md)  
**Power BI preview:** [dashboard-preview.png](bi/dashboard-preview.png)

![Power BI dashboard preview](bi/dashboard-preview.png)

## Run SQL

```bash
# from the repository root
python sql-reporting/build_database.py
python sql-reporting/run_reports.py
python sql-reporting/export_bi_data.py
python -m unittest discover -s tests -p "test_*.py" -v
```

Only the Python standard library is required for the SQL part. `build_database.py` creates `reporting.db` from the raw Kaggle CSVs and `schema.sql`. `run_reports.py` runs every query, writes CSV files and `output/report.md`, and checks report totals. `export_bi_data.py` rebuilds the SQLite database, writes the closed-deal reporting mart to `bi/data/opportunities.csv`, and points the Power BI model's `DataFolder` at your local checkout.

## SQL files

```text
sql-reporting/
├── schema.sql                raw tables and v_opportunities view
├── build_database.py         CSV → SQLite loader
├── run_reports.py            queries → CSV, markdown report, validation
├── export_bi_data.py         SQL view → Power BI CSV mart
├── queries/                  eight reporting queries
├── output/                   CSV results, report.md, validation.json
└── bi/                       Power BI project, data mart, preview, README
```

`v_opportunities` normalizes `GTXPro` to `GTX Pro`, labels missing accounts `Unknown`, joins manager and office, and calculates `won_revenue`, `cycle_days` and `close_month`.

- **Won revenue:** `close_value` for `Won` deals.
- **Win rate:** `Won / (Won + Lost)`.
- **Average deal size:** won revenue / won deals.
- **Reporting window:** 2017-03-01 to 2017-12-31.

## Power BI layer

The project in [`bi/crm-sales-dashboard`](bi/crm-sales-dashboard) is a real Power BI Project (PBIP) with editable TMDL and a PBIR report.

- **Source:** `bi/data/opportunities.csv` — 6,711 closed opportunities exported from the SQL view.
- **Model:** one `Opportunities` table, six DAX measures: `Won Revenue`, `Won Deals`, `Lost Deals`, `Win Rate`, `Avg Deal Size`, `Closed Deals`.
- **Report:** `Sales Overview` page — four KPI cards, a month dropdown slicer, monthly revenue column chart, regional-office bar chart, product bar chart and manager table.
- **Interaction:** the slicer defaults to `2017-12` and filters the cards and selected-month visuals. The monthly trend ignores the slicer (visual interaction `NoFilter`) so it always shows all ten months.
- **Open:** after cloning, run `python sql-reporting/export_bi_data.py` once (or `python sql-reporting/bi/set_data_folder.py` if the mart already exists). This sets the model's `DataFolder` to your local absolute path, because Power BI requires one. Then open `CRM Sales Dashboard.pbip` in Power BI Desktop and click **Refresh** if the data is not loaded. The committed TMDL contains only a neutral placeholder, not a personal path.

In a company this SQL layer would normally be a warehouse view and the BI model would connect straight to it; this portfolio uses a CSV mart export so the project can be opened without a database server.

See [bi/README.md](bi/README.md) for the model and design details.

## Key results

| Metric | Value |
|---|---:|
| Opportunities | 8,800 |
| Closed (Won + Lost) | 6,711 |
| Won / Lost | 4,238 / 2,473 |
| Open | 2,089 |
| 2017 won revenue | $10,005,534.00 |
| 2017 win rate | 63.2% |
| 2017 average deal size | $2,360.91 |
| December won revenue | $1,131,573.00 |
| Full weeks / revenue | 43 / $9,839,871.00 |
| Days outside full weeks | $165,663.00 |
| Reconciliation difference | $0.00 |

## SQL topics

CTEs, joins, conditional aggregation, `CASE`, window functions (`LAG`, `AVG OVER`, `COUNT OVER`, `SUM OVER`), date arithmetic, views and data-quality checks.

## Tests

`tests/test_sql_reports.py` checks source counts, full-year metrics, monthly KPIs, 43-week reconciliation, data-quality counts, December slice totals and normalization. `tests/test_excel_workbook.py` checks the Power Query workbook values and package parts. `tests/test_bi_project.py` checks the SQL-to-Power BI mart, TMDL measures and report definition.

Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (`innocentmfa`), Apache License 2.0. Dataset describes a fictional company's CRM.
