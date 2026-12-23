-- Сводка по правилам качества данных.
-- Одна строка может нарушать несколько правил, поэтому сумма замечаний
-- может быть больше числа уникальных проблемных строк (строка TOTAL).
WITH duplicate_ids AS (
    SELECT order_id
    FROM orders_raw
    GROUP BY order_id
    HAVING COUNT(*) > 1
),
flagged AS (
    SELECT
        o.*,
        CASE WHEN o.order_id IN (SELECT order_id FROM duplicate_ids) THEN 1 ELSE 0 END AS f_duplicate,
        CASE WHEN COALESCE(TRIM(o.region), '') NOT IN (
            'Москва', 'Санкт-Петербург', 'Новосибирск', 'Иркутск',
            'Екатеринбург', 'Казань', 'Краснодар', 'Владивосток'
        ) THEN 1 ELSE 0 END AS f_region,
        CASE WHEN COALESCE(TRIM(o.manager), '') NOT IN (
            'Анна Соколова', 'Дмитрий Орлов', 'Мария Лебедева', 'Илья Ковалёв',
            'Елена Морозова', 'Сергей Волков', 'Ольга Никитина', 'Павел Фролов'
        ) THEN 1 ELSE 0 END AS f_manager,
        CASE WHEN COALESCE(TRIM(o.category), '') NOT IN (
            'Канцелярия', 'Бумага и расходники', 'Электроника',
            'Офисная мебель', 'Товары для кухни'
        ) THEN 1 ELSE 0 END AS f_category,
        CASE WHEN COALESCE(TRIM(o.channel), '') NOT IN (
            'Сайт', 'Маркетплейс', 'Менеджер', 'Партнёр'
        ) THEN 1 ELSE 0 END AS f_channel,
        CASE WHEN COALESCE(TRIM(o.status), '') NOT IN (
            'Доставлен', 'Отменён', 'Возврат', 'В пути'
        ) THEN 1 ELSE 0 END AS f_status,
        CASE WHEN o.quantity IS NULL
                  OR typeof(o.quantity) NOT IN ('integer', 'real')
                  OR o.quantity <= 0 THEN 1 ELSE 0 END AS f_quantity,
        CASE WHEN o.unit_price IS NULL
                  OR typeof(o.unit_price) NOT IN ('integer', 'real')
                  OR o.unit_price <= 0 THEN 1 ELSE 0 END AS f_price,
        CASE WHEN o.discount_pct IS NULL
                  OR typeof(o.discount_pct) NOT IN ('integer', 'real')
                  OR o.discount_pct < 0 OR o.discount_pct > 100 THEN 1 ELSE 0 END AS f_discount,
        CASE WHEN o.order_date IS NULL
                  OR date(o.order_date) IS NULL
                  OR date(o.order_date) <> o.order_date
                  OR o.order_date < '2026-08-01'
                  OR o.order_date > '2026-11-30' THEN 1 ELSE 0 END AS f_order_date,
        CASE WHEN o.ship_date IS NOT NULL AND TRIM(o.ship_date) <> ''
                  AND date(o.ship_date) IS NOT NULL
                  AND o.ship_date < o.order_date THEN 1 ELSE 0 END AS f_ship_before_order,
        CASE WHEN o.delivery_date IS NOT NULL AND TRIM(o.delivery_date) <> ''
                  AND o.ship_date IS NOT NULL AND TRIM(o.ship_date) <> ''
                  AND date(o.delivery_date) IS NOT NULL AND date(o.ship_date) IS NOT NULL
                  AND o.delivery_date < o.ship_date THEN 1 ELSE 0 END AS f_delivery_before_ship
    FROM orders_raw AS o
)
SELECT 'R01' AS rule_code, 'Дубликаты order_id' AS rule, SUM(f_duplicate) AS rows_affected FROM flagged
UNION ALL SELECT 'R02', 'Регион не из справочника', SUM(f_region) FROM flagged
UNION ALL SELECT 'R03', 'Менеджер не из справочника', SUM(f_manager) FROM flagged
UNION ALL SELECT 'R04', 'Категория не из справочника', SUM(f_category) FROM flagged
UNION ALL SELECT 'R05', 'Канал не из справочника', SUM(f_channel) FROM flagged
UNION ALL SELECT 'R06', 'Статус не из справочника', SUM(f_status) FROM flagged
UNION ALL SELECT 'R07', 'Количество <= 0', SUM(f_quantity) FROM flagged
UNION ALL SELECT 'R08', 'Цена <= 0', SUM(f_price) FROM flagged
UNION ALL SELECT 'R09', 'Скидка вне диапазона 0–100%', SUM(f_discount) FROM flagged
UNION ALL SELECT 'R10', 'Дата заказа вне периода', SUM(f_order_date) FROM flagged
UNION ALL SELECT 'R11', 'Отгрузка раньше заказа', SUM(f_ship_before_order) FROM flagged
UNION ALL SELECT 'R12', 'Доставка раньше отгрузки', SUM(f_delivery_before_ship) FROM flagged
UNION ALL
SELECT
    'TOTAL',
    'Строк с критическими ошибками (уникальные)',
    SUM(CASE WHEN (
        f_duplicate + f_region + f_manager + f_category + f_channel + f_status
        + f_quantity + f_price + f_discount + f_order_date
        + f_ship_before_order + f_delivery_before_ship
    ) > 0 THEN 1 ELSE 0 END)
FROM flagged;
