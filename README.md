# CRM Sales Reporting Portfolio

Excel and SQL reporting projects built on the public **Kaggle CRM Sales Opportunities** dataset.

![CRM Sales Dashboard preview](excel-report/dashboard-preview.png)

## Projects

| Project | Tools | What it shows |
|---|---|---|
| [CRM Sales Dashboard](excel-report/README.md) | Excel, formulas, charts, data validation | Closed revenue, win rate, deal size, monthly and weekly trends, office/product/manager performance, data-quality checks |
| [CRM Sales Reporting](sql-reporting/README.md) | SQLite, SQL, Python | Cleaning layer, monthly and weekly KPIs, slice reports, open pipeline, validation queries and tests |

## Key numbers

- **8,800** opportunities: **6,711** closed (4,238 Won / 2,473 Lost) and **2,089** open.
- 2017 won revenue: **$10,005,534**; win rate **63.2%**; average deal size **$2,360.91**.
- December 2017: **$1,131,573** won revenue, **511** won deals, **78.5%** win rate, average deal **$2,214.43**.
- **14** automated tests pass: 7 SQL tests and 7 Excel/SQL consistency checks.
- Weekly reconciliation: 43 full weeks + 5 days outside full weeks = full-year revenue, difference **$0**.

## Data

Source: **CRM + Sales + Opportunities** by Mursaleen Ameer (`innocentmfa`) on Kaggle — <https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities>.

License: **Apache License 2.0**. Raw files are stored unmodified in `data/raw/`. The Kaggle page describes the data as a fictional company's CRM. See [data/README.md](data/README.md) for provenance, fields and quality notes.

## Run

```bash
python -m pip install -r requirements.txt
python sql-reporting/build_database.py
python sql-reporting/run_reports.py
python -m unittest discover -s tests -p "test_*.py" -v
```

The Excel workbook in the repository is already recalculated. To rebuild it: `python excel-report/build_workbook.py`, then open it in Excel or LibreOffice to refresh formulas.

## Structure

```text
data/                 raw Kaggle files, source metadata, license, data notes
excel-report/         workbook, builder script, previews, README
sql-reporting/        SQLite schema, queries, runner, CSV outputs, report
tests/                SQL and Excel consistency tests
```

## License

Code and written materials: MIT. Dataset: Apache License 2.0 (see `data/LICENSE-APACHE-2.0.txt` and `data/NOTICE.md`).
