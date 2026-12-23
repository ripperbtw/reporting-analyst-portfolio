-- Ежемесячные KPI за весь учебный период.
-- Признанная выручка = только валидные заказы со статусом «Доставлен».
WITH metrics AS (
    SELECT
        month_code,
        COUNT(*) AS valid_orders,
        SUM(CASE WHEN status = 'Доставлен' THEN 1 ELSE 0 END) AS delivered_orders,
        SUM(CASE WHEN status = 'В пути' THEN 1 ELSE 0 END) AS in_transit_orders,
        ROUND(SUM(CASE WHEN status = 'Доставлен' THEN order_amount ELSE 0 END), 2) AS revenue,
        ROUND(
            100.0 * SUM(CASE WHEN status IN ('Отменён', 'Возврат') THEN 1 ELSE 0 END)
            / COUNT(*),
            1
        ) AS cancel_return_pct
    FROM v_orders_clean
    GROUP BY month_code
),
planned AS (
    SELECT month_code, SUM(revenue_target) AS plan
    FROM targets
    GROUP BY month_code
),
joined AS (
    SELECT
        m.*,
        p.plan,
        ROUND(m.revenue / NULLIF(m.delivered_orders, 0), 2) AS avg_order_value,
        ROUND(m.revenue / NULLIF(p.plan, 0), 4) AS plan_completion_ratio
    FROM metrics AS m
    LEFT JOIN planned AS p ON p.month_code = m.month_code
),
with_previous AS (
    SELECT
        *,
        LAG(revenue) OVER (ORDER BY month_code) AS prev_revenue,
        LAG(delivered_orders) OVER (ORDER BY month_code) AS prev_delivered_orders,
        LAG(avg_order_value) OVER (ORDER BY month_code) AS prev_avg_order_value
    FROM joined
)
SELECT
    month_code,
    valid_orders,
    delivered_orders,
    in_transit_orders,
    revenue,
    avg_order_value,
    plan,
    ROUND(plan_completion_ratio * 100, 1) AS plan_completion_pct,
    ROUND(100.0 * (revenue - prev_revenue) / NULLIF(prev_revenue, 0), 1) AS revenue_mom_pct,
    ROUND(100.0 * (delivered_orders - prev_delivered_orders) / NULLIF(prev_delivered_orders, 0), 1)
        AS delivered_orders_mom_pct,
    ROUND(100.0 * (avg_order_value - prev_avg_order_value) / NULLIF(prev_avg_order_value, 0), 1)
        AS avg_order_value_mom_pct,
    cancel_return_pct
FROM with_previous
ORDER BY month_code;
