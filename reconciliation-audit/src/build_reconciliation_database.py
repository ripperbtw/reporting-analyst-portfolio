"""Load the synthetic reconciliation CSVs into SQLite and build analysis views."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = PROJECT_ROOT / "sql"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_DB = PROJECT_ROOT / "output" / "reconciliation.db"

TABLE_COLUMNS = {
    "payments_provider": [
        "provider_txn_id",
        "merchant_order_id",
        "captured_date",
        "settlement_date",
        "gross_amount",
        "fee_amount",
        "net_amount",
        "currency",
        "method",
    ],
    "internal_billing": [
        "billing_entry_id",
        "invoice_id",
        "order_id",
        "customer_id",
        "invoice_date",
        "booked_payment_date",
        "booked_amount",
        "currency",
        "region",
        "billing_status",
    ],
    "fx_rates": ["currency", "rate_to_usd", "rate_date"],
}

NUMERIC_COLUMNS = {
    "gross_amount",
    "fee_amount",
    "net_amount",
    "booked_amount",
    "rate_to_usd",
}


def _load_csv(conn: sqlite3.Connection, table: str, path: Path) -> int:
    columns = TABLE_COLUMNS[table]
    placeholders = ", ".join("?" for _ in columns)
    quoted_columns = ", ".join(f'"{column}"' for column in columns)
    sql = f'INSERT INTO "{table}" ({quoted_columns}) VALUES ({placeholders})'
    rows: list[tuple] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise ValueError(f"{path.name}: expected columns {columns}, got {reader.fieldnames}")
        for record in reader:
            values = []
            for column in columns:
                raw = record[column]
                values.append(float(raw) if column in NUMERIC_COLUMNS and raw not in ("", None) else raw)
            rows.append(tuple(values))
    conn.executemany(sql, rows)
    return len(rows)


def build_database(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Create a fresh database from the CSV files and return the connection."""

    target = Path(db_path) if db_path is not None else DEFAULT_DB
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()

    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.executescript((SQL_DIR / "00_schema.sql").read_text(encoding="utf-8"))

    counts = {
        "payments_provider": _load_csv(conn, "payments_provider", RAW_DIR / "payments_provider.csv"),
        "internal_billing": _load_csv(conn, "internal_billing", RAW_DIR / "internal_billing.csv"),
        "fx_rates": _load_csv(conn, "fx_rates", RAW_DIR / "fx_rates.csv"),
    }
    conn.executescript((SQL_DIR / "00_views.sql").read_text(encoding="utf-8"))
    conn.commit()
    print("Loaded rows:", counts)
    return conn


if __name__ == "__main__":
    connection = build_database()
    try:
        row = connection.execute(
            "SELECT COUNT(*) AS orders, SUM(requires_review) AS flagged, "
            "ROUND(SUM(estimated_exposure_usd), 2) AS exposure FROM v_reconciliation_results"
        ).fetchone()
        print(dict(row))
    finally:
        connection.close()
