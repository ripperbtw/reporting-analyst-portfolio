-- Manager performance for month :month.
WITH filtered AS (
    SELECT *
    FROM v_opportunities
    WHERE close_month = :month AND deal_stage IN ('Won', 'Lost')
)
SELECT
    manager,
    regional_office,
    COUNT(*) AS closed_deals,
    SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END) AS won_deals,
    SUM(CASE WHEN deal_stage = 'Lost' THEN 1 ELSE 0 END) AS lost_deals,
    ROUND(SUM(won_revenue), 2) AS won_revenue,
    ROUND(100.0 * SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END) / COUNT(*), 1)
        AS win_rate_pct,
    ROUND(SUM(won_revenue) / NULLIF(SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END), 0), 2)
        AS avg_deal_size,
    ROUND(AVG(CASE WHEN deal_stage = 'Won' THEN cycle_days END), 2) AS avg_cycle_days_won
FROM filtered
GROUP BY manager, regional_office
ORDER BY won_revenue DESC, manager;
