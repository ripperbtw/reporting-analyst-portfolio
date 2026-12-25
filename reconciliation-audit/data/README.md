# Data notes — synthetic payment reconciliation

This directory contains **fictional** data created for a public portfolio
project. It does not describe any real merchant, customer, invoice or payment.
The generator is deterministic (`seed = 20260331`) so every run reproduces the
same data and the same exception counts.

## Files

### `raw/payments_provider.csv`

Grain: a payment-provider export line. Exact export duplicates intentionally
remain in the file.

| Column | Notes |
|---|---|
| `provider_txn_id` | Provider event identifier. Repeats mark an exact export duplicate. |
| `merchant_order_id` | Merchant order key; joins to `internal_billing.order_id`. |
| `captured_date` | Date the provider captured the payment. |
| `settlement_date` | Date the provider recorded settlement. |
| `gross_amount` | Amount charged before the provider fee. |
| `fee_amount` | Provider processing fee. |
| `net_amount` | Expected provider settlement; normally `gross_amount − fee_amount`. |
| `currency` | ISO currency code: USD, EUR or GBP. |
| `method` | `card`, `bank_transfer` or `wallet`. |

### `raw/internal_billing.csv`

Grain: an internal billing entry. There are 728 rows, including three distinct
billing-entry IDs that post the same order twice.

| Column | Notes |
|---|---|
| `billing_entry_id` | Internal entry identifier. |
| `invoice_id` | Invoice identifier. |
| `order_id` | Order key; joins to `merchant_order_id`. |
| `customer_id` | Synthetic customer key. |
| `invoice_date` | Invoice issue date. |
| `booked_payment_date` | Date finance booked the payment. |
| `booked_amount` | Internal cash amount recorded for the order. |
| `currency` | Ledger currency. |
| `region` | Synthetic reporting region. |
| `billing_status` | Always `PAID` in this generated sample. |

### `raw/fx_rates.csv`

One illustrative rate per currency (`USD`, `EUR`, `GBP`) to express amounts in
USD. The rates are fixed for the exercise; they are not live market quotes.

## Why the files do not tie

The generator starts with 720 ordinary orders, then assigns non-overlapping
anomaly categories and adds records on only one side. Counts are recorded in
[`generation_manifest.json`](generation_manifest.json). The seeded result is:

- 12 repeated provider export rows (exact duplicate transaction ID);
- 4 extra provider captures on an existing order with a distinct capture ID;
- 3 duplicate internal billing entries for an existing order;
- 7 provider-only receipts and 5 internal-only paid orders;
- 5 cases where internal booked equals provider gross (fee not deducted);
- 3 residual amount differences;
- 3 currency mismatches, 6 material date mismatches and 30 one-day timing
  differences that stay inside tolerance.

The provider raw file has 743 rows and the internal raw file has 728. The final
reconciliation view returns one row per order: 732 keys.

## Rebuild

From the repository root:

```bash
python reconciliation-audit/src/generate_data.py
python reconciliation-audit/src/run_reconciliation.py
```
