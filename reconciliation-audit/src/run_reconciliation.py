"""Run the reconciliation SQL, export the evidence and write the report."""

from __future__ import annotations

import csv
import json
import sqlite3
from collections import Counter
from pathlib import Path

from build_reconciliation_database import build_database


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = PROJECT_ROOT / "sql"
OUTPUT_DIR = PROJECT_ROOT / "output"
MANIFEST_PATH = PROJECT_ROOT / "data" / "generation_manifest.json"

QUERIES = [
    ("data_quality_profile", "01_data_quality_profile.sql"),
    ("missing_records", "02_missing_records.sql"),
    ("duplicate_checks", "03_duplicate_checks.sql"),
    ("amount_mismatches", "04_amount_mismatches.sql"),
    ("currency_date_exceptions", "05_currency_and_date_checks.sql"),
    ("record_status", "06_record_status.sql"),
    ("financial_exposure", "07_financial_exposure.sql"),
    ("exception_action_queue", "08_exception_action_queue.sql"),
]


def query_rows(conn: sqlite3.Connection, filename: str) -> tuple[list[str], list[dict]]:
    cursor = conn.execute((SQL_DIR / filename).read_text(encoding="utf-8"))
    columns = [description[0] for description in cursor.description]
    return columns, [dict(row) for row in cursor.fetchall()]


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _money(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"${value:,.2f}"


def _pct(value: float) -> str:
    return f"{value:.1f}%"


def collect_metrics(conn: sqlite3.Connection, outputs: dict[str, list[dict]]) -> dict:
    orders = conn.execute("SELECT COUNT(*) FROM v_reconciliation_results").fetchone()[0]
    flagged = conn.execute("SELECT COALESCE(SUM(requires_review), 0) FROM v_reconciliation_results").fetchone()[0]
    exposure = conn.execute("SELECT ROUND(COALESCE(SUM(estimated_exposure_usd), 0), 2) FROM v_reconciliation_results").fetchone()[0]
    provider_total = conn.execute(
        "SELECT ROUND(SUM(ROUND(p.net_amount * fx.rate_to_usd, 2)), 2) "
        "FROM v_provider_primary p JOIN fx_rates fx ON fx.currency = p.currency"
    ).fetchone()[0]
    internal_total = conn.execute(
        "SELECT ROUND(SUM(ROUND(b.booked_amount * fx.rate_to_usd, 2)), 2) "
        "FROM v_internal_primary b JOIN fx_rates fx ON fx.currency = b.currency"
    ).fetchone()[0]
    raw_provider_total = conn.execute(
        "SELECT ROUND(SUM(ROUND(p.net_amount * fx.rate_to_usd, 2)), 2) "
        "FROM payments_provider p JOIN fx_rates fx ON fx.currency = p.currency"
    ).fetchone()[0]
    raw_internal_total = conn.execute(
        "SELECT ROUND(SUM(ROUND(b.booked_amount * fx.rate_to_usd, 2)), 2) "
        "FROM internal_billing b JOIN fx_rates fx ON fx.currency = b.currency"
    ).fetchone()[0]
    status_counts = Counter(row["reconciliation_status"] for row in outputs["record_status"])
    status_exposure = {
        row["reconciliation_status"]: round(row["estimated_exposure_usd"], 2)
        for row in outputs["financial_exposure"]
    }
    status_review = {
        row["reconciliation_status"]: int(row["orders_requiring_review"])
        for row in outputs["financial_exposure"]
    }
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    expected = manifest["expected_status_counts"]
    if dict(status_counts) != expected:
        raise AssertionError(
            "Reconciliation status counts do not match the generated anomaly manifest.\n"
            f"Actual:   {dict(status_counts)}\nExpected: {expected}"
        )

    profile = {row["source"]: row for row in outputs["data_quality_profile"]}
    provider_raw_rows = int(profile["PAYMENTS_PROVIDER"]["rows"])
    internal_raw_rows = int(profile["INTERNAL_BILLING"]["rows"])
    currency_pairs = Counter(
        (row["provider_currency"], row["internal_currency"])
        for row in outputs["currency_date_exceptions"]
        if row["check_type"] == "CURRENCY_MISMATCH"
    )
    date_lags = Counter(
        int(row["date_difference_days"])
        for row in outputs["currency_date_exceptions"]
        if row["check_type"] == "DATE_MISMATCH"
    )
    date_equals_settlement = sum(
        int(row["booked_equals_settlement_date"])
        for row in outputs["currency_date_exceptions"]
        if row["check_type"] == "DATE_MISMATCH"
    )
    unexplained_signed = conn.execute(
        "SELECT ROUND(COALESCE(SUM(amount_difference_usd), 0), 2) "
        "FROM v_reconciliation_results "
        "WHERE reconciliation_status = 'AMOUNT_MISMATCH_UNEXPLAINED'"
    ).fetchone()[0]
    top_items = [
        {
            "order_id": row["order_id"],
            "status": row["reconciliation_status"],
            "exposure_usd": row["estimated_exposure_usd"],
        }
        for row in outputs["exception_action_queue"][:2]
    ]
    source_quality = {
        row["source"]: {
            "missing_required_values": int(row["rows_with_missing_required_fields"]),
            "nonpositive_amounts": int(row["nonpositive_amount_rows"]),
            "arithmetic_failures": int(row["arithmetic_failures"]),
            "rows": int(row["rows"]),
        }
        for row in outputs["data_quality_profile"]
    }

    return {
        "scope": "Synthetic payment-capture reconciliation, January-March 2026; USD translation at illustrative period-end rates.",
        "source_rows": {
            "payments_provider_raw": provider_raw_rows,
            "internal_billing_raw": internal_raw_rows,
        },
        "business_order_count": orders,
        "matched_exact": status_counts["MATCHED"],
        "matched_with_1day_timing": status_counts["MATCHED_TIMING_DIFFERENCE"],
        "review_required": int(flagged),
        "review_rate_pct": round(flagged / orders * 100, 1),
        "provider_net_usd_after_ordinary_dedup": provider_total,
        "internal_booked_usd_after_ordinary_dedup": internal_total,
        "net_provider_excess_usd": round(provider_total - internal_total, 2),
        "raw_provider_net_usd": raw_provider_total,
        "raw_internal_booked_usd": raw_internal_total,
        "raw_gap_usd": round(raw_provider_total - raw_internal_total, 2),
        "estimated_exposure_usd": exposure,
        "status_counts": dict(status_counts),
        "status_exposure_usd": status_exposure,
        "status_requires_review": status_review,
        "currency_pairs": [
            {"provider_currency": provider, "internal_currency": internal, "orders": count}
            for (provider, internal), count in sorted(currency_pairs.items())
        ],
        "date_mismatch_lags": [
            {"days_after_capture": days, "orders": count}
            for days, count in sorted(date_lags.items())
        ],
        "date_mismatches_that_equal_settlement_date": date_equals_settlement,
        "unexplained_signed_usd": unexplained_signed,
        "source_quality": source_quality,
        "top_action_items": top_items,
    }


def write_report(metrics: dict) -> None:
    exp = metrics["status_exposure_usd"]
    cnt = metrics["status_counts"]
    review = metrics["review_required"]
    orders = metrics["business_order_count"]
    pass_rate = round((metrics["matched_exact"] + metrics["matched_with_1day_timing"]) / orders * 100, 1)

    provider_rows = metrics["source_rows"]["payments_provider_raw"]
    internal_rows = metrics["source_rows"]["internal_billing_raw"]
    currency_text = ", ".join(
        f"{pair['provider_currency']}→{pair['internal_currency']} ({pair['orders']})"
        for pair in metrics["currency_pairs"]
    )
    lag_text = ", ".join(
        f"{item['days_after_capture']} days ({item['orders']} {'order' if item['orders'] == 1 else 'orders'})"
        for item in metrics["date_mismatch_lags"]
    )
    quality = metrics["source_quality"]
    quality_failures = sum(
        metrics["source_quality"][source]["missing_required_values"]
        + metrics["source_quality"][source]["nonpositive_amounts"]
        + metrics["source_quality"][source]["arithmetic_failures"]
        for source in quality
    )
    top_item_lines = "\n".join(
        f"- `{item['order_id']}` — {item['status']}, estimated exposure {_money(item['exposure_usd'])}."
        for item in metrics["top_action_items"]
    )

    report = f"""# Payment Reconciliation & Data Quality Audit

**Synthetic case study · January–March 2026 · SQLite**

## Executive summary

- **{orders} order-level keys** were reconciled across the provider export and the internal billing ledger.
- **{cnt['MATCHED']}** orders matched exactly; another **{cnt['MATCHED_TIMING_DIFFERENCE']}** had only a one-day timing difference inside the agreed tolerance. Overall clean rate: **{_pct(pass_rate)}**.
- **{review} orders ({_pct(metrics['review_rate_pct'])})** need investigation.
- After removing repeated provider rows and choosing the primary record per business order, provider net receipts are **{_money(metrics['provider_net_usd_after_ordinary_dedup'])}** versus internal booked payments of **{_money(metrics['internal_booked_usd_after_ordinary_dedup'])}** — a **{_money(metrics['net_provider_excess_usd'])} net provider excess**.
- The **estimated correction exposure is {_money(metrics['estimated_exposure_usd'])}**. This is the sum of absolute exposures by issue, not a profit figure: missing receipts in the two systems and over/under-postings run in opposite directions.

The raw export difference is larger: **{_money(metrics['raw_gap_usd'])}** (provider raw {_money(metrics['raw_provider_net_usd'])} vs internal raw {_money(metrics['raw_internal_booked_usd'])}). Much of it is representational rather than economic: the provider file contains exact duplicate rows and extra captures, while the billing ledger contains duplicate postings.

## Why the numbers do not reconcile

| Driver | Orders | Estimated exposure (USD) | Finding / action |
|---|---:|---:|---|
| Provider export duplicates | {cnt['PROVIDER_EXPORT_DUPLICATE']} | {_money(exp['PROVIDER_EXPORT_DUPLICATE'])} | The same `provider_txn_id` appears more than once with identical values. Remove extra export rows before using provider totals. |
| Duplicate provider captures | {cnt['DUPLICATE_PROVIDER_CAPTURE']} | {_money(exp['DUPLICATE_PROVIDER_CAPTURE'])} | One order has two distinct capture IDs. The earliest capture is primary; review the extra capture for void/refund. |
| Duplicate internal postings | {cnt['DUPLICATE_INTERNAL_ENTRY']} | {_money(exp['DUPLICATE_INTERNAL_ENTRY'])} | One invoice/order was posted more than once under distinct billing-entry IDs. Reverse the extra entry. |
| Unapplied provider receipts | {cnt['PROVIDER_ONLY']} | {_money(exp['PROVIDER_ONLY'])} | Cash exists in the provider file with no internal order. Trace the order, delivery and refund status, then post or refund. |
| Internal receipts without provider cash | {cnt['INTERNAL_ONLY']} | {_money(exp['INTERNAL_ONLY'])} | The billing ledger says paid, but the provider export has no matching event. Check the bank feed before keeping the paid status. |
| Currency differences | {cnt['CURRENCY_MISMATCH']} | {_money(exp['CURRENCY_MISMATCH'])} | Same numeric amount booked in another currency: {currency_text}. Confirm settlement currency and revalue/correct. |
| Amount difference equal to processor fee | {cnt['AMOUNT_MISMATCH_FEE']} | {_money(exp['AMOUNT_MISMATCH_FEE'])} | The booked amount equals provider gross, not net. The difference equals the stated processing fee, so post the fee and reduce the receivable. |
| Unexplained amount differences | {cnt['AMOUNT_MISMATCH_UNEXPLAINED']} | {_money(exp['AMOUNT_MISMATCH_UNEXPLAINED'])} | Three residual differences (net provider minus booked **{_money(metrics['unexplained_signed_usd'])}** in total). Ask for receipt and invoice evidence; post a correcting journal only after approval. |
| Payment-date differences | {cnt['DATE_MISMATCH']} | {_money(exp['DATE_MISMATCH'])} | Internal booking is later than capture by **{lag_text}**. {metrics['date_mismatches_that_equal_settlement_date']} of {cnt['DATE_MISMATCH']} equal the provider settlement date. No amount is missing, but align dates to policy. |

### What looks like a root cause

The largest issues are **duplicate records in the two feeds** and **cash/book differences at period close**, not one generic “unreconciled” bucket. The fee cases are a distinct pattern: `internal.booked_amount = provider.gross_amount` and the difference exactly matches `provider.fee_amount`. That is a process problem — posting gross as net — and can be corrected systematically. The {cnt['DATE_MISMATCH']} date mismatches add no amount exposure but break cutoff reporting; they should be reviewed separately from monetary exceptions.

## Reconciliation rules

1. **Grain:** one result per `order_id` across both systems. Provider-only and internally-only orders still receive a row.
2. **Provider export deduplication:** rank rows within the same `provider_txn_id`; keep row 1 for analysis and retain the extra row count and amount as an export quality issue.
3. **Provider capture selection:** after event-ID deduplication, rank distinct captures per `merchant_order_id` by capture date and transaction ID. The earliest is primary; later captures are exceptions.
4. **Internal posting selection:** after export-style deduplication by `billing_entry_id`, rank distinct postings per order by invoice date, billing-entry ID and source row. The primary posting is compared; extra postings are exceptions.
5. **Amount comparison:** compare provider **net** amount with internal **booked** amount. A difference over $0.01 is an exception. Fee treatment is flagged when the booked amount equals provider gross within $0.01.
6. **Currency:** compare the original currency first. USD-equivalent amounts use fixed, illustrative period-end FX rates from `fx_rates.csv` for exposure display only.
7. **Date:** provider `captured_date` versus internal `booked_payment_date`. A one-day difference is accepted as timing tolerance and labelled separately; more than one day is `DATE_MISMATCH`.
8. **Priority:** missing records → provider export duplicates → duplicate captures → duplicate internal entries → currency → amount → date. Priority is a workflow aid; the raw row counts are still shown separately in the evidence.

## Source quality and scope

The two source files contain **{quality_failures} structural-quality failures** across missing required values, non-positive amounts and provider arithmetic checks (`net_amount = gross_amount - fee_amount` within $0.01). Their row counts are {provider_rows} and {internal_rows}.

**Synthetic data notice:** all customers, orders, invoices and payments are fictional. The exception patterns were intentionally injected so the reconciliation can be tested against a known manifest. FX rates are illustrative, not market data. The scope is payment captures only; refunds, chargebacks, multi-currency settlement accounts and tax are out of scope.

## What to review first

The ranked work queue is in [`output/exception_action_queue.csv`](output/exception_action_queue.csv). The two largest items by estimated exposure are:

{top_item_lines}

## Reproduce

```bash
python reconciliation-audit/src/generate_data.py
python reconciliation-audit/src/run_reconciliation.py
python -m unittest discover -s tests -p "test_*.py" -v
```

The runner rebuilds `output/reconciliation.db` from the committed CSVs, executes every SQL file in `reconciliation-audit/sql/`, and regenerates the evidence CSVs and this report. Database files are not committed.
"""

    (OUTPUT_DIR / "report.md").write_text(report, encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = build_database()
    outputs: dict[str, list[dict]] = {}
    try:
        for stem, filename in QUERIES:
            columns, rows = query_rows(conn, filename)
            outputs[stem] = rows
            write_csv(OUTPUT_DIR / f"{stem}.csv", columns, rows)
        metrics = collect_metrics(conn, outputs)
    finally:
        conn.close()

    (OUTPUT_DIR / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    write_report(metrics)
    print("Orders:", metrics["business_order_count"])
    print("Review required:", metrics["review_required"])
    print("Estimated exposure USD:", metrics["estimated_exposure_usd"])


if __name__ == "__main__":
    main()
