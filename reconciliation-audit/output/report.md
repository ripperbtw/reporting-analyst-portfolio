# Payment Reconciliation & Data Quality Audit

**Synthetic case study · January–March 2026 · SQLite**

## Executive summary

- **732 order-level keys** were reconciled across the provider export and the internal billing ledger.
- **654** orders matched exactly; another **30** had only a one-day timing difference inside the agreed tolerance. Overall clean rate: **93.4%**.
- **48 orders (6.6%)** need investigation.
- After removing repeated provider rows and choosing the primary record per business order, provider net receipts are **$876,162.01** versus internal booked payments of **$869,662.30** — a **$6,499.71 net provider excess**.
- The **estimated correction exposure is $33,724.55**. This is the sum of absolute exposures by issue, not a profit figure: missing receipts in the two systems and over/under-postings run in opposite directions.

The raw export difference is larger: **$17,957.51** (provider raw $890,646.44 vs internal raw $872,688.93). Much of it is representational rather than economic: the provider file contains exact duplicate rows and extra captures, while the billing ledger contains duplicate postings.

## Why the numbers do not reconcile

| Driver | Orders | Estimated exposure (USD) | Finding / action |
|---|---:|---:|---|
| Provider export duplicates | 12 | $11,793.63 | The same `provider_txn_id` appears more than once with identical values. Remove extra export rows before using provider totals. |
| Duplicate provider captures | 4 | $2,690.80 | One order has two distinct capture IDs. The earliest capture is primary; review the extra capture for void/refund. |
| Duplicate internal postings | 3 | $3,026.63 | One invoice/order was posted more than once under distinct billing-entry IDs. Reverse the extra entry. |
| Unapplied provider receipts | 7 | $11,325.42 | Cash exists in the provider file with no internal order. Trace the order, delivery and refund status, then post or refund. |
| Internal receipts without provider cash | 5 | $3,998.74 | The billing ledger says paid, but the provider export has no matching event. Check the bank feed before keeping the paid status. |
| Currency differences | 3 | $677.23 | Same numeric amount booked in another currency: EUR→GBP (2), USD→EUR (1). Confirm settlement currency and revalue/correct. |
| Amount difference equal to processor fee | 5 | $151.12 | The booked amount equals provider gross, not net. The difference equals the stated processing fee, so post the fee and reduce the receivable. |
| Unexplained amount differences | 3 | $60.98 | Three residual differences (net provider minus booked **$1.38** in total). Ask for receipt and invoice evidence; post a correcting journal only after approval. |
| Payment-date differences | 6 | $0.00 | Internal booking is later than capture by **2 days (4 orders), 3 days (1 order), 4 days (1 order)**. 6 of 6 equal the provider settlement date. No amount is missing, but align dates to policy. |

### What looks like a root cause

The largest issues are **duplicate records in the two feeds** and **cash/book differences at period close**, not one generic “unreconciled” bucket. The fee cases are a distinct pattern: `internal.booked_amount = provider.gross_amount` and the difference exactly matches `provider.fee_amount`. That is a process problem — posting gross as net — and can be corrected systematically. The 6 date mismatches add no amount exposure but break cutoff reporting; they should be reviewed separately from monetary exceptions.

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

The two source files contain **0 structural-quality failures** across missing required values, non-positive amounts and provider arithmetic checks (`net_amount = gross_amount - fee_amount` within $0.01). Their row counts are 743 and 728.

**Synthetic data notice:** all customers, orders, invoices and payments are fictional. The exception patterns were intentionally injected so the reconciliation can be tested against a known manifest. FX rates are illustrative, not market data. The scope is payment captures only; refunds, chargebacks, multi-currency settlement accounts and tax are out of scope.

## What to review first

The ranked work queue is in [`output/exception_action_queue.csv`](output/exception_action_queue.csv). The two largest items by estimated exposure are:

- `ORD-2026-000430` — DUPLICATE_INTERNAL_ENTRY, estimated exposure $2,293.97.
- `ORD-2026-090004` — PROVIDER_ONLY, estimated exposure $2,183.16.

## Reproduce

```bash
python reconciliation-audit/src/generate_data.py
python reconciliation-audit/src/run_reconciliation.py
python -m unittest discover -s tests -p "test_*.py" -v
```

The runner rebuilds `output/reconciliation.db` from the committed CSVs, executes every SQL file in `reconciliation-audit/sql/`, and regenerates the evidence CSVs and this report. Database files are not committed.
