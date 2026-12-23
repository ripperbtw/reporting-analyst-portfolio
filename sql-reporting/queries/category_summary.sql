-- Выручка по категориям за месяц :month (передаёт run_reports.py).
WITH month_orders AS (
    SELECT category, order_amount
    FROM v_orders_clean
    WHERE month_code = :month
      AND status = 'Доставлен'
),
by_category AS (
    SELECT
        category,
        COUNT(*) AS delivered_orders,
        ROUND(SUM(order_amount), 2) AS revenue
    FROM month_orders
    GROUP BY category
),
ranked AS (
    SELECT
        category,
        revenue,
        delivered_orders,
        ROUND(revenue / NULLIF(delivered_orders, 0), 2) AS avg_order_value,
        ROUND(100.0 * revenue / SUM(revenue) OVER (), 1) AS revenue_share_pct
    FROM by_category
)
SELECT category, revenue, delivered_orders, avg_order_value, revenue_share_pct
FROM ranked
ORDER BY revenue DESC, category;
