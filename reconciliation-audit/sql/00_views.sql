DROP VIEW IF EXISTS v_reconciliation_results;
DROP VIEW IF EXISTS v_internal_primary;
DROP VIEW IF EXISTS v_internal_order_ranked;
DROP VIEW IF EXISTS v_internal_unique_entries;
DROP VIEW IF EXISTS v_internal_entry_ranked;
DROP VIEW IF EXISTS v_provider_primary;
DROP VIEW IF EXISTS v_provider_capture_ranked;
DROP VIEW IF EXISTS v_provider_unique_events;
DROP VIEW IF EXISTS v_provider_event_ranked;

-- Raw provider rows are ranked by provider_txn_id.  A repeated export row is
-- kept in the raw table so it can be measured, but only row 1 enters analysis.
CREATE VIEW v_provider_event_ranked AS
SELECT
    p.rowid AS provider_row_id,
    p.provider_txn_id,
    p.merchant_order_id,
    p.captured_date,
    p.settlement_date,
    CAST(p.gross_amount AS REAL) AS gross_amount,
    CAST(p.fee_amount AS REAL) AS fee_amount,
    CAST(p.net_amount AS REAL) AS net_amount,
    p.currency,
    p.method,
    COUNT(*) OVER (PARTITION BY p.provider_txn_id) AS event_occurrences,
    ROW_NUMBER() OVER (PARTITION BY p.provider_txn_id ORDER BY p.rowid) AS event_row_number
FROM payments_provider p;

CREATE VIEW v_provider_unique_events AS
SELECT provider_row_id, provider_txn_id, merchant_order_id, captured_date,
       settlement_date, gross_amount, fee_amount, net_amount, currency, method
FROM v_provider_event_ranked
WHERE event_row_number = 1;

-- Distinct captures on one order remain separate after event-ID deduplication.
-- The earliest capture is the primary record; later captures are exceptions.
CREATE VIEW v_provider_capture_ranked AS
SELECT
    u.*,
    COUNT(*) OVER (PARTITION BY merchant_order_id) AS capture_count,
    ROW_NUMBER() OVER (
        PARTITION BY merchant_order_id
        ORDER BY captured_date, provider_txn_id
    ) AS capture_rank
FROM v_provider_unique_events u;

CREATE VIEW v_provider_primary AS
SELECT *
FROM v_provider_capture_ranked
WHERE capture_rank = 1;

-- Internal records follow the same approach: repeated billing_entry_id rows
-- are export duplicates, while distinct entries for one order are duplicate
-- postings.
CREATE VIEW v_internal_entry_ranked AS
SELECT
    b.rowid AS billing_row_id,
    b.billing_entry_id,
    b.invoice_id,
    b.order_id,
    b.customer_id,
    b.invoice_date,
    b.booked_payment_date,
    CAST(b.booked_amount AS REAL) AS booked_amount,
    b.currency,
    b.region,
    b.billing_status,
    COUNT(*) OVER (PARTITION BY b.billing_entry_id) AS entry_occurrences,
    ROW_NUMBER() OVER (PARTITION BY b.billing_entry_id ORDER BY b.rowid) AS entry_row_number
FROM internal_billing b;

CREATE VIEW v_internal_unique_entries AS
SELECT billing_row_id, billing_entry_id, invoice_id, order_id, customer_id,
       invoice_date, booked_payment_date, booked_amount, currency, region,
       billing_status
FROM v_internal_entry_ranked
WHERE entry_row_number = 1;

CREATE VIEW v_internal_order_ranked AS
SELECT
    b.*,
    COUNT(*) OVER (PARTITION BY order_id) AS entry_count,
    ROW_NUMBER() OVER (
        PARTITION BY order_id
        ORDER BY invoice_date, billing_entry_id, billing_row_id
    ) AS entry_rank
FROM v_internal_unique_entries b;

CREATE VIEW v_internal_primary AS
SELECT *
FROM v_internal_order_ranked
WHERE entry_rank = 1;

-- One row per business order, with the later exception rules in priority
-- order.  Missing records are classified before duplicates and mismatches.
CREATE VIEW v_reconciliation_results AS
WITH
provider_export_stats AS (
    SELECT
        e.merchant_order_id AS order_id,
        COUNT(*) AS extra_rows,
        ROUND(SUM(e.net_amount), 2) AS extra_net_amount,
        ROUND(SUM(e.net_amount * fx.rate_to_usd), 2) AS extra_net_usd
    FROM v_provider_event_ranked e
    JOIN fx_rates fx ON fx.currency = e.currency
    WHERE e.event_row_number > 1
    GROUP BY e.merchant_order_id
),
provider_capture_stats AS (
    SELECT
        r.merchant_order_id AS order_id,
        ROUND(SUM(CASE WHEN r.capture_rank > 1 THEN r.net_amount ELSE 0 END), 2) AS extra_capture_net_amount,
        ROUND(SUM(CASE WHEN r.capture_rank > 1 THEN r.net_amount * fx.rate_to_usd ELSE 0 END), 2) AS extra_capture_net_usd
    FROM v_provider_capture_ranked r
    JOIN fx_rates fx ON fx.currency = r.currency
    GROUP BY r.merchant_order_id
),
internal_entry_stats AS (
    SELECT
        r.order_id,
        ROUND(SUM(CASE WHEN r.entry_rank > 1 THEN r.booked_amount ELSE 0 END), 2) AS extra_internal_amount,
        ROUND(SUM(CASE WHEN r.entry_rank > 1 THEN r.booked_amount * fx.rate_to_usd ELSE 0 END), 2) AS extra_internal_usd
    FROM v_internal_order_ranked r
    JOIN fx_rates fx ON fx.currency = r.currency
    GROUP BY r.order_id
),
order_keys AS (
    SELECT merchant_order_id AS order_id FROM v_provider_unique_events
    UNION
    SELECT order_id FROM v_internal_unique_entries
),
joined AS (
    SELECT
        k.order_id,
        p.provider_txn_id,
        p.captured_date AS provider_captured_date,
        p.settlement_date AS provider_settlement_date,
        p.method AS provider_method,
        p.gross_amount AS provider_gross_amount,
        p.fee_amount AS provider_fee_amount,
        p.net_amount AS provider_net_amount,
        p.currency AS provider_currency,
        COALESCE(p.capture_count, 0) AS provider_capture_count,
        COALESCE(pe.extra_rows, 0) AS provider_export_extra_rows,
        i.billing_entry_id AS internal_billing_entry_id,
        i.invoice_id AS internal_invoice_id,
        i.customer_id AS internal_customer_id,
        i.invoice_date AS internal_invoice_date,
        i.booked_payment_date AS internal_booked_payment_date,
        i.booked_amount AS internal_booked_amount,
        i.currency AS internal_currency,
        i.region AS internal_region,
        i.billing_status AS internal_billing_status,
        COALESCE(i.entry_count, 0) AS internal_entry_count,
        ROUND(COALESCE(p.net_amount * pfx.rate_to_usd, 0), 2) AS provider_net_usd,
        ROUND(COALESCE(i.booked_amount * ifx.rate_to_usd, 0), 2) AS internal_booked_usd,
        CASE
            WHEN p.provider_txn_id IS NOT NULL AND i.billing_entry_id IS NOT NULL
            THEN CAST(julianday(i.booked_payment_date) - julianday(p.captured_date) AS INTEGER)
            ELSE NULL
        END AS date_difference_days,
        ROUND(COALESCE(pe.extra_net_usd, 0), 2) AS provider_export_extra_usd,
        ROUND(COALESCE(pc.extra_capture_net_usd, 0), 2) AS provider_duplicate_capture_usd,
        ROUND(COALESCE(ie.extra_internal_usd, 0), 2) AS internal_duplicate_entry_usd,
        CASE
            WHEN p.provider_txn_id IS NOT NULL AND i.billing_entry_id IS NOT NULL
            THEN ROUND(
                ROUND(p.net_amount * pfx.rate_to_usd, 2)
                - ROUND(i.booked_amount * ifx.rate_to_usd, 2), 2
            )
            ELSE NULL
        END AS amount_difference_usd
    FROM order_keys k
    LEFT JOIN v_provider_primary p ON p.merchant_order_id = k.order_id
    LEFT JOIN v_internal_primary i ON i.order_id = k.order_id
    LEFT JOIN fx_rates pfx ON pfx.currency = p.currency
    LEFT JOIN fx_rates ifx ON ifx.currency = i.currency
    LEFT JOIN provider_export_stats pe ON pe.order_id = k.order_id
    LEFT JOIN provider_capture_stats pc ON pc.order_id = k.order_id
    LEFT JOIN internal_entry_stats ie ON ie.order_id = k.order_id
),
classified AS (
    SELECT
        j.*,
        CASE
            WHEN j.provider_txn_id IS NULL THEN 'INTERNAL_ONLY'
            WHEN j.internal_billing_entry_id IS NULL THEN 'PROVIDER_ONLY'
            WHEN j.provider_export_extra_rows > 0 THEN 'PROVIDER_EXPORT_DUPLICATE'
            WHEN j.provider_capture_count > 1 THEN 'DUPLICATE_PROVIDER_CAPTURE'
            WHEN j.internal_entry_count > 1 THEN 'DUPLICATE_INTERNAL_ENTRY'
            WHEN j.provider_currency <> j.internal_currency THEN 'CURRENCY_MISMATCH'
            WHEN ABS(j.provider_net_amount - j.internal_booked_amount) > 0.01
                 AND ABS(j.internal_booked_amount - j.provider_gross_amount) <= 0.01
                THEN 'AMOUNT_MISMATCH_FEE'
            WHEN ABS(j.provider_net_amount - j.internal_booked_amount) > 0.01
                THEN 'AMOUNT_MISMATCH_UNEXPLAINED'
            WHEN ABS(j.date_difference_days) > 1 THEN 'DATE_MISMATCH'
            WHEN ABS(j.date_difference_days) = 1 THEN 'MATCHED_TIMING_DIFFERENCE'
            ELSE 'MATCHED'
        END AS reconciliation_status
    FROM joined j
)
SELECT
    c.*,
    CASE
        WHEN reconciliation_status = 'PROVIDER_ONLY' THEN ROUND(provider_net_usd, 2)
        WHEN reconciliation_status = 'INTERNAL_ONLY' THEN ROUND(internal_booked_usd, 2)
        WHEN reconciliation_status = 'PROVIDER_EXPORT_DUPLICATE' THEN provider_export_extra_usd
        WHEN reconciliation_status = 'DUPLICATE_PROVIDER_CAPTURE' THEN provider_duplicate_capture_usd
        WHEN reconciliation_status = 'DUPLICATE_INTERNAL_ENTRY' THEN internal_duplicate_entry_usd
        WHEN reconciliation_status IN ('CURRENCY_MISMATCH', 'AMOUNT_MISMATCH_FEE', 'AMOUNT_MISMATCH_UNEXPLAINED')
            THEN ROUND(ABS(amount_difference_usd), 2)
        ELSE 0.0
    END AS estimated_exposure_usd,
    CASE
        WHEN reconciliation_status = 'PROVIDER_ONLY' THEN 'Unapplied provider receipt: cash recorded with no internal order'
        WHEN reconciliation_status = 'INTERNAL_ONLY' THEN 'Booked receipt missing from provider file'
        WHEN reconciliation_status = 'PROVIDER_EXPORT_DUPLICATE' THEN 'Exact provider export rows repeated: overstatement to remove'
        WHEN reconciliation_status = 'DUPLICATE_PROVIDER_CAPTURE' THEN 'Multiple distinct provider captures for one order: excess capture to review'
        WHEN reconciliation_status = 'DUPLICATE_INTERNAL_ENTRY' THEN 'Duplicate internal posting for one order: excess entry to reverse'
        WHEN reconciliation_status = 'CURRENCY_MISMATCH' THEN 'Same numeric amount booked in a different currency'
        WHEN reconciliation_status = 'AMOUNT_MISMATCH_FEE' THEN 'Booked amount equals provider gross: processor fee not deducted'
        WHEN reconciliation_status = 'AMOUNT_MISMATCH_UNEXPLAINED' THEN 'Unresolved amount difference not explained by the processor fee'
        WHEN reconciliation_status = 'DATE_MISMATCH' THEN 'Internal payment date differs from provider capture date by more than one day'
        ELSE 'No exception'
    END AS exposure_basis,
    CASE reconciliation_status
        WHEN 'PROVIDER_ONLY' THEN 1
        WHEN 'INTERNAL_ONLY' THEN 2
        WHEN 'DUPLICATE_PROVIDER_CAPTURE' THEN 3
        WHEN 'PROVIDER_EXPORT_DUPLICATE' THEN 4
        WHEN 'DUPLICATE_INTERNAL_ENTRY' THEN 5
        WHEN 'AMOUNT_MISMATCH_UNEXPLAINED' THEN 6
        WHEN 'AMOUNT_MISMATCH_FEE' THEN 7
        WHEN 'CURRENCY_MISMATCH' THEN 8
        WHEN 'DATE_MISMATCH' THEN 9
        WHEN 'MATCHED_TIMING_DIFFERENCE' THEN 10
        ELSE 99
    END AS priority_rank,
    CASE
        WHEN reconciliation_status IN ('MATCHED', 'MATCHED_TIMING_DIFFERENCE') THEN 0
        ELSE 1
    END AS requires_review
FROM classified c;
