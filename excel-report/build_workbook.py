"""Сборка учебного Excel-отчёта ООО «Вектра».

Требуется openpyxl (см. requirements.txt в корне репозитория).
Запуск из любой папки:
    python excel-report/build_workbook.py

После сборки откройте файл в Excel/LibreOffice, чтобы пересчитать формулы.
В репозитории уже лежит пересчитанная версия книги.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from copy import copy
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, DoughnutChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.marker import DataPoint
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.series import SeriesLabel
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT = Path(__file__).resolve().parent / "vetra-reporting-dashboard.xlsx"

NAVY = "14213D"
NAVY_SOFT = "243B63"
TEAL = "0F766E"
TEAL_DARK = "115E59"
TEAL_LIGHT = "DDF3EF"
AMBER = "B45309"
AMBER_DARK = "92400E"
AMBER_LIGHT = "FEF3C7"
SLATE = "475569"
TEXT = "1E293B"
MUTED = "64748B"
LIGHT = "E2E8F0"
PALE = "F1F5F9"
CARD = "F8FAFC"
WHITE = "FFFFFF"
RED = "B91C1C"
RED_LIGHT = "FEE2E2"
GREEN = "15803D"
GREEN_LIGHT = "DCFCE7"
BLUE_LIGHT = "DBEAFE"

FONT_NAME = "Calibri"
LAST_ROW = 571
PERIOD_START = date(2026, 8, 1)
PERIOD_END = date(2026, 11, 30)
SNAPSHOT = date(2026, 12, 1)


# ---------------------------------------------------------------------------
# Данные
# ---------------------------------------------------------------------------


def load_data():
    metadata = json.loads((DATA_DIR / "metadata.json").read_text(encoding="utf-8"))
    comments = json.loads((DATA_DIR / "qa_comments.json").read_text(encoding="utf-8"))
    with (DATA_DIR / "orders.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        raw_orders = list(csv.DictReader(fh))
    with (DATA_DIR / "targets.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        targets = [
            {
                "month_code": row["month_code"],
                "manager": row["manager"],
                "revenue_target": float(row["revenue_target"]),
            }
            for row in csv.DictReader(fh)
        ]

    orders = []
    for index, row in enumerate(raw_orders):
        item = {
            "order_id": row["order_id"],
            "order_date": date.fromisoformat(row["order_date"]),
            "customer_id": row["customer_id"],
            "region": row["region"],
            "channel": row["channel"],
            "manager": row["manager"],
            "category": row["category"],
            "product": row["product"],
            "quantity": int(row["quantity"]),
            "unit_price": float(row["unit_price"]),
            "discount_pct": int(row["discount_pct"]),
            "status": row["status"],
            "ship_date": date.fromisoformat(row["ship_date"]) if row["ship_date"] else None,
            "delivery_date": date.fromisoformat(row["delivery_date"]) if row["delivery_date"] else None,
            "qa_comment": comments[index],
        }
        orders.append(item)
    return metadata, orders, targets


def net_amount(order: dict) -> float:
    return round(
        order["quantity"] * order["unit_price"] * (1 - order["discount_pct"] / 100), 2
    )


# ---------------------------------------------------------------------------
# Оформление
# ---------------------------------------------------------------------------


def fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def border(
    color: str = LIGHT,
    style: str = "thin",
    bottom: str | None = None,
) -> Border:
    side = Side(style=style, color=color)
    bottom_side = Side(style=bottom, color=color) if bottom else side
    return Border(left=side, right=side, top=side, bottom=bottom_side)


NO_BORDER = Border()


def cells_in(ws, cell_range: str):
    if ":" in cell_range:
        return [cell for row in ws[cell_range] for cell in row]
    return [ws[cell_range]]


def write_range(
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
        cell.font = Font(
            name=FONT_NAME,
            size=size,
            bold=bold,
            italic=italic,
            color=color,
        )
        cell.alignment = Alignment(
            horizontal=align,
            vertical=valign,
            wrap_text=wrap,
            indent=indent,
        )
        if bg:
            cell.fill = fill(bg)
        if box:
            cell.border = copy(box)
        if numfmt:
            cell.number_format = numfmt
    return top_left


def section_header(ws, cell_range: str, text: str):
    if ":" in cell_range:
        ws.merge_cells(cell_range)
    top_left = ws[cell_range.split(":")[0]]
    top_left.value = text
    for cell in cells_in(ws, cell_range):
        cell.font = Font(name=FONT_NAME, size=10.5, bold=True, color=TEAL_DARK)
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = Border(bottom=Side(style="medium", color=TEAL))


def table_header(ws, cell_range: str, text: str, color: str = NAVY):
    write_range(
        ws,
        cell_range,
        text,
        bg=color,
        color=WHITE,
        size=9.5,
        bold=True,
        align="center",
        wrap=True,
        box=border(color),
        merge=True if ":" in cell_range else False,
    )


def set_widths(ws, widths: dict[str, float]):
    for column, width in widths.items():
        ws.column_dimensions[column].width = width


def sm(num: float, digits: int = 1) -> str:
    """Русское форматирование числа для текста."""
    text = f"{num:,.{digits}f}"
    return text.replace(",", " ").replace(".", ",")


# ---------------------------------------------------------------------------
# Книга
# ---------------------------------------------------------------------------


def build_orders_sheet(wb, orders: list[dict], metadata: dict):
    ws = wb.create_sheet("Заказы")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = NAVY_SOFT

    headers = [
        "order_id",
        "order_date",
        "customer_id",
        "region",
        "channel",
        "manager",
        "category",
        "product",
        "quantity",
        "unit_price",
        "discount_pct",
        "status",
        "ship_date",
        "delivery_date",
        "QA: статус",
        "Сумма заказа, ₽ (расчёт)",
        "Признанная выручка, ₽",
        "QA: комментарий (демо-срез)",
    ]
    for col, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=title)
        cell.font = Font(name=FONT_NAME, size=9, bold=True, color=WHITE)
        cell.fill = fill(NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border(NAVY)
    ws.row_dimensions[1].height = 34

    for row_idx, order in enumerate(orders, start=2):
        raw_values = [
            order["order_id"],
            order["order_date"],
            order["customer_id"],
            order["region"] or None,
            order["channel"],
            order["manager"] or None,
            order["category"],
            order["product"],
            order["quantity"],
            order["unit_price"],
            order["discount_pct"],
            order["status"],
            order["ship_date"],
            order["delivery_date"],
        ]
        for col_idx, value in enumerate(raw_values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = Font(name=FONT_NAME, size=9, color=TEXT)
            cell.alignment = Alignment(vertical="center")
        for col in ("B", "M", "N"):
            ws[f"{col}{row_idx}"].number_format = "dd.mm.yyyy"
        ws[f"J{row_idx}"].number_format = "#,##0"
        ws[f"P{row_idx}"].number_format = "#,##0.00"
        ws[f"Q{row_idx}"].number_format = "#,##0.00"

        ws[f"O{row_idx}"] = (
            f'=IF(OR(COUNTIF($A$2:$A${LAST_ROW},$A{row_idx})>1,'
            f"COUNTIF('Справочники'!$A$2:$A$9,$D{row_idx})=0,"
            f"COUNTIF('Справочники'!$C$2:$C$9,$F{row_idx})=0,"
            f"COUNTIF('Справочники'!$D$2:$D$6,$G{row_idx})=0,"
            f"COUNTIF('Справочники'!$E$2:$E$5,$E{row_idx})=0,"
            f"COUNTIF('Справочники'!$B$2:$B$5,$L{row_idx})=0,"
            f"NOT(ISNUMBER($I{row_idx})),$I{row_idx}<=0,"
            f"NOT(ISNUMBER($J{row_idx})),$J{row_idx}<=0,"
            f"NOT(ISNUMBER($K{row_idx})),$K{row_idx}<0,$K{row_idx}>100,"
            f"NOT(ISNUMBER($B{row_idx})),$B{row_idx}<DATE(2026,8,1),$B{row_idx}>DATE(2026,11,30),"
            f"AND(ISNUMBER($M{row_idx}),$M{row_idx}<$B{row_idx}),"
            f'AND(ISNUMBER($N{row_idx}),ISNUMBER($M{row_idx}),$N{row_idx}<$M{row_idx})),"Ошибка","OK")'
        )
        ws[f"P{row_idx}"] = (
            f"=IF(AND(ISNUMBER($I{row_idx}),ISNUMBER($J{row_idx}),ISNUMBER($K{row_idx}),"
            f"$I{row_idx}>0,$J{row_idx}>0,$K{row_idx}>=0,$K{row_idx}<=100),"
            f"ROUND($I{row_idx}*$J{row_idx}*(1-$K{row_idx}/100),2),0)"
        )
        ws[f"Q{row_idx}"] = (
            f'=IF(AND($O{row_idx}="OK",$L{row_idx}="Доставлен"),$P{row_idx},0)'
        )
        ws[f"R{row_idx}"] = order["qa_comment"] or None
        for col in ("O", "P", "Q", "R"):
            cell = ws[f"{col}{row_idx}"]
            cell.font = Font(name=FONT_NAME, size=9, color=SLATE)
            cell.fill = fill(PALE)
            cell.border = border(LIGHT)
        ws[f"O{row_idx}"].alignment = Alignment(horizontal="center", vertical="center")
        ws[f"O{row_idx}"].font = Font(name=FONT_NAME, size=9, color=TEXT)

    widths = {
        "A": 18,
        "B": 12,
        "C": 11,
        "D": 16,
        "E": 13,
        "F": 18,
        "G": 20,
        "H": 30,
        "I": 10,
        "J": 12,
        "K": 11,
        "L": 13,
        "M": 12,
        "N": 13,
        "O": 13,
        "P": 16,
        "Q": 18,
        "R": 54,
    }
    set_widths(ws, widths)
    ws.freeze_panes = "C2"
    ws.column_dimensions.group("O", "R", hidden=False)

    table = Table(displayName="tblOrders", ref=f"A1:R{LAST_ROW}")
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws.add_table(table)

    ws.conditional_formatting.add(
        f"A2:R{LAST_ROW}",
        FormulaRule(formula=[f'$O2="Ошибка"'], fill=fill(RED_LIGHT), stopIfTrue=False),
    )
    ws.conditional_formatting.add(
        f"O2:O{LAST_ROW}",
        CellIsRule(
            operator="equal",
            formula=['"Ошибка"'],
            font=Font(name=FONT_NAME, size=9, bold=True, color=RED),
            fill=fill(RED_LIGHT),
        ),
    )

    # Подсказки-валидации для ручного ввода. Для импорта они не обязательны.
    validations = [
        ("D", "'Справочники'!$A$2:$A$9", "Регион из справочника"),
        ("E", "'Справочники'!$E$2:$E$5", "Канал из справочника"),
        ("F", "'Справочники'!$C$2:$C$9", "Менеджер из справочника"),
        ("G", "'Справочники'!$D$2:$D$6", "Категория из справочника"),
        ("L", "'Справочники'!$B$2:$B$5", "Статус из справочника"),
    ]
    for col, formula, title in validations:
        dv = DataValidation(type="list", formula1=formula, allow_blank=True)
        dv.error = "Значение отсутствует в справочнике"
        dv.errorTitle = "Проверьте значение"
        dv.prompt = f"Выберите: {title.lower()}"
        dv.promptTitle = "Справочник"
        dv.showErrorMessage = True
        dv.showInputMessage = True
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{LAST_ROW}")

    # Пояснение к служебным столбцам в первой строке.
    ws["O1"].comment = Comment(
        "Формула проверяет дубли, справочники, количество, цену, скидку, "
        "даты и границы периода. Ошибка = строка исключена из KPI.",
        "Учебный кейс",
    )
    ws["Q1"].comment = Comment(
        "Выручка признаётся только по валидным заказам со статусом «Доставлен».",
        "Учебный кейс",
    )
    return ws


def build_targets_sheet(wb, targets: list[dict]):
    ws = wb.create_sheet("План")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = "94A3B8"
    headers = ["month_code", "manager", "revenue_target"]
    for col, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=title)
        cell.font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
        cell.fill = fill(NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row_idx, target in enumerate(targets, start=2):
        ws.cell(row=row_idx, column=1, value=target["month_code"]).font = Font(
            name=FONT_NAME, size=10, color=TEXT
        )
        ws.cell(row=row_idx, column=2, value=target["manager"]).font = Font(
            name=FONT_NAME, size=10, color=TEXT
        )
        value_cell = ws.cell(row=row_idx, column=3, value=float(target["revenue_target"]))
        value_cell.font = Font(name=FONT_NAME, size=10, color=TEXT)
        value_cell.number_format = '#,##0" ₽"'
    set_widths(ws, {"A": 15, "B": 24, "C": 20})
    ws.freeze_panes = "A2"
    table = Table(displayName="tblTargets", ref=f"A1:C{len(targets) + 1}")
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws.add_table(table)
    return ws


def build_reference_sheet(wb, metadata: dict, orders: list[dict]):
    ws = wb.create_sheet("Справочники")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = "94A3B8"

    lists = [
        ("A", "Регионы", metadata["regions"]),
        ("B", "Статусы", metadata["statuses"]),
        ("C", "Менеджеры", metadata["managers"]),
        ("D", "Категории", metadata["categories"]),
        ("E", "Каналы", metadata["channels"]),
    ]
    for col, title, values in lists:
        header = ws[f"{col}1"]
        header.value = title
        header.font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
        header.fill = fill(NAVY)
        header.alignment = Alignment(horizontal="center", vertical="center")
        for idx, value in enumerate(values, start=2):
            cell = ws[f"{col}{idx}"]
            cell.value = value
            cell.font = Font(name=FONT_NAME, size=10, color=TEXT)
            cell.border = border("E2E8F0")

    month_headers = ["Код месяца", "Подпись", "Начало", "Конец"]
    for offset, title in enumerate(month_headers):
        cell = ws.cell(row=1, column=7 + offset, value=title)
        cell.font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
        cell.fill = fill(TEAL_DARK)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row_idx, month in enumerate(metadata["months"], start=2):
        ws.cell(row=row_idx, column=7, value=month["code"]).font = Font(
            name=FONT_NAME, size=10, color=TEXT
        )
        ws.cell(row=row_idx, column=8, value=month["label"]).font = Font(
            name=FONT_NAME, size=10, color=TEXT
        )
        for col_idx, value in ((9, month["start"]), (10, month["end"])):
            cell = ws.cell(row=row_idx, column=col_idx, value=date.fromisoformat(value))
            cell.font = Font(name=FONT_NAME, size=10, color=TEXT)
            cell.number_format = "dd.mm.yyyy"
    ws["L1"] = "Дата среза"
    ws["L2"] = SNAPSHOT
    ws["L2"].number_format = "dd.mm.yyyy"
    ws["M1"] = "Источник"
    ws["M2"] = "Синтетические учебные данные"
    for addr in ("L1", "M1"):
        ws[addr].font = Font(name=FONT_NAME, size=10, bold=True, color=SLATE)
    for addr in ("L2", "M2"):
        ws[addr].font = Font(name=FONT_NAME, size=10, color=TEXT)
    set_widths(
        ws,
        {
            "A": 18,
            "B": 14,
            "C": 20,
            "D": 22,
            "E": 13,
            "F": 2,
            "G": 12,
            "H": 18,
            "I": 12,
            "J": 12,
            "K": 2,
            "L": 12,
            "M": 31,
        },
    )
    ws.freeze_panes = "A2"
    return ws


def build_calc_sheet(wb):
    ws = wb.create_sheet("Расчёт")
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = "CBD5E1"
    set_widths(ws, {"A": 28, "B": 19, "C": 19, "D": 19, "E": 19, "F": 16, "G": 14})

    write_range(ws, "A1:G1", "РАСЧЁТНЫЙ ЛИСТ · не удаляйте формулы", bg=NAVY, color=WHITE, bold=True, size=10)
    write_range(ws, "A2", "Код месяца", bold=True, color=SLATE)
    write_range(ws, "B2", "='Дашборд'!$H$4", bg=AMBER_LIGHT, box=border("F2C879"), align="center", bold=True)
    write_range(ws, "C2", "Выбирается на дашборде", color=MUTED, italic=True)
    write_range(ws, "A3", "Начало периода", bold=True, color=SLATE)
    write_range(ws, "B3", "=INDEX('Справочники'!$I$2:$I$5,MATCH($B$2,'Справочники'!$G$2:$G$5,0))", numfmt="dd.mm.yyyy")
    write_range(ws, "A4", "Конец периода", bold=True, color=SLATE)
    write_range(ws, "B4", "=INDEX('Справочники'!$J$2:$J$5,MATCH($B$2,'Справочники'!$G$2:$G$5,0))", numfmt="dd.mm.yyyy")
    write_range(ws, "A5", "Подпись периода", bold=True, color=SLATE)
    write_range(ws, "B5", "=INDEX('Справочники'!$H$2:$H$5,MATCH($B$2,'Справочники'!$G$2:$G$5,0))", bold=True)
    write_range(ws, "A6", "Начало предыдущего месяца", color=SLATE)
    write_range(ws, "B6", "=EDATE($B$3,-1)", numfmt="dd.mm.yyyy")
    write_range(ws, "A7", "Конец предыдущего месяца", color=SLATE)
    write_range(ws, "B7", "=$B$3-1", numfmt="dd.mm.yyyy")

    section_header(ws, "A9:G9", "KPI ПЕРИОДА")
    for col, title in zip("ABCD", ["Показатель", "Текущий месяц", "Предыдущий месяц", "Δ, % / примечание"]):
        table_header(ws, f"{col}10", title)

    formulas = {
        11: (
            "Выручка (доставлено), ₽",
            '=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            '=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$B$2:$B$571,">="&$B$6,\'Заказы\'!$B$2:$B$571,"<="&$B$7)',
            '=IFERROR(B11/C11-1,"")',
        ),
        12: (
            "Доставленные заказы, шт.",
            '=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Доставлен",\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            '=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Доставлен",\'Заказы\'!$B$2:$B$571,">="&$B$6,\'Заказы\'!$B$2:$B$571,"<="&$B$7)',
            '=IFERROR(B12/C12-1,"")',
        ),
        13: (
            "Средний чек, ₽",
            "=IFERROR(B11/B12,0)",
            "=IFERROR(C11/C12,0)",
            '=IFERROR(B13/C13-1,"")',
        ),
        14: (
            "Все валидные заказы, шт.",
            '=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            '=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$B$2:$B$571,">="&$B$6,\'Заказы\'!$B$2:$B$571,"<="&$B$7)',
            '=IFERROR(B14/C14-1,"")',
        ),
    }
    for row, (label, cur, prev, delta) in formulas.items():
        write_range(ws, f"A{row}", label, box=border(LIGHT))
        write_range(ws, f"B{row}", cur, box=border(LIGHT), numfmt='#,##0.00" ₽"' if row in (11, 13) else "#,##0")
        write_range(ws, f"C{row}", prev, box=border(LIGHT), numfmt='#,##0.00" ₽"' if row in (11, 13) else "#,##0")
        write_range(ws, f"D{row}", delta, box=border(LIGHT), numfmt="+0.0%;-0.0%;0.0%")

    row = 15
    write_range(ws, "A15", "Отмены и возвраты, шт.", box=border(LIGHT))
    for col, start, end in (("B", "$B$3", "$B$4"), ("C", "$B$6", "$B$7")):
        formula = (
            f'=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Отменён",\'Заказы\'!$B$2:$B$571,">="&{start},\'Заказы\'!$B$2:$B$571,"<="&{end})'
            f'+COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Возврат",\'Заказы\'!$B$2:$B$571,">="&{start},\'Заказы\'!$B$2:$B$571,"<="&{end})'
        )
        write_range(ws, f"{col}15", formula, box=border(LIGHT), numfmt="#,##0")
    write_range(ws, "D15", "", box=border(LIGHT))

    write_range(ws, "A16", "Доля отмен и возвратов, %", box=border(LIGHT))
    write_range(ws, "B16", "=IFERROR(B15/B14,0)", box=border(LIGHT), numfmt="0.0%")
    write_range(ws, "C16", "=IFERROR(C15/C14,0)", box=border(LIGHT), numfmt="0.0%")
    write_range(ws, "D16", '=IFERROR(B16-C16,"")', box=border(LIGHT), numfmt='+0.0%" п.п.";-0.0%" п.п.";0.0%')

    write_range(ws, "A17", "План месяца, ₽", box=border(LIGHT))
    write_range(ws, "B17", "=SUMIFS('План'!$C$2:$C$33,'План'!$A$2:$A$33,$B$2)", box=border(LIGHT), numfmt='#,##0" ₽"')
    write_range(ws, "C17", "", box=border(LIGHT))
    write_range(ws, "D17", "Фиксированный план из листа «План»", color=MUTED, italic=True)
    write_range(ws, "A18", "Выполнение плана, %", box=border(LIGHT))
    write_range(ws, "B18", "=IFERROR(B11/B17,0)", box=border(LIGHT), numfmt="0.0%")
    write_range(ws, "C18", "", box=border(LIGHT))
    write_range(ws, "D18", "", box=border(LIGHT))
    write_range(
        ws,
        "A19:G19",
        "Выручка признаётся по валидным заказам со статусом «Доставлен». Заказы «В пути» и «Отменён» в неё не входят.",
        color=MUTED,
        italic=True,
        size=9,
    )

    section_header(ws, "A21:G21", "НЕДЕЛИ МЕСЯЦА · 7-ДНЕВНЫЕ ИНТЕРВАЛЫ ОТ НАЧАЛА МЕСЯЦА")
    for col, title in zip("ABCDE", ["Неделя", "Начало", "Конец", "Выручка, ₽", "Доставленные заказы, шт."]):
        table_header(ws, f"{col}22", title)
    for idx in range(5):
        row = 23 + idx
        offset = idx * 7
        write_range(ws, f"A{row}", f'=IF(B{row}="","",DAY(B{row})&"–"&DAY(C{row}))', box=border(LIGHT), align="center")
        if offset == 0:
            start_formula = '=IF($B$3>$B$4,"",$B$3)'
        else:
            start_formula = f'=IF($B$3+{offset}>$B$4,"",$B$3+{offset})'
        write_range(ws, f"B{row}", start_formula, box=border(LIGHT), numfmt="dd.mm.yyyy")
        write_range(ws, f"C{row}", f'=IF(B{row}="","",MIN(B{row}+6,$B$4))', box=border(LIGHT), numfmt="dd.mm.yyyy")
        write_range(
            ws,
            f"D{row}",
            f'=IF(B{row}="","",SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$B$2:$B$571,">="&B{row},\'Заказы\'!$B$2:$B$571,"<="&C{row}))',
            box=border(LIGHT),
            numfmt='#,##0.00" ₽"',
        )
        write_range(
            ws,
            f"E{row}",
            f'=IF(B{row}="","",COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Доставлен",\'Заказы\'!$B$2:$B$571,">="&B{row},\'Заказы\'!$B$2:$B$571,"<="&C{row}))',
            box=border(LIGHT),
            numfmt="#,##0",
        )

    section_header(ws, "A29:G29", "РЕГИОНЫ")
    for col, title in zip("ABCDEFG", ["Регион", "Выручка, ₽", "Пред. месяц, ₽", "Доставленные заказы", "Средний чек, ₽", "Доля, %", "Δ, %"]):
        table_header(ws, f"{col}30", title)
    for idx, region in enumerate(_reference_lists["regions"]):
        row = 31 + idx
        write_range(ws, f"A{row}", region, box=border(LIGHT))
        write_range(
            ws,
            f"B{row}",
            f'=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$D$2:$D$571,$A{row},\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            box=border(LIGHT),
            numfmt="#,##0",
        )
        write_range(
            ws,
            f"C{row}",
            f'=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$D$2:$D$571,$A{row},\'Заказы\'!$B$2:$B$571,">="&$B$6,\'Заказы\'!$B$2:$B$571,"<="&$B$7)',
            box=border(LIGHT),
            numfmt="#,##0.00",
        )
        write_range(
            ws,
            f"D{row}",
            f'=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Доставлен",\'Заказы\'!$D$2:$D$571,$A{row},\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            box=border(LIGHT),
            numfmt="#,##0",
        )
        write_range(ws, f"E{row}", f"=IFERROR(B{row}/D{row},0)", box=border(LIGHT), numfmt="#,##0.00")
        write_range(ws, f"F{row}", f"=IFERROR(B{row}/$B$11,0)", box=border(LIGHT), numfmt="0.0%")
        write_range(ws, f"G{row}", f'=IFERROR(B{row}/C{row}-1,"")', box=border(LIGHT), numfmt="+0.0%;-0.0%;0.0%")

    section_header(ws, "A40:G40", "КАТЕГОРИИ")
    for col, title in zip("ABCDE", ["Категория", "Выручка, ₽", "Доля, %", "Пред. месяц, ₽", "Δ, %"]):
        table_header(ws, f"{col}41", title)
    for idx, category in enumerate(_reference_lists["categories"]):
        row = 42 + idx
        write_range(ws, f"A{row}", category, box=border(LIGHT))
        write_range(
            ws,
            f"B{row}",
            f'=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$G$2:$G$571,$A{row},\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            box=border(LIGHT),
            numfmt="#,##0.00",
        )
        write_range(ws, f"C{row}", f"=IFERROR(B{row}/$B$11,0)", box=border(LIGHT), numfmt="0.0%")
        write_range(
            ws,
            f"D{row}",
            f'=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$G$2:$G$571,$A{row},\'Заказы\'!$B$2:$B$571,">="&$B$6,\'Заказы\'!$B$2:$B$571,"<="&$B$7)',
            box=border(LIGHT),
            numfmt="#,##0.00",
        )
        write_range(ws, f"E{row}", f'=IFERROR(B{row}/D{row}-1,"")', box=border(LIGHT), numfmt="+0.0%;-0.0%;0.0%")

    section_header(ws, "A48:G48", "МЕНЕДЖЕРЫ И ПЛАН")
    for col, title in zip("ABCDEF", ["Менеджер", "План, ₽", "Выручка, ₽", "Выполнение, %", "Заказы, шт.", "Средний чек, ₽"]):
        table_header(ws, f"{col}49", title)
    for idx, manager in enumerate(_reference_lists["managers"]):
        row = 50 + idx
        write_range(ws, f"A{row}", manager, box=border(LIGHT))
        write_range(
            ws,
            f"B{row}",
            f'=SUMIFS(\'План\'!$C$2:$C$33,\'План\'!$A$2:$A$33,$B$2,\'План\'!$B$2:$B$33,$A{row})',
            box=border(LIGHT),
            numfmt="#,##0.00",
        )
        write_range(
            ws,
            f"C{row}",
            f'=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$F$2:$F$571,$A{row},\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            box=border(LIGHT),
            numfmt="#,##0.00",
        )
        write_range(ws, f"D{row}", f"=IFERROR(C{row}/B{row},0)", box=border(LIGHT), numfmt="0.0%")
        write_range(
            ws,
            f"E{row}",
            f'=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Доставлен",\'Заказы\'!$F$2:$F$571,$A{row},\'Заказы\'!$B$2:$B$571,">="&$B$3,\'Заказы\'!$B$2:$B$571,"<="&$B$4)',
            box=border(LIGHT),
            numfmt="#,##0",
        )
        write_range(ws, f"F{row}", f"=IFERROR(C{row}/E{row},0)", box=border(LIGHT), numfmt="#,##0.00")

    write_range(
        ws,
        "A59:G59",
        "Все значения пересчитываются формулами из листов «Заказы» и «План». Период и границы меняются на дашборде.",
        color=MUTED,
        italic=True,
        size=9,
    )
    ws.freeze_panes = "B2"
    return ws


def make_delta_green_red(ws, cell_range: str):
    green_font = Font(name=FONT_NAME, size=8.5, color=GREEN, bold=True)
    red_font = Font(name=FONT_NAME, size=8.5, color=RED, bold=True)
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(operator="greaterThan", formula=["0"], font=green_font),
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(operator="lessThan", formula=["0"], font=red_font),
    )


def build_dashboard_sheet(wb, metadata: dict, orders: list[dict], targets: list[dict]):
    ws = wb.create_sheet("Дашборд", 0)
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.tabColor = TEAL
    set_widths(
        ws,
        {"A": 2.2, "B": 20, "C": 16, "D": 16, "E": 16, "F": 16, "G": 18, "H": 16, "I": 16, "J": 16, "K": 2.2},
    )
    for r, h in {1: 7, 2: 16, 3: 20, 4: 27, 5: 8, 6: 19, 7: 25, 8: 25, 9: 19, 10: 25, 11: 8}.items():
        ws.row_dimensions[r].height = h

    write_range(ws, "B2:G2", "УЧЕБНЫЙ КЕЙС  ·  ООО «ВЕКТРА»  ·  СИНТЕТИЧЕСКИЕ ДАННЫЕ", color=TEAL_DARK, size=9, bold=True)
    write_range(ws, "I2:J2", "Срез: 01.12.2026", color=MUTED, size=9, align="right")

    write_range(
        ws,
        "B3:G4",
        "Дашборд продаж: недели и месяцы",
        color=NAVY,
        size=23,
        bold=True,
        valign="center",
        wrap=True,
        merge=True,
    )
    write_range(ws, "H3:J3", "ПЕРИОД ОТЧЁТА", color=SLATE, size=8.5, bold=True)
    write_range(
        ws,
        "H4:J4",
        "2026-11",
        bg=AMBER_LIGHT,
        color=AMBER_DARK,
        size=13,
        bold=True,
        align="center",
        box=border("F2C879"),
        merge=True,
    )
    dv = DataValidation(type="list", formula1="'Справочники'!$G$2:$G$5", allow_blank=False)
    dv.error = "Выберите месяц из списка"
    dv.errorTitle = "Некорректный период"
    dv.prompt = "Выберите месяц: август–ноябрь 2026"
    dv.promptTitle = "Период отчёта"
    dv.showErrorMessage = True
    dv.showInputMessage = True
    ws.add_data_validation(dv)
    dv.add(ws["H4"])
    ws["H4"].comment = Comment("Формулы дашборда и листа «Расчёт» пересчитываются под выбранный месяц.", "Учебный кейс")

    def card(label_range, value_range, delta_range, label, value, delta, value_fmt, delta_fmt, accent=TEAL_DARK):
        write_range(ws, label_range, label, bg=PALE, color=accent, size=8, bold=True, box=border(LIGHT), merge=True, indent=1)
        write_range(ws, value_range, value, bg=CARD, color=NAVY, size=21, bold=True, box=border(LIGHT), merge=True, indent=1)
        write_range(ws, delta_range, delta, bg=PALE, color=SLATE, size=8.5, box=border(LIGHT), merge=True, numfmt=delta_fmt, indent=1)

    card("B6:C6", "B7:C8", "B9:C9", "ВЫРУЧКА · ДОСТАВЛЕНО", "='Расчёт'!$B$11", "='Расчёт'!$D$11", '#,##0" ₽"', '"к пред. месяцу: "+0.0%;"к пред. месяцу: "-0.0%;"к пред. месяцу: 0.0%"')
    card("D6:E6", "D7:E8", "D9:E9", "ДОСТАВЛЕННЫЕ ЗАКАЗЫ", "='Расчёт'!$B$12", "='Расчёт'!$D$12", '#,##0" шт."', '"к пред. месяцу: "+0.0%;"к пред. месяцу: "-0.0%;"к пред. месяцу: 0.0%"')
    card("F6:G6", "F7:G8", "F9:G9", "СРЕДНИЙ ЧЕК", "='Расчёт'!$B$13", "='Расчёт'!$D$13", '#,##0" ₽"', '"к пред. месяцу: "+0.0%;"к пред. месяцу: "-0.0%;"к пред. месяцу: 0.0%"')
    card("H6:J6", "H7:J8", "H9:J9", "ВЫПОЛНЕНИЕ ПЛАНА", "='Расчёт'!$B$18", "='Расчёт'!$B$17", "0.0%", '"план: "#,##0" ₽"', accent=AMBER)
    make_delta_green_red(ws, "B9:B9")
    make_delta_green_red(ws, "D9:D9")
    make_delta_green_red(ws, "F9:F9")
    ws["B9"].font = Font(name=FONT_NAME, size=8.5, color=SLATE)
    ws["D9"].font = Font(name=FONT_NAME, size=8.5, color=SLATE)
    ws["F9"].font = Font(name=FONT_NAME, size=8.5, color=SLATE)

    qa_count = metadata["quality"]["flagged_rows"]
    banner = (
        f'="  Контроль качества:  "&COUNTIF(\'Заказы\'!$O$2:$O$571,"Ошибка")'
        f'&" строк с критичными ошибками исключены из KPI. Подробнее — лист «Проверка_данных»."'
    )
    write_range(ws, "B10:J10", banner, bg=AMBER_LIGHT, color=AMBER_DARK, size=9.5, bold=True, box=border("F2C879"), merge=True, indent=1)

    # --- График 1: недели месяца -------------------------------------------
    chart1 = BarChart()
    chart1.type = "col"
    chart1.style = 10
    chart1.grouping = "clustered"
    chart1.gapWidth = 45
    chart1.title = "Выручка по неделям месяца, ₽"
    chart1.y_axis.numFmt = "#,##0"
    chart1.x_axis.delete = False
    chart1.y_axis.delete = False
    chart1.add_data(Reference(wb["Расчёт"], min_col=4, min_row=22, max_row=27), titles_from_data=True)
    chart1.set_categories(Reference(wb["Расчёт"], min_col=1, min_row=23, max_row=27))
    chart1.series[0].graphicalProperties = GraphicalProperties(solidFill=TEAL)
    chart1.legend = None
    chart1.width = 18.8
    chart1.height = 7.2
    ws.add_chart(chart1, "B12")

    # --- График 2: регионы --------------------------------------------------
    chart2 = BarChart()
    chart2.type = "bar"
    chart2.style = 10
    chart2.grouping = "clustered"
    chart2.gapWidth = 40
    chart2.title = "Выручка по регионам, ₽"
    chart2.x_axis.delete = False
    chart2.y_axis.delete = False
    chart2.add_data(Reference(wb["Расчёт"], min_col=2, min_row=30, max_row=38), titles_from_data=True)
    chart2.set_categories(Reference(wb["Расчёт"], min_col=1, min_row=31, max_row=38))
    chart2.series[0].graphicalProperties = GraphicalProperties(solidFill=NAVY_SOFT)
    chart2.legend = None
    chart2.x_axis.scaling.orientation = "maxMin"
    chart2.y_axis.delete = True
    chart2.dataLabels = DataLabelList()
    chart2.dataLabels.showVal = True
    chart2.dataLabels.numFmt = "#,##0"
    chart2.dataLabels.showCatName = False
    chart2.dataLabels.showSerName = False
    chart2.dataLabels.showLegendKey = False
    chart2.width = 9.1
    chart2.height = 7.2
    ws.add_chart(chart2, "H12")

    # --- Донат: категории ---------------------------------------------------
    section_header(ws, "B26:F26", "СТРУКТУРА ВЫРУЧКИ: КАТЕГОРИИ")
    section_header(ws, "G26:J26", "ВЫПОЛНЕНИЕ ПЛАНА: МЕНЕДЖЕРЫ")
    chart3 = DoughnutChart(holeSize=56)
    chart3.title = "Доля категорий в выручке"
    chart3.add_data(Reference(wb["Расчёт"], min_col=2, min_row=41, max_row=46), titles_from_data=True)
    chart3.set_categories(Reference(wb["Расчёт"], min_col=1, min_row=42, max_row=46))
    colors = [TEAL, NAVY_SOFT, AMBER, "3B82F6", "94A3B8"]
    chart3.series[0].data_points = [
        DataPoint(idx=i, spPr=GraphicalProperties(solidFill=color))
        for i, color in enumerate(colors)
    ]
    chart3.dataLabels = DataLabelList()
    chart3.dataLabels.showPercent = True
    chart3.dataLabels.showVal = False
    chart3.dataLabels.showCatName = False
    chart3.dataLabels.showSerName = False
    chart3.dataLabels.showLeaderLines = True
    chart3.legend.position = "r"
    chart3.width = 15.5
    chart3.height = 7.7
    ws.add_chart(chart3, "B27")

    # --- Таблица менеджеров -------------------------------------------------
    for col, title in zip("GHIJ", ["Менеджер", "Выручка, ₽", "План, %", "Заказы"]):
        table_header(ws, f"{col}27", title)
    for idx in range(8):
        row = 28 + idx
        calc_row = 50 + idx
        write_range(ws, f"G{row}", f"='Расчёт'!$A{calc_row}", box=border(LIGHT), size=9)
        write_range(ws, f"H{row}", f"='Расчёт'!$C{calc_row}", box=border(LIGHT), size=9, align="right", numfmt='#,##0" ₽"')
        write_range(ws, f"I{row}", f"='Расчёт'!$D{calc_row}", box=border(LIGHT), size=9, align="center", numfmt="0.0%", bold=True)
        write_range(ws, f"J{row}", f"='Расчёт'!$E{calc_row}", box=border(LIGHT), size=9, align="center", numfmt="0")
        ws.row_dimensions[row].height = 21
    write_range(ws, "G36", "Итого", bg=PALE, color=NAVY, bold=True, box=border(LIGHT), size=9)
    write_range(ws, "H36", "='Расчёт'!$B$11", bg=PALE, color=NAVY, bold=True, box=border(LIGHT), size=9, align="right", numfmt='#,##0" ₽"')
    write_range(ws, "I36", "='Расчёт'!$B$18", bg=PALE, color=NAVY, bold=True, box=border(LIGHT), size=9, align="center", numfmt="0.0%")
    write_range(ws, "J36", "='Расчёт'!$B$12", bg=PALE, color=NAVY, bold=True, box=border(LIGHT), size=9, align="center", numfmt="0")
    ws.conditional_formatting.add(
        "I28:I35",
        CellIsRule(operator="greaterThanOrEqual", formula=["1"], fill=fill(GREEN_LIGHT), font=Font(name=FONT_NAME, size=9, bold=True, color=GREEN)),
    )
    ws.conditional_formatting.add(
        "I28:I35",
        CellIsRule(operator="lessThan", formula=["1"], fill=fill(RED_LIGHT), font=Font(name=FONT_NAME, size=9, bold=True, color=RED)),
    )
    write_range(
        ws,
        "G37:J37",
        "План выше — зелёный, ниже — красный. «Итого» = признанная выручка месяца.",
        color=MUTED,
        size=8,
        italic=True,
        wrap=True,
        merge=True,
    )
    ws.row_dimensions[37].height = 24

    # --- Динамические наблюдения по ноябрю ---------------------------------
    clean = [o for o in orders if not o["qa_comment"] and not _has_duplicate(o, orders)]
    nov = [o for o in clean if o["order_date"].strftime("%Y-%m") == "2026-11"]
    octo = [o for o in clean if o["order_date"].strftime("%Y-%m") == "2026-10"]

    def delivered_rev(rows):
        return sum(net_amount(o) for o in rows if o["status"] == "Доставлен")

    def group_rev(rows, field):
        result = defaultdict(float)
        for item in rows:
            if item["status"] == "Доставлен":
                result[item[field]] += net_amount(item)
        return result

    nov_rev = delivered_rev(nov)
    oct_rev = delivered_rev(octo)
    nov_delivered = [o for o in nov if o["status"] == "Доставлен"]
    oct_delivered = [o for o in octo if o["status"] == "Доставлен"]
    aov_nov = nov_rev / len(nov_delivered)
    aov_oct = oct_rev / len(oct_delivered)
    nov_target = sum(t["revenue_target"] for t in targets if t["month_code"] == "2026-11")
    plan_nov = nov_rev / nov_target
    cat_nov = group_rev(nov, "category")
    cat_oct = group_rev(octo, "category")
    cats_delta = {key: cat_nov.get(key, 0) - cat_oct.get(key, 0) for key in set(cat_nov) | set(cat_oct)}
    furniture = cats_delta.get("Офисная мебель", 0)
    kitchen = cats_delta.get("Товары для кухни", 0)
    paper = cats_delta.get("Бумага и расходники", 0)

    rev_map = group_rev(nov, "manager")
    plan_map = {t["manager"]: t["revenue_target"] for t in targets if t["month_code"] == "2026-11"}
    completion = {m: rev_map.get(m, 0) / plan_map[m] for m in plan_map}
    above_plan = sum(value >= 1 for value in completion.values())
    best_manager = max(completion, key=completion.get)
    worst_manager = min(completion, key=completion.get)
    second_worst = sorted(completion, key=completion.get)[1]
    flagged = metadata["quality"]["flagged_rows"]
    total_rows = metadata["quality"]["total_rows"]
    in_transit = sum(o["status"] == "В пути" for o in nov)

    def signed_money(value: float) -> str:
        sign = "+" if value > 0 else "−" if value < 0 else ""
        return f"{sign}{sm(abs(value), 0)} ₽"

    insights = [
        f"Ноябрь: выручка {sm(nov_rev, 0)} ₽ — на {sm(abs(nov_rev / oct_rev - 1) * 100)}% ниже октября и {sm(plan_nov * 100)}% плана. Средний чек — {sm(aov_nov, 0)} ₽ ({signed_money(aov_nov - aov_oct)} к октябрю).",
        f"Снижение к октябрю дали офисная мебель ({signed_money(furniture)}) и товары для кухни ({signed_money(kitchen)}); бумага и расходники частично компенсировали падение ({signed_money(paper)}).",
        f"План выполнили {above_plan} из {len(completion)} менеджеров. Лучший результат — {best_manager} ({sm(completion[best_manager] * 100)}%); в зоне внимания {worst_manager} ({sm(completion[worst_manager] * 100)}%) и {second_worst} ({sm(completion[second_worst] * 100)}%).",
        f"Контроль: {flagged} из {total_rows} строк исключены из KPI из-за ошибок QA ({sm(flagged / total_rows * 100)}%). {in_transit} заказа «В пути» не включены в признанную выручку. Полные недели сверены с месяцами — расхождений нет.",
    ]

    section_header(ws, "B39:J39", "КЛЮЧЕВЫЕ НАБЛЮДЕНИЯ · НОЯБРЬ 2026")
    for idx, text in enumerate(insights):
        row = 40 + idx
        write_range(ws, f"B{row}:J{row}", f"{idx + 1}.  {text}", color=TEXT, size=9.5, box=Border(bottom=Side(style="thin", color=LIGHT)), merge=True, wrap=True)
        ws.row_dimensions[row].height = 23

    write_range(
        ws,
        "B45:J45",
        "Учебный проект. Компания, клиенты и показатели вымышлены; данные синтетические. Текстовые наблюдения относятся к ноябрю 2026 — при смене фильтра пересмотрите выводы.",
        color=MUTED,
        size=8,
        italic=True,
    )
    ws.row_dimensions[45].height = 22

    ws.print_area = "A1:K45"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25
    ws.page_margins.top = 0.35
    ws.page_margins.bottom = 0.35
    ws.oddFooter.center.text = "Учебный кейс · ООО «Вектра» · синтетические данные"
    ws.oddFooter.center.size = 8
    ws.oddFooter.center.color = MUTED
    return ws


def _has_duplicate(order: dict, orders: list[dict]) -> bool:
    return sum(o["order_id"] == order["order_id"] for o in orders) > 1


def build_weekly_sheet(wb, metadata: dict):
    ws = wb.create_sheet("Недельный_отчёт", 1)
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.tabColor = "3B82F6"
    set_widths(
        ws,
        {"A": 2.2, "B": 18, "C": 11.5, "D": 11.5, "E": 16, "F": 14, "G": 14, "H": 18, "I": 17, "J": 15, "K": 15},
    )
    for r, h in {1: 7, 2: 28, 3: 30, 4: 8, 5: 31}.items():
        ws.row_dimensions[r].height = h
    write_range(ws, "B2:K2", "Недельный отчёт: выручка по полным календарным неделям", color=NAVY, size=19, bold=True, merge=True)
    write_range(
        ws,
        "B3:K3",
        "Пн–вс · 17 полных недель с 03.08.2026 по 29.11.2026 · только валидные заказы со статусом «Доставлен» · синтетические данные, срез 01.12.2026",
        color=MUTED,
        size=9,
        italic=True,
        wrap=True,
        merge=True,
    )
    headers = [
        "Неделя (пн–вс)",
        "Начало",
        "Конец",
        "Выручка, ₽",
        "Доставленные заказы, шт.",
        "Средний чек, ₽",
        "Δ к прошлой неделе, %",
        "Среднее за 4 недели, ₽",
        "Отмены и возвраты, %",
        "Все валидные заказы, шт.",
    ]
    for idx, title in enumerate(headers, start=2):
        table_header(ws, f"{get_column_letter(idx)}5", title, color=TEAL_DARK)

    first_monday = PERIOD_START + timedelta(days=(7 - PERIOD_START.weekday()) % 7)
    weeks = []
    cursor = first_monday
    while cursor + timedelta(days=6) <= PERIOD_END:
        weeks.append((cursor, cursor + timedelta(days=6)))
        cursor += timedelta(days=7)
    assert len(weeks) == 17, len(weeks)
    FIRST_ROW = 6
    for idx, (start, end) in enumerate(weeks):
        row = FIRST_ROW + idx
        ws.row_dimensions[row].height = 21
        ws[f"B{row}"] = f"{start:%d.%m}–{end:%d.%m}"
        ws[f"C{row}"] = start
        ws[f"D{row}"] = end
        ws[f"E{row}"] = (
            f'=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$B$2:$B$571,">="&C{row},\'Заказы\'!$B$2:$B$571,"<="&D{row})'
        )
        ws[f"F{row}"] = (
            f'=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Доставлен",\'Заказы\'!$B$2:$B$571,">="&C{row},\'Заказы\'!$B$2:$B$571,"<="&D{row})'
        )
        ws[f"G{row}"] = f"=IFERROR(E{row}/F{row},0)"
        ws[f"H{row}"] = '=""' if idx == 0 else f'=IFERROR(E{row}/E{row - 1}-1,"")'
        if idx >= 3:
            ws[f"I{row}"] = f"=AVERAGE(E{row - 3}:E{row})"
        else:
            ws[f"I{row}"] = None
        numerator = (
            f'COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Отменён",\'Заказы\'!$B$2:$B$571,">="&C{row},\'Заказы\'!$B$2:$B$571,"<="&D{row})'
            f'+COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$L$2:$L$571,"Возврат",\'Заказы\'!$B$2:$B$571,">="&C{row},\'Заказы\'!$B$2:$B$571,"<="&D{row})'
        )
        ws[f"J{row}"] = f'=IFERROR(({numerator})/K{row},0)'
        ws[f"K{row}"] = (
            f'=COUNTIFS(\'Заказы\'!$O$2:$O$571,"OK",\'Заказы\'!$B$2:$B$571,">="&C{row},\'Заказы\'!$B$2:$B$571,"<="&D{row})'
        )
        for col in "BCDEFGHIJK":
            cell = ws[f"{col}{row}"]
            cell.font = Font(name=FONT_NAME, size=9.5, color=TEXT)
            cell.border = border(LIGHT)
            cell.alignment = Alignment(
                horizontal="left" if col == "B" else "center",
                vertical="center",
                wrap_text=False,
            )
        for col in ("C", "D"):
            ws[f"{col}{row}"].number_format = "dd.mm.yyyy"
        for col in ("E", "G", "I"):
            ws[f"{col}{row}"].number_format = '#,##0.00" ₽"'
        for col in ("F", "K"):
            ws[f"{col}{row}"].number_format = "#,##0"
        ws[f"H{row}"].number_format = '+0.0%;-0.0%;0.0%'
        ws[f"J{row}"].number_format = "0.0%"
        if idx % 2 == 0:
            for col in "BCDEFGHIJK":
                ws[f"{col}{row}"].fill = fill(CARD)

    LAST_WEEK_ROW = FIRST_ROW + len(weeks) - 1
    ws.conditional_formatting.add(
        f"H{FIRST_ROW}:H{LAST_WEEK_ROW}",
        CellIsRule(operator="greaterThan", formula=["0"], font=Font(name=FONT_NAME, size=9.5, color=GREEN, bold=True), fill=fill(GREEN_LIGHT)),
    )
    ws.conditional_formatting.add(
        f"H{FIRST_ROW}:H{LAST_WEEK_ROW}",
        CellIsRule(operator="lessThan", formula=["0"], font=Font(name=FONT_NAME, size=9.5, color=RED, bold=True), fill=fill(RED_LIGHT)),
    )
    ws.conditional_formatting.add(
        f"J{FIRST_ROW}:J{LAST_WEEK_ROW}",
        CellIsRule(operator="greaterThanOrEqual", formula=["0.12"], font=Font(name=FONT_NAME, size=9.5, color=RED, bold=True)),
    )
    table = Table(displayName="tblWeeklyReport", ref=f"B5:K{LAST_WEEK_ROW}")
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=False,
        showColumnStripes=False,
    )
    ws.add_table(table)
    ws.freeze_panes = "C6"

    section_header(ws, "B24:K24", "СВЕРКА: СУММА НЕДЕЛЬ + ДНИ ВНЕ ПОЛНЫХ НЕДЕЛЬ = ВЫРУЧКА ПЕРИОДА")
    reconciliation = [
        (25, "Сумма выручки по полным неделям, ₽", "=SUM(E6:E22)"),
        (26, "Выручка за весь отчётный период, ₽", "=SUM('Заказы'!$Q$2:$Q$571)"),
        (27, "Дни вне полных недель (01–02.08 и 30.11), ₽", '=SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$B$2:$B$571,"<"&$C$6)+SUMIFS(\'Заказы\'!$Q$2:$Q$571,\'Заказы\'!$B$2:$B$571,">"&$D$22)'),
        (28, "Расхождение, ₽", "=ROUND(E25+E27-E26,2)"),
        (29, "Статус сверки", '=IF(ABS(E28)<0.01,"OK","ПРОВЕРИТЬ")'),
    ]
    for row, label, formula in reconciliation:
        write_range(ws, f"B{row}:D{row}", label, color=TEXT, box=border(LIGHT), size=9.5, merge=True)
        write_range(ws, f"E{row}", formula, color=TEXT, box=border(LIGHT), size=9.5, bold=True, numfmt='#,##0.00" ₽"' if row != 29 else "General")
        for col in "FGHIJK":
            ws[f"{col}{row}"].border = border(LIGHT)
        ws.row_dimensions[row].height = 20
    write_range(ws, "B30:K30", "Полные недели: 03.08–29.11.2026. Статус «OK» должен сохраняться после пересчёта формул.", color=MUTED, size=8.5, italic=True)
    ws["E29"].fill = fill(GREEN_LIGHT)
    ws["E29"].font = Font(name=FONT_NAME, size=10, bold=True, color=GREEN)
    ws["E29"].alignment = Alignment(horizontal="center", vertical="center")

    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.grouping = "clustered"
    chart.gapWidth = 28
    chart.title = "Выручка по полным календарным неделям, ₽"
    chart.y_axis.title = "₽"
    chart.y_axis.numFmt = "#,##0"
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.x_axis.tickLblSkip = 1
    chart.add_data(Reference(ws, min_col=5, min_row=5, max_row=LAST_WEEK_ROW), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=2, min_row=FIRST_ROW, max_row=LAST_WEEK_ROW))
    chart.series[0].graphicalProperties = GraphicalProperties(solidFill="3B82F6")
    chart.legend = None
    chart.width = 28.5
    chart.height = 9.7
    ws.add_chart(chart, "B33")

    ws.print_area = "A1:K54"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25
    ws.page_margins.top = 0.3
    ws.page_margins.bottom = 0.3
    return ws


def build_qa_sheet(wb, orders: list[dict], metadata: dict):
    ws = wb.create_sheet("Проверка_данных", 2)
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.tabColor = AMBER
    set_widths(ws, {"A": 2.2, "B": 19, "C": 36, "D": 42, "E": 16, "F": 31})
    for r, h in {1: 7, 2: 26, 3: 30, 4: 8, 5: 8, 6: 20, 7: 22, 8: 26, 9: 8, 10: 27, 11: 8}.items():
        ws.row_dimensions[r].height = h
    write_range(ws, "B2:F2", "Проверка качества данных перед отправкой", color=NAVY, size=19, bold=True, merge=True)
    write_range(
        ws,
        "B3:F3",
        "Учебный набор: 570 строк CRM/ERP-выгрузки за 01.08–30.11.2026, срез 01.12.2026. Формулы пересчитываются из листа «Заказы»; комментарии ниже — демонстрационный срез.",
        color=MUTED,
        size=9,
        wrap=True,
        merge=True,
    )

    def kpi(range_label, range_value, label, value, fmt, accent=TEAL_DARK):
        write_range(ws, range_label, label, bg=PALE, color=accent, size=8, bold=True, box=border(LIGHT), merge=True, indent=1)
        write_range(ws, range_value, value, bg=CARD, color=NAVY, size=20, bold=True, box=border(LIGHT), merge=True, align="center", numfmt=fmt)

    kpi("B6:C6", "B7:C8", "СТРОК В ИСТОЧНИКЕ", "=COUNTA('Заказы'!$A$2:$A$571)", "#,##0")
    kpi("D6:E6", "D7:E8", "СТРОК С ОШИБКАМИ QA", "=COUNTIF('Заказы'!$O$2:$O$571,\"Ошибка\")", "#,##0", accent=AMBER)
    kpi("F6", "F7:F8", "ДОЛЯ ОШИБОЧНЫХ СТРОК", "=IFERROR(COUNTIF('Заказы'!$O$2:$O$571,\"Ошибка\")/COUNTA('Заказы'!$A$2:$A$571),0)", "0.0%", accent=AMBER)
    for cell in ("D7", "D8"):
        ws[cell].fill = fill(AMBER_LIGHT)
    for cell in ("F7", "F8"):
        ws[cell].fill = fill(AMBER_LIGHT)
    write_range(
        ws,
        "B10:F10",
        "Ошибочные строки исключены из расчёта KPI. Доля рассчитана от всех строк источника. После исправления данных показатели могут измениться.",
        color=AMBER_DARK,
        size=9,
        box=Border(bottom=Side(style="thin", color=LIGHT)),
        wrap=True,
        merge=True,
    )
    write_range(ws, "B12:F12", "ПРАВИЛА ПРОВЕРКИ И КОЛИЧЕСТВО ЗАМЕЧАНИЙ", color=TEAL_DARK, size=10.5, bold=True, merge=True)
    # нижняя линия под заголовком
    for c in cells_in(ws, "B12:F12"):
        c.border = Border(bottom=Side(style="medium", color=TEAL))
    for col, title in zip("BCDEF", ["Код", "Проверка", "Что означает / почему важно", "Строк с замечанием", "Что сделать"]):
        table_header(ws, f"{col}13", title)

    rules = [
        ("R01", "Дубликаты order_id", "Один номер заказа встречается несколько раз: риск двойного учёта выручки.", "Сверить с CRM/ERP и оставить одну запись.", "=SUMPRODUCT(--(COUNTIF('Заказы'!$A$2:$A$571,'Заказы'!$A$2:$A$571)>1))"),
        ("R02", "Регион не из справочника", "Пустой или неизвестный регион: продажи нельзя корректно разнести.", "Уточнить у владельца данных, обновить справочник.", "=SUMPRODUCT(--(COUNTIF('Справочники'!$A$2:$A$9,'Заказы'!$D$2:$D$571)=0))"),
        ("R03", "Менеджер не из справочника", "Не указан или неизвестен менеджер: искажается план по команде.", "Уточнить ответственного и исправить запись.", "=SUMPRODUCT(--(COUNTIF('Справочники'!$C$2:$C$9,'Заказы'!$F$2:$F$571)=0))"),
        ("R04", "Категория не из справочника", "Категория не входит в справочник: возможна опечатка или новая группа.", "Проверить категорию, при необходимости дополнить справочник.", "=SUMPRODUCT(--(COUNTIF('Справочники'!$D$2:$D$6,'Заказы'!$G$2:$G$571)=0))"),
        ("R05", "Канал не из справочника", "Канал не входит в справочник: ломается разрез по каналам.", "Проверить значение и справочник каналов.", "=SUMPRODUCT(--(COUNTIF('Справочники'!$E$2:$E$5,'Заказы'!$E$2:$E$571)=0))"),
        ("R06", "Статус не из справочника", "Неизвестный статус: заказ может не попасть в выручку или попасть неверно.", "Запросить актуальный статус у источника.", "=SUMPRODUCT(--(COUNTIF('Справочники'!$B$2:$B$5,'Заказы'!$L$2:$L$571)=0))"),
        ("R07", "Количество ≤ 0", "Нулевое или отрицательное количество искажает сумму заказа.", "Проверить первичный заказ; вернуть/отменить строку.", "=COUNTIF('Заказы'!$I$2:$I$571,\"<=0\")"),
        ("R08", "Цена ≤ 0", "Нулевая или отрицательная цена: заказ нельзя учитывать в выручке.", "Проверить прайс и условия сделки.", "=COUNTIF('Заказы'!$J$2:$J$571,\"<=0\")"),
        ("R09", "Скидка вне диапазона 0–100%", "Отрицательная или слишком большая скидка даёт некорректную сумму.", "Сверить с договором/акцией, исправить процент.", "=COUNTIF('Заказы'!$K$2:$K$571,\"<0\")+COUNTIF('Заказы'!$K$2:$K$571,\">100\")"),
        ("R10", "Дата заказа вне периода", "Дата раньше 01.08.2026 или позже 30.11.2026 выпадает из отчёта.", "Проверить дату; при необходимости исправить или исключить.", "=COUNTIF('Заказы'!$B$2:$B$571,\"<\"&DATE(2026,8,1))+COUNTIF('Заказы'!$B$2:$B$571,\">\"&DATE(2026,11,30))"),
        ("R11", "Отгрузка раньше заказа", "Нарушена хронология: возможна ошибка даты или подмена записи.", "Сверить даты с ERP/складом.", "=SUMPRODUCT(--ISNUMBER('Заказы'!$M$2:$M$571),--ISNUMBER('Заказы'!$B$2:$B$571),--('Заказы'!$M$2:$M$571<'Заказы'!$B$2:$B$571))"),
        ("R12", "Доставка раньше отгрузки", "Нарушена хронология: доставка не может предшествовать отгрузке.", "Сверить статусы и даты в источнике.", "=SUMPRODUCT(--ISNUMBER('Заказы'!$N$2:$N$571),--ISNUMBER('Заказы'!$M$2:$M$571),--('Заказы'!$N$2:$N$571<'Заказы'!$M$2:$M$571))"),
    ]
    RULES_FIRST = 14
    for idx, (code, title, why, action, formula) in enumerate(rules):
        row = RULES_FIRST + idx
        ws.row_dimensions[row].height = 30
        write_range(ws, f"B{row}", code, bg=PALE, color=TEAL_DARK, bold=True, size=9, align="center", box=border(LIGHT))
        write_range(ws, f"C{row}", title, size=9, box=border(LIGHT), wrap=True)
        write_range(ws, f"D{row}", why, size=9, color=SLATE, box=border(LIGHT), wrap=True)
        write_range(ws, f"E{row}", formula, size=10, bold=True, align="center", box=border(LIGHT), numfmt="#,##0")
        write_range(ws, f"F{row}", action, size=9, color=SLATE, box=border(LIGHT), wrap=True)
    RULES_LAST = RULES_FIRST + len(rules) - 1
    total_row = RULES_LAST + 1
    write_range(ws, f"B{total_row}:D{total_row}", "ИТОГО замечаний (одна строка может нарушать несколько правил)", bg=PALE, bold=True, box=border(LIGHT), size=9, align="right", merge=True)
    write_range(ws, f"E{total_row}", f"=SUM(E{RULES_FIRST}:E{RULES_LAST})", bg=PALE, bold=True, align="center", box=border(LIGHT), size=10, numfmt="#,##0")
    write_range(ws, f"F{total_row}", f'="Строк с ошибкой: "&COUNTIF(\'Заказы\'!$O$2:$O$571,"Ошибка")', bg=PALE, bold=True, box=border(LIGHT), size=9)
    ws.conditional_formatting.add(
        f"E{RULES_FIRST}:E{RULES_LAST}",
        CellIsRule(operator="greaterThan", formula=["0"], fill=fill(AMBER_LIGHT), font=Font(name=FONT_NAME, size=10, bold=True, color=AMBER_DARK)),
    )
    ws.conditional_formatting.add(
        f"E{RULES_FIRST}:E{RULES_LAST}",
        CellIsRule(operator="equal", formula=["0"], font=Font(name=FONT_NAME, size=10, color=GREEN)),
    )

    examples_header = total_row + 2
    write_range(ws, f"B{examples_header}:F{examples_header}", "ПРИМЕРЫ ПРОБЛЕМНЫХ ЗАПИСЕЙ · ДЕМОНСТРАЦИОННЫЙ СРЕЗ", color=TEAL_DARK, size=10.5, bold=True, merge=True)
    for c in cells_in(ws, f"B{examples_header}:F{examples_header}"):
        c.border = Border(bottom=Side(style="medium", color=TEAL))
    headers_row = examples_header + 1
    for col, title in zip("BCDEF", ["order_id", "Дата заказа", "QA-комментарий", "Статус", "Регион / менеджер"]):
        table_header(ws, f"{col}{headers_row}", title)
    bad_orders = [o for o in orders if o["qa_comment"]]
    bad_orders.sort(key=lambda o: (o["order_date"], o["order_id"], o["qa_comment"]))
    for idx, order in enumerate(bad_orders):
        row = headers_row + 1 + idx
        ws.row_dimensions[row].height = 21
        write_range(ws, f"B{row}", order["order_id"], size=9, box=border(LIGHT), bold=True)
        write_range(ws, f"C{row}", order["order_date"], size=9, box=border(LIGHT), numfmt="dd.mm.yyyy", align="center")
        write_range(ws, f"D{row}", order["qa_comment"], size=9, box=border(LIGHT), wrap=True, color=AMBER_DARK)
        write_range(ws, f"E{row}", order["status"], size=9, box=border(LIGHT), align="center")
        who = f"{order['region'] or '—'} / {order['manager'] or '—'}"
        write_range(ws, f"F{row}", who, size=9, box=border(LIGHT), color=SLATE)
        ws[f"B{row}"].fill = fill(AMBER_LIGHT)
    last = headers_row + len(bad_orders) + 1
    write_range(ws, f"B{last}:F{last}", "Комментарии — статичный срез. Формульный статус QA и сводка выше пересчитаются при изменении листа «Заказы». Отфильтруйте столбец «QA: статус» = «Ошибка».", color=MUTED, size=8.5, italic=True, wrap=True, merge=True)
    ws.row_dimensions[last].height = 25
    ws.freeze_panes = "B13"
    ws.print_area = f"A1:F{last}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25
    return ws


_reference_lists: dict[str, list[str]] = {}


def main():
    global _reference_lists
    metadata, orders, targets = load_data()
    _reference_lists = {
        "regions": metadata["regions"],
        "categories": metadata["categories"],
        "managers": metadata["managers"],
    }

    wb = Workbook()
    wb.remove(wb.active)
    build_reference_sheet(wb, metadata, orders)
    build_orders_sheet(wb, orders, metadata)
    build_targets_sheet(wb, targets)
    build_calc_sheet(wb)
    build_dashboard_sheet(wb, metadata, orders, targets)
    build_weekly_sheet(wb, metadata)
    build_qa_sheet(wb, orders, metadata)

    # Порядок листов.
    desired = ["Дашборд", "Недельный_отчёт", "Проверка_данных", "Заказы", "План", "Справочники", "Расчёт"]
    wb._sheets = [wb[name] for name in desired]
    for name in desired:
        wb[name].sheet_view.tabSelected = name == "Дашборд"
    wb.active = 0

    wb.properties.creator = "Учебное портфолио Reporting Analyst"
    wb.properties.title = "ООО «Вектра» — учебный дашборд продаж"
    wb.properties.subject = "Excel, SQL, контроль качества данных"
    wb.properties.description = (
        "Синтетические данные. Не является отчётностью реальной компании."
    )
    wb.properties.keywords = "Excel, отчётность, дашборд, SQL, QA, учебный проект"
    wb.calculation.calcMode = "auto"
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.save(OUT)
    print(f"Сохранено: {OUT}")
    print("После открытия в Excel/LibreOffice формулы пересчитаются автоматически.")


if __name__ == "__main__":
    main()
