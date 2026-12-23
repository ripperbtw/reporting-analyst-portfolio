# CRM Sales Report — 2017

**Source:** [CRM + Sales + Opportunities](https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities) by Mursaleen Ameer (Kaggle: `innocentmfa`), licensed under **Apache License 2.0**. The dataset describes a fictional company's CRM. Raw files are not modified.

**Scope:** opportunities in `sales_pipeline.csv`; reporting window is the close-date range `2017-03-01` to `2017-12-31`. Amounts are USD as provided in `close_value`.

**KPI definitions**

- **Won revenue:** sum of `close_value` for deals closed as `Won` in the period.
- **Win rate:** `Won / (Won + Lost)` × 100. Open deals are excluded.
- **Average deal size:** won revenue / number of won deals.
- **Sales cycle:** `close_date - engage_date` in days, averaged over won deals.
- **Open pipeline:** `Engaging` and `Prospecting` opportunities; no close date or close value in the source.

## 1. Headline numbers

- **8,800** opportunities: **6,711** closed (**4,238** Won, **2,473** Lost) and **2,089** open.
- 2017 won revenue: **$10,005,534.00**; win rate **63.2%**; average deal **$2,360.91**; average won sales cycle **51.8 days**.
- **Dec 2017:** revenue +20.5%, win rate 78.5% (+25.6 pp month over month), average deal $2,214.43. Won revenue is **$1,131,573** from **511** won deals out of **651** closed.

## 2. Monthly performance

| Month | Closed deals | Won | Lost | Won revenue | Win rate | Avg deal | Rev. MoM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mar 2017 | 647 | 531 | 116 | $1,134,672 | 82.1% | $2,136.86 | — |
| Apr 2017 | 586 | 285 | 301 | $721,932 | 48.6% | $2,533.09 | -36.4% |
| May 2017 | 805 | 438 | 367 | $1,025,713 | 54.4% | $2,341.81 | +42.1% |
| Jun 2017 | 641 | 531 | 110 | $1,338,466 | 82.8% | $2,520.65 | +30.5% |
| Jul 2017 | 627 | 308 | 319 | $696,932 | 49.1% | $2,262.77 | -47.9% |
| Aug 2017 | 785 | 446 | 339 | $1,050,059 | 56.8% | $2,354.39 | +50.7% |
| Sep 2017 | 635 | 503 | 132 | $1,235,264 | 79.2% | $2,455.79 | +17.6% |
| Oct 2017 | 566 | 279 | 287 | $731,980 | 49.3% | $2,623.58 | -40.7% |
| Nov 2017 | 768 | 406 | 362 | $938,943 | 52.9% | $2,312.67 | +28.3% |
| Dec 2017 | 651 | 511 | 140 | $1,131,573 | 78.5% | $2,214.43 | +20.5% |

Revenue and win rate move sharply by close month. The dataset does not include targets, budgets or forecasts, so this report compares actuals month over month rather than plan vs actual.

## 3. Regional offices — December 2017

| Regional office | Won revenue | Won deals | Closed deals | Win rate | Avg deal |
| --- | ---: | ---: | ---: | ---: | ---: |
| Central | $397,701 | 191 | 237 | 80.6% | $2,082.20 |
| West | $369,924 | 187 | 224 | 83.5% | $1,978.20 |
| East | $363,948 | 133 | 190 | 70.0% | $2,736.45 |

## 4. Products — December 2017

| Product | Series | Won revenue | Share | Won deals | Win rate | Avg deal |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| GTX Pro | GTX | $377,005 | 33.3% | 78 | 82.1% | $4,833.40 |
| GTX Plus Pro | GTX | $332,502 | 29.4% | 60 | 87.0% | $5,541.70 |
| MG Advanced | MG | $239,086 | 21.1% | 72 | 67.9% | $3,320.64 |
| GTX Plus Basic | GTX | $82,913 | 7.3% | 76 | 68.5% | $1,090.96 |
| GTX Basic | GTX | $65,137 | 5.8% | 120 | 84.5% | $542.81 |
| GTK 500 | GTK | $29,220 | 2.6% | 1 | 100.0% | $29,220.00 |
| MG Special | MG | $5,710 | 0.5% | 104 | 81.9% | $54.90 |

The top three products generate **83.8%** of December won revenue. The `GTXPro` label was normalized to `GTX Pro` for product reporting.

## 5. Managers — December 2017

| Manager | Office | Won revenue | Won deals | Closed | Win rate | Avg deal |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Melvin Marxen | Central | $255,530 | 99 | 130 | 76.2% | $2,581.11 |
| Rocco Neubert | East | $245,607 | 79 | 114 | 69.3% | $3,108.95 |
| Summer Sewald | West | $202,920 | 105 | 126 | 83.3% | $1,932.57 |
| Celia Rouche | West | $167,004 | 82 | 98 | 83.7% | $2,036.63 |
| Dustin Brinkmann | Central | $142,171 | 92 | 107 | 86.0% | $1,545.34 |
| Cara Losch | East | $118,341 | 54 | 76 | 71.1% | $2,191.50 |

## 6. Account sectors — December 2017

| Sector (source label) | Won revenue | Won deals | Win rate | Avg deal |
| --- | ---: | ---: | ---: | ---: |
| retail | $236,392 | 108 | 75.5% | $2,188.81 |
| technolgy | $173,871 | 85 | 78.7% | $2,045.54 |
| medical | $139,674 | 65 | 76.5% | $2,148.83 |
| finance | $128,179 | 42 | 84.0% | $3,051.88 |
| software | $114,083 | 51 | 77.3% | $2,236.92 |
| marketing | $92,397 | 40 | 76.9% | $2,309.93 |
| telecommunications | $81,085 | 36 | 78.3% | $2,252.36 |
| entertainment | $66,529 | 33 | 75.0% | $2,016.03 |
| services | $52,083 | 27 | 84.4% | $1,929.00 |
| employment | $47,280 | 24 | 96.0% | $1,970.00 |

Sector labels are shown as provided in `accounts.csv` (for example, `technolgy`).

## 7. Weekly trend and reconciliation

Full weeks (Mon–Sun): **43**, from `2017-03-06` to `2017-12-31`. Highest week: `2017-06-26` with **$375,115**. Lowest week: `2017-07-10` with **$118,521**. Last week: **$299,803** (+25.2% week over week).

- Sum of full weeks: **$9,839,871.00**
- Days outside full weeks (`2017-03-01` to `2017-03-06` minus one day): **$165,663.00**
- Total won revenue: **$10,005,534.00** — difference **$0.00**.

The complete weekly table is in `weekly_kpis.csv`.

## 8. Open pipeline

| Open stage | Opportunities | Missing account |
| --- | ---: | ---: |
| Engaging | 1589 | 1088 |
| Prospecting | 500 | 337 |

Open pipeline totals **2,089** opportunities. **1,425** of them have no account name. All closed deals have an account, so closed-deal revenue is fully attributable.

## 9. Data quality and normalization

| Check | Rows affected | Treatment |
| --- | ---: | --- |
| Total opportunities | 8800 | Source: sales_pipeline.csv |
| Closed deals (Won or Lost) | 6711 | Used for closed-deal KPIs |
| Open opportunities (Engaging or Prospecting) | 2089 | Reported separately as open pipeline |
| Duplicate opportunity_id | 0 | No action; identifiers are unique |
| Product label GTXPro not in Products master | 1480 | Normalized to GTX Pro in the reporting view |
| Sales agent not in sales_teams | 0 | No action; all agents matched |
| Missing account | 1425 | All belong to open stages; displayed as Unknown |
| Missing account on closed deals | 0 | No action; closed-deal revenue is fully attributable |
| Nonblank account not in Accounts master | 0 | No action; all nonblank accounts matched |
| Missing engage_date | 500 | All are Prospecting; expected by stage definition |
| Missing close_date or close_value | 2089 | Open opportunities; excluded from closed-deal KPIs |
| Won deals with missing close_date | 0 | No action |
| Won deals with close_value <= 0 or missing | 0 | No action |
| Lost deals with close_value > 0 | 0 | No action |
| Closed deals missing engage_date | 0 | No action |
| Closed deals with close_date before engage_date | 0 | No action |
| Closed deals outside 2017 | 0 | No action |

Key points: 0 duplicate opportunity IDs, 0 missing values among won deals, and 0 invalid won values. The two adjustments visible in reporting are: `GTXPro` → `GTX Pro` (1,480 rows; 729 won deals) and missing account → `Unknown` for open-stage records only. Missing close dates and values on open opportunities are expected by the stage definition and are excluded from closed-deal KPIs.

## 10. Reproduce

```bash
python sql-reporting/build_database.py
python sql-reporting/run_reports.py
python -m unittest discover -s tests -p "test_*.py" -v
```

Outputs: `monthly_kpis.csv`, `weekly_kpis.csv`, `office_summary_2017-12.csv`, `product_summary_2017-12.csv`, `manager_summary_2017-12.csv`, `sector_summary_2017-12.csv`, `open_pipeline.csv`, `data_quality_checks.csv`, `validation.json`.
