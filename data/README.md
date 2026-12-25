# Data

## Source

- **Dataset:** CRM + Sales + Opportunities — <https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities>
- **Creator:** Mursaleen Ameer (Kaggle: `innocentmfa`)
- **License:** Apache License 2.0 — full text in [LICENSE-APACHE-2.0.txt](LICENSE-APACHE-2.0.txt)
- **Version / last updated on Kaggle:** version 1, 2024-05-08
- **Retrieved:** 2026-12-24
- **Attribution / changes:** see [NOTICE.md](NOTICE.md)
- **Provenance and SHA-256:** [source.json](source.json)

The Kaggle page describes the data as a **fictional company's CRM**. The five CSVs in `raw/` are stored without modification.

## Raw files

| File | Rows | Fields |
|---|---:|---|
| `raw/sales_pipeline.csv` | 8,800 | `opportunity_id`, `sales_agent`, `product`, `account`, `deal_stage`, `engage_date`, `close_date`, `close_value` |
| `raw/accounts.csv` | 85 | `account`, `sector`, `year_established`, `revenue`, `employees`, `office_location`, `subsidiary_of` |
| `raw/products.csv` | 7 | `product`, `series`, `sales_price` |
| `raw/sales_teams.csv` | 35 | `sales_agent`, `manager`, `regional_office` |
| `raw/data_dictionary.csv` | 21 | `Table`, `Field`, `Description` |

`sales_pipeline.csv` covers four stages:

| Stage | Rows | Meaning |
|---|---:|---|
| Won | 4,238 | Closed deal; positive `close_value` and `close_date` |
| Lost | 2,473 | Closed deal; `close_value = 0` and `close_date` exists |
| Engaging | 1,589 | Open opportunity; no close date or value |
| Prospecting | 500 | Open opportunity; no `engage_date`, close date or value |

The closed-deal reporting period is **2017-03-01 to 2017-12-31** (all closed deals).

## Data quality notes

- **0** duplicate `opportunity_id` values; **0** missing sales agents; **0** missing values among Won deals.
- **1,480** rows use the product label `GTXPro`, which is not in `products.csv`; the reporting layer normalizes it to **`GTX Pro`**. This affects 729 won deals and **$3,510,578** of won revenue.
- **1,425** rows have no account. All of them are open opportunities (1,088 Engaging, 337 Prospecting). Closed deals have complete accounts; missing account is shown as `Unknown` in pipeline views.
- **500** rows have no `engage_date`; all are Prospecting.
- **2,089** rows have no `close_date` or `close_value`; all are open opportunities.
- Open and lost deals are kept in counts but excluded from won revenue. `close_value` is treated as revenue for Won deals only.

## Derived fields

The Excel queries and the SQL view `v_opportunities` apply the same business
rules with different field names:

- **Product:** Excel `product_clean`; SQL `product` (raw value in `product_raw`)
  maps `GTXPro` → `GTX Pro`.
- **Account:** Excel `account_filled`; SQL `account` (raw value in `account_raw`)
  maps a missing account → `Unknown`.
- **`manager`, `regional_office`:** from `sales_teams` matched on `sales_agent`.
- **`cycle_days`:** `close_date − engage_date` in days when both exist.
- **`close_month`:** `YYYY-MM` of `close_date` for closed deals.
- **`won_revenue`:** `close_value` for Won deals, otherwise zero.
