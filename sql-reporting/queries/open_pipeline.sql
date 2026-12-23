-- Open opportunities by stage. Open deals have no close value in the source.
SELECT
    deal_stage,
    COUNT(*) AS opportunities,
    SUM(CASE WHEN account_raw IS NULL THEN 1 ELSE 0 END) AS missing_account
FROM v_opportunities
WHERE deal_stage IN ('Engaging', 'Prospecting')
GROUP BY deal_stage
ORDER BY opportunities DESC;
