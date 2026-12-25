SELECT
    priority_rank,
    order_id,
    reconciliation_status,
    ROUND(estimated_exposure_usd, 2) AS estimated_exposure_usd,
    provider_txn_id,
    internal_invoice_id,
    provider_currency,
    ROUND(provider_net_amount, 2) AS provider_net_amount,
    internal_currency,
    ROUND(internal_booked_amount, 2) AS internal_booked_amount,
    provider_export_extra_rows,
    provider_capture_count,
    internal_entry_count,
    date_difference_days,
    exposure_basis,
    CASE reconciliation_status
        WHEN 'PROVIDER_ONLY' THEN 'Trace the order, confirm fulfilment, then post the receipt to billing or refund it'
        WHEN 'INTERNAL_ONLY' THEN 'Locate the missing provider payment, check the bank feed, then correct the invoice status'
        WHEN 'PROVIDER_EXPORT_DUPLICATE' THEN 'Remove repeated provider_txn_id rows from the import and rerun totals'
        WHEN 'DUPLICATE_PROVIDER_CAPTURE' THEN 'Compare both capture IDs; void or refund the extra capture if confirmed'
        WHEN 'DUPLICATE_INTERNAL_ENTRY' THEN 'Reverse the duplicate billing entry and retain the primary invoice'
        WHEN 'AMOUNT_MISMATCH_FEE' THEN 'Post the processor fee and reduce the billed receivable to provider net'
        WHEN 'AMOUNT_MISMATCH_UNEXPLAINED' THEN 'Request the receipt and invoice; approve and post the correcting journal'
        WHEN 'CURRENCY_MISMATCH' THEN 'Confirm settlement currency and correct ledger currency at the policy FX rate'
        WHEN 'DATE_MISMATCH' THEN 'Verify capture vs settlement date and align the payment date to policy'
        ELSE 'No action'
    END AS recommended_action
FROM v_reconciliation_results
WHERE requires_review = 1
ORDER BY estimated_exposure_usd DESC, priority_rank, order_id;
