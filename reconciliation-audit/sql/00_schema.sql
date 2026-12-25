PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS payments_provider;
CREATE TABLE payments_provider (
    provider_txn_id     TEXT NOT NULL,
    merchant_order_id   TEXT NOT NULL,
    captured_date       TEXT NOT NULL,
    settlement_date     TEXT NOT NULL,
    gross_amount        NUMERIC NOT NULL CHECK (gross_amount > 0),
    fee_amount          NUMERIC NOT NULL CHECK (fee_amount >= 0),
    net_amount          NUMERIC NOT NULL CHECK (net_amount > 0),
    currency            TEXT NOT NULL CHECK (length(currency) = 3),
    method              TEXT NOT NULL
);
CREATE INDEX ix_provider_event ON payments_provider(provider_txn_id);
CREATE INDEX ix_provider_order ON payments_provider(merchant_order_id);

DROP TABLE IF EXISTS internal_billing;
CREATE TABLE internal_billing (
    billing_entry_id    TEXT NOT NULL,
    invoice_id          TEXT NOT NULL,
    order_id            TEXT NOT NULL,
    customer_id         TEXT NOT NULL,
    invoice_date        TEXT NOT NULL,
    booked_payment_date TEXT NOT NULL,
    booked_amount       NUMERIC NOT NULL CHECK (booked_amount > 0),
    currency            TEXT NOT NULL CHECK (length(currency) = 3),
    region              TEXT NOT NULL,
    billing_status      TEXT NOT NULL
);
CREATE INDEX ix_billing_entry ON internal_billing(billing_entry_id);
CREATE INDEX ix_billing_order ON internal_billing(order_id);

DROP TABLE IF EXISTS fx_rates;
CREATE TABLE fx_rates (
    currency    TEXT PRIMARY KEY,
    rate_to_usd NUMERIC NOT NULL CHECK (rate_to_usd > 0),
    rate_date   TEXT NOT NULL
);
