-- Учебная схема SQLite для портфолио Reporting Analyst.
-- Все данные синтетические.

DROP VIEW IF EXISTS v_orders_clean;
DROP TABLE IF EXISTS targets;
DROP TABLE IF EXISTS orders_raw;

CREATE TABLE orders_raw (
    order_id       TEXT,
    order_date     TEXT,
    customer_id    TEXT,
    region         TEXT,
    channel        TEXT,
    manager        TEXT,
    category       TEXT,
    product        TEXT,
    quantity       REAL,
    unit_price     REAL,
    discount_pct   REAL,
    status         TEXT,
    ship_date      TEXT,
    delivery_date  TEXT
);

CREATE TABLE targets (
    month_code      TEXT NOT NULL,
    manager         TEXT NOT NULL,
    revenue_target  REAL NOT NULL,
    PRIMARY KEY (month_code, manager)
);

CREATE INDEX idx_orders_order_id ON orders_raw (order_id);
CREATE INDEX idx_orders_order_date ON orders_raw (order_date);
CREATE INDEX idx_orders_manager ON orders_raw (manager);

-- Слой очистки: в v_orders_clean попадают только строки, прошедшие
-- критические проверки. Логика совпадает с формулой QA в Excel-проекте.
CREATE VIEW v_orders_clean AS
WITH duplicate_ids AS (
    SELECT order_id
    FROM orders_raw
    GROUP BY order_id
    HAVING COUNT(*) > 1
)
SELECT
    o.order_id,
    o.order_date,
    o.customer_id,
    o.region,
    o.channel,
    o.manager,
    o.category,
    o.product,
    o.quantity,
    o.unit_price,
    o.discount_pct,
    o.status,
    o.ship_date,
    o.delivery_date,
    strftime('%Y-%m', o.order_date) AS month_code,
    ROUND(o.quantity * o.unit_price * (1 - o.discount_pct / 100.0), 2) AS order_amount
FROM orders_raw AS o
WHERE
    o.order_id NOT IN (SELECT order_id FROM duplicate_ids)
    AND COALESCE(TRIM(o.region), '') IN (
        'Москва', 'Санкт-Петербург', 'Новосибирск', 'Иркутск',
        'Екатеринбург', 'Казань', 'Краснодар', 'Владивосток'
    )
    AND COALESCE(TRIM(o.manager), '') IN (
        'Анна Соколова', 'Дмитрий Орлов', 'Мария Лебедева', 'Илья Ковалёв',
        'Елена Морозова', 'Сергей Волков', 'Ольга Никитина', 'Павел Фролов'
    )
    AND COALESCE(TRIM(o.category), '') IN (
        'Канцелярия', 'Бумага и расходники', 'Электроника',
        'Офисная мебель', 'Товары для кухни'
    )
    AND COALESCE(TRIM(o.channel), '') IN ('Сайт', 'Маркетплейс', 'Менеджер', 'Партнёр')
    AND COALESCE(TRIM(o.status), '') IN ('Доставлен', 'Отменён', 'Возврат', 'В пути')
    AND typeof(o.quantity) IN ('integer', 'real') AND o.quantity > 0
    AND typeof(o.unit_price) IN ('integer', 'real') AND o.unit_price > 0
    AND typeof(o.discount_pct) IN ('integer', 'real')
    AND o.discount_pct BETWEEN 0 AND 100
    AND date(o.order_date) IS NOT NULL
    AND date(o.order_date) = o.order_date
    AND o.order_date BETWEEN '2026-08-01' AND '2026-11-30'
    AND (
        o.ship_date IS NULL OR TRIM(o.ship_date) = ''
        OR date(o.ship_date) IS NULL
        OR o.ship_date >= o.order_date
    )
    AND (
        o.delivery_date IS NULL OR TRIM(o.delivery_date) = ''
        OR o.ship_date IS NULL OR TRIM(o.ship_date) = ''
        OR date(o.delivery_date) IS NULL
        OR o.delivery_date >= o.ship_date
    );
