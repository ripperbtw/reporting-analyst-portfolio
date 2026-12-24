# CRM Sales Dashboard — Excel + Power Query + PivotTables

An Excel 2021 workbook built on the public Kaggle CRM Sales Opportunities dataset. Power Query loads and cleans the CSV files; PivotTables calculate the KPIs; PivotCharts, a slicer and a months table present the results.

**Workbook:** [crm-sales-dashboard.xlsx](crm-sales-dashboard.xlsx)  
**Preview:** [dashboard](dashboard-preview.png) · [monthly](monthly-preview.png) · [weekly](weekly-preview.png) · [data quality](data-quality-preview.png)

![CRM Sales Dashboard preview](dashboard-preview.png)

## How it works

```text
data/raw/*.csv
      │
      ▼
Power Query (6 queries)
  Products, Teams, Accounts, Opportunities,
  ClosedOpportunities, WeeklyData
      │
      ▼
PivotCaches → PivotTables (8) → PivotCharts (3), slicer, dashboard formulas
```

### Power Query

- Loads the five raw CSVs; the raw files stay unchanged in `../data/raw/`.
- Promotes headers and sets data types.
- Joins `sales_team` attributes and product series to the pipeline.
- Normalizes `GTXPro` → `GTX Pro`.
- Adds `account_filled`, `cycle_days`, `close_month`, `won_revenue`, `won_deal`, `lost_deal`, `closed_deal`, `week_start` and `full_week`.
- Builds `ClosedOpportunities` (6,711 closed deals) and `WeeklyData` (closed deals in complete Monday–Sunday weeks), each with a readable `week_label`.

The data folder is a one-cell table **Parameters!A2** whose value is a formula: it derives `../data/raw` from the saved workbook's own location. Keep the workbook in `excel-report/` inside the repository; no path editing is needed. Click **Data → Refresh All** after opening.

### PivotTables

| PivotTable | Source query | Purpose |
|---|---|---|
| `pvtMonthly` | ClosedOpportunities | Monthly KPI table with grand total |
| `pvtWeekly` | WeeklyData | 43 full weeks with grand total |
| `pvtTrend` | ClosedOpportunities | Monthly won revenue for the 2017 trend chart |
| `pvtKPI` | ClosedOpportunities | Base totals for the four dashboard KPI cards |
| `pvtOffice` | ClosedOpportunities | Regional-office chart |
| `pvtProduct` | ClosedOpportunities | Product chart |
| `pvtManager` / `pvtManagerDash` | ClosedOpportunities | Manager detail (source and dashboard table) |

The month slicer controls `pvtKPI`, `pvtOffice`, `pvtProduct` and `pvtManagerDash`. `pvtTrend` shares a separate PivotCache so the monthly trend always shows all ten months. Win rate and average deal size are small formulas beside the PivotTable totals. The default slicer selection is **2017-12**.

### Design

White background, one royal-blue accent (`#1D4ED8`), royal-blue headings, pale blue card fills, no decorative underlines. The weekly Won revenue cells keep a soft blue **gradient data bar**, with its scale limited to 900,000 so the right-aligned numbers stay readable. The full memo is in the [portfolio README](../README.md#design-notes).

### Data quality

The `Data_Quality` sheet is a snapshot of the checks on the raw data: 8,800 opportunities, 6,711 closed, 1,480 `GTXPro` labels normalized, 1,425 missing accounts on open deals, 500 missing `engage_date` on Prospecting deals. The raw CSVs are never edited.

## Rebuild

Requires Windows and Microsoft Excel 2021 (or newer) plus the packages in `../requirements.txt`.

```powershell
python -m pip install -r ..\requirements.txt
python build_power_query_workbook.py
```

The builder uses Excel COM automation so the saved workbook contains real Power Query definitions, PivotCaches, PivotTables, slicers and PivotCharts. The committed workbook is already refreshed and contains cached values.

Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (`innocentmfa`), Apache License 2.0. Dataset describes a fictional company's CRM.
