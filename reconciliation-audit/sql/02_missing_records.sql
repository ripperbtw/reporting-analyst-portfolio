WITH internal_orders AS (
    SELECT DISTINCT order_id FROM v_internal_unique_entries
),
provider_orders AS (
    SELECT DISTINCT merchant_order_id AS order_id FROM v_provider_unique_events
),
provider_without_internal AS (
    SELECT
        'PAYMENT_WITHOUT_INTERNAL_ORDER' AS exception_type,
        p.merchant_order_id AS order_id,
        p.provider_txn_id,
        NULL AS internal_billing_entry_id,
        NULL AS internal_invoice_id,
        ROUND(p.net_amount, 2) AS provider_net_amount,
        p.currency AS provider_currency,
        ROUND(p.net_amount * fx.rate_to_usd, 2) AS provider_net_usd,
        NULL AS internal_booked_amount,
        NULL AS internal_currency,
        NULL AS internal_booked_usd,
        p.captured_date AS provider_captured_date,
        NULL AS internal_booked_payment_date,
        ROUND(p.net_amount * fx.rate_to_usd, 2) AS estimated_exposure_usd
    FROM v_provider_primary p
    JOIN fx_rates fx ON fx.currency = p.currency
    LEFT JOIN internal_orders io ON io.order_id = p.merchant_order_id
    WHERE io.order_id IS NULL
),
internal_without_provider AS (
    SELECT
        'INTERNAL_PAID_WITHOUT_PROVIDER_PAYMENT' AS exception_type,
        i.order_id,
        NULL AS provider_txn_id,
        i.billing_entry_id AS internal_billing_entry_id,
        i.invoice_id AS internal_invoice_id,
        NULL AS provider_net_amount,
        NULL AS provider_currency,
        NULL AS provider_net_usd,
        ROUND(i.booked_amount, 2) AS internal_booked_amount,
        i.currency AS internal_currency,
        ROUND(i.booked_amount * fx.rate_to_usd, 2) AS internal_booked_usd,
        NULL AS provider_captured_date,
        i.booked_payment_date AS internal_booked_payment_date,
        ROUND(i.booked_amount * fx.rate_to_usd, 2) AS estimated_exposure_usd
    FROM v_internal_primary i
    JOIN fx_rates fx ON fx.currency = i.currency
    LEFT JOIN provider_orders po ON po.order_id = i.order_id
    WHERE po.order_id IS NULL
)
SELECT * FROM provider_without_internal
UNION ALL
SELECT * FROM internal_without_provider
ORDER BY exception_type, order_id;
