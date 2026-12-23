-- Account-sector performance for month :month.
WITH closed AS (
    SELECT o.*, a.sector
    FROM v_opportunities AS o
    LEFT JOIN accounts AS a ON a.account = o.account
    WHERE o.close_month = :month
      AND o.deal_stage IN ('Won', 'Lost')
      AND o.account_raw IS NOT NULL
)
SELECT
    COALESCE(sector, 'Unknown') AS sector,
    COUNT(*) AS closed_deals,
    SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END) AS won_deals,
    ROUND(SUM(won_revenue), 2) AS won_revenue,
    ROUND(100.0 * SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END) / COUNT(*), 1)
        AS win_rate_pct,
    ROUND(SUM(won_revenue) / NULLIF(SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END), 0), 2)
        AS avg_deal_size
FROM closed
GROUP BY COALESCE(sector, 'Unknown')
ORDER BY won_revenue DESC, sector;
