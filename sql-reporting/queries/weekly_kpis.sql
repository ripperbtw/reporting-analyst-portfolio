-- Full calendar weeks (Monday-Sunday) within the closed-deal period.
-- Parameters :period_start and :period_end are supplied by run_reports.py.
WITH closed AS (
    SELECT
        *,
        date(
            close_date,
            '-' || ((CAST(strftime('%w', close_date) AS INTEGER) + 6) % 7) || ' days'
        ) AS week_start
    FROM v_opportunities
    WHERE deal_stage IN ('Won', 'Lost') AND close_date IS NOT NULL
),
weekly AS (
    SELECT
        week_start,
        date(week_start, '+6 days') AS week_end,
        COUNT(*) AS closed_deals,
        SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END) AS won_deals,
        SUM(CASE WHEN deal_stage = 'Lost' THEN 1 ELSE 0 END) AS lost_deals,
        ROUND(SUM(won_revenue), 2) AS won_revenue,
        ROUND(AVG(CASE WHEN deal_stage = 'Won' THEN cycle_days END), 2)
            AS avg_cycle_days_won
    FROM closed
    GROUP BY week_start
),
full_weeks AS (
    SELECT *
    FROM weekly
    WHERE week_start >= date(:period_start, 'weekday 1')
      AND date(week_start, '+6 days') <= :period_end
),
calculated AS (
    SELECT
        *,
        ROUND(100.0 * won_deals / closed_deals, 1) AS win_rate_pct,
        ROUND(won_revenue / NULLIF(won_deals, 0), 2) AS avg_deal_size
    FROM full_weeks
),
enriched AS (
    SELECT
        *,
        LAG(won_revenue) OVER (ORDER BY week_start) AS previous_revenue,
        CASE
            WHEN COUNT(*) OVER (
                ORDER BY week_start ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
            ) = 4
            THEN ROUND(
                AVG(won_revenue) OVER (
                    ORDER BY week_start ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
                ),
                2
            )
        END AS revenue_4w_avg
    FROM calculated
)
SELECT
    week_start,
    week_end,
    closed_deals,
    won_deals,
    lost_deals,
    won_revenue,
    win_rate_pct,
    avg_deal_size,
    avg_cycle_days_won,
    ROUND(100.0 * (won_revenue - previous_revenue) / NULLIF(previous_revenue, 0), 1)
        AS revenue_wow_pct,
    revenue_4w_avg
FROM enriched
ORDER BY week_start;
