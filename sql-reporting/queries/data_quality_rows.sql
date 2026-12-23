-- Построчный список проблемных записей с расшифровкой.
WITH duplicate_ids AS (
    SELECT order_id
    FROM orders_raw
    GROUP BY order_id
    HAVING COUNT(*) > 1
),
flagged AS (
    SELECT
        o.rowid AS source_rowid,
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
),
issues AS (
    SELECT
        *,
        TRIM(
            CASE WHEN f_duplicate = 1 THEN 'R01 Дубликат order_id. ' ELSE '' END ||
            CASE WHEN f_region = 1 THEN 'R02 Регион не указан или отсутствует в справочнике. ' ELSE '' END ||
            CASE WHEN f_manager = 1 THEN 'R03 Менеджер не указан или отсутствует в справочнике. ' ELSE '' END ||
            CASE WHEN f_category = 1 THEN 'R04 Категория отсутствует в справочнике. ' ELSE '' END ||
            CASE WHEN f_channel = 1 THEN 'R05 Канал отсутствует в справочнике. ' ELSE '' END ||
            CASE WHEN f_status = 1 THEN 'R06 Статус отсутствует в справочнике. ' ELSE '' END ||
            CASE WHEN f_quantity = 1 THEN 'R07 Количество <= 0. ' ELSE '' END ||
            CASE WHEN f_price = 1 THEN 'R08 Цена <= 0. ' ELSE '' END ||
            CASE WHEN f_discount = 1 THEN 'R09 Скидка вне диапазона 0–100%. ' ELSE '' END ||
            CASE WHEN f_order_date = 1 THEN 'R10 Дата заказа вне периода. ' ELSE '' END ||
            CASE WHEN f_ship_before_order = 1 THEN 'R11 Отгрузка раньше заказа. ' ELSE '' END ||
            CASE WHEN f_delivery_before_ship = 1 THEN 'R12 Доставка раньше отгрузки. ' ELSE '' END
        ) AS issues
    FROM flagged
)
SELECT
    ROW_NUMBER() OVER (ORDER BY order_date, order_id, source_rowid) AS row_num,
    order_id,
    order_date,
    region,
    manager,
    status,
    quantity,
    unit_price,
    discount_pct,
    ship_date,
    delivery_date,
    issues
FROM issues
WHERE (
    f_duplicate + f_region + f_manager + f_category + f_channel + f_status
    + f_quantity + f_price + f_discount + f_order_date
    + f_ship_before_order + f_delivery_before_ship
) > 0
ORDER BY order_date, order_id, source_rowid;
