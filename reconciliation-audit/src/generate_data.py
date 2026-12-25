"""Generate a deterministic synthetic payment-reconciliation dataset.

The data is entirely fictional.  It is deliberately constructed with a
known, reproducible set of exceptions so the SQL reconciliation can be
tested against an expected outcome.
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
MANIFEST_PATH = PROJECT_ROOT / "data" / "generation_manifest.json"

SEED = 20260331
BASE_ORDERS = 720
START_DATE = date(2026, 1, 5)
DAY_SPAN = 75  # 5 January through 20 March 2026, inclusive
CENT = Decimal("0.01")

ANOMALY_COUNTS = {
    "AMOUNT_MISMATCH_FEE": 5,
    "AMOUNT_MISMATCH_UNEXPLAINED": 3,
    "CURRENCY_MISMATCH": 3,
    "DATE_MISMATCH": 6,
    "MATCHED_TIMING_DIFFERENCE": 30,
    "PROVIDER_EXPORT_DUPLICATE": 12,
    "DUPLICATE_PROVIDER_CAPTURE": 4,
    "DUPLICATE_INTERNAL_ENTRY": 3,
}

PROVIDER_ONLY_COUNT = 7
INTERNAL_ONLY_COUNT = 5

CURRENCY_RANGES_CENTS = {
    "USD": (4_000, 250_000),
    "EUR": (3_500, 220_000),
    "GBP": (3_000, 180_000),
}
CURRENCY_WEIGHTS = {"USD": 0.55, "EUR": 0.30, "GBP": 0.15}
CURRENCY_NEXT = {"USD": "EUR", "EUR": "GBP", "GBP": "USD"}
REGION_BY_CURRENCY = {
    "USD": "North America",
    "EUR": "Europe",
    "GBP": "United Kingdom",
}
METHODS = ["card", "bank_transfer", "wallet"]
METHOD_WEIGHTS = [0.60, 0.25, 0.15]
METHOD_CONFIG = {
    "card": {"rate": Decimal("0.029"), "fixed": Decimal("0.30"), "lag": 2},
    "bank_transfer": {"rate": Decimal("0.012"), "fixed": Decimal("0.20"), "lag": 4},
    "wallet": {"rate": Decimal("0.018"), "fixed": Decimal("0.15"), "lag": 3},
}
FX_RATES = {"USD": Decimal("1.00"), "EUR": Decimal("1.08"), "GBP": Decimal("1.26")}
UNEXPLAINED_DELTAS = [
    Decimal("-19.75"),
    Decimal("27.60"),
    Decimal("-6.30"),
]

PROVIDER_FIELDS = [
    "provider_txn_id",
    "merchant_order_id",
    "captured_date",
    "settlement_date",
    "gross_amount",
    "fee_amount",
    "net_amount",
    "currency",
    "method",
]

INTERNAL_FIELDS = [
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
]


def _money(value: Decimal) -> str:
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _make_billing_record(rng: random.Random, number: int) -> dict:
    currency = rng.choices(list(CURRENCY_WEIGHTS), weights=CURRENCY_WEIGHTS.values(), k=1)[0]
    gross_cents = rng.randint(*CURRENCY_RANGES_CENTS[currency])
    gross = (Decimal(gross_cents) / Decimal(100)).quantize(CENT)
    method = rng.choices(METHODS, weights=METHOD_WEIGHTS, k=1)[0]
    cfg = METHOD_CONFIG[method]
    fee = (gross * cfg["rate"] + cfg["fixed"]).quantize(CENT, rounding=ROUND_HALF_UP)
    net = (gross - fee).quantize(CENT, rounding=ROUND_HALF_UP)
    captured = START_DATE + timedelta(days=rng.randrange(DAY_SPAN))
    invoice_date = captured - timedelta(days=rng.randrange(1, 4))
    settlement = captured + timedelta(days=cfg["lag"])

    provider = {
        "provider_txn_id": f"TXN-2026-{number:06d}",
        "merchant_order_id": f"ORD-2026-{number:06d}",
        "captured_date": captured.isoformat(),
        "settlement_date": settlement.isoformat(),
        "gross_amount": _money(gross),
        "fee_amount": _money(fee),
        "net_amount": _money(net),
        "currency": currency,
        "method": method,
    }
    internal = {
        "billing_entry_id": f"BILL-2026-{number:06d}",
        "invoice_id": f"INV-2026-{number:06d}",
        "order_id": provider["merchant_order_id"],
        "customer_id": f"CUST-{((number * 37) % 120) + 1:04d}",
        "invoice_date": invoice_date.isoformat(),
        "booked_payment_date": captured.isoformat(),
        "booked_amount": provider["net_amount"],
        "currency": currency,
        "region": REGION_BY_CURRENCY[currency],
        "billing_status": "PAID",
    }
    return {"provider": provider, "internal": internal}


def _money_as_decimal(record: dict, key: str) -> Decimal:
    return Decimal(record[key])


def generate(seed: int = SEED) -> dict:
    """Generate CSVs and return the generation manifest."""

    rng = random.Random(seed)
    records = [_make_billing_record(rng, number) for number in range(1, BASE_ORDERS + 1)]

    categories = list(ANOMALY_COUNTS)
    allocation = [
        category
        for category in categories
        for _ in range(ANOMALY_COUNTS[category])
    ]
    rng.shuffle(allocation)
    chosen = rng.sample(range(BASE_ORDERS), len(allocation))
    assigned: dict[int, str] = dict(zip(chosen, allocation))

    provider_rows = [deepcopy(record["provider"]) for record in records]
    internal_rows = [deepcopy(record["internal"]) for record in records]

    extra_provider_number = 800_001
    extra_internal_number = 800_001
    unexplained_i = 0
    extra_examples: list[dict] = []

    for index, category in sorted(assigned.items()):
        provider = provider_rows[index]
        internal = internal_rows[index]

        if category == "PROVIDER_EXPORT_DUPLICATE":
            provider_rows.append(deepcopy(provider))
            extra_examples.append({"order_id": provider["merchant_order_id"], "type": category})
        elif category == "DUPLICATE_PROVIDER_CAPTURE":
            extra = deepcopy(provider)
            extra["provider_txn_id"] = f"TXN-2026-{extra_provider_number:06d}"
            extra_provider_number += 1
            provider_rows.append(extra)
            extra_examples.append({"order_id": provider["merchant_order_id"], "type": category})
        elif category == "DUPLICATE_INTERNAL_ENTRY":
            extra = deepcopy(internal)
            extra["billing_entry_id"] = f"BILL-2026-{extra_internal_number:06d}"
            extra_internal_number += 1
            internal_rows.append(extra)
            extra_examples.append({"order_id": provider["merchant_order_id"], "type": category})
        elif category == "CURRENCY_MISMATCH":
            internal["currency"] = CURRENCY_NEXT[internal["currency"]]
        elif category == "AMOUNT_MISMATCH_FEE":
            internal["booked_amount"] = provider["gross_amount"]
        elif category == "AMOUNT_MISMATCH_UNEXPLAINED":
            adjusted = _money_as_decimal(internal, "booked_amount") + UNEXPLAINED_DELTAS[unexplained_i]
            unexplained_i += 1
            internal["booked_amount"] = _money(adjusted)
        elif category == "DATE_MISMATCH":
            internal["booked_payment_date"] = provider["settlement_date"]
        elif category == "MATCHED_TIMING_DIFFERENCE":
            captured = date.fromisoformat(provider["captured_date"])
            internal["booked_payment_date"] = (captured + timedelta(days=1)).isoformat()
        else:  # pragma: no cover - guard against an unhandled generated category
            raise AssertionError(category)

    # Additional provider records have no internal invoice: they should be
    # investigated as cash received without a matching billing entry.
    for offset in range(1, PROVIDER_ONLY_COUNT + 1):
        record = _make_billing_record(rng, 90_000 + offset)["provider"]
        record["merchant_order_id"] = f"ORD-2026-{90_000 + offset:06d}"
        provider_rows.append(record)

    # Additional internal paid records have no provider event: they should be
    # investigated as booked receipts without supporting settlement cash.
    for offset in range(1, INTERNAL_ONLY_COUNT + 1):
        record = _make_billing_record(rng, 91_000 + offset)["internal"]
        record["order_id"] = f"ORD-2026-{91_000 + offset:06d}"
        internal_rows.append(record)

    # Sorting makes the later duplicate rows non-adjacent while keeping the
    # output deterministic.  Duplicate exports remain exactly identical rows.
    provider_rows.sort(key=lambda row: (row["captured_date"], row["provider_txn_id"], row["method"]))
    internal_rows.sort(key=lambda row: (row["invoice_date"], row["order_id"], row["billing_entry_id"]))

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    _write_csv(RAW_DIR / "payments_provider.csv", PROVIDER_FIELDS, provider_rows)
    _write_csv(RAW_DIR / "internal_billing.csv", INTERNAL_FIELDS, internal_rows)
    _write_csv(
        RAW_DIR / "fx_rates.csv",
        ["currency", "rate_to_usd", "rate_date"],
        [
            {"currency": currency, "rate_to_usd": f"{rate:.4f}", "rate_date": "2026-03-31"}
            for currency, rate in FX_RATES.items()
        ],
    )

    assignment_counts = Counter(assigned.values())
    expected_status_counts = {
        "AMOUNT_MISMATCH_FEE": assignment_counts["AMOUNT_MISMATCH_FEE"],
        "AMOUNT_MISMATCH_UNEXPLAINED": assignment_counts["AMOUNT_MISMATCH_UNEXPLAINED"],
        "CURRENCY_MISMATCH": assignment_counts["CURRENCY_MISMATCH"],
        "DATE_MISMATCH": assignment_counts["DATE_MISMATCH"],
        "MATCHED_TIMING_DIFFERENCE": assignment_counts["MATCHED_TIMING_DIFFERENCE"],
        "PROVIDER_EXPORT_DUPLICATE": assignment_counts["PROVIDER_EXPORT_DUPLICATE"],
        "DUPLICATE_PROVIDER_CAPTURE": assignment_counts["DUPLICATE_PROVIDER_CAPTURE"],
        "DUPLICATE_INTERNAL_ENTRY": assignment_counts["DUPLICATE_INTERNAL_ENTRY"],
        "PROVIDER_ONLY": PROVIDER_ONLY_COUNT,
        "INTERNAL_ONLY": INTERNAL_ONLY_COUNT,
        "MATCHED": BASE_ORDERS - len(allocation),
    }
    manifest = {
        "description": "Deterministic synthetic payment reconciliation dataset. All names and amounts are fictional.",
        "seed": seed,
        "period": {"from": START_DATE.isoformat(), "to": "2026-03-31"},
        "rows": {
            "payments_provider": len(provider_rows),
            "internal_billing": len(internal_rows),
            "fx_rates": len(FX_RATES),
        },
        "base_orders": BASE_ORDERS,
        "business_order_count": len(
            {row["merchant_order_id"] for row in provider_rows}
            | {row["order_id"] for row in internal_rows}
        ),
        "expected_status_counts": expected_status_counts,
        "anomaly_examples": extra_examples[:12],
        "notes": [
            "DATASET IS SYNTHETIC: no customer, invoice, or payment data is real.",
            "FX rates are illustrative period-end policy rates, not market quotes.",
            "Provider net_amount equals gross_amount minus fee_amount for every normal record.",
            "Dates differing by one calendar day are within the stated reconciliation tolerance.",
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    result = generate()
    print(json.dumps(result["rows"], indent=2))
    print("Expected statuses:", json.dumps(result["expected_status_counts"], indent=2))
