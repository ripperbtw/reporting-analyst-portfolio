# SQL → Power BI

The second portfolio project: SQL prepares the reporting mart, then Power BI presents it with DAX measures and a light royal-blue report page.

![Power BI dashboard](dashboard-preview.png)

## Open the report

Power BI's file connector requires an absolute path, so after cloning the repository point the model at your checkout once:

```bash
python sql-reporting/export_bi_data.py
```

This writes the SQL mart and runs [set_data_folder.py](set_data_folder.py), which sets `DataFolder` in the TMDL model to your local `sql-reporting/bi/data/` folder. If the mart already exists, `python sql-reporting/bi/set_data_folder.py` does just the path update.

Then open [crm-sales-dashboard/CRM Sales Dashboard.pbip](crm-sales-dashboard/CRM%20Sales%20Dashboard.pbip) in **Power BI Desktop** and click **Refresh** if data is not shown yet. The project is a Power BI Project (PBIP): TMDL semantic model + PBIR report files, not a screenshot or a static image.

The default month is **2017-12**. Change it with the **Month** dropdown. The three KPI visuals below respond with the selected month, while the monthly trend always shows all ten months of 2017.

## Data flow

```text
data/raw/*.csv
  → build_database.py
  → SQLite v_opportunities
  → export_bi_data.py
  → bi/data/opportunities.csv (6,711 closed opportunities)
  → Power BI Desktop → Opportunities table → DAX measures → report
```

The SQL view cleans the data once: product `GTXPro` → `GTX Pro`, missing account → `Unknown`, manager/office joined from `sales_teams`, won revenue and sales-cycle days derived. The BI mart exports only closed deals and includes `close_month`, `regional_office`, `manager`, `product`, `sector`, `deal_stage`, won/lost flags and won revenue.

In production, Power BI would connect directly to the warehouse view. Here the handoff is a CSV so the project opens locally without a database server.

## Semantic model

- One imported table: `Opportunities` (14 columns, 6,711 rows)
- Data folder parameter: `DataFolder` → your local `sql-reporting/bi/data/` (set by `set_data_folder.py`; the committed TMDL contains a neutral placeholder, not a personal path)
- Six measures in [measures.dax](measures.dax), all with explicit names and formats
- Dates auto-marked by Power BI; the report uses the text `close_month` (`2017-03` … `2017-12`) for predictable ordering

## Report page

- **Header:** report title and source note.
- **Month slicer:** `close_month`, dropdown, default `2017-12`.
- **KPI cards:** Won Revenue, Won Deals, Win Rate, Avg Deal Size.
- **Monthly trend:** column chart for all 2017 months. A visual interaction (`NoFilter`) stops the month slicer from filtering it.
- **Regional office** and **product:** horizontal bar charts, sorted by Won Revenue descending, with data labels.
- **Manager performance:** table sorted by Won Revenue, with Won Revenue, Won Deals, Lost Deals and Win Rate.

The page uses a white background, pale blue KPI cards, one royal-blue data colour, no decorative underlines and muted grey axis labels. KPI cards are set to exact display units so values show as `$1 131 573`, not `$1 млн` on a Russian-locale desktop.

## Refresh after updating the SQL export

```bash
python sql-reporting/export_bi_data.py
```

Then in Power BI Desktop click **Refresh** (or press Ctrl+S after refresh to update the cached model).

## Files

```text
bi/
├── data/opportunities.csv          SQL-exported BI mart
├── crm-sales-dashboard/
│   ├── CRM Sales Dashboard.pbip
│   ├── CRM Sales Dashboard.Report/          PBIR report definition
│   └── CRM Sales Dashboard.SemanticModel/   TMDL model + measures
├── set_data_folder.py              point the model at this checkout
├── measures.dax
├── dashboard-preview.png
└── README.md
```

PBIP is Power BI's text-based, source-control-friendly project format. The `.pbi` cache and local settings are ignored by `.gitignore`; Power BI regenerates them on first refresh.
