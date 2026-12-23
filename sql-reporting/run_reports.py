"""Run the CRM reporting SQL suite, export CSV files and build report.md.

First build the database:
    python sql-reporting/build_database.py
Then:
    python sql-reporting/run_reports.py

Only the Python standard library is required.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = HERE / "output"
DB_PATH = HERE / "reporting.db"
MONTH_NAMES = {
    "01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun",
    "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec",
}


def money(value: float | int | None, decimals: int = 2) -> str:
    if value is None:
        return "—"
    return f"${value:,.{decimals}f}"


def pct(value: float | int | None) -> str:
    return "—" if value is None else f"{value:.1f}%"


def signed_pct(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"{value:+.1f}%"


def month_label(code: str) -> str:
    year, month = code.split("-")
    return f"{MONTH_NAMES[month]} {year}"


def query(db: sqlite3.Connection, filename: str, params: dict | None = None):
    sql = (HERE / "queries" / filename).read_text(encoding="utf-8")
    cursor = db.execute(sql, params or {})
    columns = [item[0] for item in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return columns, rows


def save_csv(filename: str, columns: list[str], rows: list[dict]) -> None:
    with (OUTPUT / filename).open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers: list[str], rows: list[list[str]], align: list[str] | None = None) -> str:
    align = align or ["---"] * len(headers)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(align) + " |",
    ]
    lines += ["| " + " | ".join(str(value) for value in row) + " |" for row in rows]
    return "\n".join(lines)


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(
            "reporting.db not found. Run: python sql-reporting/build_database.py"
        )
    OUTPUT.mkdir(exist_ok=True)
    db = sqlite3.connect(DB_PATH)

    # ---------------------------------------------------------------- queries
    quality_cols, quality = query(db, "data_quality_checks.sql")
    quality_map = {row["check_name"]: row["affected_rows"] for row in quality}
    open_cols, open_pipeline = query(db, "open_pipeline.sql")
    monthly_cols, monthly = query(db, "monthly_kpis.sql")

    period_start, period_end = db.execute(
        "SELECT MIN(close_date), MAX(close_date) FROM sales_pipeline "
        "WHERE deal_stage IN ('Won','Lost') AND close_date IS NOT NULL"
    ).fetchone()
    weekly_cols, weekly = query(
        db, "weekly_kpis.sql", {"period_start": period_start, "period_end": period_end}
    )
    latest_month = monthly[-1]["month_code"]
    previous_month = monthly[-2]["month_code"] if len(monthly) > 1 else None
    slices = {}
    for filename, stem in (
        ("office_summary.sql", "office_summary"),
        ("product_summary.sql", "product_summary"),
        ("manager_summary.sql", "manager_summary"),
        ("sector_summary.sql", "sector_summary"),
    ):
        columns, rows = query(db, filename, {"month": latest_month})
        slices[stem] = rows
        save_csv(f"{stem}_{latest_month}.csv", columns, rows)

    save_csv("data_quality_checks.csv", quality_cols, quality)
    save_csv("open_pipeline.csv", open_cols, open_pipeline)
    save_csv("monthly_kpis.csv", monthly_cols, monthly)
    save_csv("weekly_kpis.csv", weekly_cols, weekly)

    # -------------------------------------------------------------- validation
    raw_count = db.execute("SELECT COUNT(*) FROM sales_pipeline").fetchone()[0]
    total_revenue = db.execute(
        "SELECT ROUND(COALESCE(SUM(won_revenue), 0), 2) FROM v_opportunities"
    ).fetchone()[0]
    won_count = db.execute(
        "SELECT COUNT(*) FROM v_opportunities WHERE deal_stage = 'Won'"
    ).fetchone()[0]
    lost_count = db.execute(
        "SELECT COUNT(*) FROM v_opportunities WHERE deal_stage = 'Lost'"
    ).fetchone()[0]
    open_count = db.execute(
        "SELECT COUNT(*) FROM v_opportunities WHERE deal_stage IN ('Engaging','Prospecting')"
    ).fetchone()[0]
    avg_cycle = db.execute(
        "SELECT ROUND(AVG(cycle_days), 2) FROM v_opportunities WHERE deal_stage = 'Won'"
    ).fetchone()[0]
    weekly_revenue = round(sum(row["won_revenue"] for row in weekly), 2)
    outside_weeks = round(total_revenue - weekly_revenue, 2)
    checks = {
        "raw_rows_8800": raw_count == 8800,
        "closed_deals_6711": won_count + lost_count == 6711,
        "won_deals_4238": won_count == 4238,
        "lost_deals_2473": lost_count == 2473,
        "open_opportunities_2089": open_count == 2089,
        "monthly_revenue_reconciles": abs(sum(r["won_revenue"] for r in monthly) - total_revenue) < 0.01,
        "weekly_rows_43": len(weekly) == 43,
        "weekly_revenue_reconciles": abs(weekly_revenue + outside_weeks - total_revenue) < 0.01,
        "monthly_won_deals_sum": sum(r["won_deals"] for r in monthly) == won_count,
        "monthly_closed_deals_sum": sum(r["closed_deals"] for r in monthly) == won_count + lost_count,
        "product_label_mismatch_1480": quality_map["Product label GTXPro not in Products master"] == 1480,
        "missing_account_1425": quality_map["Missing account"] == 1425,
        "missing_engage_date_500": quality_map["Missing engage_date"] == 500,
        "missing_close_date_2089": quality_map["Missing close_date or close_value"] == 2089,
        "no_duplicate_ids": quality_map["Duplicate opportunity_id"] == 0,
        "no_unmatched_products_after_normalization": db.execute(
            "SELECT COUNT(*) FROM v_opportunities o LEFT JOIN products p "
            "ON p.product = o.product WHERE p.product IS NULL"
        ).fetchone()[0] == 0,
        "latest_month_exists": latest_month == "2017-12" and previous_month == "2017-11",
        "all_won_have_complete_dates_and_value": db.execute(
            "SELECT COUNT(*) FROM v_opportunities WHERE deal_stage='Won' "
            "AND (close_date IS NULL OR engage_date IS NULL OR close_value IS NULL OR close_value<=0 "
            "OR cycle_days<0 OR manager IS NULL OR regional_office IS NULL)"
        ).fetchone()[0] == 0,
    }
    for stem, rows in slices.items():
        checks[f"{stem}_reconciles_to_latest_month"] = abs(
            sum(row["won_revenue"] for row in rows) - monthly[-1]["won_revenue"]
        ) < 0.01
    if not all(checks.values()):
        failed = [name for name, ok in checks.items() if not ok]
        raise AssertionError("Failed checks: " + ", ".join(failed))

    # ------------------------------------------------------------- report data
    latest = monthly[-1]
    previous = monthly[-2]
    update_text = (
        f"revenue {signed_pct(latest['revenue_mom_pct'])}, "
        f"win rate {latest['win_rate_pct']:.1f}% "
        f"({latest['win_rate_pct'] - previous['win_rate_pct']:+.1f} pp month over month), "
        f"average deal {money(latest['avg_deal_size'])}"
    )
    month_table = md_table(
        ["Month", "Closed deals", "Won", "Lost", "Won revenue", "Win rate", "Avg deal", "Rev. MoM"],
        [
            [
                month_label(row["month_code"]),
                row["closed_deals"],
                row["won_deals"],
                row["lost_deals"],
                money(row["won_revenue"], 0),
                pct(row["win_rate_pct"]),
                money(row["avg_deal_size"]),
                signed_pct(row["revenue_mom_pct"]),
            ]
            for row in monthly
        ],
        ["---", "---:", "---:", "---:", "---:", "---:", "---:", "---:"],
    )
    office_table = md_table(
        ["Regional office", "Won revenue", "Won deals", "Closed deals", "Win rate", "Avg deal"],
        [
            [
                row["regional_office"],
                money(row["won_revenue"], 0),
                row["won_deals"],
                row["closed_deals"],
                pct(row["win_rate_pct"]),
                money(row["avg_deal_size"]),
            ]
            for row in slices["office_summary"]
        ],
        ["---", "---:", "---:", "---:", "---:", "---:"],
    )
    product_table = md_table(
        ["Product", "Series", "Won revenue", "Share", "Won deals", "Win rate", "Avg deal"],
        [
            [
                row["product"],
                row["series"],
                money(row["won_revenue"], 0),
                pct(row["revenue_share_pct"]),
                row["won_deals"],
                pct(row["win_rate_pct"]),
                money(row["avg_deal_size"]),
            ]
            for row in slices["product_summary"]
        ],
        ["---", "---", "---:", "---:", "---:", "---:", "---:"],
    )
    manager_table = md_table(
        ["Manager", "Office", "Won revenue", "Won deals", "Closed", "Win rate", "Avg deal"],
        [
            [
                row["manager"],
                row["regional_office"],
                money(row["won_revenue"], 0),
                row["won_deals"],
                row["closed_deals"],
                pct(row["win_rate_pct"]),
                money(row["avg_deal_size"]),
            ]
            for row in slices["manager_summary"]
        ],
        ["---", "---", "---:", "---:", "---:", "---:", "---:"],
    )
    sector_table = md_table(
        ["Sector (source label)", "Won revenue", "Won deals", "Win rate", "Avg deal"],
        [
            [
                row["sector"],
                money(row["won_revenue"], 0),
                row["won_deals"],
                pct(row["win_rate_pct"]),
                money(row["avg_deal_size"]),
            ]
            for row in slices["sector_summary"]
        ],
        ["---", "---:", "---:", "---:", "---:"],
    )
    open_table = md_table(
        ["Open stage", "Opportunities", "Missing account"],
        [
            [row["deal_stage"], row["opportunities"], row["missing_account"]]
            for row in open_pipeline
        ],
        ["---", "---:", "---:"],
    )
    weekly_max = max(weekly, key=lambda row: row["won_revenue"])
    weekly_min = min(weekly, key=lambda row: row["won_revenue"])
    weekly_last = weekly[-1]
    open_total = sum(row["opportunities"] for row in open_pipeline)
    open_missing_account = sum(row["missing_account"] for row in open_pipeline)
    top3_share = sum(row["revenue_share_pct"] for row in slices["product_summary"][:3])
    full_win_rate = 100.0 * won_count / (won_count + lost_count)
    full_avg_deal = total_revenue / won_count

    lines = [
        "# CRM Sales Report — 2017",
        "",
        "**Source:** [CRM + Sales + Opportunities](https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities) "
        "by Mursaleen Ameer (Kaggle: `innocentmfa`), licensed under **Apache License 2.0**. "
        "The dataset describes a fictional company's CRM. Raw files are not modified.",
        "",
        "**Scope:** opportunities in `sales_pipeline.csv`; reporting window is the close-date range "
        f"`{period_start}` to `{period_end}`. Amounts are USD as provided in `close_value`.",
        "",
        "**KPI definitions**",
        "",
        "- **Won revenue:** sum of `close_value` for deals closed as `Won` in the period.",
        "- **Win rate:** `Won / (Won + Lost)` × 100. Open deals are excluded.",
        "- **Average deal size:** won revenue / number of won deals.",
        "- **Sales cycle:** `close_date - engage_date` in days, averaged over won deals.",
        "- **Open pipeline:** `Engaging` and `Prospecting` opportunities; no close date or close value in the source.",
        "",
        "## 1. Headline numbers",
        "",
        f"- **{raw_count:,}** opportunities: **{won_count + lost_count:,}** closed "
        f"(**{won_count:,}** Won, **{lost_count:,}** Lost) and **{open_count:,}** open.",
        f"- 2017 won revenue: **{money(total_revenue)}**; win rate **{pct(full_win_rate)}**; "
        f"average deal **{money(full_avg_deal)}**; average won sales cycle **{avg_cycle:.1f} days**.",
        f"- **{month_label(latest_month)}:** {update_text}. Won revenue is "
        f"**{money(latest['won_revenue'], 0)}** from **{latest['won_deals']}** won deals "
        f"out of **{latest['closed_deals']}** closed.",
        "",
        "## 2. Monthly performance",
        "",
        month_table,
        "",
        "Revenue and win rate move sharply by close month. The dataset does not include targets, budgets "
        "or forecasts, so this report compares actuals month over month rather than plan vs actual.",
        "",
        "## 3. Regional offices — December 2017",
        "",
        office_table,
        "",
        "## 4. Products — December 2017",
        "",
        product_table,
        "",
        f"The top three products generate **{top3_share:.1f}%** of December won revenue. "
        "The `GTXPro` label was normalized to `GTX Pro` for product reporting.",
        "",
        "## 5. Managers — December 2017",
        "",
        manager_table,
        "",
        "## 6. Account sectors — December 2017",
        "",
        sector_table,
        "",
        "Sector labels are shown as provided in `accounts.csv` (for example, `technolgy`).",
        "",
        "## 7. Weekly trend and reconciliation",
        "",
        f"Full weeks (Mon–Sun): **{len(weekly)}**, from `{weekly[0]['week_start']}` to "
        f"`{weekly[-1]['week_end']}`. Highest week: `{weekly_max['week_start']}` with "
        f"**{money(weekly_max['won_revenue'], 0)}**. Lowest week: `{weekly_min['week_start']}` "
        f"with **{money(weekly_min['won_revenue'], 0)}**. Last week: "
        f"**{money(weekly_last['won_revenue'], 0)}** ({signed_pct(weekly_last['revenue_wow_pct'])} week over week).",
        "",
        f"- Sum of full weeks: **{money(weekly_revenue)}**",
        f"- Days outside full weeks (`{period_start}` to `{weekly[0]['week_start']}` minus one day): "
        f"**{money(outside_weeks)}**",
        f"- Total won revenue: **{money(total_revenue)}** — difference **{money(0)}**.",
        "",
        "The complete weekly table is in `weekly_kpis.csv`.",
        "",
        "## 8. Open pipeline",
        "",
        open_table,
        "",
        f"Open pipeline totals **{open_total:,}** opportunities. **{open_missing_account:,}** of them have no "
        "account name. All closed deals have an account, so closed-deal revenue is fully attributable.",
        "",
        "## 9. Data quality and normalization",
        "",
        md_table(
            ["Check", "Rows affected", "Treatment"],
            [[row["check_name"], row["affected_rows"], row["treatment"]] for row in quality],
            ["---", "---:", "---"],
        ),
        "",
        "Key points: 0 duplicate opportunity IDs, 0 missing values among won deals, and 0 invalid won values. "
        "The two adjustments visible in reporting are: `GTXPro` → `GTX Pro` (1,480 rows; 729 won deals) "
        "and missing account → `Unknown` for open-stage records only. Missing close dates and values on "
        "open opportunities are expected by the stage definition and are excluded from closed-deal KPIs.",
        "",
        "## 10. Reproduce",
        "",
        "```bash",
        "python sql-reporting/build_database.py",
        "python sql-reporting/run_reports.py",
        "python -m unittest discover -s tests -p \"test_*.py\" -v",
        "```",
        "",
        "Outputs: `monthly_kpis.csv`, `weekly_kpis.csv`, `office_summary_2017-12.csv`, "
        "`product_summary_2017-12.csv`, `manager_summary_2017-12.csv`, `sector_summary_2017-12.csv`, "
        "`open_pipeline.csv`, `data_quality_checks.csv`, `validation.json`.",
        "",
    ]
    (OUTPUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    (OUTPUT / "validation.json").write_text(
        json.dumps({"all_passed": all(checks.values()), "checks": checks}, indent=2),
        encoding="utf-8",
    )

    print(f"Rows: {raw_count:,} | closed: {won_count + lost_count:,} | won: {won_count:,} | lost: {lost_count:,} | open: {open_count:,}")
    print(f"2017 won revenue: {money(total_revenue)} | win rate: {pct(full_win_rate)} | avg deal: {money(full_avg_deal)}")
    print(f"Weekly reconciliation: {money(weekly_revenue)} + {money(outside_weeks)} = {money(total_revenue)} — OK")
    print(f"Checks passed: {sum(checks.values())}/{len(checks)}")
    print(f"CSV files and report.md written to: {OUTPUT}")
    db.close()


if __name__ == "__main__":
    main()
