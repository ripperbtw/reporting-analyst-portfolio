WITH exact_provider_duplicates AS (
    SELECT
        'PROVIDER_EXPORT_DUPLICATE' AS issue_type,
        merchant_order_id AS order_id,
        provider_txn_id AS record_key,
        COUNT(*) AS record_count,
        COUNT(*) - 1 AS extra_record_count,
        ROUND((COUNT(*) - 1) * MIN(CAST(net_amount AS REAL)), 2) AS duplicate_amount,
        MIN(currency) AS currency,
        'Identical provider_txn_id repeated in the provider export. Remove extra rows before totals.'
            AS detail
    FROM payments_provider
    GROUP BY provider_txn_id, merchant_order_id, currency
    HAVING COUNT(*) > 1
),
provider_capture_duplicates AS (
    SELECT
        'DUPLICATE_PROVIDER_CAPTURE' AS issue_type,
        merchant_order_id AS order_id,
        GROUP_CONCAT(provider_txn_id, ', ') AS record_key,
        COUNT(*) AS record_count,
        COUNT(*) - 1 AS extra_record_count,
        ROUND(SUM(CASE WHEN capture_rank > 1 THEN net_amount ELSE 0 END), 2) AS duplicate_amount,
        MIN(currency) AS currency,
        'Distinct captures for one order remain after event-ID deduplication. Review the later capture.'
            AS detail
    FROM v_provider_capture_ranked
    WHERE capture_count > 1
    GROUP BY merchant_order_id
),
internal_duplicate_entries AS (
    SELECT
        'DUPLICATE_INTERNAL_ENTRY' AS issue_type,
        order_id,
        GROUP_CONCAT(billing_entry_id, ', ') AS record_key,
        COUNT(*) AS record_count,
        COUNT(*) - 1 AS extra_record_count,
        ROUND(SUM(CASE WHEN entry_rank > 1 THEN booked_amount ELSE 0 END), 2) AS duplicate_amount,
        MIN(currency) AS currency,
        'Multiple billing entries share one order. Reverse the extra posting and keep the primary invoice.'
            AS detail
    FROM v_internal_order_ranked
    WHERE entry_count > 1
    GROUP BY order_id
)
SELECT * FROM exact_provider_duplicates
UNION ALL
SELECT * FROM provider_capture_duplicates
UNION ALL
SELECT * FROM internal_duplicate_entries
ORDER BY issue_type, duplicate_amount DESC, order_id;
