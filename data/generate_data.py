"""Генератор учебного набора данных для портфолио.

Все записи синтетические. Компания, клиенты, менеджеры и показатели
вымышлены. Скрипт детерминирован: при одном seed получается один и тот же
набор данных, включая намеренно внесённые ошибки качества.

Запуск:
    python generate_data.py
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path


SEED = 20261224
ROOT = Path(__file__).resolve().parent
PERIOD_START = date(2026, 8, 1)
PERIOD_END = date(2026, 11, 30)
SNAPSHOT_DATE = date(2026, 12, 1)

REGIONS = [
    "Москва",
    "Санкт-Петербург",
    "Новосибирск",
    "Иркутск",
    "Екатеринбург",
    "Казань",
    "Краснодар",
    "Владивосток",
]
REGION_WEIGHTS = [0.28, 0.17, 0.12, 0.07, 0.11, 0.09, 0.10, 0.06]

MANAGERS = [
    "Анна Соколова",
    "Дмитрий Орлов",
    "Мария Лебедева",
    "Илья Ковалёв",
    "Елена Морозова",
    "Сергей Волков",
    "Ольга Никитина",
    "Павел Фролов",
]

CHANNELS = ["Сайт", "Маркетплейс", "Менеджер", "Партнёр"]
CHANNEL_WEIGHTS = [0.28, 0.34, 0.28, 0.10]
CHANNEL_DISCOUNTS = {
    "Сайт": [0, 0, 3, 5, 5, 7, 10, 12],
    "Маркетплейс": [5, 7, 10, 10, 12, 15, 15, 20],
    "Менеджер": [0, 3, 5, 5, 7, 10, 12],
    "Партнёр": [5, 7, 10, 10, 12, 15],
}

# Категория, товар, цена, максимальное количество, вес выбора.
PRODUCTS = [
    ("Канцелярия", "Ручки шариковые, 50 шт.", 450, 8, 8),
    ("Канцелярия", "Тетради офисные, 10 шт.", 180, 12, 10),
    ("Канцелярия", "Степлер офисный", 890, 3, 3),
    ("Канцелярия", "Папка-регистратор", 320, 8, 6),
    ("Бумага и расходники", "Бумага А4, 500 листов", 410, 10, 10),
    ("Бумага и расходники", "Картридж лазерный", 3490, 2, 3),
    ("Бумага и расходники", "Скотч упаковочный", 140, 10, 5),
    ("Бумага и расходники", "Салфетки офисные", 95, 12, 4),
    ("Электроника", "Клавиатура проводная", 1250, 3, 4),
    ("Электроника", "Мышь беспроводная", 980, 2, 4),
    ("Электроника", "Наушники офисные", 2750, 2, 2),
    ("Электроника", "Веб-камера HD", 3290, 2, 2),
    ("Офисная мебель", "Кресло офисное", 12500, 2, 2),
    ("Офисная мебель", "Стол письменный", 8900, 1, 1),
    ("Офисная мебель", "Тумба под документы", 5100, 1, 1),
    ("Офисная мебель", "Полка настенная", 2400, 2, 2),
    ("Товары для кухни", "Чайник электрический", 2900, 2, 3),
    ("Товары для кухни", "Кофемашина капсульная", 9900, 1, 1),
    ("Товары для кухни", "Кружка керамическая", 390, 12, 5),
    ("Товары для кухни", "Набор посуды", 5750, 1, 1),
]

STATUSES = ["Доставлен", "Отменён", "Возврат", "В пути"]
MONTHLY_TARGET_TOTALS = {
    "2026-08": 300_000,
    "2026-09": 320_000,
    "2026-10": 345_000,
    "2026-11": 380_000,
}
# Доли квартального плана, закреплённые за менеджерами. Сумма долей = 1.
MANAGER_TARGET_SHARE = {
    "Дмитрий Орлов": 0.16,
    "Ольга Никитина": 0.14,
    "Сергей Волков": 0.13,
    "Павел Фролов": 0.12,
    "Анна Соколова": 0.12,
    "Елена Морозова": 0.11,
    "Илья Ковалёв": 0.11,
    "Мария Лебедева": 0.11,
}
MONTHS = [
    ("2026-08", "Август 2026", date(2026, 8, 1), date(2026, 8, 31), 130),
    ("2026-09", "Сентябрь 2026", date(2026, 9, 1), date(2026, 9, 30), 135),
    ("2026-10", "Октябрь 2026", date(2026, 10, 1), date(2026, 10, 31), 145),
    ("2026-11", "Ноябрь 2026", date(2026, 11, 1), date(2026, 11, 30), 150),
]

ORDER_FIELDS = [
    "order_id",
    "order_date",
    "customer_id",
    "region",
    "channel",
    "manager",
    "category",
    "product",
    "quantity",
    "unit_price",
    "discount_pct",
    "status",
    "ship_date",
    "delivery_date",
]


def iso(value: date | None) -> str:
    return value.isoformat() if value else ""


def amount(order: dict) -> float:
    return round(
        order["quantity"] * order["unit_price"] * (1 - order["discount_pct"] / 100),
        2,
    )


def build_targets(managers: list[str]) -> list[dict]:
    """Квартальный план: фиксированные цели по месяцам и долям менеджеров."""
    targets: list[dict] = []
    for month_code, _, _, _, _ in MONTHS:
        total = MONTHLY_TARGET_TOTALS[month_code]
        for manager in managers:
            value = int(round(total * MANAGER_TARGET_SHARE[manager] / 1000.0) * 1000)
            targets.append(
                {
                    "month_code": month_code,
                    "manager": manager,
                    "revenue_target": max(5000, value),
                }
            )
    return targets


def make_clean_orders(rng: random.Random) -> list[dict]:
    orders: list[dict] = []
    for month_code, _, _, _, count in MONTHS:
        year, month = map(int, month_code.split("-"))
        days_in_month = (date(year + (month == 12), month % 12 + 1, 1) - date(year, month, 1)).days
        # Распределяем заказы между менеджерами почти поровну, чтобы в
        # небольшой выборке не возникало случайных перекосов в 5–8 раз.
        manager_pool = [MANAGERS[i % len(MANAGERS)] for i in range(count)]
        rng.shuffle(manager_pool)
        for index in range(1, count + 1):
            order_date = date(year, month, rng.randint(1, days_in_month))
            region = rng.choices(REGIONS, weights=REGION_WEIGHTS, k=1)[0]
            channel = rng.choices(CHANNELS, weights=CHANNEL_WEIGHTS, k=1)[0]
            manager = manager_pool[index - 1]
            category, product, price, max_qty, _ = rng.choices(
                PRODUCTS, weights=[row[4] for row in PRODUCTS], k=1
            )[0]
            quantity = rng.randint(1, max_qty)
            discount_pct = rng.choice(CHANNEL_DISCOUNTS[channel])
            customer_id = f"C{rng.randint(1, 180):04d}"

            if order_date >= date(2026, 11, 28):
                status = rng.choices(
                    ["Доставлен", "В пути", "Отменён", "Возврат"],
                    weights=[0.55, 0.30, 0.05, 0.10],
                    k=1,
                )[0]
            else:
                status = rng.choices(
                    ["Доставлен", "Отменён", "Возврат"],
                    weights=[0.90, 0.06, 0.04],
                    k=1,
                )[0]

            ship_date = None
            delivery_date = None
            if status in ("Доставлен", "Возврат"):
                ship_date = order_date + timedelta(days=rng.randint(1, 4))
                delivery_date = ship_date + timedelta(days=rng.randint(1, 5))
            elif status == "В пути":
                ship_date = order_date + timedelta(days=rng.randint(1, 2))

            orders.append(
                {
                    "order_id": f"ORD-{year % 100:02d}{month:02d}-{index:04d}",
                    "order_date": order_date,
                    "customer_id": customer_id,
                    "region": region,
                    "channel": channel,
                    "manager": manager,
                    "category": category,
                    "product": product,
                    "quantity": quantity,
                    "unit_price": price,
                    "discount_pct": discount_pct,
                    "status": status,
                    "ship_date": ship_date,
                    "delivery_date": delivery_date,
                    "_comment": "",
                }
            )
    return orders


def add_quality_anomalies(orders: list[dict], rng: random.Random) -> list[str]:
    """Добавляет 10 лишних строк и возвращает список комментариев QA."""
    # 1. Дубль реальной доставленной строки. Ошибка затрагивает обе строки.
    donor = next(
        order
        for order in orders
        if order["order_date"].month == 11
        and order["order_date"].day <= 25
        and order["status"] == "Доставлен"
        and order["region"] == "Москва"
    )
    donor["_comment"] = "Дубликат order_id — запись встречается 2 раза"
    duplicate = dict(donor)
    duplicate["_comment"] = donor["_comment"]
    orders.append(duplicate)

    def anomaly(**overrides: object) -> dict:
        base = {
            "order_id": "ORD-0000-0000",
            "order_date": date(2026, 10, 10),
            "customer_id": "C0099",
            "region": "Москва",
            "channel": "Менеджер",
            "manager": "Анна Соколова",
            "category": "Канцелярия",
            "product": "Тетради офисные, 10 шт.",
            "quantity": 2,
            "unit_price": 180,
            "discount_pct": 0,
            "status": "Доставлен",
            "ship_date": date(2026, 10, 12),
            "delivery_date": date(2026, 10, 15),
            "_comment": "",
        }
        base.update(overrides)
        return base

    # 2. Не указан регион.
    orders.append(
        anomaly(
            order_id="ORD-2609-9001",
            order_date=date(2026, 9, 14),
            region="",
            manager="Анна Соколова",
            quantity=4,
            unit_price=450,
            discount_pct=5,
            ship_date=date(2026, 9, 16),
            delivery_date=date(2026, 9, 18),
            _comment="Регион не указан или отсутствует в справочнике",
        )
    )
    # 3. Не указан менеджер.
    orders.append(
        anomaly(
            order_id="ORD-2610-9001",
            order_date=date(2026, 10, 7),
            manager="",
            channel="Сайт",
            product="Бумага А4, 500 листов",
            quantity=5,
            unit_price=410,
            ship_date=date(2026, 10, 9),
            delivery_date=date(2026, 10, 12),
            _comment="Менеджер не указан или отсутствует в справочнике",
        )
    )
    # 4. Отрицательное количество.
    orders.append(
        anomaly(
            order_id="ORD-2608-9001",
            order_date=date(2026, 8, 19),
            region="Иркутск",
            manager="Дмитрий Орлов",
            product="Бумага А4, 500 листов",
            quantity=-3,
            unit_price=410,
            ship_date=date(2026, 8, 21),
            delivery_date=date(2026, 8, 24),
            _comment="Количество ≤ 0",
        )
    )
    # 5. Нулевая цена.
    orders.append(
        anomaly(
            order_id="ORD-2611-9001",
            order_date=date(2026, 11, 11),
            region="Казань",
            manager="Мария Лебедева",
            category="Офисная мебель",
            product="Кресло офисное",
            quantity=1,
            unit_price=0,
            discount_pct=10,
            ship_date=date(2026, 11, 13),
            delivery_date=date(2026, 11, 17),
            _comment="Цена ≤ 0",
        )
    )
    # 6. Скидка 120%.
    orders.append(
        anomaly(
            order_id="ORD-2609-9002",
            order_date=date(2026, 9, 23),
            region="Новосибирск",
            manager="Илья Ковалёв",
            category="Товары для кухни",
            product="Кофемашина капсульная",
            quantity=1,
            unit_price=9900,
            discount_pct=120,
            ship_date=date(2026, 9, 25),
            delivery_date=date(2026, 9, 29),
            _comment="Скидка вне диапазона 0–100%",
        )
    )
    # 7. Неизвестный статус.
    orders.append(
        anomaly(
            order_id="ORD-2610-9002",
            order_date=date(2026, 10, 18),
            region="Санкт-Петербург",
            manager="Елена Морозова",
            channel="Сайт",
            product="Бумага А4, 500 листов",
            quantity=6,
            unit_price=410,
            status="Уточняется",
            ship_date=date(2026, 10, 20),
            delivery_date=date(2026, 10, 23),
            _comment="Статус отсутствует в справочнике",
        )
    )
    # 8. Отгрузка раньше заказа.
    orders.append(
        anomaly(
            order_id="ORD-2610-9003",
            order_date=date(2026, 10, 22),
            region="Краснодар",
            manager="Сергей Волков",
            channel="Сайт",
            category="Электроника",
            product="Мышь беспроводная",
            quantity=2,
            unit_price=980,
            discount_pct=5,
            ship_date=date(2026, 10, 18),
            delivery_date=date(2026, 10, 25),
            _comment="Дата отгрузки раньше даты заказа",
        )
    )
    # 9. Доставка раньше отгрузки.
    orders.append(
        anomaly(
            order_id="ORD-2611-9002",
            order_date=date(2026, 11, 17),
            region="Владивосток",
            manager="Ольга Никитина",
            channel="Сайт",
            product="Тетради офисные, 10 шт.",
            quantity=5,
            unit_price=180,
            ship_date=date(2026, 11, 20),
            delivery_date=date(2026, 11, 19),
            _comment="Дата доставки раньше даты отгрузки",
        )
    )
    # 10. Заказ вне периода / в будущем относительно среза.
    orders.append(
        anomaly(
            order_id="ORD-2701-9001",
            order_date=date(2027, 1, 5),
            region="Екатеринбург",
            manager="Павел Фролов",
            channel="Сайт",
            category="Электроника",
            product="Клавиатура проводная",
            quantity=1,
            unit_price=1250,
            status="В пути",
            ship_date=date(2027, 1, 6),
            delivery_date=None,
            _comment="Дата заказа вне отчётного периода (в будущем)",
        )
    )
    return []


def calculate_metadata(orders: list[dict], rng: random.Random) -> dict:
    # Дубликаты и прочие аномалии не участвуют в расчёте плана.
    bad_ids = {key for key, count in Counter(o["order_id"] for o in orders).items() if count > 1}
    clean = [
        o
        for o in orders
        if not o["_comment"]
        and o["order_id"] not in bad_ids
        and o["status"] in STATUSES
        and o["order_date"] <= PERIOD_END
    ]
    delivered = [o for o in clean if o["status"] == "Доставлен"]

    overall_by_region = defaultdict(float)
    overall_by_category = defaultdict(float)
    overall_by_manager = defaultdict(float)
    for order in delivered:
        overall_by_region[order["region"]] += amount(order)
        overall_by_category[order["category"]] += amount(order)
        overall_by_manager[order["manager"]] += amount(order)

    regions = sorted(REGIONS, key=lambda name: (-overall_by_region[name], name))
    categories = sorted(overall_by_category, key=lambda name: (-overall_by_category[name], name))
    managers = sorted(MANAGERS, key=lambda name: (-overall_by_manager[name], name))

    targets = build_targets(managers)

    summary_by_month = []
    for month_code, label, _, _, _ in MONTHS:
        rows = [o for o in clean if o["order_date"].strftime("%Y-%m") == month_code]
        delivered_rows = [o for o in rows if o["status"] == "Доставлен"]
        revenue = sum(amount(o) for o in delivered_rows)
        target = sum(t["revenue_target"] for t in targets if t["month_code"] == month_code)
        summary_by_month.append(
            {
                "month_code": month_code,
                "label": label,
                "valid_orders": len(rows),
                "delivered_orders": len(delivered_rows),
                "in_transit_orders": sum(o["status"] == "В пути" for o in rows),
                "revenue": round(revenue, 2),
                "target": target,
                "plan_pct": round(revenue / target, 6) if target else None,
            }
        )

    issue_counts = Counter()
    for order in orders:
        if order["_comment"]:
            issue_counts["flagged_rows"] += 1
    for key, count in Counter(o["order_id"] for o in orders).items():
        if count > 1:
            issue_counts["duplicate_rows"] += count
    issue_counts["blank_region"] = sum(not o["region"] for o in orders)
    issue_counts["blank_manager"] = sum(not o["manager"] for o in orders)
    issue_counts["status_not_in_list"] = sum(o["status"] not in STATUSES for o in orders)
    issue_counts["quantity_le_zero"] = sum(o["quantity"] <= 0 for o in orders)
    issue_counts["price_le_zero"] = sum(o["unit_price"] <= 0 for o in orders)
    issue_counts["discount_out_of_range"] = sum(
        o["discount_pct"] < 0 or o["discount_pct"] > 100 for o in orders
    )
    issue_counts["date_out_of_period"] = sum(
        o["order_date"] < PERIOD_START or o["order_date"] > PERIOD_END for o in orders
    )
    issue_counts["ship_before_order"] = sum(
        o["ship_date"] is not None and o["ship_date"] < o["order_date"] for o in orders
    )
    issue_counts["delivery_before_ship"] = sum(
        o["delivery_date"] is not None
        and o["ship_date"] is not None
        and o["delivery_date"] < o["ship_date"]
        for o in orders
    )
    issue_counts["total_rows"] = len(orders)

    return {
        "seed": SEED,
        "generated_for": "учебное портфолио; данные синтетические",
        "company": "ООО «Вектра» — вымышленный поставщик товаров для офиса",
        "snapshot_date": SNAPSHOT_DATE.isoformat(),
        "period_start": PERIOD_START.isoformat(),
        "period_end": PERIOD_END.isoformat(),
        "months": [
            {
                "code": code,
                "label": label,
                "start": start.isoformat(),
                "end": end.isoformat(),
            }
            for code, label, start, end, _ in MONTHS
        ],
        "regions": regions,
        "categories": categories,
        "managers": managers,
        "channels": CHANNELS,
        "statuses": STATUSES,
        "cleaned_rows": len(clean),
        "raw_rows": len(orders),
        "summary_by_month": summary_by_month,
        "quality": dict(issue_counts),
        "deliberate_issue_count": sum(issue_counts.values())
        - issue_counts["total_rows"],
    }


def main() -> None:
    rng = random.Random(SEED)
    orders = make_clean_orders(rng)
    add_quality_anomalies(orders, rng)
    orders.sort(key=lambda o: (o["order_date"], o["order_id"], o["_comment"]))
    metadata = calculate_metadata(orders, rng)

    with (ROOT / "orders.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=ORDER_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for order in orders:
            row = {key: order[key] for key in ORDER_FIELDS}
            row["order_date"] = iso(order["order_date"])
            row["ship_date"] = iso(order["ship_date"])
            row["delivery_date"] = iso(order["delivery_date"])
            writer.writerow(row)

    # Комментарии идут в том же порядке, что и строки orders.csv.
    # Они нужны только для демонстрационного листа «Проверка_данных»:
    # статус QA в Excel пересчитывается формулами, а комментарии — статичный
    # срез для наглядности.
    (ROOT / "qa_comments.json").write_text(
        json.dumps([order["_comment"] for order in orders], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )

    targets = build_targets(metadata["managers"])
    with (ROOT / "targets.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=["month_code", "manager", "revenue_target"])
        writer.writeheader()
        writer.writerows(targets)

    (ROOT / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"Сгенерировано строк: {len(orders)} (включая {metadata['quality']['flagged_rows']} с ошибками)")
    print(f"Валидных строк для расчётов: {metadata['cleaned_rows']}")
    print(f"Целей по месяцам и менеджерам: {len(targets)}")
    for item in metadata["summary_by_month"]:
        print(
            f"{item['label']}: выручка {item['revenue']:,.2f} ₽, "
            f"доставлено {item['delivered_orders']} заказов, "
            f"выполнение плана {item['plan_pct']:.1%}, в пути {item['in_transit_orders']}"
        )


if __name__ == "__main__":
    main()
