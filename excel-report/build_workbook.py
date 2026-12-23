"""Build the Excel CRM sales dashboard from the Kaggle dataset.

Requirements: openpyxl (see requirements.txt at the repository root).
Run:
    python excel-report/build_workbook.py
After building, open the workbook in Excel/LibreOffice to recalculate formulas.
"""

from __future__ import annotations

import calendar
import csv
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.comments import Comment
from openpyxl.drawing.line import LineProperties
from openpyxl.formatting.rule import CellIsRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation


ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = Path(__file__).resolve().parent / "crm-sales-dashboard.xlsx"

# White and royal-blue-only palette.
ROYAL = "1D4ED8"
ROYAL_DARK = "1E3A8A"
ROYAL_MED = "2563EB"
ROYAL_SOFT = "4169E1"
ROYAL_LIGHT = "DBEAFE"
ROYAL_PALE = "EFF6FF"
ROYAL_WASH = "F7FAFF"
BORDER = "D6E0F5"
GRID = "E5ECFA"
TEXT = "1F2937"
MUTED = "64748B"
WHITE = "FFFFFF"
FONT = "Calibri"

MONTHS = {
    "01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun",
    "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec",
}


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------


def read_csv(filename: str) -> list[dict]:
    with (RAW / filename).open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def parse_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def load_data():
    accounts = read_csv("accounts.csv")
    products = read_csv("products.csv")
    teams = read_csv("sales_teams.csv")
    pipeline = read_csv("sales_pipeline.csv")
    team_map = {t["sales_agent"]: t for t in teams}

    opportunities = []
    for raw in pipeline:
        stage = raw["deal_stage"]
        engage = parse_date(raw["engage_date"])
        close = parse_date(raw["close_date"])
        close_value = float(raw["close_value"]) if raw["close_value"] else None
        team = team_map.get(raw["sales_agent"], {})
        product_clean = "GTX Pro" if raw["product"] == "GTXPro" else raw["product"]
        account = raw["account"] or None
        cycle_days = (close - engage).days if close and engage else None
        close_month = close.strftime("%Y-%m") if close and stage in ("Won", "Lost") else None
        opportunities.append(
            {
                "opportunity_id": raw["opportunity_id"],
                "sales_agent": raw["sales_agent"],
                "product_raw": raw["product"],
                "account_raw": account,
                "deal_stage": stage,
                "engage_date": engage,
                "close_date": close,
                "close_value": close_value,
                "product": product_clean,
                "manager": team.get("manager"),
                "regional_office": team.get("regional_office"),
                "account": account or "Unknown",
                "cycle_days": cycle_days,
                "close_month": close_month,
            }
        )

    # Keep the source order in the Opportunities sheet.
    month_codes = sorted({o["close_month"] for o in opportunities if o["close_month"]})
    months = []
    for code in month_codes:
        year, month = map(int, code.split("-"))
        months.append(
            {
                "code": code,
                "label": f"{MONTHS[code[-2:]]} {year}",
                "start": date(year, month, 1),
                "end": date(year, month, calendar.monthrange(year, month)[1]),
            }
        )

    # Full calendar weeks inside the closed-deal period.
    closed_dates = [o["close_date"] for o in opportunities if o["close_date"] and o["deal_stage"] in ("Won", "Lost")]
    min_close, max_close = min(closed_dates), max(closed_dates)
    first_monday = date.fromordinal(min_close.toordinal() + ((7 - min_close.weekday()) % 7))
    days_after_sunday = (max_close.weekday() + 1) % 7
    last_sunday = date.fromordinal(max_close.toordinal() - days_after_sunday)
    weeks = []
    cursor = first_monday
    while date.fromordinal(cursor.toordinal() + 6) <= last_sunday:
        end = date.fromordinal(cursor.toordinal() + 6)
        weeks.append((cursor, end))
        cursor = date.fromordinal(cursor.toordinal() + 7)

    return accounts, products, teams, opportunities, months, weeks


# ---------------------------------------------------------------------------
# Style helpers
# ---------------------------------------------------------------------------


def fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def box(color: str = BORDER, style: str = "thin") -> Border:
    side = Side(style=style, color=color)
    return Border(left=side, right=side, top=side, bottom=side)


def top_box(top: str = ROYAL, top_style: str = "medium", color: str = BORDER) -> Border:
    thin = Side(style="thin", color=color)
    return Border(
        left=thin,
        right=thin,
        top=Side(style=top_style, color=top),
        bottom=thin,
    )


def cells_in(ws, cell_range: str):
    if ":" in cell_range:
        return [cell for row in ws[cell_range] for cell in row]
    return [ws[cell_range]]


def write(
    ws,
    cell_range: str,
    value=None,
    *,
    bg: str | None = None,
    color: str = TEXT,
    size: float = 10,
    bold: bool = False,
    italic: bool = False,
    align: str = "left",
    valign: str = "center",
    wrap: bool = False,
    box: Border | None = None,
    numfmt: str | None = None,
    merge: bool = False,
    indent: int = 0,
):
    if merge and ":" in cell_range:
        ws.merge_cells(cell_range)
    top_left = ws[cell_range.split(":")[0]]
    if value is not None:
        top_left.value = value
    for cell in cells_in(ws, cell_range):
        cell.font = Font(name=FONT, size=size, bold=bold, italic=italic, color=color)
        cell.alignment = Alignment(horizontal=align, vertical=valign, wrap_text=wrap, indent=indent)
        if bg:
            cell.fill = fill(bg)
        if box:
            cell.border = box
        if numfmt:
            cell.number_format = numfmt
    return top_left


def section(ws, cell_range: str, text: str):
    if ":" in cell_range:
        ws.merge_cells(cell_range)
    top_left = ws[cell_range.split(":")[0]]
    top_left.value = text
    for cell in cells_in(ws, cell_range):
        cell.font = Font(name=FONT, size=10.5, bold=True, color=ROYAL)
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = Border(bottom=Side(style="medium", color=ROYAL))


def table_header(ws, cell_range: str, text: str, bg: str = ROYAL):
    write(
        ws,
        cell_range,
        text,
        bg=bg,
        color=WHITE,
        size=9.5,
        bold=True,
        align="center",
        wrap=True,
        box=box(bg),
    )


def set_widths(ws, widths: dict[str, float]):
    for col, width in widths.items():
        ws.column_dimensions[col].width = width


# ---------------------------------------------------------------------------
# Lookup sheets
# ---------------------------------------------------------------------------


def build_reference_sheets(wb, accounts, products, teams, months):
    ws = wb.create_sheet("Accounts")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ROYAL_LIGHT
    headers = ["account", "sector", "year_established", "revenue", "employees", "office_location", "subsidiary_of"]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(1, c, h)
        cell.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        cell.fill = fill(ROYAL)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r, row in enumerate(accounts, 2):
        for c, h in enumerate(headers, 1):
            value = row[h] or None
            if h in ("year_established", "employees") and value is not None:
                value = int(float(value))
            elif h == "revenue" and value is not None:
                value = float(value)
            cell = ws.cell(r, c, value)
            cell.font = Font(name=FONT, size=9.5, color=TEXT)
        ws.cell(r, 4).number_format = "#,##0.00"
    set_widths(ws, {"A": 24, "B": 20, "C": 17, "D": 13, "E": 12, "F": 18, "G": 18})
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:G{len(accounts) + 1}"

    ws = wb.create_sheet("Products")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ROYAL_LIGHT
    headers = ["product", "series", "sales_price"]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(1, c, h)
        cell.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        cell.fill = fill(ROYAL)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r, row in enumerate(products, 2):
        for c, h in enumerate(headers, 1):
            cell = ws.cell(r, c, float(row[h]) if h == "sales_price" else row[h])
            cell.font = Font(name=FONT, size=9.5, color=TEXT)
        ws.cell(r, 3).number_format = '"$"#,##0'
    set_widths(ws, {"A": 20, "B": 12, "C": 14})
    ws.freeze_panes = "A2"

    ws = wb.create_sheet("Teams")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ROYAL_LIGHT
    headers = ["sales_agent", "manager", "regional_office"]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(1, c, h)
        cell.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        cell.fill = fill(ROYAL)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r, row in enumerate(teams, 2):
        for c, h in enumerate(headers, 1):
            cell = ws.cell(r, c, row[h])
            cell.font = Font(name=FONT, size=9.5, color=TEXT)
    set_widths(ws, {"A": 24, "B": 22, "C": 18})
    ws.freeze_panes = "A2"

    ws = wb.create_sheet("Months")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ROYAL_LIGHT
    for c, h in enumerate(["month_code", "label", "start_date", "end_date"], 1):
        cell = ws.cell(1, c, h)
        cell.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        cell.fill = fill(ROYAL)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r, month in enumerate(months, 2):
        ws.cell(r, 1, month["code"])
        ws.cell(r, 2, month["label"])
        ws.cell(r, 3, month["start"]).number_format = "yyyy-mm-dd"
        ws.cell(r, 4, month["end"]).number_format = "yyyy-mm-dd"
        for c in range(1, 5):
            ws.cell(r, c).font = Font(name=FONT, size=9.5, color=TEXT)
    set_widths(ws, {"A": 13, "B": 13, "C": 13, "D": 13})
    ws.freeze_panes = "A2"


def build_opportunities_sheet(wb, opportunities):
    ws = wb.create_sheet("Opportunities")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ROYAL
    headers = [
        "opportunity_id", "sales_agent", "product", "account", "deal_stage", "engage_date",
        "close_date", "close_value", "product_clean", "manager", "regional_office",
        "account_filled", "cycle_days", "close_month",
    ]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(1, c, h)
        cell.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        cell.fill = fill(ROYAL if c <= 8 else ROYAL_SOFT)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = box(ROYAL)
    ws.row_dimensions[1].height = 32
    body_font = Font(name=FONT, size=9, color=TEXT)
    helper_fill = fill(ROYAL_WASH)
    center_alignment = Alignment(horizontal="center")
    for r, o in enumerate(opportunities, 2):
        values = [
            o["opportunity_id"], o["sales_agent"], o["product_raw"], o["account_raw"],
            o["deal_stage"], o["engage_date"], o["close_date"], o["close_value"],
            o["product"], o["manager"], o["regional_office"], o["account"],
            o["cycle_days"], o["close_month"],
        ]
        for c, v in enumerate(values, 1):
            cell = ws.cell(r, c, v)
            cell.font = body_font
            if c >= 9:
                cell.fill = helper_fill
        ws.cell(r, 6).number_format = "yyyy-mm-dd"
        ws.cell(r, 7).number_format = "yyyy-mm-dd"
        ws.cell(r, 8).number_format = '"$"#,##0.00'
        ws.cell(r, 13).alignment = center_alignment
    last = len(opportunities) + 1
    set_widths(ws, {
        "A": 15, "B": 20, "C": 18, "D": 20, "E": 14, "F": 12, "G": 12,
        "H": 13, "I": 18, "J": 20, "K": 18, "L": 20, "M": 11, "N": 12,
    })
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:N{last}"
    ws["I1"].comment = Comment(
        "Derived column. GTXPro is mapped to the master product label GTX Pro.",
        "CRM Sales Reporting",
    )
    ws["J1"].comment = Comment(
        "Derived column: sales_teams.manager matched on sales_agent.",
        "CRM Sales Reporting",
    )
    ws["K1"].comment = Comment(
        "Derived column: sales_teams.regional_office matched on sales_agent.",
        "CRM Sales Reporting",
    )
    ws["L1"].comment = Comment(
        "Derived column: missing account is displayed as Unknown.",
        "CRM Sales Reporting",
    )
    ws["M1"].comment = Comment(
        "Derived column: close_date - engage_date in days when both dates exist.",
        "CRM Sales Reporting",
    )
    ws["N1"].comment = Comment(
        "Derived column: YYYY-MM of close_date for closed deals.",
        "CRM Sales Reporting",
    )
    return ws


# ---------------------------------------------------------------------------
# Calc
# ---------------------------------------------------------------------------


def build_calc_sheet(wb, months, product_order, manager_order):
    ws = wb.create_sheet("Calc")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ROYAL_LIGHT
    set_widths(ws, {"A": 24, "B": 20, "C": 18, "D": 18, "E": 17, "F": 13, "G": 13, "H": 13,
                    "I": 13, "J": 15, "K": 15})
    write(ws, "A1:K1", "CALCULATION SHEET · inputs for the dashboard and weekly report",
          bg=ROYAL, color=WHITE, bold=True, size=10)
    write(ws, "A2", "Month code", bold=True, color=MUTED)
    write(ws, "B2", "=Dashboard!H4", bold=True, color=ROYAL_DARK, box=box(), align="center")
    write(ws, "A3", "Start date", color=MUTED)
    write(ws, "B3", "=INDEX(Months!$C$2:$C$11,MATCH($B$2,Months!$A$2:$A$11,0))", numfmt="yyyy-mm-dd")
    write(ws, "A4", "End date", color=MUTED)
    write(ws, "B4", "=INDEX(Months!$D$2:$D$11,MATCH($B$2,Months!$A$2:$A$11,0))", numfmt="yyyy-mm-dd")
    write(ws, "A5", "Month label", color=MUTED)
    write(ws, "B5", "=INDEX(Months!$B$2:$B$11,MATCH($B$2,Months!$A$2:$A$11,0))", bold=True)
    write(ws, "A6", "Previous month start", color=MUTED)
    write(ws, "B6", "=EDATE($B$3,-1)", numfmt="yyyy-mm-dd")
    write(ws, "A7", "Previous month end", color=MUTED)
    write(ws, "B7", "=$B$3-1", numfmt="yyyy-mm-dd")

    section(ws, "A9:K9", "MONTHLY SUMMARY · ALL MONTHS")
    for c, title in enumerate(
        ["Month code", "Month", "Start", "End", "Won revenue", "Won deals", "Lost deals",
         "Closed deals", "Win rate", "Avg deal size", "Avg cycle days"], 1
    ):
        table_header(ws, f"{get_column_letter(c)}10", title)
    for idx in range(len(months)):
        row = 11 + idx
        m_row = idx + 2
        write(ws, f"A{row}", f"=Months!A{m_row}", box=box(), align="center")
        write(ws, f"B{row}", f"=Months!B{m_row}", box=box())
        write(ws, f"C{row}", f"=Months!C{m_row}", box=box(), numfmt="yyyy-mm-dd")
        write(ws, f"D{row}", f"=Months!D{m_row}", box=box(), numfmt="yyyy-mm-dd")
        write(
            ws, f"E{row}",
            f'=SUMIFS(Opportunities!$H$2:$H$8801,Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$G$2:$G$8801,">="&C{row},Opportunities!$G$2:$G$8801,"<="&D{row})',
            box=box(), numfmt='"$"#,##0', align="right",
        )
        write(
            ws, f"F{row}",
            f'=COUNTIFS(Opportunities!$E$2:$E$8801,"Won",Opportunities!$G$2:$G$8801,">="&C{row},'
            f'Opportunities!$G$2:$G$8801,"<="&D{row})', box=box(), numfmt="#,##0", align="right",
        )
        write(
            ws, f"G{row}",
            f'=COUNTIFS(Opportunities!$E$2:$E$8801,"Lost",Opportunities!$G$2:$G$8801,">="&C{row},'
            f'Opportunities!$G$2:$G$8801,"<="&D{row})', box=box(), numfmt="#,##0", align="right",
        )
        write(ws, f"H{row}", f"=F{row}+G{row}", box=box(), numfmt="#,##0", align="right")
        write(ws, f"I{row}", f"=IFERROR(F{row}/H{row},0)", box=box(), numfmt="0.0%", align="right")
        write(ws, f"J{row}", f"=IFERROR(E{row}/F{row},0)", box=box(), numfmt='"$"#,##0.00', align="right")
        write(
            ws, f"K{row}",
            f'=IFERROR(AVERAGEIFS(Opportunities!$M$2:$M$8801,Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$G$2:$G$8801,">="&C{row},Opportunities!$G$2:$G$8801,"<="&D{row}),0)',
            box=box(), numfmt="0.0", align="right",
        )

    section(ws, "A22:E22", "SELECTED MONTH KPIs")
    for c, title in enumerate(["Metric", "Current month", "Previous month", "Change"], 1):
        table_header(ws, f"{get_column_letter(c)}23", title)
    kpi_defs = [
        (24, "Won revenue", "SUMIFS", '"$"#,##0.00'),
        (25, "Won deals", "WON_COUNT", "#,##0"),
        (26, "Lost deals", "LOST_COUNT", "#,##0"),
    ]
    for row, label, mode, fmt in kpi_defs:
        write(ws, f"A{row}", label, box=box())
        for col, start, end in (("B", "$B$3", "$B$4"), ("C", "$B$6", "$B$7")):
            if mode == "SUMIFS":
                formula = (
                    f'=SUMIFS(Opportunities!$H$2:$H$8801,Opportunities!$E$2:$E$8801,"Won",'
                    f'Opportunities!$G$2:$G$8801,">="&{start},Opportunities!$G$2:$G$8801,"<="&{end})'
                )
            elif mode == "WON_COUNT":
                formula = (
                    f'=COUNTIFS(Opportunities!$E$2:$E$8801,"Won",Opportunities!$G$2:$G$8801,">="&{start},'
                    f'Opportunities!$G$2:$G$8801,"<="&{end})'
                )
            else:
                formula = (
                    f'=COUNTIFS(Opportunities!$E$2:$E$8801,"Lost",Opportunities!$G$2:$G$8801,">="&{start},'
                    f'Opportunities!$G$2:$G$8801,"<="&{end})'
                )
            write(ws, f"{col}{row}", formula, box=box(), numfmt=fmt, align="right")
        write(ws, f"D{row}", f'=IFERROR(B{row}/C{row}-1,"")', box=box(), numfmt="+0.0%;-0.0%;0.0%", align="right")
    write(ws, "A27", "Closed deals", box=box())
    write(ws, "B27", "=B25+B26", box=box(), numfmt="#,##0", align="right")
    write(ws, "C27", "=C25+C26", box=box(), numfmt="#,##0", align="right")
    write(ws, "D27", '=IFERROR(B27/C27-1,"")', box=box(), numfmt="+0.0%;-0.0%;0.0%", align="right")
    write(ws, "A28", "Win rate", box=box())
    write(ws, "B28", "=IFERROR(B25/B27,0)", box=box(), numfmt="0.0%", align="right")
    write(ws, "C28", "=IFERROR(C25/C27,0)", box=box(), numfmt="0.0%", align="right")
    write(ws, "D28", '=IFERROR((B28-C28)*100,"")', box=box(), numfmt='+0.0" pp";-0.0" pp";0.0" pp"', align="right")
    write(ws, "A29", "Avg deal size", box=box())
    write(ws, "B29", "=IFERROR(B24/B25,0)", box=box(), numfmt='"$"#,##0.00', align="right")
    write(ws, "C29", "=IFERROR(C24/C25,0)", box=box(), numfmt='"$"#,##0.00', align="right")
    write(ws, "D29", '=IFERROR(B29/C29-1,"")', box=box(), numfmt="+0.0%;-0.0%;0.0%", align="right")
    write(ws, "A30", "Avg cycle days (won)", box=box())
    for col, start, end in (("B", "$B$3", "$B$4"), ("C", "$B$6", "$B$7")):
        write(
            ws, f"{col}30",
            f'=IFERROR(AVERAGEIFS(Opportunities!$M$2:$M$8801,Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$G$2:$G$8801,">="&{start},Opportunities!$G$2:$G$8801,"<="&{end}),0)',
            box=box(), numfmt="0.0", align="right",
        )
    write(ws, "D30", '=IFERROR(B30-C30,"")', box=box(), numfmt='+0.0" days";-0.0" days";0.0" days"', align="right")

    section(ws, "A32:B32", "FULL-YEAR TOTALS · CLOSED DEALS")
    table_header(ws, "A33", "Metric")
    table_header(ws, "B33", "2017")
    full = [
        (34, "Won revenue", "=SUM(E11:E20)", '"$"#,##0.00'),
        (35, "Won deals", "=SUM(F11:F20)", "#,##0"),
        (36, "Lost deals", "=SUM(G11:G20)", "#,##0"),
        (37, "Closed deals", "=SUM(H11:H20)", "#,##0"),
        (38, "Win rate", "=IFERROR(B35/B37,0)", "0.0%"),
        (39, "Avg deal size", "=IFERROR(B34/B35,0)", '"$"#,##0.00'),
        (40, "Avg cycle days (won)",
         '=IFERROR(AVERAGEIFS(Opportunities!$M$2:$M$8801,Opportunities!$E$2:$E$8801,"Won"),0)', "0.0"),
    ]
    for row, label, formula, fmt in full:
        write(ws, f"A{row}", label, box=box())
        write(ws, f"B{row}", formula, box=box(), numfmt=fmt, align="right")

    section(ws, "A42:G42", "REGIONAL OFFICE · SELECTED MONTH")
    for c, title in enumerate(["Regional office", "Won revenue", "Won deals", "Lost deals", "Win rate",
                               "Avg deal size", "Avg cycle days"], 1):
        table_header(ws, f"{get_column_letter(c)}43", title)
    for idx, office in enumerate(["Central", "West", "East"]):
        row = 44 + idx
        write(ws, f"A{row}", office, box=box())
        write(
            ws, f"B{row}",
            f'=SUMIFS(Opportunities!$H$2:$H$8801,Opportunities!$K$2:$K$8801,$A{row},'
            f'Opportunities!$E$2:$E$8801,"Won",Opportunities!$G$2:$G$8801,">="&$B$3,'
            f'Opportunities!$G$2:$G$8801,"<="&$B$4)', box=box(), numfmt='"$"#,##0', align="right",
        )
        write(
            ws, f"C{row}",
            f'=COUNTIFS(Opportunities!$K$2:$K$8801,$A{row},Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$G$2:$G$8801,">="&$B$3,Opportunities!$G$2:$G$8801,"<="&$B$4)',
            box=box(), numfmt="#,##0", align="right",
        )
        write(
            ws, f"D{row}",
            f'=COUNTIFS(Opportunities!$K$2:$K$8801,$A{row},Opportunities!$E$2:$E$8801,"Lost",'
            f'Opportunities!$G$2:$G$8801,">="&$B$3,Opportunities!$G$2:$G$8801,"<="&$B$4)',
            box=box(), numfmt="#,##0", align="right",
        )
        write(ws, f"E{row}", f"=IFERROR(C{row}/(C{row}+D{row}),0)", box=box(), numfmt="0.0%", align="right")
        write(ws, f"F{row}", f"=IFERROR(B{row}/C{row},0)", box=box(), numfmt='"$"#,##0.00', align="right")
        write(
            ws, f"G{row}",
            f'=IFERROR(AVERAGEIFS(Opportunities!$M$2:$M$8801,Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$K$2:$K$8801,$A{row},Opportunities!$G$2:$G$8801,">="&$B$3,'
            f'Opportunities!$G$2:$G$8801,"<="&$B$4),0)', box=box(), numfmt="0.0", align="right",
        )

    section(ws, "A48:G48", "PRODUCT · SELECTED MONTH")
    for c, title in enumerate(["Product", "Series", "Won revenue", "Won deals", "Win rate",
                               "Avg deal size", "Revenue share"], 1):
        table_header(ws, f"{get_column_letter(c)}49", title)
    for idx, prod in enumerate(product_order):
        row = 50 + idx
        write(ws, f"A{row}", prod["product"], box=box())
        write(ws, f"B{row}", prod["series"], box=box())
        write(
            ws, f"C{row}",
            f'=SUMIFS(Opportunities!$H$2:$H$8801,Opportunities!$I$2:$I$8801,$A{row},'
            f'Opportunities!$E$2:$E$8801,"Won",Opportunities!$G$2:$G$8801,">="&$B$3,'
            f'Opportunities!$G$2:$G$8801,"<="&$B$4)', box=box(), numfmt='"$"#,##0', align="right",
        )
        write(
            ws, f"D{row}",
            f'=COUNTIFS(Opportunities!$I$2:$I$8801,$A{row},Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$G$2:$G$8801,">="&$B$3,Opportunities!$G$2:$G$8801,"<="&$B$4)',
            box=box(), numfmt="#,##0", align="right",
        )
        write(
            ws, f"E{row}",
            f'=IFERROR(D{row}/(D{row}+COUNTIFS(Opportunities!$I$2:$I$8801,$A{row},'
            f'Opportunities!$E$2:$E$8801,"Lost",Opportunities!$G$2:$G$8801,">="&$B$3,'
            f'Opportunities!$G$2:$G$8801,"<="&$B$4)),0)', box=box(), numfmt="0.0%", align="right",
        )
        write(ws, f"F{row}", f"=IFERROR(C{row}/D{row},0)", box=box(), numfmt='"$"#,##0.00', align="right")
        write(ws, f"G{row}", f"=IFERROR(C{row}/$B$24,0)", box=box(), numfmt="0.0%", align="right")

    section(ws, "A59:G59", "MANAGER · SELECTED MONTH")
    for c, title in enumerate(["Manager", "Regional office", "Won revenue", "Won deals", "Lost deals",
                               "Win rate", "Avg deal size"], 1):
        table_header(ws, f"{get_column_letter(c)}60", title)
    for idx, mgr in enumerate(manager_order):
        row = 61 + idx
        write(ws, f"A{row}", mgr["manager"], box=box())
        write(ws, f"B{row}", mgr["regional_office"], box=box())
        write(
            ws, f"C{row}",
            f'=SUMIFS(Opportunities!$H$2:$H$8801,Opportunities!$J$2:$J$8801,$A{row},'
            f'Opportunities!$E$2:$E$8801,"Won",Opportunities!$G$2:$G$8801,">="&$B$3,'
            f'Opportunities!$G$2:$G$8801,"<="&$B$4)', box=box(), numfmt='"$"#,##0', align="right",
        )
        write(
            ws, f"D{row}",
            f'=COUNTIFS(Opportunities!$J$2:$J$8801,$A{row},Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$G$2:$G$8801,">="&$B$3,Opportunities!$G$2:$G$8801,"<="&$B$4)',
            box=box(), numfmt="#,##0", align="right",
        )
        write(
            ws, f"E{row}",
            f'=COUNTIFS(Opportunities!$J$2:$J$8801,$A{row},Opportunities!$E$2:$E$8801,"Lost",'
            f'Opportunities!$G$2:$G$8801,">="&$B$3,Opportunities!$G$2:$G$8801,"<="&$B$4)',
            box=box(), numfmt="#,##0", align="right",
        )
        write(ws, f"F{row}", f"=IFERROR(D{row}/(D{row}+E{row}),0)", box=box(), numfmt="0.0%", align="right")
        write(ws, f"G{row}", f"=IFERROR(C{row}/D{row},0)", box=box(), numfmt='"$"#,##0.00', align="right")
    ws.freeze_panes = "B2"
    return ws


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


def make_delta_cf(ws, cell_range: str):
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator="greaterThan", formula=["0"],
            font=Font(name=FONT, size=8.5, color=ROYAL_MED, bold=True),
        ),
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator="lessThan", formula=["0"],
            font=Font(name=FONT, size=8.5, color=MUTED, bold=False),
        ),
    )


def build_dashboard(wb, months, product_order, manager_order):
    ws = wb.create_sheet("Dashboard", 0)
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.tabColor = ROYAL
    set_widths(ws, {
        "A": 2.5, "B": 22, "C": 15, "D": 15, "E": 15, "F": 15, "G": 19,
        "H": 15, "I": 15, "J": 15, "K": 15, "L": 2.5,
    })
    for r, h in {
        1: 8, 2: 24, 3: 21, 4: 26, 5: 18, 6: 18, 7: 25, 8: 25, 9: 18, 10: 8,
        11: 22, 12: 8, 13: 20, 14: 22,
    }.items():
        ws.row_dimensions[r].height = h

    write(ws, "B2:G2", "CRM Sales Dashboard", color=ROYAL_DARK, size=25, bold=True)
    write(ws, "B3:G3", "Closed opportunities · 2017 · Kaggle CRM Sales Opportunities",
          color=MUTED, size=9.5)
    write(ws, "H3:K3", "REPORTING MONTH", color=MUTED, size=8.5, bold=True, align="right")
    write(
        ws, "H4:K4", months[-1]["code"], bg=ROYAL_PALE, color=ROYAL_DARK, size=13, bold=True,
        align="center", box=box(ROYAL_SOFT), merge=True,
    )
    dv = DataValidation(type="list", formula1="Months!$A$2:$A$11", allow_blank=False)
    dv.error = "Choose a month from the list"
    dv.errorTitle = "Invalid month"
    dv.prompt = "Choose a reporting month"
    dv.promptTitle = "Reporting month"
    dv.showErrorMessage = True
    dv.showInputMessage = True
    ws.add_data_validation(dv)
    dv.add(ws["H4"])

    def card(label_rng, value_rng, delta_rng, label, value, delta, value_fmt, delta_fmt):
        write(ws, label_rng, label, bg=ROYAL_PALE, color=ROYAL_DARK, size=8, bold=True,
              box=top_box(), merge=True, indent=1)
        write(ws, value_rng, value, bg=WHITE, color=ROYAL_DARK, size=22, bold=True,
              box=Border(left=Side(style="thin", color=BORDER), right=Side(style="thin", color=BORDER)),
              merge=True, indent=1)
        write(ws, delta_rng, delta, bg=WHITE, color=MUTED, size=8.5, box=Border(
            left=Side(style="thin", color=BORDER), right=Side(style="thin", color=BORDER),
            bottom=Side(style="thin", color=BORDER)),
            merge=True, numfmt=delta_fmt, indent=1)

    delta_pct = '"vs previous month: "+0.0%;"vs previous month: "-0.0%;"vs previous month: 0.0%"'
    delta_pp = '"vs previous month: "+0.0" pp";"vs previous month: "-0.0" pp";"vs previous month: 0.0" pp"'
    # Four cards: label row 5, value rows 6-8, delta row 9.
    card("B5:C5", "B6:C8", "B9:C9", "WON REVENUE", "=Calc!B24", "=Calc!D24", '"$"#,##0', delta_pct)
    card("D5:E5", "D6:E8", "D9:E9", "WON DEALS", "=Calc!B25", "=Calc!D25", "#,##0", delta_pct)
    card("F5:G5", "F6:G8", "F9:G9", "WIN RATE", "=Calc!B28", "=Calc!D28", "0.0%", delta_pp)
    card("H5:K5", "H6:K8", "H9:K9", "AVG DEAL SIZE", "=Calc!B29", "=Calc!D29", '"$"#,##0', delta_pct)
    make_delta_cf(ws, "B9:B9")
    make_delta_cf(ws, "D9:D9")
    make_delta_cf(ws, "F9:F9")
    make_delta_cf(ws, "H9:H9")

    # Static full-year line: values are checked by tests and match Calc totals.
    info = (
        "2017 FULL YEAR   ·   $10,005,534 won revenue   ·   4,238 won deals   ·   "
        "63.2% win rate   ·   6,711 closed deals"
    )
    write(ws, "B11:K11", info, bg=ROYAL_PALE, color=ROYAL_DARK, size=9.5, bold=True,
          box=box(BORDER), merge=True, indent=1)

    section(ws, "B13:G13", "MONTHLY WON REVENUE · 2017")
    section(ws, "H13:K13", "WON REVENUE BY REGIONAL OFFICE · SELECTED MONTH")

    # Chart 1: monthly revenue (all months).
    chart1 = BarChart()
    chart1.type = "col"
    chart1.style = 10
    chart1.grouping = "clustered"
    chart1.gapWidth = 40
    chart1.title = "Won revenue by close month"
    chart1.y_axis.numFmt = '"$"#,##0'
    chart1.y_axis.delete = False
    chart1.x_axis.delete = False
    chart1.add_data(Reference(wb["Calc"], min_col=5, min_row=10, max_row=20), titles_from_data=True)
    chart1.set_categories(Reference(wb["Calc"], min_col=2, min_row=11, max_row=20))
    chart1.series[0].graphicalProperties = GraphicalProperties(solidFill=ROYAL)
    chart1.legend = None
    chart1.graphical_properties = GraphicalProperties(solidFill=WHITE, ln=LineProperties(solidFill=BORDER))
    chart1.width = 19.7
    chart1.height = 8.4
    ws.add_chart(chart1, "B14")

    # Chart 2: regional office revenue.
    chart2 = BarChart()
    chart2.type = "bar"
    chart2.style = 10
    chart2.grouping = "clustered"
    chart2.gapWidth = 55
    chart2.title = "Won revenue by office"
    chart2.x_axis.delete = False
    chart2.y_axis.delete = False
    chart2.add_data(Reference(wb["Calc"], min_col=2, min_row=43, max_row=46), titles_from_data=True)
    chart2.set_categories(Reference(wb["Calc"], min_col=1, min_row=44, max_row=46))
    chart2.series[0].graphicalProperties = GraphicalProperties(solidFill=ROYAL_SOFT)
    chart2.legend = None
    chart2.x_axis.scaling.orientation = "maxMin"
    chart2.y_axis.delete = True
    chart2.dataLabels = DataLabelList()
    chart2.dataLabels.showVal = True
    chart2.dataLabels.showCatName = False
    chart2.dataLabels.showSerName = False
    chart2.dataLabels.showLegendKey = False
    chart2.dataLabels.numFmt = '"$"#,##0'
    chart2.graphical_properties = GraphicalProperties(solidFill=WHITE, ln=LineProperties(solidFill=BORDER))
    chart2.width = 11.1
    chart2.height = 8.4
    ws.add_chart(chart2, "H14")

    section(ws, "B31:F31", "WON REVENUE BY PRODUCT · SELECTED MONTH")
    section(ws, "G31:K31", "MANAGER PERFORMANCE · SELECTED MONTH")

    # Chart 3: product revenue.
    chart3 = BarChart()
    chart3.type = "bar"
    chart3.style = 10
    chart3.grouping = "clustered"
    chart3.gapWidth = 40
    chart3.title = "Won revenue by product"
    chart3.x_axis.delete = False
    chart3.y_axis.delete = True
    product_last_row = 49 + len(product_order)
    chart3.add_data(Reference(wb["Calc"], min_col=3, min_row=49, max_row=product_last_row), titles_from_data=True)
    chart3.set_categories(Reference(wb["Calc"], min_col=1, min_row=50, max_row=product_last_row))
    chart3.series[0].graphicalProperties = GraphicalProperties(solidFill=ROYAL)
    chart3.legend = None
    chart3.x_axis.scaling.orientation = "maxMin"
    chart3.dataLabels = DataLabelList()
    chart3.dataLabels.showVal = True
    chart3.dataLabels.showCatName = False
    chart3.dataLabels.showSerName = False
    chart3.dataLabels.showLegendKey = False
    chart3.dataLabels.numFmt = '"$"#,##0'
    chart3.graphical_properties = GraphicalProperties(solidFill=WHITE, ln=LineProperties(solidFill=BORDER))
    chart3.width = 15.4
    chart3.height = 7.6
    ws.add_chart(chart3, "B32")

    # Manager table.
    table_headers = ["Manager", "Won revenue", "Won", "Win rate", "Avg deal"]
    for col, title in zip("GHIJK", table_headers):
        table_header(ws, f"{col}32", title)
    for idx in range(len(manager_order)):
        row = 33 + idx
        calc_row = 61 + idx
        ws.row_dimensions[row].height = 21
        write(ws, f"G{row}", f"=Calc!A{calc_row}", box=box(), size=9)
        write(ws, f"H{row}", f"=Calc!C{calc_row}", box=box(), size=9, align="right", numfmt='"$"#,##0')
        write(ws, f"I{row}", f"=Calc!D{calc_row}", box=box(), size=9, align="right", numfmt="#,##0")
        write(ws, f"J{row}", f"=Calc!F{calc_row}", box=box(), size=9, align="right", numfmt="0.0%")
        write(ws, f"K{row}", f"=Calc!G{calc_row}", box=box(), size=9, align="right", numfmt='"$"#,##0')
    total_row = 33 + len(manager_order)
    write(ws, f"G{total_row}", "Total", bg=ROYAL_PALE, color=ROYAL_DARK, bold=True, box=box(), size=9)
    write(ws, f"H{total_row}", "=Calc!B24", bg=ROYAL_PALE, color=ROYAL_DARK, bold=True, box=box(), size=9, align="right", numfmt='"$"#,##0')
    write(ws, f"I{total_row}", "=Calc!B25", bg=ROYAL_PALE, color=ROYAL_DARK, bold=True, box=box(), size=9, align="right", numfmt="#,##0")
    write(ws, f"J{total_row}", "=Calc!B28", bg=ROYAL_PALE, color=ROYAL_DARK, bold=True, box=box(), size=9, align="right", numfmt="0.0%")
    write(ws, f"K{total_row}", "=Calc!B29", bg=ROYAL_PALE, color=ROYAL_DARK, bold=True, box=box(), size=9, align="right", numfmt='"$"#,##0')

    # Small definitions block under the manager table, white and blue only.
    note_row = total_row + 2
    write(ws, f"G{note_row}:K{note_row}", "HOW THE METRICS ARE CALCULATED", color=ROYAL, size=8.5, bold=True,
          box=Border(bottom=Side(style="thin", color=ROYAL)))
    notes = [
        "Won revenue: close_value for deals closed as Won in the selected month.",
        "Win rate: Won ÷ (Won + Lost). Open deals are excluded.",
        "Average deal size: Won revenue ÷ Won deals.",
    ]
    for idx, text in enumerate(notes):
        row = note_row + 1 + idx
        write(ws, f"G{row}:K{row}", text, color=MUTED, size=8.2, wrap=False, merge=True)
    footer_row = max(48, note_row + len(notes) + 3)
    write(
        ws, f"B{footer_row}:K{footer_row}",
        "Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (innocentmfa), Apache License 2.0 · "
        "retrieved 24 Dec 2026 · dataset describes a fictional company's CRM.",
        color=MUTED, size=8, italic=True, merge=True,
    )

    ws.print_area = f"A1:L{footer_row}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25
    ws.page_margins.top = 0.35
    ws.page_margins.bottom = 0.35
    return ws


# ---------------------------------------------------------------------------
# Weekly report
# ---------------------------------------------------------------------------


def build_weekly_sheet(wb, weeks):
    ws = wb.create_sheet("Weekly")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ROYAL_SOFT
    set_widths(ws, {
        "A": 2.5, "B": 18, "C": 12, "D": 12, "E": 16, "F": 11, "G": 11, "H": 11,
        "I": 14, "J": 16, "K": 16, "L": 2.5,
    })
    ws.merge_cells("B2:K2")
    ws["B2"] = "Weekly Sales Performance"
    ws["B2"].font = Font(name=FONT, size=20, bold=True, color=ROYAL_DARK)
    ws.merge_cells("B3:K3")
    ws["B3"] = "Full calendar weeks (Mon–Sun) within the closed-deal period · Won deals only for revenue"
    ws["B3"].font = Font(name=FONT, size=9.5, color=MUTED)
    ws.row_dimensions[1].height = 7
    ws.row_dimensions[2].height = 28
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 7
    headers = [
        "Week", "Start", "End", "Won revenue", "Won", "Lost", "Win rate", "Avg deal",
        "Revenue WoW", "4-week average",
    ]
    for idx, title in enumerate(headers, 2):
        table_header(ws, f"{get_column_letter(idx)}5", title)
    ws.row_dimensions[5].height = 30
    first_row = 6
    last_row = first_row + len(weeks) - 1
    for idx, (start, end) in enumerate(weeks):
        row = first_row + idx
        ws.row_dimensions[row].height = 19
        label = f"{MONTHS[start.strftime('%m')]} {start.day:02d}–{end.day:02d}"
        values = [label, start, end]
        for col, value in enumerate(values, 2):
            cell = ws.cell(row, col, value)
            cell.font = Font(name=FONT, size=9, color=TEXT)
            cell.border = box()
            cell.alignment = Alignment(horizontal="left" if col == 2 else "center", vertical="center")
        ws.cell(row, 3).number_format = "yyyy-mm-dd"
        ws.cell(row, 4).number_format = "yyyy-mm-dd"
        ws.cell(row, 5, (
            f'=SUMIFS(Opportunities!$H$2:$H$8801,Opportunities!$E$2:$E$8801,"Won",'
            f'Opportunities!$G$2:$G$8801,">="&C{row},Opportunities!$G$2:$G$8801,"<="&D{row})'
        )).number_format = '"$"#,##0'
        ws.cell(row, 6, (
            f'=COUNTIFS(Opportunities!$E$2:$E$8801,"Won",Opportunities!$G$2:$G$8801,">="&C{row},'
            f'Opportunities!$G$2:$G$8801,"<="&D{row})'
        )).number_format = "#,##0"
        ws.cell(row, 7, (
            f'=COUNTIFS(Opportunities!$E$2:$E$8801,"Lost",Opportunities!$G$2:$G$8801,">="&C{row},'
            f'Opportunities!$G$2:$G$8801,"<="&D{row})'
        )).number_format = "#,##0"
        ws.cell(row, 8, f"=IFERROR(F{row}/(F{row}+G{row}),0)").number_format = "0.0%"
        ws.cell(row, 9, f"=IFERROR(E{row}/F{row},0)").number_format = '"$"#,##0.00'
        if idx == 0:
            ws.cell(row, 10, None)
        else:
            ws.cell(row, 10, f'=IFERROR(E{row}/E{row - 1}-1,"")').number_format = "+0.0%;-0.0%;0.0%"
        if idx >= 3:
            ws.cell(row, 11, f"=AVERAGE(E{row - 3}:E{row})").number_format = '"$"#,##0'
        else:
            ws.cell(row, 11, None)
        for col in range(5, 12):
            cell = ws.cell(row, col)
            cell.font = Font(name=FONT, size=9, color=TEXT)
            cell.border = box()
            cell.alignment = Alignment(horizontal="right", vertical="center")
        if idx % 2 == 1:
            for col in range(2, 12):
                ws.cell(row, col).fill = fill(ROYAL_WASH)
    ws.auto_filter.ref = f"B5:K{last_row}"
    ws.freeze_panes = "C6"
    ws.conditional_formatting.add(
        f"E{first_row}:E{last_row}",
        DataBarRule(start_type="num", start_value=0, end_type="max", color=ROYAL, showValue=True),
    )
    ws.conditional_formatting.add(
        f"H{first_row}:H{last_row}",
        DataBarRule(start_type="num", start_value=0, end_type="num", end_value=1, color=ROYAL_LIGHT, showValue=True),
    )

    rec_row = last_row + 2
    section(ws, f"B{rec_row}:K{rec_row}", "RECONCILIATION · FULL WEEKS + DAYS OUTSIDE FULL WEEKS = FULL-YEAR REVENUE")
    rec = [
        ("Sum of full weeks", f"=SUM(E{first_row}:E{last_row})", f'"$"#,##0.00'),
        ("Full-year won revenue", "=SUM(Calc!E11:E20)", f'"$"#,##0.00'),
        ("Outside full weeks", f"=E{rec_row + 2}-E{rec_row + 1}", f'"$"#,##0.00'),
        ("Difference", f"=ROUND(E{rec_row + 1}+E{rec_row + 3}-E{rec_row + 2},2)", f'"$"#,##0.00'),
        ("Status", f'=IF(ABS(E{rec_row + 4})<0.01,"OK","CHECK")', "General"),
    ]
    for idx, (label, formula, fmt) in enumerate(rec):
        row = rec_row + 1 + idx
        write(ws, f"B{row}:D{row}", label, box=box(), size=9.5, merge=True)
        write(ws, f"E{row}", formula, box=box(), size=9.5, bold=True, align="left",
              numfmt=fmt, color=ROYAL_DARK if idx == 4 else TEXT)
        for col in "FGHIJK":
            ws.cell(row, ord(col) - 64).border = box()
        ws.row_dimensions[row].height = 20
    ws.cell(rec_row + 5, 5).fill = fill(ROYAL_PALE)
    note_row = rec_row + 7
    write(
        ws, f"B{note_row}:K{note_row}",
        "Closed-deal data range: 2017-03-01 to 2017-12-31. First full Monday–Sunday week starts 2017-03-06. "
        "March 1–5 is the only period outside full weeks. Full weekly detail is also exported to CSV by the SQL script.",
        color=MUTED, size=8.5, italic=True, merge=True, wrap=True,
    )
    ws.row_dimensions[note_row].height = 26
    ws.print_area = f"A1:L{note_row}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25
    return ws


# ---------------------------------------------------------------------------
# Data Quality
# ---------------------------------------------------------------------------


def build_quality_sheet(wb, quality):
    ws = wb.create_sheet("Data_Quality")
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.tabColor = ROYAL_MED
    set_widths(ws, {"A": 2.5, "B": 44, "C": 12, "D": 13, "E": 69, "F": 2.5})
    ws.row_dimensions[1].height = 7
    ws.row_dimensions[2].height = 27
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 14
    ws.merge_cells("B2:E2")
    ws["B2"] = "Data Quality & Normalization"
    ws["B2"].font = Font(name=FONT, size=20, bold=True, color=ROYAL_DARK)
    ws.merge_cells("B3:E3")
    ws["B3"] = "Kaggle CRM Sales Opportunities · 8,800 rows · checks on raw CRM tables"
    ws["B3"].font = Font(name=FONT, size=9.5, color=MUTED)
    ws.merge_cells("B4:E4")
    ws["B4"] = "8,800 opportunities  ·  6,711 closed (4,238 Won / 2,473 Lost)  ·  2,089 open"
    ws["B4"].font = Font(name=FONT, size=10, bold=True, color=ROYAL)

    headers = ["Check", "Rows affected", "Share", "Treatment"]
    header_row = 6
    for c, h in enumerate(headers, 2):
        table_header(ws, f"{get_column_letter(c)}{header_row}", h)
    ws.row_dimensions[header_row].height = 30

    raw_total = "COUNTA(Opportunities!$A$2:$A$8801)"
    checks = [
        ("Total opportunities", f"={raw_total}", "Source: sales_pipeline.csv"),
        ("Closed deals (Won or Lost)",
         '=COUNTIF(Opportunities!$E$2:$E$8801,"Won")+COUNTIF(Opportunities!$E$2:$E$8801,"Lost")',
         "Used for closed-deal KPIs"),
        ("Won deals", '=COUNTIF(Opportunities!$E$2:$E$8801,"Won")', "Won revenue is recognized on close month"),
        ("Lost deals", '=COUNTIF(Opportunities!$E$2:$E$8801,"Lost")', "Lost deals carry close_value = 0"),
        ("Open opportunities",
         '=COUNTIF(Opportunities!$E$2:$E$8801,"Engaging")+COUNTIF(Opportunities!$E$2:$E$8801,"Prospecting")',
         "Reported separately as open pipeline"),
        ("Duplicate opportunity_id", 0, "No action; identifiers are unique (SQL test)"),
        ("Product label GTXPro not in Products master", '=COUNTIF(Opportunities!$C$2:$C$8801,"GTXPro")',
         "Normalized to GTX Pro in the reporting layer (1,480 rows; 729 won deals)"),
        ("Missing account", "=COUNTBLANK(Opportunities!$D$2:$D$8801)",
         "All belong to open stages; displayed as Unknown"),
        ("Missing account on closed deals",
         '=COUNTIFS(Opportunities!$E$2:$E$8801,"Won",Opportunities!$D$2:$D$8801,"")'
         '+COUNTIFS(Opportunities!$E$2:$E$8801,"Lost",Opportunities!$D$2:$D$8801,"")',
         "No action; closed-deal revenue is fully attributable"),
        ("Missing engage_date", "=COUNTBLANK(Opportunities!$F$2:$F$8801)",
         "All are Prospecting; expected by stage definition"),
        ("Missing close_date or close_value",
         "=COUNTBLANK(Opportunities!$G$2:$G$8801)",
         "Open opportunities; excluded from closed-deal KPIs"),
        ("Won deals with missing close_date",
         '=COUNTIFS(Opportunities!$E$2:$E$8801,"Won",Opportunities!$G$2:$G$8801,"")', "No action"),
        ("Won deals with close_value <= 0 or missing",
         '=COUNTIFS(Opportunities!$E$2:$E$8801,"Won",Opportunities!$H$2:$H$8801,"<=0")'
         '+COUNTIFS(Opportunities!$E$2:$E$8801,"Won",Opportunities!$H$2:$H$8801,"")', "No action"),
        ("Lost deals with close_value > 0",
         '=COUNTIFS(Opportunities!$E$2:$E$8801,"Lost",Opportunities!$H$2:$H$8801,">0")', "No action"),
        ("Closed deals with close_date before engage_date",
         '=SUMPRODUCT(--(Opportunities!$G$2:$G$8801<>""),--(Opportunities!$F$2:$F$8801<>""),'
         '--(Opportunities!$G$2:$G$8801<Opportunities!$F$2:$F$8801))', "No action"),
    ]
    first = header_row + 1
    for idx, (label, formula, treatment) in enumerate(checks):
        row = first + idx
        ws.row_dimensions[row].height = 31 if len(label) > 38 else 26
        write(ws, f"B{row}", label, box=box(), size=9.5, wrap=True)
        write(ws, f"C{row}", formula, box=box(), size=9.5, bold=True, align="right", numfmt="#,##0")
        write(ws, f"D{row}", f"=IFERROR(C{row}/$C${first},0)", box=box(), size=9.5, align="right", numfmt="0.0%", indent=1)
        write(ws, f"E{row}", treatment, box=box(), size=9, color=MUTED, wrap=True, indent=1)
    last = first + len(checks) - 1
    ws.conditional_formatting.add(
        f"B{first}:E{last}",
        FormulaRule(formula=[f"$C{first}>0"], fill=fill(ROYAL_WASH)),
    )
    ws.conditional_formatting.add(
        f"C{first}:C{last}",
        CellIsRule(operator="greaterThan", formula=["0"], font=Font(name=FONT, size=9.5, bold=True, color=ROYAL_MED)),
    )
    ws.conditional_formatting.add(
        f"C{first}:C{last}",
        CellIsRule(operator="equal", formula=["0"], font=Font(name=FONT, size=9.5, color=MUTED)),
    )
    footer = last + 3
    ws.merge_cells(f"B{footer}:E{footer}")
    ws[f"B{footer}"] = (
        "Transformations applied in reports: GTXPro → GTX Pro (product label); missing account → Unknown; "
        "won revenue = close_value for Won deals only. Raw Kaggle files are stored unmodified in data/raw."
    )
    ws[f"B{footer}"].font = Font(name=FONT, size=9, color=TEXT)
    ws[f"B{footer}"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[footer].height = 31
    source_row = footer + 2
    ws.merge_cells(f"B{source_row}:E{source_row}")
    ws[f"B{source_row}"] = (
        "Source: Kaggle — CRM + Sales + Opportunities by Mursaleen Ameer (innocentmfa) · Apache License 2.0 · "
        "https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities · retrieved 24 Dec 2026 · "
        "dataset describes a fictional company's CRM."
    )
    ws[f"B{source_row}"].font = Font(name=FONT, size=8.5, italic=True, color=MUTED)
    ws[f"B{source_row}"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[source_row].height = 30
    ws.freeze_panes = "B7"
    ws.print_area = f"A1:F{source_row}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25
    return ws


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    accounts, products, teams, opportunities, months, weeks = load_data()

    # Stable ordering for charts/tables: December 2017 won revenue, then full-year revenue.
    def revenue(order, field, value):
        return sum(
            o["close_value"] or 0
            for o in opportunities
            if o["deal_stage"] == "Won" and o["close_date"] and o["close_date"].strftime("%Y-%m") == "2017-12"
            and o[field] == value
        )

    def full_revenue(order, field, value):
        return sum(
            o["close_value"] or 0
            for o in opportunities
            if o["deal_stage"] == "Won" and o[field] == value
        )

    product_order = sorted(
        [{"product": p["product"], "series": p["series"]} for p in products],
        key=lambda p: (-revenue(None, "product", p["product"]), -full_revenue(None, "product", p["product"]), p["product"]),
    )
    manager_order = sorted(
        [{"manager": t["manager"], "regional_office": t["regional_office"]} for t in teams],
        key=lambda m: m["manager"],
    )
    # De-duplicate managers and order by December won revenue, then full-year.
    manager_map = {t["manager"]: t["regional_office"] for t in teams}
    manager_order = sorted(
        [{"manager": name, "regional_office": office} for name, office in manager_map.items()],
        key=lambda m: (-revenue(None, "manager", m["manager"]), -full_revenue(None, "manager", m["manager"]), m["manager"]),
    )

    wb = Workbook()
    wb.remove(wb.active)
    build_reference_sheets(wb, accounts, products, teams, months)
    build_opportunities_sheet(wb, opportunities)
    build_calc_sheet(wb, months, product_order, manager_order)
    build_dashboard(wb, months, product_order, manager_order)
    build_weekly_sheet(wb, weeks)
    build_quality_sheet(wb, None)

    desired = ["Dashboard", "Weekly", "Data_Quality", "Opportunities", "Accounts", "Products", "Teams", "Months", "Calc"]
    wb._sheets = [wb[name] for name in desired]
    wb.active = 0
    for name in desired:
        wb[name].sheet_view.tabSelected = name == "Dashboard"
    wb.properties.creator = "Albert Namsaraev"
    wb.properties.title = "CRM Sales Dashboard — 2017"
    wb.properties.subject = "Excel reporting portfolio project on Kaggle CRM Sales Opportunities"
    wb.properties.description = (
        "Source: Kaggle CRM + Sales + Opportunities by Mursaleen Ameer (innocentmfa), Apache License 2.0. "
        "Dataset describes a fictional company's CRM."
    )
    wb.properties.keywords = "Excel, CRM, sales reporting, dashboard, data quality, Kaggle"
    wb.calculation.calcMode = "auto"
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.save(OUT)
    print(f"Saved: {OUT}")
    print(f"Rows: {len(opportunities)} · months: {len(months)} · full weeks: {len(weeks)}")
    print("Open the workbook in Excel/LibreOffice to recalculate formulas.")


if __name__ == "__main__":
    main()
