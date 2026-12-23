"""Загружает synthetic CSV в SQLite и применяет schema.sql.

Запуск:
    python sql-reporting/build_database.py
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_DIR = ROOT / "data"
DB_PATH = HERE / "reporting.db"


def nullable_number(value: str) -> float | int | None:
    if value is None or value == "":
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def nullable_date(value: str) -> str | None:
    return value if value else None


def load_orders(db: sqlite3.Connection) -> int:
    columns = [
        "order_id", "order_date", "customer_id", "region", "channel", "manager",
        "category", "product", "quantity", "unit_price", "discount_pct", "status",
        "ship_date", "delivery_date",
    ]
    placeholders = ", ".join(["?"] * len(columns))
    with (DATA_DIR / "orders.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    payload = []
    for row in rows:
        payload.append(
            [
                row["order_id"],
                row["order_date"],
                row["customer_id"],
                row["region"] or None,
                row["channel"],
                row["manager"] or None,
                row["category"],
                row["product"],
                nullable_number(row["quantity"]),
                nullable_number(row["unit_price"]),
                nullable_number(row["discount_pct"]),
                row["status"],
                nullable_date(row["ship_date"]),
                nullable_date(row["delivery_date"]),
            ]
        )
    db.executemany(
        f"INSERT INTO orders_raw ({', '.join(columns)}) VALUES ({placeholders})",
        payload,
    )
    return len(payload)


def load_targets(db: sqlite3.Connection) -> int:
    with (DATA_DIR / "targets.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    db.executemany(
        "INSERT INTO targets (month_code, manager, revenue_target) VALUES (?, ?, ?)",
        [(r["month_code"], r["manager"], float(r["revenue_target"])) for r in rows],
    )
    return len(rows)


def build_database(db_path: Path = DB_PATH) -> sqlite3.Connection:
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(db_path)
    db.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    load_orders(db)
    load_targets(db)
    db.commit()
    return db


def main() -> None:
    db = build_database()
    try:
        raw = db.execute("SELECT COUNT(*) FROM orders_raw").fetchone()[0]
        clean = db.execute("SELECT COUNT(*) FROM v_orders_clean").fetchone()[0]
        targets = db.execute("SELECT COUNT(*) FROM targets").fetchone()[0]
        revenue = db.execute(
            "SELECT SUM(order_amount) FROM v_orders_clean WHERE status = 'Доставлен'"
        ).fetchone()[0]
        print(f"База создана: {DB_PATH}")
        print(f"orders_raw: {raw} строк; targets: {targets} строк")
        print(f"v_orders_clean: {clean} строк; признанная выручка: {revenue:,.2f} ₽")
        print(f"Исключено из KPI: {raw - clean} строк")
    finally:
        db.close()


if __name__ == "__main__":
    main()
