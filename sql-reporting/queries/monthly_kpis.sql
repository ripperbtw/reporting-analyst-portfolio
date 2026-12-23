-- Closed-deal KPIs by close month.
-- Revenue is recognized in the month the opportunity closed as Won.
WITH monthly AS (
    SELECT
        close_month AS month_code,
        COUNT(*) AS closed_deals,
        SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END) AS won_deals,
        SUM(CASE WHEN deal_stage = 'Lost' THEN 1 ELSE 0 END) AS lost_deals,
        ROUND(SUM(won_revenue), 2) AS won_revenue,
        AVG(CASE WHEN deal_stage = 'Won' THEN cycle_days END) AS avg_cycle_days_won
    FROM v_opportunities
    WHERE deal_stage IN ('Won', 'Lost') AND close_date IS NOT NULL
    GROUP BY close_month
),
with_previous AS (
    SELECT
        *,
        LAG(won_revenue) OVER (ORDER BY month_code) AS previous_revenue
    FROM monthly
)
SELECT
    month_code,
    closed_deals,
    won_deals,
    lost_deals,
    won_revenue,
    ROUND(100.0 * won_deals / closed_deals, 1) AS win_rate_pct,
    ROUND(won_revenue / NULLIF(won_deals, 0), 2) AS avg_deal_size,
    ROUND(avg_cycle_days_won, 2) AS avg_cycle_days_won,
    ROUND(100.0 * (won_revenue - previous_revenue) / NULLIF(previous_revenue, 0), 1)
        AS revenue_mom_pct
FROM with_previous
ORDER BY month_code;
