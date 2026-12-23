# CRM Sales Dashboard — Excel

An Excel reporting workbook built from the public Kaggle CRM Sales Opportunities dataset.

**Workbook:** [crm-sales-dashboard.xlsx](crm-sales-dashboard.xlsx)  
**Preview:** [dashboard-preview.png](dashboard-preview.png) · [weekly-preview.png](weekly-preview.png) · [data-quality-preview.png](data-quality-preview.png)

## Workbook

| Sheet | Content |
|---|---|
| **Dashboard** | Four KPI cards, full-year line, three charts, manager table and metric definitions. Month selector in `H4`. |
| **Weekly** | 43 complete Monday–Sunday weeks: won revenue, won/lost deals, win rate, average deal, week-over-week change, 4-week average and reconciliation. |
| **Data_Quality** | Formula-driven checks on raw data and the treatment of each issue. |
| **Opportunities** | 8,800 source rows plus derived columns for product, manager, office, account, sales cycle and close month. |
| **Accounts / Products / Teams / Months** | Source lookup tables and reporting calendar. |
| **Calc** | Formula engine used by the dashboard and weekly report. |

## How to use it

1. Open the workbook and go to **Dashboard**.
2. Choose a month in cell **H4** (`2017-03` … `2017-12`). KPI cards, office/product charts and the manager table update.
3. **Weekly** shows complete calendar weeks only. The reconciliation block at the bottom confirms the full-year total.
4. **Data_Quality** lists the real data issues: 1,480 rows use the label `GTXPro` instead of `GTX Pro`, 1,425 open opportunities have no account, and 500 Prospecting opportunities have no `engage_date`. Open deals lack close date/value by definition.

## Key definitions

- **Won revenue:** `close_value` for deals closed as `Won` in the selected close month.
- **Win rate:** `Won / (Won + Lost)`.
- **Average deal size:** won revenue divided by won deals.
- **Sales cycle:** `close_date − engage_date` in days, when both dates exist.

## Data quality and normalization

- `GTXPro` → `GTX Pro`: all 1,480 affected rows are included in product reporting.
- Missing account → `Unknown`: applies to open opportunities only; every closed deal has an account.
- `Lost` deals have `close_value = 0`; open opportunities have no close date or value and are excluded from closed-deal KPIs.
- Raw Kaggle files are stored unchanged in `../data/raw/`.

## Rebuild

From the repository root:

```bash
python -m pip install -r requirements.txt
python excel-report/build_workbook.py
```

After rebuilding, open the workbook in Excel or LibreOffice to recalculate the formulas. The committed workbook is already recalculated.

Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (`innocentmfa`), Apache License 2.0. The dataset describes a fictional company's CRM.
