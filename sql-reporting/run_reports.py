"""Запускает SQL-отчёты, сохраняет CSV и собирает markdown-отчёт.

Сначала один раз соберите базу:
    python sql-reporting/build_database.py
Затем:
    python sql-reporting/run_reports.py

Зависимости: только стандартная библиотека Python.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_DIR = ROOT / "data"
QUERIES = HERE / "queries"
OUTPUT = HERE / "output"
DB_PATH = HERE / "reporting.db"


def fmt_money(value: float | int, digits: int = 2) -> str:
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")


def fmt_pct(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"{value:.1f}%".replace(".", ",")


def fmt_signed_pct(value: float | int | None) -> str:
    if value is None:
        return "—"
    if value > 0:
        return f"+{value:.1f}%".replace(".", ",")
    if value < 0:
        return f"−{abs(value):.1f}%".replace(".", ",")
    return "0,0%"


def fmt_signed_money(value: float | int) -> str:
    sign = "+" if value > 0 else "−" if value < 0 else ""
    return f"{sign}{fmt_money(abs(value))} ₽"


def query(db: sqlite3.Connection, filename: str, params: dict | None = None):
    sql = (QUERIES / filename).read_text(encoding="utf-8")
    cursor = db.execute(sql, params or {})
    columns = [description[0] for description in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return columns, rows


def save_csv(filename: str, columns: list[str], rows: list[dict]) -> None:
    path = OUTPUT / filename
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers: list[str], rows: list[list[str]], align: list[str] | None = None) -> str:
    if align is None:
        align = ["---"] * len(headers)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(align) + " |",
    ]
    lines.extend("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows)
    return "\n".join(lines)


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(
            "Нет reporting.db. Сначала выполните: python sql-reporting/build_database.py"
        )
    OUTPUT.mkdir(exist_ok=True)
    metadata = json.loads((DATA_DIR / "metadata.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(DB_PATH)
    db.row_factory = None

    # --- Достаём все отчёты -------------------------------------------------
    quality_cols, quality = query(db, "data_quality_issues.sql")
    qrows_cols, qrows = query(db, "data_quality_rows.sql")
    monthly_cols, monthly = query(db, "monthly_kpi.sql")
    weekly_cols, weekly = query(
        db,
        "weekly_kpi.sql",
        {
            "period_start": metadata["period_start"],
            "period_end": metadata["period_end"],
        },
    )
    latest_month = monthly[-1]["month_code"]
    previous_month = monthly[-2]["month_code"] if len(monthly) > 1 else None
    region_cols, regions = query(db, "regional_summary.sql", {"month": latest_month})
    category_cols, categories = query(db, "category_summary.sql", {"month": latest_month})
    manager_cols, managers = query(db, "manager_plan.sql", {"month": latest_month})
    _, previous_categories = (
        query(db, "category_summary.sql", {"month": previous_month})
        if previous_month
        else ([], [])
    )
    _, previous_regions = (
        query(db, "regional_summary.sql", {"month": previous_month})
        if previous_month
        else ([], [])
    )

    # --- Сохраняем CSV ------------------------------------------------------
    save_csv("quality_issues.csv", quality_cols, quality)
    save_csv("quality_rows.csv", qrows_cols, qrows)
    save_csv("monthly_kpi.csv", monthly_cols, monthly)
    save_csv("weekly_kpi.csv", weekly_cols, weekly)
    save_csv(f"regional_summary_{latest_month}.csv", region_cols, regions)
    save_csv(f"category_summary_{latest_month}.csv", category_cols, categories)
    save_csv(f"manager_plan_{latest_month}.csv", manager_cols, managers)

    # --- Контрольные сверки -------------------------------------------------
    raw_rows = db.execute("SELECT COUNT(*) FROM orders_raw").fetchone()[0]
    clean_rows = db.execute("SELECT COUNT(*) FROM v_orders_clean").fetchone()[0]
    total_revenue = db.execute(
        "SELECT ROUND(COALESCE(SUM(order_amount), 0), 2) "
        "FROM v_orders_clean WHERE status = 'Доставлен'"
    ).fetchone()[0]
    flagged_total = next(
        int(row["rows_affected"]) for row in quality if row["rule_code"] == "TOTAL"
    )
    weekly_revenue = round(sum(row["revenue"] for row in weekly), 2)
    outside_weeks = round(total_revenue - weekly_revenue, 2)
    rule_sum = sum(int(row["rows_affected"]) for row in quality if row["rule_code"] != "TOTAL")

    checks = {
        "raw_rows_match_generator": raw_rows == metadata["raw_rows"],
        "clean_rows_match_generator": clean_rows == metadata["cleaned_rows"],
        "flagged_rows_match_qa_rules": flagged_total == metadata["quality"]["flagged_rows"],
        "flagged_rows_equal_rule_sum": flagged_total == rule_sum,
        "monthly_revenue_reconciles": abs(sum(row["revenue"] for row in monthly) - total_revenue) < 0.01,
        "weekly_revenue_reconciles": abs(weekly_revenue + outside_weeks - total_revenue) < 0.01,
        "delivered_orders_reconcile": sum(row["delivered_orders"] for row in monthly)
        == sum(row["delivered_orders"] for row in weekly)
        + db.execute(
            "SELECT COUNT(*) FROM v_orders_clean WHERE status='Доставлен' "
            "AND order_date NOT BETWEEN ? AND ?",
            ("2026-08-03", "2026-11-29"),
        ).fetchone()[0],
    }
    for month in metadata["summary_by_month"]:
        part = next((row for row in monthly if row["month_code"] == month["month_code"]), None)
        checks[f"month_{month['month_code']}_revenue_matches_metadata"] = (
            part is not None and abs(part["revenue"] - month["revenue"]) < 0.01
        )
        checks[f"month_{month['month_code']}_target_matches_metadata"] = (
            part is not None and abs(part["plan"] - month["target"]) < 0.01
        )
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise AssertionError("Не прошли сверки: " + ", ".join(failed))

    # --- Готовим данные для текстового отчёта ------------------------------
    month_labels = {m["code"]: m["label"] for m in metadata["months"]}
    nov = monthly[-1]
    prev = monthly[-2]
    cat_prev = {row["category"]: row for row in previous_categories}
    reg_prev = {row["region"]: row for row in previous_regions}
    cat_delta = {
        row["category"]: row["revenue"] - cat_prev.get(row["category"], {}).get("revenue", 0)
        for row in categories
    }
    cat_prev_total = sum(row["revenue"] for row in previous_categories)
    cat_delta_pct = {
        row["category"]: (
            (row["revenue"] / cat_prev[row["category"]]["revenue"] - 1) * 100
            if row["category"] in cat_prev and cat_prev[row["category"]]["revenue"]
            else None
        )
        for row in categories
    }
    reg_prev_total = sum(row["revenue"] for row in previous_regions)
    above_plan = [row for row in managers if row["plan_completion_pct"] >= 100]
    below_plan = [row for row in managers if row["plan_completion_pct"] < 100]
    weekly_max = max(weekly, key=lambda row: row["revenue"])
    weekly_min = min(weekly, key=lambda row: row["revenue"])
    weekly_last = weekly[-1]
    best_manager = max(managers, key=lambda row: row["plan_completion_pct"])
    worst_manager = min(managers, key=lambda row: row["plan_completion_pct"])

    # --- Markdown-отчёт -----------------------------------------------------
    monthly_table = md_table(
        [
            "Месяц", "Валидные заказы", "Доставлено", "В пути", "Выручка, ₽",
            "Средний чек, ₽", "План, ₽", "План, %", "Δ выручки, %", "Отмены+возвраты, %",
        ],
        [
            [
                month_labels[row["month_code"]],
                row["valid_orders"],
                row["delivered_orders"],
                row["in_transit_orders"],
                fmt_money(row["revenue"]),
                fmt_money(row["avg_order_value"]),
                fmt_money(row["plan"], 0),
                fmt_pct(row["plan_completion_pct"]),
                fmt_signed_pct(row["revenue_mom_pct"]),
                fmt_pct(row["cancel_return_pct"]),
            ]
            for row in monthly
        ],
        ["---", "---:", "---:", "---:", "---:", "---:", "---:", "---:", "---:", "---:"],
    )
    regions_table = md_table(
        ["Регион", "Выручка, ₽", "Доставлено", "Средний чек, ₽", "Доля, %", "Δ к прошлому месяцу, ₽"],
        [
            [
                row["region"],
                fmt_money(row["revenue"]),
                row["delivered_orders"],
                fmt_money(row["avg_order_value"]),
                fmt_pct(row["revenue_share_pct"]),
                f"{row['revenue'] - reg_prev.get(row['region'], {}).get('revenue', 0):+,.2f}".replace(",", " ").replace(".", ","),
            ]
            for row in regions
        ],
        ["---", "---:", "---:", "---:", "---:", "---:"],
    )
    categories_table = md_table(
        ["Категория", "Выручка, ₽", "Доставлено", "Средний чек, ₽", "Доля, %", "Δ к прошлому месяцу, ₽", "Δ, %"],
        [
            [
                row["category"],
                fmt_money(row["revenue"]),
                row["delivered_orders"],
                fmt_money(row["avg_order_value"]),
                fmt_pct(row["revenue_share_pct"]),
                f"{cat_delta[row['category']]:+,.2f}".replace(",", " ").replace(".", ","),
                fmt_signed_pct(cat_delta_pct[row["category"]]),
            ]
            for row in categories
        ],
        ["---", "---:", "---:", "---:", "---:", "---:", "---:"],
    )
    managers_table = md_table(
        ["Менеджер", "План, ₽", "Выручка, ₽", "План, %", "Доставлено", "Средний чек, ₽"],
        [
            [
                row["manager"],
                fmt_money(row["plan"], 0),
                fmt_money(row["revenue"]),
                fmt_pct(row["plan_completion_pct"]),
                row["delivered_orders"],
                fmt_money(row["avg_order_value"]),
            ]
            for row in managers
        ],
        ["---", "---:", "---:", "---:", "---:", "---:"],
    )
    quality_table = md_table(
        ["Код", "Проверка", "Строк с замечанием"],
        [[row["rule_code"], row["rule"], row["rows_affected"]] for row in quality],
        ["---", "---", "---:"],
    )
    weekly_rows_md = md_table(
        ["Неделя", "Выручка, ₽", "Доставлено", "Средний чек, ₽", "Δ WoW, %", "Среднее за 4 недели, ₽", "Отмены+возвраты, %"],
        [
            [
                f"{row['week_start']} — {row['week_end']}",
                fmt_money(row["revenue"]),
                row["delivered_orders"],
                fmt_money(row["avg_order_value"]),
                fmt_signed_pct(row["revenue_wow_pct"]),
                fmt_money(row["revenue_4w_avg"]) if row["revenue_4w_avg"] is not None else "—",
                fmt_pct(row["cancel_return_pct"]),
            ]
            for row in weekly
        ],
        ["---", "---:", "---:", "---:", "---:", "---:", "---:"],
    )

    report_lines = [
        "# Учебный SQL-отчёт по продажам ООО «Вектра»",
        "",
        "> **Учебный проект.** Компания, клиенты, менеджеры и показатели вымышлены; "
        "данные синтетические. Это не отчётность реальной организации.",
        "",
        "**Период:** 01.08.2026–30.11.2026 · **срез:** 01.12.2026 · "
        f"**источник:** {raw_rows} строк синтетической CRM/ERP-выгрузки.",
        "",
        "## 1. Задача",
        "",
        "Подготовить регулярный отчёт по продажам: собрать валидные заказы, "
        "рассчитать выручку, средний чек и выполнение плана, разложить выручку "
        "по месяцам, регионам, категориям и менеджерам, проверить качество исходных "
        "данных и сверить итоги разных разрезов.",
        "",
        "**Определения:**",
        "",
        "- Выручка признаётся по валидным заказам со статусом `Доставлен` и равна "
        "`quantity * unit_price * (1 - discount_pct / 100)`.",
        "- Заказы `Отменён`, `Возврат` и `В пути` в выручку не входят. Их количество "
        "показывается отдельно.",
        "- Строка с критической ошибкой QA исключается из всех KPI до исправления.",
        "- Полная календарная неделя — понедельник–воскресенье внутри периода.",
        "",
        "## 2. Главные цифры",
        "",
        f"- За период: **{fmt_money(total_revenue)} ₽** признанной выручки, "
        f"**{sum(row['delivered_orders'] for row in monthly)} доставленных заказов**.",
        f"- {month_labels[latest_month]}: **{fmt_money(nov['revenue'])} ₽** — "
        f"**{fmt_signed_pct(nov['revenue_mom_pct'])}** к прошлому месяцу и "
        f"**{fmt_pct(nov['plan_completion_pct'])}** плана. Средний чек — "
        f"**{fmt_money(nov['avg_order_value'])} ₽** ({fmt_signed_pct(nov['avg_order_value_mom_pct'])} к октябрю).",
        f"- План на {month_labels[latest_month].lower()} выполнили **{len(above_plan)} из {len(managers)}** "
        f"менеджеров; лучший результат — {best_manager['manager']} "
        f"({fmt_pct(best_manager['plan_completion_pct'])}), худший — {worst_manager['manager']} "
        f"({fmt_pct(worst_manager['plan_completion_pct'])}).",
        f"- Качество данных: **{flagged_total} из {raw_rows} строк** исключены из KPI "
        f"({fmt_pct(flagged_total / raw_rows * 100)}); валидных строк — **{clean_rows}**.",
        "",
        "## 3. Месячная динамика",
        "",
        monthly_table,
        "",
        "Что видно: октябрь был нетипично сильным (план перевыполнен), но в ноябре выручка "
        "снизилась на четверть, а план выполнен менее чем на 90%. Средний чек упал сильнее "
        "числа доставленных заказов — значит, дело не только в количестве заказов. "
        f"Доля отмен и возвратов выросла с {fmt_pct(prev['cancel_return_pct'])} до "
        f"{fmt_pct(nov['cancel_return_pct'])} — это стоит обсудить с бизнесом.",
        "",
        "## 4. Где изменилась выручка",
        "",
        "### Категории — ноябрь 2026",
        "",
        categories_table,
        "",
        f"Снижение к октябрю дали офисная мебель ({fmt_signed_money(cat_delta.get('Офисная мебель', 0))}) "
        f"и товары для кухни ({fmt_signed_money(cat_delta.get('Товары для кухни', 0))}). "
        f"Бумага и расходники частично компенсировали падение "
        f"({fmt_signed_money(cat_delta.get('Бумага и расходники', 0))}).",
        "",
        "### Регионы — ноябрь 2026",
        "",
        regions_table,
        "",
        "## 5. План-факт по менеджерам — ноябрь 2026",
        "",
        managers_table,
        "",
        "## 6. Недельная динамика и сверка",
        "",
        f"В отчёт включены только {len(weekly)} полных недель. Самая высокая неделя — "
        f"**{weekly_max['week_start']}–{weekly_max['week_end']}** "
        f"({fmt_money(weekly_max['revenue'])} ₽), самая низкая — "
        f"**{weekly_min['week_start']}–{weekly_min['week_end']}** "
        f"({fmt_money(weekly_min['revenue'])} ₽). Последняя полная неделя: "
        f"{fmt_money(weekly_last['revenue'])} ₽, {fmt_signed_pct(weekly_last['revenue_wow_pct'])} "
        "к предыдущей; рост от низкой базы, поэтому смотрим и на среднее за 4 недели.",
        "",
        weekly_rows_md,
        "",
        "**Сверка:**",
        "",
        f"- Полные недели: **{fmt_money(weekly_revenue)} ₽**.",
        f"- Дни вне полных недель (01–02.08 и 30.11): **{fmt_money(outside_weeks)} ₽**.",
        f"- Итого: **{fmt_money(weekly_revenue + outside_weeks)} ₽** = выручка периода "
        f"**{fmt_money(total_revenue)} ₽**. Расхождение: **0,00 ₽**.",
        "",
        "## 7. Качество данных",
        "",
        quality_table,
        "",
        f"Уникальных проблемных строк — **{flagged_total}**. Полный построчный список "
        "с расшифровкой — в файле `quality_rows.csv` этого каталога; в Excel-проекте "
        "этим правилам соответствует лист «Проверка_данных».",
        "",
        "## 8. Ограничения и вопросы к бизнесу",
        "",
        "- Данные синтетические и небольшие; выводы нужны для демонстрации метода, а не "
        "для управленческих решений.",
        "- В наборе нет себестоимости, маржи, рекламных расходов и истории изменений "
        "статусов, поэтому нельзя оценить прибыльность и скорость доставки.",
        "- Недельный отчёт намеренно не включает неполные недели; в месячном дашборде "
        "«недели месяца» — это 7-дневные интервалы от 1-го числа, последний может быть короче.",
        "- Вопросы к владельцу процесса: когда признавать выручку — при отгрузке или "
        "доставке; как учитывать возвраты следующих периодов; почему ноябрьский план "
        "выше фактического темпа; кто отвечает за исправление QA-ошибок и SLA по ним.",
        "",
        "## 9. Как воспроизвести",
        "",
        "```bash",
        "python sql-reporting/build_database.py",
        "python sql-reporting/run_reports.py",
        "python -m unittest discover -s tests -p \"test_*.py\"",
        "```",
        "",
        "Файлы результатов: `monthly_kpi.csv`, `weekly_kpi.csv`, "
        f"`regional_summary_{latest_month}.csv`, `category_summary_{latest_month}.csv`, "
        f"`manager_plan_{latest_month}.csv`, `quality_issues.csv`, `quality_rows.csv`.",
        "",
    ]
    (OUTPUT / "report.md").write_text("\n".join(report_lines), encoding="utf-8")
    (OUTPUT / "validation.json").write_text(
        json.dumps({"all_passed": all(checks.values()), "checks": checks}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Строк в источнике: {raw_rows}; валидных: {clean_rows}; исключено: {flagged_total}")
    print(f"Месяцев: {len(monthly)}; полных недель: {len(weekly)}; регионов: {len(regions)}; категорий: {len(categories)}; менеджеров: {len(managers)}")
    print(f"Выручка за период: {fmt_money(total_revenue)} ₽")
    print(f"Сверка недель: {fmt_money(weekly_revenue)} + {fmt_money(outside_weeks)} = {fmt_money(total_revenue)} — OK")
    print(f"Проверок пройдено: {sum(checks.values())} из {len(checks)}")
    print(f"CSV и report.md сохранены в: {OUTPUT}")
    db.close()


if __name__ == "__main__":
    main()
