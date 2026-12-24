"""Export the SQL reporting view for the Power BI semantic model.

Run from any directory:
    python sql-reporting/export_bi_data.py

The SQLite database is rebuilt from the raw Kaggle files first, then the closed
deals from v_opportunities are written to bi/data/opportunities.csv.
The Power BI model's DataFolder parameter is pointed at this checkout too.
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from build_database import build_database
from bi.set_data_folder import set_data_folder

HERE = Path(__file__).resolve().parent
BI_DATA = HERE / "bi" / "data"
OUT = BI_DATA / "opportunities.csv"


def main() -> None:
    BI_DATA.mkdir(parents=True, exist_ok=True)
    db = build_database()
    db.row_factory = sqlite3.Row
    try:
        rows = db.execute(
            """
            SELECT
                v.opportunity_id,
                v.close_date,
                v.close_month,
                v.regional_office,
                v.manager,
                v.product,
                v.account,
                a.sector,
                v.deal_stage,
                v.close_value,
                v.won_revenue,
                CASE WHEN v.deal_stage = 'Won' THEN 1 ELSE 0 END AS won_deal,
                CASE WHEN v.deal_stage = 'Lost' THEN 1 ELSE 0 END AS lost_deal,
                v.cycle_days
            FROM v_opportunities AS v
            LEFT JOIN accounts AS a ON a.account = v.account_raw
            WHERE v.deal_stage IN ('Won', 'Lost') AND v.close_date IS NOT NULL
            ORDER BY v.close_date, v.opportunity_id
            """
        ).fetchall()
    finally:
        db.close()

    columns = list(rows[0].keys())
    with OUT.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows([dict(row) for row in rows])

    print(f"Wrote {len(rows):,} closed opportunities to {OUT}")
    print(f"Rows: {len(rows):,}; columns: {len(columns)}")
    folder = set_data_folder()
    print(f"Power BI DataFolder -> {folder}")


if __name__ == "__main__":
    main()
