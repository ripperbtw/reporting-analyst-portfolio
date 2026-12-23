"""Load the Kaggle CRM Sales Opportunities CSVs into SQLite.

Run from any directory:
    python sql-reporting/build_database.py
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW = ROOT / "data" / "raw"
DB_PATH = HERE / "reporting.db"


def read_rows(filename: str) -> list[dict]:
    with (RAW / filename).open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def nullable(value: str | None) -> str | None:
    return value if value not in (None, "") else None


def nullable_float(value: str | None) -> float | None:
    return float(value) if value not in (None, "") else None


def nullable_int(value: str | None) -> int | None:
    return int(float(value)) if value not in (None, "") else None


def load_data(db: sqlite3.Connection) -> dict[str, int]:
    counts: dict[str, int] = {}

    accounts = []
    for row in read_rows("accounts.csv"):
        accounts.append(
            (
                row["account"],
                nullable(row["sector"]),
                nullable_int(row["year_established"]),
                nullable_float(row["revenue"]),
                nullable_int(row["employees"]),
                nullable(row["office_location"]),
                nullable(row["subsidiary_of"]),
            )
        )
    db.executemany(
        "INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?, ?)", accounts
    )
    counts["accounts"] = len(accounts)

    products = [
        (row["product"], nullable(row["series"]), nullable_float(row["sales_price"]))
        for row in read_rows("products.csv")
    ]
    db.executemany("INSERT INTO products VALUES (?, ?, ?)", products)
    counts["products"] = len(products)

    teams = [
        (row["sales_agent"], nullable(row["manager"]), nullable(row["regional_office"]))
        for row in read_rows("sales_teams.csv")
    ]
    db.executemany("INSERT INTO sales_teams VALUES (?, ?, ?)", teams)
    counts["sales_teams"] = len(teams)

    pipeline = [
        (
            row["opportunity_id"],
            nullable(row["sales_agent"]),
            nullable(row["product"]),
            nullable(row["account"]),
            nullable(row["deal_stage"]),
            nullable(row["engage_date"]),
            nullable(row["close_date"]),
            nullable_float(row["close_value"]),
        )
        for row in read_rows("sales_pipeline.csv")
    ]
    db.executemany(
        "INSERT INTO sales_pipeline VALUES (?, ?, ?, ?, ?, ?, ?, ?)", pipeline
    )
    counts["sales_pipeline"] = len(pipeline)
    db.commit()
    return counts


def build_database(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(db_path)
    db.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    load_data(db)
    return db


def main() -> None:
    db = build_database()
    try:
        counts = {
            "opportunities": db.execute("SELECT COUNT(*) FROM sales_pipeline").fetchone()[0],
            "won": db.execute("SELECT COUNT(*) FROM sales_pipeline WHERE deal_stage='Won'").fetchone()[0],
            "lost": db.execute("SELECT COUNT(*) FROM sales_pipeline WHERE deal_stage='Lost'").fetchone()[0],
            "open": db.execute("SELECT COUNT(*) FROM sales_pipeline WHERE deal_stage IN ('Engaging','Prospecting')").fetchone()[0],
        }
        revenue = db.execute(
            "SELECT ROUND(COALESCE(SUM(won_revenue), 0), 2) FROM v_opportunities"
        ).fetchone()[0]
        print(f"Created: {DB_PATH}")
        for key, value in counts.items():
            print(f"{key}: {value}")
        print(f"Won revenue: ${revenue:,.2f}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
