# Payment Reconciliation & Data Quality Audit

![Reconciliation audit scorecard](dashboard-preview.png)

An independent SQL + Python case study that compares a fictional merchant's
payment-provider export with its internal billing ledger, explains the gaps,
and turns the exceptions into a ranked review queue.

## At a glance

| Measure | Result |
|---|---:|
| Business orders reconciled | **732** |
| Exact matches | **654** |
| One-day timing differences within tolerance | **30** |
| Orders requiring review | **48 (6.6%)** |
| Net provider excess after ordinary deduplication | **$6,499.71** |
| Estimated correction exposure (absolute) | **$33,724.55** |

The provider export contains **743 rows** and the internal billing ledger
contains **728 rows**. `743` vs `728` is not the answer: the files have
different grains, duplicate rows, distinct captures for the same order,
duplicate internal postings, and records that exist on only one side.

## The business question

Finance needs to close the period with confidence. Which orders do not agree,
what kind of problem is each one, how much is at stake, and what should an
analyst or operations owner check next?

This project deliberately compares **provider net settlement amount** with
**internally booked payment amount**. Provider gross and fee are retained so
that fee-related differences can be diagnosed rather than lumped into an
“unexplained amount gap”.

## Data

All data is synthetic, deterministic and generated locally by
[`src/generate_data.py`](src/generate_data.py). No real customer, invoice or
payment information is used. The seed and expected anomaly counts are in
[`data/generation_manifest.json`](data/generation_manifest.json); field notes
are in [`data/README.md`](data/README.md).

| File | Grain | Rows |
|---|---|---:|
| `data/raw/payments_provider.csv` | provider payment event (duplicates deliberately retained) | 743 |
| `data/raw/internal_billing.csv` | internal billing entry (duplicate postings deliberately retained) | 728 |
| `data/raw/fx_rates.csv` | currency → illustrative USD rate | 3 |

The exception mix covers exact export duplicates, multiple distinct captures,
duplicate internal postings, one-sided records, processor-fee treatment,
currency mismatch, unexplained amount differences and payment-date delays.

## How the reconciliation works

The logic is in SQL views in [`sql/00_views.sql`](sql/00_views.sql):

1. **Profile the sources** — row counts, distinct keys, date coverage, missing
   required fields, non-positive amounts and provider arithmetic checks.
2. **Find records missing on either side** — provider cash without an internal
   order, and internal paid invoices without provider evidence.
3. **Find duplicates** — repeated `provider_txn_id` export rows, distinct
   captures for one order after event-ID deduplication, and multiple billing
   entries for one order.
4. **Check amounts** — compare provider net with booked amount; identify the
   fee pattern where booked equals provider gross.
5. **Check currency and dates** — compare original currencies, use fixed
   illustrative FX rates for exposure display, and apply a one-day timing
   tolerance to capture date vs internal booked-payment date.
6. **Assign a per-order status** — missing → export duplicate → duplicate
   capture → duplicate internal posting → currency → amount → date → matched.
7. **Measure the exposure** — absolute value to investigate per exception;
   the total is not a profit or double-entry adjustment.
8. **Build the action queue** — one row per reviewed order, ordered by
   estimated exposure and workflow priority, with a specific next step.

### Why the numbers do not reconcile

| Driver | Orders | Exposure | Root-cause signal |
|---|---:|---:|---|
| Exact provider export duplicates | 12 | $11,793.63 | The same transaction ID and values were exported twice. Remove the extra row before aggregating. |
| Unapplied provider receipts | 7 | $11,325.42 | Valid-looking cash captured by the provider has no internal order. This is not a rounding issue. |
| Internal receipts without provider cash | 5 | $3,998.74 | The ledger marks an invoice paid, but the provider file has no matching event. Check the feed before trusting the paid status. |
| Duplicate internal postings | 3 | $3,026.63 | One order/invoice appears under two billing-entry IDs. Reverse the extra posting. |
| Duplicate provider captures | 4 | $2,690.80 | One order has two distinct capture IDs after removing exact export duplicates. Review the extra capture. |
| Currency mismatch | 3 | $677.23 | The same numeric amount was posted in another currency (EUR→GBP twice; USD→EUR once). Confirm settlement currency. |
| Processor fee not deducted in billing | 5 | $151.12 | Booked amount equals provider gross; the difference is exactly the stated fee. Post the fee and reduce the receivable. |
| Other amount differences | 3 | $60.98 | Residual differences with no fee explanation. Evidence is needed before posting an adjustment. |
| Payment-date mismatch | 6 | $0.00 | Internal booking occurred 2–4 days after capture; all six dates equal the provider settlement date, indicating settlement date was used instead of capture date. |

The three largest available records to review are a duplicate internal entry
(`ORD-2026-000430`, $2,293.97), an unapplied provider receipt
(`ORD-2026-090004`, $2,183.16), and another unapplied receipt
(`ORD-2026-090003`, $2,137.42). See
[`output/exception_action_queue.csv`](output/exception_action_queue.csv) for
all 48 rows and the recommended action.

## Outputs

| File | Purpose |
|---|---|
| [`output/report.md`](output/report.md) | Executive summary, findings, rules and limitations |
| [`output/metrics.json`](output/metrics.json) | Headline measures used by the preview |
| [`output/data_quality_profile.csv`](output/data_quality_profile.csv) | Source profile and structural checks |
| [`output/missing_records.csv`](output/missing_records.csv) | Provider-only and internal-only records |
| [`output/duplicate_checks.csv`](output/duplicate_checks.csv) | Three kinds of duplicate issue |
| [`output/amount_mismatches.csv`](output/amount_mismatches.csv) | Amount exceptions and fee diagnosis |
| [`output/currency_date_exceptions.csv`](output/currency_date_exceptions.csv) | Currency and date exceptions |
| [`output/record_status.csv`](output/record_status.csv) | Full per-order reconciliation result (732 rows) |
| [`output/financial_exposure.csv`](output/financial_exposure.csv) | Aggregated counts and exposure by status |
| [`output/exception_action_queue.csv`](output/exception_action_queue.csv) | Ranked review queue with next action |

## Run and test

From the repository root:

```bash
python -m pip install -r requirements.txt
python reconciliation-audit/src/generate_data.py
python reconciliation-audit/src/run_reconciliation.py
python reconciliation-audit/src/render_dashboard.py
python -m unittest discover -s tests -p "test_*.py" -v
```

`run_reconciliation.py` rebuilds `output/reconciliation.db` from the committed
CSVs, runs the eight SQL files in order, checks the result against the
generation manifest, and writes the evidence CSVs, report and metrics. The
SQLite database is generated locally and ignored by Git.

The regression suite verifies source counts, the injected exception manifest,
duplicate detection, fee-pattern separation, currency/date checks, unique
business grain, financial totals and the completeness of the action queue.

## Scope and limitations

- This is a **synthetic** portfolio project; revenue and customer names are
  fictional. Results were not copied from a real employer or another public
  repository.
- Scope is limited to payment captures in January–March 2026. Refunds,
  chargebacks, settlement accounts, tax and multi-entity consolidation are
  deliberately out of scope.
- FX rates are fixed illustrative period-end rates for USD exposure display,
  not a treasury revaluation.
- Structural quality checks are clean (no missing required values, no
  non-positive amounts, provider `gross − fee = net` holds); the reconciliation
  exceptions are business and data-flow problems, not basic schema errors.
- Thresholds (one-day timing tolerance, $0.01 amount tolerance, classification
  priority) are explicit policy choices that a finance team could adjust.

## Project layout

```text
reconciliation-audit/
├── data/                 # synthetic raw CSVs, manifest and field notes
├── sql/                  # schema, reusable views and the 8 analysis steps
├── src/                  # generator, SQLite builder, runner and preview renderer
├── output/               # checked-in reports, metrics and evidence CSVs
├── dashboard-preview.png # one-page scorecard
└── README.md
```
