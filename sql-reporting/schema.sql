-- SQLite schema for the Kaggle CRM Sales Opportunities dataset.
-- Source: https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities
-- License: Apache License 2.0. Raw files are loaded without modification.

DROP VIEW IF EXISTS v_opportunities;
DROP TABLE IF EXISTS sales_pipeline;
DROP TABLE IF EXISTS sales_teams;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS accounts;

CREATE TABLE accounts (
    account          TEXT PRIMARY KEY,
    sector           TEXT,
    year_established INTEGER,
    revenue          REAL,
    employees        INTEGER,
    office_location  TEXT,
    subsidiary_of    TEXT
);

CREATE TABLE products (
    product     TEXT PRIMARY KEY,
    series      TEXT,
    sales_price REAL
);

CREATE TABLE sales_teams (
    sales_agent     TEXT PRIMARY KEY,
    manager         TEXT,
    regional_office TEXT
);

CREATE TABLE sales_pipeline (
    opportunity_id TEXT PRIMARY KEY,
    sales_agent    TEXT,
    product        TEXT,
    account        TEXT,
    deal_stage     TEXT,
    engage_date    TEXT,
    close_date     TEXT,
    close_value    REAL
);

CREATE INDEX idx_pipeline_stage_date ON sales_pipeline (deal_stage, close_date);
CREATE INDEX idx_pipeline_agent ON sales_pipeline (sales_agent);

-- Reporting layer.
-- Transformations:
--   1) product 'GTXPro' is normalized to the master label 'GTX Pro';
--   2) missing account is displayed as 'Unknown';
--   3) sales-team attributes are joined on sales_agent;
--   4) won_revenue is close_value for Won deals and 0 otherwise;
--   5) cycle_days is close_date - engage_date when both dates exist.
CREATE VIEW v_opportunities AS
SELECT
    p.opportunity_id,
    p.sales_agent,
    p.product AS product_raw,
    CASE WHEN p.product = 'GTXPro' THEN 'GTX Pro' ELSE p.product END AS product,
    p.account AS account_raw,
    COALESCE(p.account, 'Unknown') AS account,
    p.deal_stage,
    p.engage_date,
    p.close_date,
    p.close_value,
    CASE WHEN p.deal_stage = 'Won' THEN COALESCE(p.close_value, 0) ELSE 0 END AS won_revenue,
    t.manager,
    t.regional_office,
    CASE
        WHEN p.close_date IS NOT NULL AND p.engage_date IS NOT NULL
        THEN CAST(ROUND(julianday(p.close_date) - julianday(p.engage_date)) AS INTEGER)
    END AS cycle_days,
    strftime('%Y-%m', p.close_date) AS close_month
FROM sales_pipeline AS p
LEFT JOIN sales_teams AS t ON t.sales_agent = p.sales_agent;
