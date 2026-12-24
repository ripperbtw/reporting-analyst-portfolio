"""Build the Excel + Power Query + PivotTable CRM dashboard.

Windows only: uses Microsoft Excel via COM (pywin32) so the workbook contains
real Power Query queries, PivotTables, a slicer and PivotCharts.

Run from the repository root:
    python -m pip install -r requirements.txt
    python excel-report/build_power_query_workbook.py

The workbook is saved next to this script as crm-sales-dashboard.xlsx.
"""

from __future__ import annotations

import csv
import re
import sys
import zipfile
from pathlib import Path

import pythoncom
import win32com.client as win32


ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = Path(__file__).resolve().parent / "crm-sales-dashboard.xlsx"
DATA_FOLDER = str(RAW.resolve()) + "\\"
# The saved workbook derives this path from its own location (see main());
# DATA_FOLDER above is only used while the builder is loading the queries.
PORTABLE_PATH_FORMULA = '=LEFT(CELL("filename",$A$1),FIND("[",CELL("filename",$A$1))-1)&"..\\data\\raw\\"'

ROYAL = "1D4ED8"
ROYAL_DARK = "1E3A8A"
ROYAL_MED = "2563EB"
ROYAL_LIGHT = "DBEAFE"
ROYAL_PALE = "EFF6FF"
ROYAL_WASH = "F7FAFF"
WHITE = "FFFFFF"
TEXT = "1F2937"
MUTED = "64748B"
FONT = "Calibri"


def rgb(hex_color: str) -> int:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    return r + g * 256 + b * 65536


def sanitize_workbook_metadata(path: Path) -> None:
    """Remove local paths/usernames Excel writes to a saved workbook.

    The DataFolder parameter is a formula after the final save, so its cached
    value can be normalised to a relative sample without changing behaviour.
    """
    tmp = path.with_name(path.name + ".clean.tmp")
    with zipfile.ZipFile(path, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            name = info.filename
            if name == "xl/workbook.xml":
                text = data.decode("utf-8")
                text = re.sub(
                    r"<mc:AlternateContent\b[^>]*>.*?<x15ac:absPath\b[^>]*/>.*?</mc:AlternateContent>",
                    "", text, count=1, flags=re.S,
                )
                data = text.encode("utf-8")
            elif name == "docProps/core.xml":
                text = data.decode("utf-8")
                text = re.sub(r"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>", "<cp:lastModifiedBy>Albert Namsaraev</cp:lastModifiedBy>", text)
                data = text.encode("utf-8")
            elif name.startswith("xl/pivotCache/pivotCacheDefinition") and name.endswith(".xml"):
                text = data.decode("utf-8")
                text = re.sub(r'refreshedBy="[^"]*"', 'refreshedBy="Albert Namsaraev"', text)
                data = text.encode("utf-8")
            elif name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                text = data.decode("utf-8")
                if 'CELL("filename"' in text:
                    text, count = re.subn(
                        r'(<f[^>]*>[^<]*CELL\("filename"[^<]*</f>)<v>[^<]*</v>',
                        r"\1<v>..\\data\\raw\\</v>", text, count=1,
                    )
                    if count != 1:
                        raise RuntimeError("Could not normalise the cached DataFolder formula value")
                    data = text.encode("utf-8")
            zout.writestr(info, data)
    tmp.replace(path)


def read_csv(filename: str) -> list[dict]:
    with (RAW / filename).open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def add_query(wb, name: str, formula: str, description: str = ""):
    if description:
        wb.Queries.Add(name, formula, description)
    else:
        wb.Queries.Add(name, formula)


def load_query(wb, name: str, sheet_name: str, table_name: str):
    ws = wb.Worksheets.Add(After=wb.Worksheets.Item(wb.Worksheets.Count))
    ws.Name = sheet_name
    source = (
        f"OLEDB;Provider=Microsoft.Mashup.OleDb.1;Data Source=$Workbook$;"
        f"Location={name};Extended Properties=\"\";"
    )
    lo = ws.ListObjects.Add(SourceType=0, Source=source, Destination=ws.Range("A1"))
    qt = lo.QueryTable
    qt.CommandType = 2  # xlCmdSql
    qt.CommandText = f"SELECT * FROM [{name}]"
    qt.Refresh(False)
    lo.Name = table_name
    return ws, lo


def set_value_cell(ws, addr, value):
    ws.Range(addr).Value = value


def style(ws, addr, *, value=None, bg=None, color=TEXT, size=10, bold=False,
          italic=False, halign="left", valign="center", wrap=False,
          numfmt=None, merge=False):
    rng = ws.Range(addr)
    if merge:
        rng.Merge()
    if value is not None:
        rng.Value = value
    rng.Font.Name = FONT
    rng.Font.Size = size
    rng.Font.Bold = bold
    rng.Font.Italic = italic
    rng.Font.Color = rgb(color)
    rng.HorizontalAlignment = {"left": -4131, "center": -4108, "right": -4152}[halign]
    rng.VerticalAlignment = {"center": -4108, "top": -4160, "bottom": -4107}[valign]
    rng.WrapText = wrap
    if bg:
        rng.Interior.Color = rgb(bg)
    if numfmt:
        rng.NumberFormat = numfmt
    return rng


def set_col_widths(ws, widths: dict[str, float]):
    for col, width in widths.items():
        ws.Columns(col).ColumnWidth = width


def set_row_heights(ws, heights: dict[int, float]):
    for row, height in heights.items():
        ws.Rows(row).RowHeight = height


def remove_borders(rng):
    try:
        rng.Borders.LineStyle = -4142  # xlNone
    except Exception:
        pass


def hide_field_buttons(pt):
    try:
        for i in range(1, pt.PivotFields().Count + 1):
            try:
                pt.PivotFields(i).EnableItemSelection = False
            except Exception:
                pass
    except Exception:
        pass
    try:
        pt.ShowDrillIndicators = False
    except Exception:
        pass


def pivot_table(cache, ws, addr: str, name: str):
    pt = cache.CreatePivotTable(TableDestination=ws.Range(addr), TableName=name)
    pt.PreserveFormatting = True
    return pt


def add_row(pt, field: str, caption: str):
    pf = pt.PivotFields(field)
    pf.Orientation = 1  # xlRowField
    pf.Position = 1
    pf.Caption = caption
    return pf


def add_value(pt, field: str, caption: str, func=-4157, numfmt=None):
    df = pt.AddDataField(pt.PivotFields(field), caption, func)
    if numfmt:
        df.NumberFormat = numfmt
    return df


def clear_range(ws, addr: str):
    try:
        ws.Range(addr).ClearContents()
    except Exception:
        pass


def build_queries(wb):
    folder = 'Excel.CurrentWorkbook(){[Name="tblParameters"]}[Content]{0}[DataFolder]'
    queries = {}
    queries["Products"] = f'''let
    DataFolder = {folder},
    Source = Csv.Document(File.Contents(DataFolder & "products.csv"),[Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted,{{{{"product", type text}}, {{"series", type text}}, {{"sales_price", Int64.Type}}}})
in
    Typed'''
    queries["Teams"] = f'''let
    DataFolder = {folder},
    Source = Csv.Document(File.Contents(DataFolder & "sales_teams.csv"),[Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted,{{{{"sales_agent", type text}}, {{"manager", type text}}, {{"regional_office", type text}}}})
in
    Typed'''
    queries["Accounts"] = f'''let
    DataFolder = {folder},
    Source = Csv.Document(File.Contents(DataFolder & "accounts.csv"),[Delimiter=",", Columns=7, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted,{{{{"account", type text}}, {{"sector", type text}}, {{"year_established", Int64.Type}}, {{"revenue", type number}}, {{"employees", Int64.Type}}, {{"office_location", type text}}, {{"subsidiary_of", type text}}}})
in
    Typed'''
    queries["Opportunities"] = '''let
    DataFolder = Excel.CurrentWorkbook(){[Name="tblParameters"]}[Content]{0}[DataFolder],
    Source = Csv.Document(File.Contents(DataFolder & "sales_pipeline.csv"),[Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted,{{"opportunity_id", type text}, {"sales_agent", type text}, {"product", type text}, {"account", type text}, {"deal_stage", type text}, {"engage_date", type date}, {"close_date", type date}, {"close_value", type number}}),
    AddedProduct = Table.AddColumn(Typed, "product_clean", each if [product] = "GTXPro" then "GTX Pro" else [product], type text),
    MergedTeams = Table.NestedJoin(AddedProduct, {"sales_agent"}, Teams, {"sales_agent"}, "Team", JoinKind.LeftOuter),
    ExpandedTeams = Table.ExpandTableColumn(MergedTeams, "Team", {"manager", "regional_office"}, {"manager", "regional_office"}),
    MergedProducts = Table.NestedJoin(ExpandedTeams, {"product_clean"}, Products, {"product"}, "ProductInfo", JoinKind.LeftOuter),
    ExpandedProducts = Table.ExpandTableColumn(MergedProducts, "ProductInfo", {"series"}, {"series"}),
    AddedAccountFilled = Table.AddColumn(ExpandedProducts, "account_filled", each if [account] = null then "Unknown" else if Text.Trim([account]) = "" then "Unknown" else [account], type text),
    AddedCycleDays = Table.AddColumn(AddedAccountFilled, "cycle_days", each if [engage_date] <> null and [close_date] <> null then Duration.Days([close_date] - [engage_date]) else null, Int64.Type),
    AddedCloseMonth = Table.AddColumn(AddedCycleDays, "close_month", each if [close_date] <> null and List.Contains({"Won", "Lost"}, [deal_stage]) then Date.ToText([close_date], "yyyy-MM") else null, type text),
    AddedWonRevenue = Table.AddColumn(AddedCloseMonth, "won_revenue", each if [deal_stage] = "Won" then [close_value] else 0, type number),
    AddedWonDeal = Table.AddColumn(AddedWonRevenue, "won_deal", each if [deal_stage] = "Won" then 1 else 0, Int64.Type),
    AddedLostDeal = Table.AddColumn(AddedWonDeal, "lost_deal", each if [deal_stage] = "Lost" then 1 else 0, Int64.Type),
    AddedClosedDeal = Table.AddColumn(AddedLostDeal, "closed_deal", each if List.Contains({"Won", "Lost"}, [deal_stage]) then 1 else 0, Int64.Type),
    AddedWeekStart = Table.AddColumn(AddedClosedDeal, "week_start", each if [closed_deal] = 1 and [close_date] <> null then Date.StartOfWeek([close_date], Day.Monday) else null, type date),
    ClosedDates = Table.SelectRows(AddedWeekStart, each [closed_deal] = 1 and [close_date] <> null),
    MinClose = List.Min(ClosedDates[close_date]),
    MaxClose = List.Max(ClosedDates[close_date]),
    WeekSeed = Date.StartOfWeek(MinClose, Day.Monday),
    FirstWeek = if WeekSeed < MinClose then Date.AddDays(WeekSeed, 7) else WeekSeed,
    LastWeek = Date.StartOfWeek(MaxClose, Day.Monday),
    AddedFullWeek = Table.AddColumn(AddedWeekStart, "full_week", each if [week_start] <> null and [week_start] >= FirstWeek and [week_start] <= LastWeek then 1 else 0, Int64.Type),
    Reordered = Table.ReorderColumns(AddedFullWeek, {"opportunity_id","sales_agent","product","product_clean","series","account","account_filled","deal_stage","engage_date","close_date","close_value","manager","regional_office","cycle_days","close_month","won_revenue","won_deal","lost_deal","closed_deal","week_start","full_week"})
in
    Reordered'''
    queries["WeeklyData"] = '''let
    Source = Table.SelectRows(Opportunities, each [full_week] = 1),
    Labeled = Table.AddColumn(Source, "week_label", each Date.ToText([week_start], "yyyy-MM-dd"), type text),
    Kept = Table.SelectColumns(Labeled, {"opportunity_id", "week_start", "week_label", "deal_stage", "won_revenue", "won_deal", "lost_deal", "closed_deal", "cycle_days"})
in
    Kept'''
    queries["ClosedOpportunities"] = '''let
    Source = Table.SelectRows(Opportunities, each [closed_deal] = 1),
    Kept = Table.SelectColumns(Source, {"opportunity_id", "sales_agent", "product", "product_clean", "series", "account", "account_filled", "deal_stage", "engage_date", "close_date", "close_value", "manager", "regional_office", "cycle_days", "close_month", "won_revenue", "won_deal", "lost_deal", "closed_deal"})
in
    Kept'''
    for name, formula in queries.items():
        add_query(wb, name, formula, f"Power Query: {name} from Kaggle CRM CSVs")
    return queries


def style_pivot_table(pt, ws, header_row: int, first_data_row: int, last_data_row: int,
                      total_row: int | None, last_col: str, header_labels: dict[int, str] | None = None):
    # header
    header = ws.Range(f"B{header_row}:{last_col}{header_row}")
    header.Interior.Color = rgb(ROYAL)
    header.Font.Name = FONT
    header.Font.Size = 9
    header.Font.Bold = True
    header.Font.Color = rgb(WHITE)
    header.HorizontalAlignment = -4108
    header.VerticalAlignment = -4108
    remove_borders(header)
    # body
    body = ws.Range(f"B{first_data_row}:{last_col}{last_data_row}")
    body.Interior.Color = rgb(WHITE)
    body.Font.Name = FONT
    body.Font.Size = 9.5
    body.Font.Bold = False
    body.Font.Color = rgb(TEXT)
    body.VerticalAlignment = -4108
    body.Rows.RowHeight = 20
    remove_borders(body)
    # light alternate shading
    for i, row in enumerate(range(first_data_row, last_data_row + 1)):
        fill = ROYAL_WASH if i % 2 == 1 else WHITE
        ws.Range(f"B{row}:{last_col}{row}").Interior.Color = rgb(fill)
    if total_row:
        tr = ws.Range(f"B{total_row}:{last_col}{total_row}")
        tr.Interior.Color = rgb(ROYAL_PALE)
        tr.Font.Bold = True
        tr.Font.Color = rgb(ROYAL_DARK)
        tr.Font.Name = FONT
        tr.Font.Size = 9.5
        remove_borders(tr)
    if header_labels:
        for col, text in header_labels.items():
            letter = ws.Cells(1, col).ColumnLetter if False else None
    pass


def chart_style_common(chart, title: str):
    chart.HasTitle = True
    chart.ChartTitle.Text = title
    chart.HasLegend = False
    chart.ChartArea.Format.Fill.ForeColor.RGB = rgb(WHITE)
    chart.ChartArea.Format.Line.Visible = False
    chart.PlotArea.Format.Fill.ForeColor.RGB = rgb(WHITE)
    chart.ChartTitle.Font.Name = FONT
    chart.ChartTitle.Font.Size = 12
    chart.ChartTitle.Font.Bold = True
    chart.ChartTitle.Font.Color = rgb(ROYAL_DARK)
    for prop in ("ShowAllFieldButtons", "ShowValueFieldButtons", "ShowAxisFieldButtons",
                 "ShowReportFilterFieldButtons", "ShowLegendFieldButtons"):
        try:
            setattr(chart, prop, False)
        except Exception:
            pass


def main():
    pythoncom.CoInitialize()
    xl = win32.gencache.EnsureDispatch("Excel.Application")
    xl.Visible = False
    xl.DisplayAlerts = False
    xl.ScreenUpdating = False
    xl.AskToUpdateLinks = False
    xl.EnableEvents = False
    wb = xl.Workbooks.Add()
    saved = False
    try:
        # ------------------------------------------------------------ sheets
        readme = wb.Worksheets.Item(1)
        readme.Name = "README"
        params = wb.Worksheets.Add(After=wb.Worksheets.Item(wb.Worksheets.Count))
        params.Name = "Parameters"
        params.Range("A1").Value = "DataFolder"
        params.Range("A2").Value = DATA_FOLDER
        params.Range("A1:A2").ColumnWidth = 16
        params.Range("B1:B2").ColumnWidth = 92
        params.Range("B1").Value = "Folder containing accounts.csv, products.csv, sales_pipeline.csv, sales_teams.csv"
        params.Range("B2").Value = DATA_FOLDER
        params.Range("B2").Font.Name = "Consolas"
        params.Range("B2").Font.Size = 9
        try:
            params.Range("A1:A2").AutoFit()
        except Exception:
            pass
        params.Range("A1:A2").ColumnWidth = 16
        # one-column table so the M expression is stable
        params.Range("B1:B2").ClearContents()
        ptable = params.ListObjects.Add(1, params.Range("A1:A2"), None, 1)
        ptable.Name = "tblParameters"
        params.Range("A1").Interior.Color = rgb(ROYAL)
        params.Range("A1").Font.Color = rgb(WHITE)
        params.Range("A1").Font.Bold = True
        params.Range("A2").Font.Name = "Consolas"
        params.Range("A2").Font.Size = 9
        params.Range("C1").Value = "DataFolder is calculated from this workbook's location. Keep the workbook in excel-report/ so it finds data/raw; then Data → Refresh All."
        params.Range("C1").Font.Name = FONT
        params.Range("C1").Font.Size = 9
        params.Range("C1").Font.Color = rgb(MUTED)

        build_queries(wb)
        ws_p, lo_p = load_query(wb, "Products", "Data_Products", "tblProducts")
        ws_t, lo_t = load_query(wb, "Teams", "Data_Teams", "tblTeams")
        ws_a, lo_a = load_query(wb, "Accounts", "Data_Accounts", "tblAccounts")
        ws_o, lo_o = load_query(wb, "Opportunities", "Data_Opportunities", "tblOpportunities")
        ws_c, lo_c = load_query(wb, "ClosedOpportunities", "Data_Closed", "tblClosedOpportunities")
        ws_w, lo_w = load_query(wb, "WeeklyData", "Data_Weekly", "tblWeeklyData")

        # ------------------------------------------------------------ caches/pivots
        cache_all = wb.PivotCaches().Create(SourceType=1, SourceData=lo_c.Range, Version=5)
        cache_filtered = wb.PivotCaches().Create(SourceType=1, SourceData=lo_c.Range, Version=5)
        cache_weekly = wb.PivotCaches().Create(SourceType=1, SourceData=lo_w.Range, Version=5)
        pivots = wb.Worksheets.Add(After=wb.Worksheets.Item(wb.Worksheets.Count))
        pivots.Name = "Pivots"

        # Monthly table on its own sheet
        monthly = wb.Worksheets.Add(After=readme)
        monthly.Name = "Monthly"
        pt_monthly = pivot_table(cache_all, monthly, "B5", "pvtMonthly")
        add_row(pt_monthly, "close_month", "Month")
        add_value(pt_monthly, "won_revenue", "Won revenue", -4157, '"$"# ##0,00')
        add_value(pt_monthly, "won_deal", "Won deals", -4157, "# ##0")
        add_value(pt_monthly, "lost_deal", "Lost deals", -4157, "# ##0")
        pt_monthly.RowAxisLayout(1)
        pt_monthly.RowGrand = True
        pt_monthly.ColumnGrand = True
        hide_field_buttons(pt_monthly)
        mrange = pt_monthly.TableRange2
        m_headers = [mrange.Cells(1, c).Value for c in range(1, mrange.Columns.Count + 1)]
        print("monthly headers:", m_headers, "range:", mrange.Address)

        # Weekly table
        weekly = wb.Worksheets.Add(After=monthly)
        weekly.Name = "Weekly"
        pt_weekly = pivot_table(cache_weekly, weekly, "B5", "pvtWeekly")
        add_row(pt_weekly, "week_label", "Week starting")
        add_value(pt_weekly, "won_revenue", "Won revenue", -4157, '"$"# ##0,00')
        add_value(pt_weekly, "won_deal", "Won deals", -4157, "# ##0")
        add_value(pt_weekly, "lost_deal", "Lost deals", -4157, "# ##0")
        pt_weekly.RowAxisLayout(1)
        pt_weekly.RowGrand = True
        pt_weekly.ColumnGrand = True
        hide_field_buttons(pt_weekly)
        wrange = pt_weekly.TableRange2
        w_headers = [wrange.Cells(1, c).Value for c in range(1, wrange.Columns.Count + 1)]
        print("weekly headers:", w_headers, "range:", wrange.Address, "rows", wrange.Rows.Count)

        # Pivot caching: separate caches keep trend unfiltered and dashboard filtered by slicer.
        pt_trend = pivot_table(cache_all, pivots, "A3", "pvtTrend")
        add_row(pt_trend, "close_month", "Month")
        add_value(pt_trend, "won_revenue", "Won revenue", -4157, '"$"# ##0')
        pt_trend.RowAxisLayout(1)
        pt_trend.RowGrand = False
        pt_trend.ColumnGrand = False
        print("trend range", pt_trend.TableRange2.Address)

        pt_office = pivot_table(cache_filtered, pivots, "A20", "pvtOffice")
        add_row(pt_office, "regional_office", "Regional office")
        add_value(pt_office, "won_revenue", "Won revenue", -4157, '"$"# ##0')
        pt_office.RowAxisLayout(1)
        pt_office.RowGrand = False
        pt_office.ColumnGrand = False
        print("office range", pt_office.TableRange2.Address)

        pt_product = pivot_table(cache_filtered, pivots, "A27", "pvtProduct")
        add_row(pt_product, "product_clean", "Product (clean)")
        add_value(pt_product, "won_revenue", "Won revenue", -4157, '"$"# ##0')
        pt_product.RowAxisLayout(1)
        pt_product.RowGrand = False
        pt_product.ColumnGrand = False
        print("product range", pt_product.TableRange2.Address)

        pt_kpi = pivot_table(cache_filtered, pivots, "F3", "pvtKPI")
        add_value(pt_kpi, "won_revenue", "Won revenue", -4157, '"$"# ##0,00')
        add_value(pt_kpi, "won_deal", "Won deals", -4157, "# ##0")
        add_value(pt_kpi, "lost_deal", "Lost deals", -4157, "# ##0")
        pt_kpi.ColumnGrand = False
        krange = pt_kpi.TableRange2
        print("KPI range", krange.Address, [[krange.Cells(r, c).Value for c in range(1, krange.Columns.Count + 1)] for r in range(1, krange.Rows.Count + 1)])

        pt_manager = pivot_table(cache_filtered, pivots, "F12", "pvtManager")
        add_row(pt_manager, "manager", "Manager")
        add_value(pt_manager, "won_revenue", "Won revenue", -4157, '"$"# ##0')
        add_value(pt_manager, "won_deal", "Won deals", -4157, "# ##0")
        add_value(pt_manager, "lost_deal", "Lost deals", -4157, "# ##0")
        pt_manager.RowAxisLayout(1)
        pt_manager.RowGrand = True
        pt_manager.ColumnGrand = True
        mgr_range = pt_manager.TableRange2
        print("manager range", mgr_range.Address, "headers", [mgr_range.Cells(1, c).Value for c in range(1, mgr_range.Columns.Count + 1)])
        print("manager rows", [[mgr_range.Cells(r, 1).Value2, mgr_range.Cells(r, 2).Value2] for r in range(2, mgr_range.Rows.Count + 1)])

        # ------------------------------------------------------------ slicer
        slicer_cache = wb.SlicerCaches.Add2(pt_kpi, "close_month", "MonthSlicer")
        dash = wb.Worksheets.Add(Before=readme)
        dash.Name = "Dashboard"

        # ------------------------------------------------------------ dashboard layout
        dash_sheet = dash
        set_col_widths(dash_sheet, {
            "A": 2.3, "B": 22, "C": 15, "D": 15, "E": 15, "F": 15, "G": 19,
            "H": 15, "I": 15, "J": 15, "K": 15, "L": 2.3,
        })
        set_row_heights(dash_sheet, {
            1: 6, 2: 28, 3: 20, 4: 42, 5: 42, 6: 42, 7: 42, 8: 42, 9: 10,
            10: 18, 11: 25, 12: 25, 13: 10, 14: 22, 15: 10, 16: 20,
            17: 15, 18: 15, 19: 15, 20: 15, 21: 15, 22: 15, 23: 15, 24: 15, 25: 15,
            26: 15, 27: 15, 28: 15, 29: 15, 30: 10, 31: 20,
            32: 20, 33: 20, 34: 20, 35: 20, 36: 20, 37: 20, 38: 20, 39: 20,
            40: 15, 41: 15, 42: 15, 43: 10, 44: 30,
        })
        # title and subtitle
        style(dash_sheet, "B2:G2", value="CRM Sales Dashboard", color=ROYAL_DARK, size=24, bold=True, merge=True)
        style(dash_sheet, "B3:G3", value="Kaggle CRM Sales Opportunities · closed deals 2017", color=MUTED, size=9.5, merge=True)
        style(dash_sheet, "B5:G6",
              value="Use the Month slicer on the right to change the KPI cards and the office, product and manager views. The monthly trend shows all 10 months. Data → Refresh All refreshes the queries and pivots.",
              color=MUTED, size=9.5, italic=True, merge=True, wrap=True, valign="center")
        # KPI cards — labels row 10, values rows 11–12
        cards = [
            ("B10:C10", "B11:C12", "WON REVENUE", "=Pivots!F4", '"$"# ##0'),
            ("D10:E10", "D11:E12", "WON DEALS", "=Pivots!G4", "# ##0"),
            ("F10:G10", "F11:G12", "WIN RATE", '=IFERROR(Pivots!G4/(Pivots!G4+Pivots!H4),0)', "0,0%"),
            ("H10:K10", "H11:K12", "AVERAGE DEAL SIZE", '=IFERROR(Pivots!F4/Pivots!G4,0)', '"$"# ##0'),
        ]
        for label_rng, value_rng, label, formula, fmt in cards:
            style(dash_sheet, label_rng, value=label, bg=ROYAL_PALE, color=ROYAL_DARK, size=8, bold=True,
                  halign="left", wrap=False, merge=True)
            style(dash_sheet, value_rng, value=formula, bg=WHITE, color=ROYAL_DARK, size=22, bold=True,
                  halign="left", numfmt=fmt, merge=True)
        # info line
        style(
            dash_sheet, "B14:K14",
            value="2017 FULL YEAR   ·   $10,005,534 won revenue   ·   4,238 won deals   ·   63.2% win rate   ·   6,711 closed deals",
            bg=ROYAL_PALE, color=ROYAL_DARK, size=9.5, bold=True, merge=True,
        )
        # section headings (no underline)
        style(dash_sheet, "B16:G16", value="MONTHLY WON REVENUE · 2017", color=ROYAL, size=10, bold=True, merge=True)
        style(dash_sheet, "H16:K16", value="WON REVENUE BY REGIONAL OFFICE · SELECTED MONTH", color=ROYAL, size=10, bold=True, merge=True)
        style(dash_sheet, "B31:F31", value="WON REVENUE BY PRODUCT · SELECTED MONTH", color=ROYAL, size=10, bold=True, merge=True)
        style(dash_sheet, "G31:K31", value="MANAGER PERFORMANCE · SELECTED MONTH", color=ROYAL, size=10, bold=True, merge=True)
        # position slicer top-right across H2:K8
        top = dash_sheet.Range("H2").Top
        left = dash_sheet.Range("H2").Left
        width = dash_sheet.Range("H2:K8").Width
        height = dash_sheet.Range("H2:K8").Height
        slicer = slicer_cache.Slicers.Add(SlicerDestination=dash_sheet, Name="MonthFilter", Caption="Month", Top=top, Left=left, Width=width, Height=height)
        # default month: December 2017
        for i in range(1, slicer_cache.SlicerItems.Count + 1):
            item = slicer_cache.SlicerItems.Item(i)
            if item.Name == "2017-12":
                item.Selected = True
        for i in range(1, slicer_cache.SlicerItems.Count + 1):
            item = slicer_cache.SlicerItems.Item(i)
            if item.Name != "2017-12":
                item.Selected = False

        # Manager PivotTable directly on the dashboard (G32), filtered by the same slicer cache.
        pt_dash_manager = pivot_table(cache_filtered, dash_sheet, "G32", "pvtManagerDash")
        add_row(pt_dash_manager, "manager", "Manager")
        add_value(pt_dash_manager, "won_revenue", "Won revenue", -4157, '"$"# ##0')
        add_value(pt_dash_manager, "won_deal", "Won deals", -4157, "# ##0")
        add_value(pt_dash_manager, "lost_deal", "Lost deals", -4157, "# ##0")
        pt_dash_manager.RowAxisLayout(1)
        pt_dash_manager.RowGrand = True
        pt_dash_manager.ColumnGrand = True
        hide_field_buttons(pt_dash_manager)
        dm = pt_dash_manager.TableRange2
        dm_addr = dm.Address
        dm_rows, dm_cols = dm.Rows.Count, dm.Columns.Count
        dm_headers = [dm.Cells(1, c).Value for c in range(1, dm_cols + 1)]
        print("dash manager range", dm_addr, dm_rows, dm_cols, dm_headers)

        # Every PivotTable from the filtered cache must be connected to the slicer cache.
        for pt_filtered in (pt_office, pt_product, pt_manager, pt_dash_manager):
            try:
                slicer_cache.PivotTables.AddPivotTable(pt_filtered)
            except Exception as exc:
                print("slicer connection warning", exc)
        # The new connections inherit the current slicer state; re-apply December.
        for i in range(1, slicer_cache.SlicerItems.Count + 1):
            item = slicer_cache.SlicerItems.Item(i)
            if item.Name == "2017-12":
                item.Selected = True
        for i in range(1, slicer_cache.SlicerItems.Count + 1):
            item = slicer_cache.SlicerItems.Item(i)
            if item.Name != "2017-12":
                item.Selected = False

        # Manager ratio column K (formulas next to pivot)
        style(dash_sheet, f"G32", value=None)
        style(dash_sheet, "K32", value="Win rate", bg=ROYAL, color=WHITE, size=9, bold=True, halign="center")
        # map pivot columns by header names
        won_rev_col = dm_headers.index("Won revenue") + 1
        won_deal_col = dm_headers.index("Won deals") + 1
        lost_deal_col = dm_headers.index("Lost deals") + 1
        def col_letter(idx: int) -> str:
            from openpyxl.utils import get_column_letter
            return get_column_letter(idx)
        # the pivot starts at G (column 7 on the worksheet)
        def ws_col(pivot_col: int) -> str:
            return col_letter(6 + pivot_col)
        start_dm_row = dm.Row
        for r in range(1, dm_rows + 1):
            row = start_dm_row + r - 1
            if r == 1:
                continue
            wr_letter = ws_col(won_deal_col)
            ld_letter = ws_col(lost_deal_col)
            style(dash_sheet, f"K{row}", value=f"=IFERROR({wr_letter}{row}/({wr_letter}{row}+{ld_letter}{row}),0)", size=9.5, halign="right", numfmt="0,0%")
        # style manager table area (G:K). Use pivot range plus formula col
        dm_last_row = start_dm_row + dm_rows - 1
        header_rng = dash_sheet.Range(f"G{start_dm_row}:K{start_dm_row}")
        header_rng.Interior.Color = rgb(ROYAL)
        header_rng.Font.Name = FONT
        header_rng.Font.Size = 9
        header_rng.Font.Bold = True
        header_rng.Font.Color = rgb(WHITE)
        header_rng.HorizontalAlignment = -4108
        header_rng.VerticalAlignment = -4108
        remove_borders(header_rng)
        for r in range(start_dm_row + 1, dm_last_row + 1):
            rng = dash_sheet.Range(f"G{r}:K{r}")
            rng.Font.Name = FONT
            rng.Font.Size = 9.5
            rng.Font.Color = rgb(ROYAL_DARK if r == dm_last_row else TEXT)
            rng.Font.Bold = (r == dm_last_row)
            rng.Interior.Color = rgb(ROYAL_PALE if r == dm_last_row else (ROYAL_WASH if (r - start_dm_row) % 2 == 0 else WHITE))
            rng.VerticalAlignment = -4108
            remove_borders(rng)
        for c in range(1, dm_cols + 1):
            col_letter_dm = ws_col(c)
            for r in range(start_dm_row + 1, dm_last_row + 1):
                cell = dash_sheet.Range(f"{col_letter_dm}{r}")
                cell.HorizontalAlignment = -4131 if c == 1 else -4152
                if c == 2:
                    cell.NumberFormat = '"$"# ##0'
                elif c in (3, 4):
                    cell.NumberFormat = "# ##0"
        dash_sheet.Range(f"K{start_dm_row + 1}:K{dm_last_row}").HorizontalAlignment = -4152
        # footer
        style(
            dash_sheet, "B44:K44",
            value="Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (innocentmfa), Apache License 2.0 · retrieved 24 Dec 2026 · fictional company CRM",
            color=MUTED, size=8, italic=True, merge=True, wrap=True,
        )

        # ------------------------------------------------------------ monthly formatting
        style(monthly, "B2:G2", value="Monthly Performance", color=ROYAL_DARK, size=20, bold=True, merge=True)
        style(monthly, "B3:G3", value="2017 closed deals by close month · Power Query + PivotTable", color=MUTED, size=9.5, merge=True)
        set_col_widths(monthly, {"A": 2.3, "B": 15, "C": 17, "D": 12, "E": 12, "F": 12, "G": 15, "H": 2.3})
        style(monthly, "F5", value="Win rate", bg=ROYAL, color=WHITE, size=9, bold=True, halign="center")
        style(monthly, "G5", value="Avg deal size", bg=ROYAL, color=WHITE, size=9, bold=True, halign="center")
        # monthly pivot columns should be B:E, data rows 6..15, total 16
        for r in range(6, 16 + 1):
            style(monthly, f"F{r}", value=f"=IFERROR(D{r}/(D{r}+E{r}),0)", size=9.5, halign="right", numfmt="0,0%")
            style(monthly, f"G{r}", value=f"=IFERROR(C{r}/D{r},0)", size=9.5, halign="right", numfmt='"$"# ##0,00')
        style_pivot_table(pt_monthly, monthly, 5, 6, 15, 16, "G")
        # header style for formula cols
        # total row will be re-applied after formulas
        for c, fmt in (("B", None), ("C", '"$"# ##0,00'), ("D", "# ##0"), ("E", "# ##0"), ("F", "0,0%"), ("G", '"$"# ##0,00')):
            if fmt:
                monthly.Range(f"{c}6:{c}16").NumberFormat = fmt
        for col in ("F", "G"):
            for r in range(6, 17):
                cell = monthly.Range(f"{col}{r}")
                cell.HorizontalAlignment = -4152
                cell.Font.Name = FONT
                cell.Font.Size = 9.5
                cell.Font.Color = rgb(ROYAL_DARK if r == 16 else TEXT)
                cell.Font.Bold = (r == 16)
                cell.Interior.Color = rgb(ROYAL_PALE if r == 16 else (ROYAL_WASH if (r - 5) % 2 == 0 else WHITE))
                cell.VerticalAlignment = -4108
                remove_borders(cell)
                if r == 16:
                    cell.Borders.LineStyle = -4142
        style(monthly, "B18:G18", value="Win rate = Won deals ÷ (Won + Lost). Average deal size = Won revenue ÷ Won deals.", color=MUTED, size=8.5, italic=True, merge=True)
        style(monthly, "B19:G19", value="Source: Kaggle — CRM + Sales + Opportunities (Mursaleen Ameer, innocentmfa), Apache License 2.0.", color=MUTED, size=8.5, italic=True, merge=True)

        # ------------------------------------------------------------ weekly formatting
        style(weekly, "B2:G2", value="Weekly Sales Performance", color=ROYAL_DARK, size=20, bold=True, merge=True)
        style(weekly, "B3:G3", value="Complete Monday–Sunday weeks · closed deals 2017 · Power Query + PivotTable", color=MUTED, size=9.5, merge=True)
        set_col_widths(weekly, {"A": 2.3, "B": 16, "C": 16, "D": 12, "E": 12, "F": 12, "G": 14, "H": 2.3})
        # weekly pivot columns B:E; rows 6..48; total 49
        style(weekly, "F5", value="Win rate", bg=ROYAL, color=WHITE, size=9, bold=True, halign="center")
        style(weekly, "G5", value="Avg deal size", bg=ROYAL, color=WHITE, size=9, bold=True, halign="center")
        for r in range(6, 48 + 1):
            style(weekly, f"F{r}", value=f"=IFERROR(D{r}/(D{r}+E{r}),0)", size=9.5, halign="right", numfmt="0,0%")
            style(weekly, f"G{r}", value=f"=IFERROR(C{r}/D{r},0)", size=9.5, halign="right", numfmt='"$"# ##0,00')
        style(weekly, "F49", value="=IFERROR(D49/(D49+E49),0)", size=9.5, halign="right", numfmt="0,0%", bold=True)
        style(weekly, "G49", value="=IFERROR(C49/D49,0)", size=9.5, halign="right", numfmt='"$"# ##0,00', bold=True)
        style_pivot_table(pt_weekly, weekly, 5, 6, 48, 49, "G")
        for c, fmt in (("B", None), ("C", '"$"# ##0,00'), ("D", "# ##0"), ("E", "# ##0"), ("F", "0,0%"), ("G", '"$"# ##0,00')):
            if fmt:
                weekly.Range(f"{c}6:{c}49").NumberFormat = fmt
        for col in ("F", "G"):
            for r in range(6, 50):
                cell = weekly.Range(f"{col}{r}")
                cell.HorizontalAlignment = -4152
                cell.Font.Name = FONT
                cell.Font.Size = 9.5
                cell.Font.Color = rgb(ROYAL_DARK if r == 49 else TEXT)
                cell.Font.Bold = (r == 49)
                cell.Interior.Color = rgb(ROYAL_PALE if r == 49 else (ROYAL_WASH if (r - 5) % 2 == 0 else WHITE))
                cell.VerticalAlignment = -4108
                remove_borders(cell)
        # date format on week-start row labels
        # gradient data bars on Won revenue (C6:C48)
        rng = weekly.Range("C6:C48")
        try:
            fc = rng.FormatConditions.AddDatabar()
            fc.BarColor.Color = rgb(ROYAL)
            try:
                fc.BarFillType = 0  # xlDataBarFillGradient
            except Exception:
                pass
            try:
                fc.BarBorder.Type = 0
            except Exception:
                pass
            try:
                fc.MaxPoint.Modify(0, 900000)  # numeric max keeps the gradient clear of right-aligned values
            except Exception as exc:
                print("databar max warning", exc)
        except Exception as exc:
            print("databar warning", exc)
        style(weekly, "B52:G52", value="Full weeks: 2017-03-06 to 2017-12-31 (43 weeks). First days 2017-03-01 to 2017-03-05 are outside complete weeks.", color=MUTED, size=8.5, italic=True, merge=True)
        style(weekly, "B53:G53", value="Win rate = Won deals ÷ (Won + Lost). Average deal size = Won revenue ÷ Won deals.", color=MUTED, size=8.5, italic=True, merge=True)

        # ------------------------------------------------------------ data quality sheet
        dq = wb.Worksheets.Add(After=weekly)
        dq.Name = "Data_Quality"
        set_col_widths(dq, {"A": 2.3, "B": 48, "C": 14, "D": 12, "E": 73, "F": 2.3})
        set_row_heights(dq, {1: 6, 2: 28, 3: 20, 4: 10, 5: 30})
        style(dq, "B2:E2", value="Data Quality & Normalization", color=ROYAL_DARK, size=20, bold=True, merge=True)
        style(dq, "B3:E3", value="Kaggle CRM Sales Opportunities · checks on raw CRM tables", color=MUTED, size=9.5, merge=True)
        headers = ["Check", "Rows affected", "Share", "Treatment"]
        for c, h in zip("BCDE", headers):
            style(dq, f"{c}5", value=h, bg=ROYAL, color=WHITE, size=9, bold=True, halign="center")
        qa = [
            ("Total opportunities", 8800, "Source: sales_pipeline.csv"),
            ("Closed deals (Won or Lost)", 6711, "Used for closed-deal KPIs"),
            ("Won deals", 4238, "Won revenue is recognized on close month"),
            ("Lost deals", 2473, "Lost deals carry close_value = 0"),
            ("Open opportunities", 2089, "Reported separately as open pipeline"),
            ("Duplicate opportunity_id", 0, "No action; identifiers are unique (SQL test)"),
            ("Product label GTXPro not in Products master", 1480, "Normalized to GTX Pro (1,480 rows; 729 won deals)"),
            ("Missing account", 1425, "All belong to open stages; displayed as Unknown"),
            ("Missing account on closed deals", 0, "No action; closed-deal revenue is fully attributable"),
            ("Missing engage_date", 500, "All are Prospecting; expected by stage definition"),
            ("Missing close_date or close_value", 2089, "Open opportunities; excluded from closed-deal KPIs"),
            ("Won deals with missing close_date", 0, "No action"),
            ("Won deals with close_value <= 0 or missing", 0, "No action"),
            ("Lost deals with close_value > 0", 0, "No action"),
            ("Closed deals with close_date before engage_date", 0, "No action"),
        ]
        for i, (label, count, treatment) in enumerate(qa):
            r = 6 + i
            fill = ROYAL_WASH if i % 2 == 0 else WHITE
            style(dq, f"B{r}", value=label, bg=fill, size=9.5)
            style(dq, f"C{r}", value=count, bg=fill, size=9.5, bold=True, halign="right", numfmt="# ##0")
            style(dq, f"D{r}", value=count / 8800, bg=fill, size=9.5, halign="right", numfmt="0,0%")
            style(dq, f"E{r}", value=treatment, bg=fill, size=9, color=MUTED)
        style(dq, "B23:E23", value="GTXPro → GTX Pro; missing account → Unknown; won revenue = close_value for Won deals only. Raw Kaggle files are stored unmodified in data/raw.", color=MUTED, size=8.8, italic=True, merge=True, wrap=True)
        dq.Rows(23).RowHeight = 28
        style(dq, "B25:E25", value="Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (innocentmfa), Apache License 2.0 · retrieved 24 Dec 2026 · fictional company CRM.", color=MUTED, size=8.5, italic=True, merge=True, wrap=True)
        dq.Rows(25).RowHeight = 28

        # ------------------------------------------------------------ README sheet
        rd = readme
        set_col_widths(rd, {"A": 2.3, "B": 28, "C": 105, "D": 2.3})
        style(rd, "B2:C2", value="CRM Sales Dashboard — how to use", color=ROYAL_DARK, size=20, bold=True, merge=True)
        readme_rows = [
            ("Open the dashboard", "Dashboard shows KPI cards, three charts and a manager table for the month selected in the Month slicer. Initial month: 2017-12."),
            ("Refresh", "Data → Refresh All reloads the CSV files through Power Query and refreshes PivotCaches, PivotTables, charts and the slicer."),
            ("Data folder", "Parameters!A2 is a formula that finds data/raw relative to this workbook. Keep the workbook in excel-report/; no path editing is needed."),
            ("Data source", "Kaggle: CRM + Sales + Opportunities by Mursaleen Ameer (innocentmfa), Apache License 2.0. Dataset describes a fictional company's CRM."),
            ("Power Query", "Products, Teams, Accounts and Opportunities are loaded from CSV and cleaned in Power Query. ClosedOpportunities and WeeklyData are derived queries (typed columns, joins, normalized product, account fill, cycle days, close month, won revenue, week start, full-week flag)."),
            ("PivotTables", "Monthly, Weekly, Pivots and manager table are real PivotTables. Win rate and average deal size are formulas on the dashboard using PivotTable totals."),
            ("Design notes", "I prefer light reports: white background, one royal-blue accent (#1D4ED8), no decorative underlines, pale blue fills instead of heavy borders, and blue gradient data bars for weekly revenue. More in the repository README."),
            ("Worksheets", "Monthly and Weekly show details. Data_Quality lists checks. Parameters holds the data folder. Data_* and Pivots sheets are hidden and can be unhidden via right-click a sheet tab → Unhide."),
        ]
        r = 4
        for label, text in readme_rows:
            style(rd, f"B{r}", value=label, color=ROYAL, size=10, bold=True, valign="top")
            style(rd, f"C{r}", value=text, size=10, valign="top", wrap=True)
            rd.Rows(r).RowHeight = 33 if len(text) > 105 else 22
            r += 1
        style(rd, "B16:C16", value="Source: https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities", color=MUTED, size=8.5, italic=True, merge=True)

        # ------------------------------------------------------------ chart creation
        # Chart 1: monthly trend (cache_all, independent of slicer)
        left = dash_sheet.Range("B17").Left
        top = dash_sheet.Range("B17").Top
        width = dash_sheet.Range("B17:G17").Width
        height = 180
        shape = dash_sheet.Shapes.AddChart2(Style=10, XlChartType=51, Left=left, Top=top, Width=width, Height=height)
        chart1 = shape.Chart
        chart1.SetSourceData(Source=pt_trend.TableRange2)
        chart_style_common(chart1, "Won revenue by close month")
        chart1.ChartGroups(1).GapWidth = 40
        chart1.SeriesCollection(1).Format.Fill.ForeColor.RGB = rgb(ROYAL)
        chart1.SeriesCollection(1).Format.Line.Visible = False
        try:
            chart1.Axes(1).TickLabels.Font.Name = FONT
            chart1.Axes(1).TickLabels.Font.Size = 8.5
            chart1.Axes(1).TickLabels.Font.Color = rgb(MUTED)
            chart1.Axes(2).TickLabels.Font.Name = FONT
            chart1.Axes(2).TickLabels.Font.Size = 8.5
            chart1.Axes(2).TickLabels.Font.Color = rgb(MUTED)
            chart1.Axes(2).TickLabels.NumberFormat = '# ##0'
            chart1.Axes(2).HasMajorGridlines = True
            chart1.Axes(2).MajorGridlines.Format.Line.ForeColor.RGB = rgb(ROYAL_LIGHT)
            chart1.Axes(2).MajorGridlines.Format.Line.ForeColor.Brightness = 0.15
            chart1.Axes(1).Format.Line.Visible = False
            chart1.Axes(2).Format.Line.Visible = False
        except Exception as exc:
            print("chart1 axis warning", exc)

        # Chart 2: office (filtered by slicer)
        left = dash_sheet.Range("H17").Left
        top = dash_sheet.Range("H17").Top
        width = dash_sheet.Range("H17:K17").Width
        shape = dash_sheet.Shapes.AddChart2(Style=10, XlChartType=57, Left=left, Top=top, Width=width, Height=height)
        chart2 = shape.Chart
        chart2.SetSourceData(Source=pt_office.TableRange2)
        chart_style_common(chart2, "Won revenue by office")
        chart2.ChartGroups(1).GapWidth = 55
        chart2.SeriesCollection(1).Format.Fill.ForeColor.RGB = rgb(ROYAL_LIGHT)
        chart2.SeriesCollection(1).Format.Line.Visible = False
        try:
            chart2.Axes(2).TickLabelPosition = -4142
            chart2.Axes(2).HasMajorGridlines = False
            chart2.Axes(1).TickLabels.Font.Name = FONT
            chart2.Axes(1).TickLabels.Font.Size = 8.5
            chart2.Axes(1).TickLabels.Font.Color = rgb(MUTED)
            chart2.Axes(1).Format.Line.Visible = False
            chart2.Axes(2).Format.Line.Visible = False
        except Exception as exc:
            print("chart2 axis warning", exc)
        try:
            s = chart2.SeriesCollection(1)
            s.HasDataLabels = True
            dl = s.DataLabels()
            dl.NumberFormat = '# ##0'
            dl.Font.Name = FONT
            dl.Font.Size = 8.5
            dl.Font.Color = rgb(TEXT)
        except Exception as exc:
            print("chart2 labels warning", exc)

        # Chart 3: product (filtered by slicer)
        left = dash_sheet.Range("B32").Left
        top = dash_sheet.Range("B32").Top
        width = dash_sheet.Range("B32:F32").Width
        height3 = dash_sheet.Range("B32:F41").Height
        shape = dash_sheet.Shapes.AddChart2(Style=10, XlChartType=57, Left=left, Top=top, Width=width, Height=height3)
        chart3 = shape.Chart
        chart3.SetSourceData(Source=pt_product.TableRange2)
        chart_style_common(chart3, "Won revenue by product")
        chart3.ChartGroups(1).GapWidth = 35
        chart3.SeriesCollection(1).Format.Fill.ForeColor.RGB = rgb(ROYAL)
        chart3.SeriesCollection(1).Format.Line.Visible = False
        try:
            chart3.Axes(2).TickLabelPosition = -4142
            chart3.Axes(2).HasMajorGridlines = False
            chart3.Axes(1).TickLabels.Font.Name = FONT
            chart3.Axes(1).TickLabels.Font.Size = 8.5
            chart3.Axes(1).TickLabels.Font.Color = rgb(MUTED)
            chart3.Axes(1).Format.Line.Visible = False
            chart3.Axes(2).Format.Line.Visible = False
        except Exception as exc:
            print("chart3 axis warning", exc)
        try:
            s = chart3.SeriesCollection(1)
            s.HasDataLabels = True
            dl = s.DataLabels()
            dl.NumberFormat = '# ##0'
            dl.Font.Name = FONT
            dl.Font.Size = 8.5
            dl.Font.Color = rgb(TEXT)
        except Exception as exc:
            print("chart3 labels warning", exc)

        # hide data sheets after all logic is built
        for ws in (pivots, ws_o, ws_c, ws_w, ws_a, ws_p, ws_t):
            ws.Visible = 0
        # tab colors and gridlines
        for ws in (dash_sheet, monthly, weekly, dq):
            ws.Tab.Color = rgb(ROYAL)
            ws.Activate()
            xl.ActiveWindow.DisplayGridlines = False
            xl.ActiveWindow.Zoom = 85
        dash_sheet.Activate()
        try:
            xl.ActiveWindow.ScrollRow = 1
            xl.ActiveWindow.ScrollColumn = 1
        except Exception:
            pass
        # set page setup for exports/previews
        for ws, area in ((dash_sheet, "A1:L44"), (monthly, "A1:H19"), (weekly, "A1:H53"), (dq, "A1:F25")):
            try:
                ws.PageSetup.Orientation = 2  # landscape
                ws.PageSetup.PaperSize = 9
                ws.PageSetup.Zoom = False
                ws.PageSetup.FitToPagesWide = 1
                ws.PageSetup.FitToPagesTall = 1
                ws.PageSetup.PrintArea = area
            except Exception as exc:
                print("page setup warning", ws.Name, exc)
        try:
            wb.BuiltinDocumentProperties("Title").Value = "CRM Sales Dashboard — Excel + Power Query + PivotTables"
            wb.BuiltinDocumentProperties("Subject").Value = "Kaggle CRM Sales Opportunities"
            wb.BuiltinDocumentProperties("Author").Value = "Albert Namsaraev"
            wb.BuiltinDocumentProperties("Last author").Value = "Albert Namsaraev"
            wb.BuiltinDocumentProperties("Comments").Value = "Source: Kaggle CRM + Sales + Opportunities by Mursaleen Ameer (innocentmfa), Apache License 2.0; fictional company CRM."
        except Exception as exc:
            print("docprops warning", exc)
        # order sheets cleanly
        desired = ["README", "Dashboard", "Monthly", "Weekly", "Data_Quality", "Parameters", "Data_Opportunities", "Data_Closed", "Data_Accounts", "Data_Products", "Data_Teams", "Data_Weekly", "Pivots"]
        # Build order via Move: loop from last to first moving after previous
        for idx, name in enumerate(desired):
            ws = wb.Worksheets(name)
            if idx == 0:
                ws.Move(Before=wb.Worksheets.Item(1))
            else:
                ws.Move(After=wb.Worksheets.Item(desired[idx - 1]))
        dash_sheet.Activate()
        wb.SaveAs(str(OUT), FileFormat=51)
        # From now on the workbook exists on disk, so CELL("filename") can
        # resolve its location. Store DataFolder as a portable formula instead
        # of this machine's absolute path.
        params.Range("A2").Formula = PORTABLE_PATH_FORMULA
        xl.CalculateFull()
        wb.Save()
        saved = True
        print("Saved:", OUT)
        print("Queries:", wb.Queries.Count, "PivotTables:", sum(wb.Worksheets(i).PivotTables().Count for i in range(1, wb.Worksheets.Count + 1)))
        print("Slicers:", wb.SlicerCaches.Count, "Charts on Dashboard:", dash_sheet.ChartObjects().Count)
        # snapshot values after default slicer selection
        print("KPI values:", [[krange.Cells(r, c).Value for c in range(1, krange.Columns.Count + 1)] for r in range(1, krange.Rows.Count + 1)])
        print("office after Dec:", [[pt_office.TableRange2.Cells(r, c).Value for c in range(1, 3)] for r in range(1, pt_office.TableRange2.Rows.Count + 1)])
    finally:
        try:
            wb.Close(False)
        except Exception:
            pass
        xl.Quit()
        pythoncom.CoUninitialize()
    if saved:
        sanitize_workbook_metadata(OUT)


if __name__ == "__main__":
    main()
