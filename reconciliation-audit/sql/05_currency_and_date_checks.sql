SELECT
    reconciliation_status AS check_type,
    order_id,
    provider_txn_id,
    internal_billing_entry_id,
    provider_currency,
    internal_currency,
    ROUND(provider_net_amount, 2) AS provider_net_amount,
    ROUND(internal_booked_amount, 2) AS internal_booked_amount,
    ROUND(amount_difference_usd, 2) AS provider_minus_billed_usd,
    provider_captured_date,
    provider_settlement_date,
    internal_booked_payment_date,
    date_difference_days,
    CASE
        WHEN internal_booked_payment_date = provider_settlement_date THEN 1
        ELSE 0
    END AS booked_equals_settlement_date,
    CASE
        WHEN reconciliation_status = 'CURRENCY_MISMATCH'
            THEN 'Confirm the settlement currency and correct the ledger currency at the policy FX rate'
        WHEN date_difference_days > 1
            THEN 'Payment is booked after capture; check whether settlement date was used instead of capture date'
        ELSE 'Payment is booked before capture; confirm the source date'
    END AS likely_cause
FROM v_reconciliation_results
WHERE reconciliation_status IN ('CURRENCY_MISMATCH', 'DATE_MISMATCH')
ORDER BY reconciliation_status, ABS(COALESCE(amount_difference_usd, 0)) DESC, order_id;
