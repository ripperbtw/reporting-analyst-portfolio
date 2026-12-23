# CRM Sales Reporting — SQL

A SQLite reporting layer for the public Kaggle CRM Sales Opportunities dataset.

**Full report:** [output/report.md](output/report.md)

## Run

```bash
# from the repository root
python sql-reporting/build_database.py
python sql-reporting/run_reports.py
python -m unittest discover -s tests -p "test_*.py" -v
```

Only the Python standard library is required. `build_database.py` creates `reporting.db` from the raw Kaggle CSVs and `schema.sql`. `run_reports.py` runs every query, writes CSV files and `output/report.md`, and checks the report totals.

## Files

```text
sql-reporting/
├── schema.sql                tables and v_opportunities view
├── build_database.py         CSV → SQLite loader
├── run_reports.py            queries → CSV, markdown report, validation
├── queries/
│   ├── data_quality_checks.sql
│   ├── monthly_kpis.sql
│   ├── weekly_kpis.sql
│   ├── office_summary.sql
│   ├── product_summary.sql
│   ├── manager_summary.sql
│   ├── sector_summary.sql
│   └── open_pipeline.sql
└── output/                   CSV results, report.md, validation.json
```

## Reporting logic

`v_opportunities` joins `sales_pipeline` with `sales_teams`, normalizes `GTXPro` to `GTX Pro`, labels missing accounts as `Unknown`, and calculates `won_revenue`, `cycle_days` and `close_month`.

- **Won revenue:** `close_value` for `Won` deals.
- **Win rate:** `Won / (Won + Lost)`.
- **Average deal size:** won revenue / won deals.
- **Sales cycle:** `close_date − engage_date` in days for won deals.
- **Reporting window:** 2017-03-01 to 2017-12-31 (the complete closed-deal date range).

## Key results

| Metric | Value |
|---|---:|
| Opportunities | 8,800 |
| Closed (Won + Lost) | 6,711 |
| Won / Lost | 4,238 / 2,473 |
| Open (Engaging + Prospecting) | 2,089 |
| 2017 won revenue | $10,005,534.00 |
| 2017 win rate | 63.2% |
| 2017 average deal size | $2,360.91 |
| December won revenue | $1,131,573.00 |
| Full weeks / revenue | 43 / $9,839,871.00 |
| Days outside full weeks | $165,663.00 |
| Reconciliation difference | $0.00 |

## Outputs

`output/report.md` contains the narrative, monthly table, December slices (office, product, manager, sector), weekly highlights and data-quality table. CSV files hold the full results:

- `monthly_kpis.csv`, `weekly_kpis.csv`
- `office_summary_2017-12.csv`, `product_summary_2017-12.csv`, `manager_summary_2017-12.csv`, `sector_summary_2017-12.csv`
- `open_pipeline.csv`, `data_quality_checks.csv`, `validation.json`

## SQL topics

CTEs, joins, conditional aggregation, `CASE`, window functions (`LAG`, `AVG OVER`, `COUNT OVER`, `SUM OVER`), date arithmetic, views and data-quality checks.

## Tests

`tests/test_sql_reports.py` checks source counts, full-year metrics, monthly KPIs, 43-week reconciliation, data-quality counts, December slice totals and normalization. `tests/test_excel_workbook.py` verifies the Excel workbook independently and compares it with the SQL outputs.

Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (`innocentmfa`), Apache License 2.0. The dataset describes a fictional company's CRM.
