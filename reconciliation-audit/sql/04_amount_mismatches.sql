SELECT
    order_id,
    provider_txn_id,
    internal_invoice_id,
    reconciliation_status,
    provider_currency AS currency,
    ROUND(provider_gross_amount, 2) AS provider_gross_amount,
    ROUND(provider_fee_amount, 2) AS provider_fee_amount,
    ROUND(provider_net_amount, 2) AS provider_net_amount,
    ROUND(internal_booked_amount, 2) AS internal_booked_amount,
    ROUND(amount_difference_usd, 2) AS provider_minus_billed_usd,
    ROUND(ABS(amount_difference_usd), 2) AS absolute_difference_usd,
    CASE
        WHEN amount_difference_usd > 0 THEN 'Provider settled more than internal booked'
        ELSE 'Internal booked more than provider net'
    END AS difference_direction,
    CASE
        WHEN reconciliation_status = 'AMOUNT_MISMATCH_FEE'
            THEN 'Billed amount equals provider gross: processor fee was not deducted'
        ELSE 'Unexplained: review invoice, capture receipt and any manual journal'
    END AS likely_cause
FROM v_reconciliation_results
WHERE reconciliation_status IN ('AMOUNT_MISMATCH_FEE', 'AMOUNT_MISMATCH_UNEXPLAINED')
ORDER BY ABS(amount_difference_usd) DESC, order_id;
