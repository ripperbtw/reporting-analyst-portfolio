-- Data quality checks on the raw CRM tables.
-- affected_rows is a count of rows for the stated condition.
WITH duplicate_ids AS (
    SELECT opportunity_id, COUNT(*) AS copies
    FROM sales_pipeline
    GROUP BY opportunity_id
    HAVING COUNT(*) > 1
)
SELECT 'Total opportunities' AS check_name, COUNT(*) AS affected_rows,
       'Source: sales_pipeline.csv' AS treatment
FROM sales_pipeline
UNION ALL
SELECT 'Closed deals (Won or Lost)', COUNT(*), 'Used for closed-deal KPIs'
FROM sales_pipeline WHERE deal_stage IN ('Won', 'Lost')
UNION ALL
SELECT 'Open opportunities (Engaging or Prospecting)', COUNT(*), 'Reported separately as open pipeline'
FROM sales_pipeline WHERE deal_stage IN ('Engaging', 'Prospecting')
UNION ALL
SELECT 'Duplicate opportunity_id', COALESCE(SUM(copies), 0), 'No action; identifiers are unique'
FROM duplicate_ids
UNION ALL
SELECT 'Product label GTXPro not in Products master', COUNT(*), 'Normalized to GTX Pro in the reporting view'
FROM sales_pipeline WHERE product = 'GTXPro'
UNION ALL
SELECT 'Sales agent not in sales_teams', COUNT(*), 'No action; all agents matched'
FROM sales_pipeline p
WHERE NOT EXISTS (SELECT 1 FROM sales_teams t WHERE t.sales_agent = p.sales_agent)
UNION ALL
SELECT 'Missing account', COUNT(*), 'All belong to open stages; displayed as Unknown'
FROM sales_pipeline WHERE account IS NULL OR TRIM(account) = ''
UNION ALL
SELECT 'Missing account on closed deals', COUNT(*), 'No action; closed-deal revenue is fully attributable'
FROM sales_pipeline
WHERE deal_stage IN ('Won', 'Lost') AND (account IS NULL OR TRIM(account) = '')
UNION ALL
SELECT 'Nonblank account not in Accounts master', COUNT(*), 'No action; all nonblank accounts matched'
FROM sales_pipeline p
WHERE p.account IS NOT NULL AND TRIM(p.account) <> ''
  AND NOT EXISTS (SELECT 1 FROM accounts a WHERE a.account = p.account)
UNION ALL
SELECT 'Missing engage_date', COUNT(*), 'All are Prospecting; expected by stage definition'
FROM sales_pipeline WHERE engage_date IS NULL OR TRIM(engage_date) = ''
UNION ALL
SELECT 'Missing close_date or close_value', COUNT(*), 'Open opportunities; excluded from closed-deal KPIs'
FROM sales_pipeline
WHERE close_date IS NULL OR TRIM(close_date) = '' OR close_value IS NULL
UNION ALL
SELECT 'Won deals with missing close_date', COUNT(*), 'No action'
FROM sales_pipeline WHERE deal_stage = 'Won' AND (close_date IS NULL OR TRIM(close_date) = '')
UNION ALL
SELECT 'Won deals with close_value <= 0 or missing', COUNT(*), 'No action'
FROM sales_pipeline WHERE deal_stage = 'Won' AND (close_value IS NULL OR close_value <= 0)
UNION ALL
SELECT 'Lost deals with close_value > 0', COUNT(*), 'No action'
FROM sales_pipeline WHERE deal_stage = 'Lost' AND close_value > 0
UNION ALL
SELECT 'Closed deals missing engage_date', COUNT(*), 'No action'
FROM sales_pipeline
WHERE deal_stage IN ('Won', 'Lost') AND (engage_date IS NULL OR TRIM(engage_date) = '')
UNION ALL
SELECT 'Closed deals with close_date before engage_date', COUNT(*), 'No action'
FROM sales_pipeline
WHERE deal_stage IN ('Won', 'Lost') AND close_date IS NOT NULL AND engage_date IS NOT NULL
  AND close_date < engage_date
UNION ALL
SELECT 'Closed deals outside 2017', COUNT(*), 'No action'
FROM sales_pipeline
WHERE deal_stage IN ('Won', 'Lost') AND strftime('%Y', close_date) <> '2017';
