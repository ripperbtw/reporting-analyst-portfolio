# Project 03 — Payment Reconciliation & Data Quality Audit

**SQL · Python · SQLite · synthetic data**

An independent SQL and Python case study that compares a fictional merchant's
payment-provider export with its internal billing ledger, explains the gaps,
and turns the exceptions into a ranked review queue.

**Quick navigation:** [Scorecard](#visual-preview) · [Executive audit report](output/report.md) · [Exception action queue](output/exception_action_queue.csv) · [SQL logic](sql/00_views.sql) · [Python scripts](src/) · [Output files](#output-files) · [Methodology](#methodology) · [Tests](#tests) · [Portfolio overview](../README.md)

## Project Overview

Finance needs to close the period with confidence. This project reconciles two
payment records for the same fictional business: the provider's settlement
export and the internal billing ledger. Rather than reporting a single
unexplained difference, it assigns every order a status, quantifies the
financial exposure and says what to review next.

The entire analysis runs locally on SQLite. The 743-row provider export and
728-row internal ledger produce **732 order-level keys**. Raw row counts are
not expected to match because the files have different grains, duplicates and
records that exist on only one side.

## Business Problem

Which orders do not agree, what kind of problem is each one, how much is at
stake, and what should an analyst or operations owner check next?

The project deliberately compares **provider net settlement amount** with
**internally booked payment amount**. Provider gross and fee are retained so
that fee-related differences can be diagnosed instead of being lumped into an
“unexplained amount gap”. The output is an audit trail and a work queue, not
just a list of mismatched rows.

## Visual Preview

![Royal-blue payment reconciliation scorecard with 732 orders, 48 exceptions, $33,724.55 estimated exposure and a ranked bar chart of exception types](dashboard-preview.png)

*One-page reconciliation scorecard generated from the checked-in metrics.*

Read the reasoning in the [executive audit report](output/report.md), or go
straight to the [ranked action queue](output/exception_action_queue.csv).

## Dataset and Scope

All data is synthetic, deterministic and generated locally by
[`src/generate_data.py`](src/generate_data.py). No real customer, invoice or
payment information is used. The seed and expected anomaly counts are in
[`data/generation_manifest.json`](data/generation_manifest.json); field notes
are in [`data/README.md`](data/README.md).

| File | Grain | Rows |
|---|---|---:|
| [`data/raw/payments_provider.csv`](data/raw/payments_provider.csv) | provider payment event (duplicates deliberately retained) | 743 |
| [`data/raw/internal_billing.csv`](data/raw/internal_billing.csv) | internal billing entry (duplicate postings deliberately retained) | 728 |
| [`data/raw/fx_rates.csv`](data/raw/fx_rates.csv) | currency → illustrative USD rate | 3 |

**Period:** January–March 2026 payment captures; USD equivalents use fixed,
illustrative period-end FX rates dated 2026-03-31. **Scope:** payment captures
only. Refunds, chargebacks, multi-currency settlement accounts and tax are out
of scope.

## Methodology

The reusable logic lives in SQL views in [`sql/00_views.sql`](sql/00_views.sql);
eight analysis files in [`sql/`](sql/) follow the workflow from source profile
to action queue.

1. **Profile the sources** — row counts, distinct keys, date coverage, missing
   required fields, non-positive amounts and provider arithmetic checks.
2. **Find records missing on either side** — provider cash without an internal
   order, and internal paid invoices without provider evidence.
3. **Find duplicates** — repeated `provider_txn_id` export rows, distinct
   captures for one order after event-ID deduplication, and multiple billing
   entries for one order.
4. **Check amounts** — compare provider net with booked amount; identify the
   fee pattern where booked equals provider gross.
5. **Check currency and dates** — compare original currencies, translate for
   exposure display only, and apply a one-day tolerance between provider
   capture date and internal booked-payment date.
6. **Assign a per-order status** — missing → export duplicate → duplicate
   capture → duplicate internal posting → currency → amount → date → matched.
7. **Measure the exposure** — absolute value to investigate per exception;
   the total is not a profit or double-entry adjustment.
8. **Build the action queue** — one row per reviewed order, ordered by
   estimated exposure and workflow priority, with a specific next step.

### Reconciliation rules in detail

- **Grain:** one result per `order_id` across both systems. Provider-only and
  internally-only orders still receive a row.
- **Provider export deduplication:** rank rows within the same
  `provider_txn_id`; keep row 1 for analysis and retain the extra row count and
  amount as an export quality issue.
- **Provider capture selection:** after event-ID deduplication, rank distinct
  captures per `merchant_order_id` by capture date and transaction ID. The
  earliest is primary; later captures are exceptions.
- **Internal posting selection:** after export-style deduplication by
  `billing_entry_id`, rank distinct postings per order by invoice date,
  billing-entry ID and source row. The primary posting is compared; extra
  postings are exceptions.
- **Amount comparison:** compare provider net with internal booked amount. A
  difference over $0.01 is an exception. Fee treatment is flagged when the
  booked amount equals provider gross within $0.01.
- **Currency and date:** compare original currency first. A one-day date
  difference is accepted as timing tolerance and labelled separately; more
  than one day is `DATE_MISMATCH`.
- **Priority:** priority is a workflow aid; raw row counts are still shown
  separately in the evidence.

## Workflow

```mermaid
flowchart LR
    A["Synthetic inputs<br/>provider 743 rows · billing 728 rows"] --> B["SQL matching<br/>views · joins · window functions"]
    B --> C["Quality checks & exception classification<br/>missing · duplicates · amount · currency · date"]
    C --> D["Financial exposure<br/>USD at illustrative policy FX"]
    C --> E["Ranked action queue<br/>48 orders · next action"]
    classDef data fill:#EFF6FF,stroke:#1D4ED8,color:#1E3A8A,stroke-width:1.5px;
    classDef stage fill:#FFFFFF,stroke:#1D4ED8,color:#1E3A8A,stroke-width:1.5px;
    classDef finish fill:#1D4ED8,stroke:#1E3A8A,color:#FFFFFF,stroke-width:1.5px;
    class A data;
    class B,C stage;
    class D,E finish;
    linkStyle default stroke:#1D4ED8,stroke-width:1.5px;
```

## Key Results

| Measure | Result |
|---|---:|
| Business orders reconciled | **732** |
| Exact matches | **654** |
| One-day timing differences within tolerance | **30** |
| Orders requiring review | **48 (6.6%)** |
| Net provider excess after ordinary deduplication | **$6,499.71** |
| Estimated correction exposure (absolute) | **$33,724.55** |

### What drives the gap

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

The three largest items to review are a duplicate internal entry
(`ORD-2026-000430`, $2,293.97), an unapplied provider receipt
(`ORD-2026-090004`, $2,183.16), and another unapplied receipt
(`ORD-2026-090003`, $2,137.42). See
[`output/exception_action_queue.csv`](output/exception_action_queue.csv) for
all 48 rows and the recommended action.

## Data Quality and Validation

- **Source structure:** both raw files contain **0** missing required values,
  **0** non-positive amounts and **0** provider arithmetic failures
  (`net_amount = gross_amount − fee_amount` within $0.01). Their row counts
  are 743 and 728.
- **Injected exceptions:** the deterministic data generator records expected
  counts for every status in [`data/generation_manifest.json`](data/generation_manifest.json).
  The runner stops if actual status counts do not match that manifest.
- **Evidence tables:** [`output/data_quality_profile.csv`](output/data_quality_profile.csv),
  [`output/duplicate_checks.csv`](output/duplicate_checks.csv),
  [`output/amount_mismatches.csv`](output/amount_mismatches.csv) and
  [`output/currency_date_exceptions.csv`](output/currency_date_exceptions.csv)
  keep each issue type separate for review.
- **Automated checks:** **11** tests in [`tests/test_reconciliation.py`](../tests/test_reconciliation.py)
  verify the manifest, duplicate rules, fee-pattern separation, currency/date
  checks, unique grain, totals and the completeness of the action queue. The
  SQL analysis and validation are reproducible with the commands below.

## Output Files

| File | Purpose |
|---|---|
| [`dashboard-preview.png`](dashboard-preview.png) | One-page reconciliation scorecard |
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

### Repository layout

```text
reconciliation-audit/
├── data/                 # synthetic raw CSVs, manifest and field notes
├── sql/                  # schema, reusable views and the 8 analysis steps
├── src/                  # generator, SQLite builder, runner and preview renderer
├── output/               # checked-in reports, metrics and evidence CSVs
├── dashboard-preview.png # one-page scorecard
└── README.md
```

The SQLite database generated during a run is ignored by Git. The report and
evidence CSVs are checked in so the result can be inspected without a rebuild.

## How to Run

From the repository root:

```bash
python -m pip install -r requirements.txt
python reconciliation-audit/src/generate_data.py
python reconciliation-audit/src/run_reconciliation.py
python reconciliation-audit/src/render_dashboard.py
```

`generate_data.py` recreates the deterministic synthetic CSVs from seed; skip
it if you only want to analyse the committed inputs. `run_reconciliation.py`
rebuilds `output/reconciliation.db` from the committed CSVs, executes the eight
analysis files in order, checks the result against the generation manifest,
and writes the evidence CSVs, report and metrics. `render_dashboard.py` reads
`output/metrics.json` and renders the scorecard with Pillow. The database file
is generated locally and ignored by Git.

## Tests

From the repository root:

```bash
python -m unittest tests.test_reconciliation -v
```

The **11 reconciliation tests** cover source counts, the injected exception
manifest, duplicate detection, fee-pattern separation, currency/date checks,
unique business grain, financial totals and action-queue completeness. The
full portfolio suite has **31 tests**; see
[Reproducibility](../README.md#reproducibility).

## Limitations

- This is a **synthetic** portfolio project; revenue and customer names are
  fictional. Exception patterns were intentionally injected so the
  reconciliation can be tested against a known manifest. Results were not
  copied from a real employer or another public repository.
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
- The estimated correction exposure is an absolute portfolio measure, not a
  net profit figure or an accounting journal entry. Missing receipts and
  over/under-postings can point in opposite directions.

## License and Data Sources

- **Data:** original synthetic payment data generated by
  [`src/generate_data.py`](src/generate_data.py); no third-party records or
  external customer data. The data is released with the repository's MIT terms.
  Field definitions and generation notes are in [`data/README.md`](data/README.md).
- **Code and documentation:** MIT; see [`../LICENSE`](../LICENSE).
- **FX rates:** fixed illustrative values in
  [`data/raw/fx_rates.csv`](data/raw/fx_rates.csv), not live market quotes.
