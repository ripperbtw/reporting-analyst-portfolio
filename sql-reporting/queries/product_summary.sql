-- Product performance for month :month. Uses normalized product label.
WITH closed AS (
    SELECT o.*, pr.series
    FROM v_opportunities AS o
    LEFT JOIN products AS pr ON pr.product = o.product
    WHERE o.close_month = :month AND o.deal_stage IN ('Won', 'Lost')
),
agg AS (
    SELECT
        product,
        series,
        COUNT(*) AS closed_deals,
        SUM(CASE WHEN deal_stage = 'Won' THEN 1 ELSE 0 END) AS won_deals,
        ROUND(SUM(won_revenue), 2) AS won_revenue
    FROM closed
    GROUP BY product, series
)
SELECT
    product,
    series,
    closed_deals,
    won_deals,
    won_revenue,
    ROUND(100.0 * won_deals / closed_deals, 1) AS win_rate_pct,
    ROUND(won_revenue / NULLIF(won_deals, 0), 2) AS avg_deal_size,
    ROUND(100.0 * won_revenue / NULLIF(SUM(won_revenue) OVER (), 0), 1) AS revenue_share_pct
FROM agg
ORDER BY won_revenue DESC, product;
