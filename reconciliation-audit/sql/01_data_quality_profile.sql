WITH provider AS (
    SELECT
        'PAYMENTS_PROVIDER' AS source,
        COUNT(*) AS rows,
        COUNT(DISTINCT provider_txn_id) AS distinct_record_ids,
        COUNT(DISTINCT merchant_order_id) AS distinct_orders,
        GROUP_CONCAT(DISTINCT currency) AS currencies,
        MIN(captured_date) AS first_date,
        MAX(captured_date) AS last_date,
        SUM(CASE
            WHEN provider_txn_id IS NULL OR TRIM(provider_txn_id) = ''
              OR merchant_order_id IS NULL OR TRIM(merchant_order_id) = ''
              OR captured_date IS NULL OR TRIM(captured_date) = ''
              OR settlement_date IS NULL OR TRIM(settlement_date) = ''
              OR currency IS NULL OR TRIM(currency) = ''
              OR method IS NULL OR TRIM(method) = ''
              OR gross_amount IS NULL OR fee_amount IS NULL OR net_amount IS NULL
            THEN 1 ELSE 0 END) AS rows_with_missing_required_fields,
        SUM(CASE WHEN gross_amount <= 0 OR fee_amount < 0 OR net_amount <= 0 THEN 1 ELSE 0 END)
            AS nonpositive_amount_rows,
        SUM(CASE WHEN ABS(CAST(net_amount AS REAL) - (CAST(gross_amount AS REAL) - CAST(fee_amount AS REAL))) > 0.01
                 THEN 1 ELSE 0 END) AS arithmetic_failures
    FROM payments_provider
),
internal AS (
    SELECT
        'INTERNAL_BILLING' AS source,
        COUNT(*) AS rows,
        COUNT(DISTINCT billing_entry_id) AS distinct_record_ids,
        COUNT(DISTINCT order_id) AS distinct_orders,
        GROUP_CONCAT(DISTINCT currency) AS currencies,
        MIN(booked_payment_date) AS first_date,
        MAX(booked_payment_date) AS last_date,
        SUM(CASE
            WHEN billing_entry_id IS NULL OR TRIM(billing_entry_id) = ''
              OR invoice_id IS NULL OR TRIM(invoice_id) = ''
              OR order_id IS NULL OR TRIM(order_id) = ''
              OR invoice_date IS NULL OR TRIM(invoice_date) = ''
              OR booked_payment_date IS NULL OR TRIM(booked_payment_date) = ''
              OR currency IS NULL OR TRIM(currency) = ''
              OR region IS NULL OR TRIM(region) = ''
              OR billing_status IS NULL OR TRIM(billing_status) = ''
              OR booked_amount IS NULL
            THEN 1 ELSE 0 END) AS rows_with_missing_required_fields,
        SUM(CASE WHEN booked_amount <= 0 THEN 1 ELSE 0 END) AS nonpositive_amount_rows,
        0 AS arithmetic_failures
    FROM internal_billing
)
SELECT * FROM provider
UNION ALL
SELECT * FROM internal;
