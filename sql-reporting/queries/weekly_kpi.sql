-- Недельная динамика только по полным календарным неделям (пн–вс),
-- которые целиком лежат внутри :period_start … :period_end.
-- Параметры передаёт run_reports.py.
WITH clean AS (
    SELECT
        *,
        date(
            order_date,
            '-' || ((CAST(strftime('%w', order_date) AS INTEGER) + 6) % 7) || ' days'
        ) AS week_start
    FROM v_orders_clean
),
weekly AS (
    SELECT
        week_start,
        date(week_start, '+6 days') AS week_end,
        COUNT(*) AS valid_orders,
        SUM(CASE WHEN status = 'Доставлен' THEN 1 ELSE 0 END) AS delivered_orders,
        ROUND(SUM(CASE WHEN status = 'Доставлен' THEN order_amount ELSE 0 END), 2) AS revenue,
        ROUND(
            100.0 * SUM(CASE WHEN status IN ('Отменён', 'Возврат') THEN 1 ELSE 0 END) / COUNT(*),
            1
        ) AS cancel_return_pct
    FROM clean
    GROUP BY week_start
),
full_weeks AS (
    SELECT *
    FROM weekly
    WHERE week_start >= date(:period_start, 'weekday 1')
      AND date(week_start, '+6 days') <= :period_end
),
calc AS (
    SELECT
        *,
        ROUND(revenue / NULLIF(delivered_orders, 0), 2) AS avg_order_value
    FROM full_weeks
),
enriched AS (
    SELECT
        *,
        LAG(revenue) OVER (ORDER BY week_start) AS prev_revenue,
        CASE
            WHEN COUNT(*) OVER (
                ORDER BY week_start ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
            ) = 4
            THEN ROUND(
                AVG(revenue) OVER (
                    ORDER BY week_start ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
                ),
                2
            )
        END AS revenue_4w_avg
    FROM calc
)
SELECT
    week_start,
    week_end,
    valid_orders,
    delivered_orders,
    revenue,
    avg_order_value,
    ROUND(100.0 * (revenue - prev_revenue) / NULLIF(prev_revenue, 0), 1) AS revenue_wow_pct,
    revenue_4w_avg,
    cancel_return_pct
FROM enriched
ORDER BY week_start;
