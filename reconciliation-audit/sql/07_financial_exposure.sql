SELECT
    priority_rank,
    reconciliation_status,
    COUNT(*) AS order_count,
    SUM(requires_review) AS orders_requiring_review,
    ROUND(SUM(estimated_exposure_usd), 2) AS estimated_exposure_usd
FROM v_reconciliation_results
GROUP BY priority_rank, reconciliation_status
ORDER BY priority_rank;
