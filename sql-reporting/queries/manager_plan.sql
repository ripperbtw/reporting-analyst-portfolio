-- План-факт по менеджерам за месяц :month (передаёт run_reports.py).
WITH actual AS (
    SELECT
        manager,
        COUNT(*) AS delivered_orders,
        ROUND(SUM(order_amount), 2) AS revenue
    FROM v_orders_clean
    WHERE month_code = :month
      AND status = 'Доставлен'
    GROUP BY manager
),
plans AS (
    SELECT manager, revenue_target AS plan
    FROM targets
    WHERE month_code = :month
)
SELECT
    p.manager,
    ROUND(p.plan, 2) AS plan,
    ROUND(COALESCE(a.revenue, 0), 2) AS revenue,
    ROUND(100.0 * COALESCE(a.revenue, 0) / NULLIF(p.plan, 0), 1) AS plan_completion_pct,
    COALESCE(a.delivered_orders, 0) AS delivered_orders,
    ROUND(COALESCE(a.revenue, 0) / NULLIF(a.delivered_orders, 0), 2) AS avg_order_value
FROM plans AS p
LEFT JOIN actual AS a ON a.manager = p.manager
ORDER BY revenue DESC, p.manager;
