"""Регрессионные проверки SQL-проекта на учебном наборе данных.

Запуск из корня репозитория:
    python -m unittest discover -s tests -p "test_*.py" -v
"""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = REPO_ROOT / "sql-reporting"
sys.path.insert(0, str(SQL_DIR))

import build_database  # noqa: E402


class ReportingSqlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmp.name) / "test-reporting.db"
        cls.db = build_database.build_database(cls.db_path)
        cls.metadata = json.loads(
            (REPO_ROOT / "data" / "metadata.json").read_text(encoding="utf-8")
        )

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls._tmp.cleanup()

    def test_source_and_clean_counts(self):
        raw = self.db.execute("SELECT COUNT(*) FROM orders_raw").fetchone()[0]
        clean = self.db.execute("SELECT COUNT(*) FROM v_orders_clean").fetchone()[0]
        self.assertEqual(raw, 570)
        self.assertEqual(clean, 559)
        self.assertEqual(raw - clean, 11)
        self.assertEqual(raw, self.metadata["raw_rows"])
        self.assertEqual(clean, self.metadata["cleaned_rows"])

    def test_no_flag_or_duplicate_leaks_into_clean_view(self):
        duplicate_counts = self.db.execute(
            "SELECT COUNT(*) FROM (SELECT order_id FROM v_orders_clean "
            "GROUP BY order_id HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        self.assertEqual(duplicate_counts, 0)
        for bad_id in ("ORD-2608-9001", "ORD-2609-9001", "ORD-2609-9002", "ORD-2701-9001"):
            count = self.db.execute(
                "SELECT COUNT(*) FROM v_orders_clean WHERE order_id = ?", (bad_id,)
            ).fetchone()[0]
            self.assertEqual(count, 0, bad_id)
        duplicate_rows = self.db.execute(
            "SELECT COUNT(*) FROM v_orders_clean WHERE order_id = 'ORD-2611-0004'"
        ).fetchone()[0]
        self.assertEqual(duplicate_rows, 0)
        self.assertEqual(
            self.db.execute(
                "SELECT COUNT(*) FROM orders_raw WHERE order_id = 'ORD-2611-0004'"
            ).fetchone()[0],
            2,
        )

    def test_total_recognized_revenue_and_orders(self):
        revenue, orders = self.db.execute(
            "SELECT ROUND(SUM(order_amount), 2), COUNT(*) FROM v_orders_clean "
            "WHERE status = 'Доставлен'"
        ).fetchone()
        self.assertAlmostEqual(revenue, 1_396_971.10, places=2)
        self.assertEqual(orders, 502)

    def test_monthly_kpi(self):
        sql = (SQL_DIR / "queries" / "monthly_kpi.sql").read_text(encoding="utf-8")
        cursor = self.db.execute(sql)
        columns = [item[0] for item in cursor.description]
        rows = {row[0]: dict(zip(columns, row)) for row in cursor.fetchall()}
        self.assertEqual(list(rows), ["2026-08", "2026-09", "2026-10", "2026-11"])
        expected = {
            "2026-08": (324_163.35, 121),
            "2026-09": (275_195.55, 120),
            "2026-10": (456_170.25, 133),
            "2026-11": (341_441.95, 128),
        }
        for month_code, (revenue, delivered) in expected.items():
            row = rows[month_code]
            self.assertAlmostEqual(row["revenue"], revenue, places=2)
            self.assertEqual(row["delivered_orders"], delivered)
            self.assertEqual(row["valid_orders"], next(
                m["valid_orders"] for m in self.metadata["summary_by_month"]
                if m["month_code"] == month_code
            ))
        nov = rows["2026-11"]
        self.assertAlmostEqual(nov["avg_order_value"], 2667.52, places=2)
        self.assertAlmostEqual(nov["plan"], 381_000.0, places=2)
        self.assertAlmostEqual(nov["plan_completion_pct"], 89.6, places=1)
        self.assertAlmostEqual(nov["revenue_mom_pct"], -25.2, places=1)
        self.assertAlmostEqual(nov["avg_order_value_mom_pct"], -22.2, places=1)
        self.assertAlmostEqual(nov["cancel_return_pct"], 12.8, places=1)
        self.assertEqual(nov["in_transit_orders"], 2)

    def test_weekly_full_weeks_and_reconciliation(self):
        sql = (SQL_DIR / "queries" / "weekly_kpi.sql").read_text(encoding="utf-8")
        cursor = self.db.execute(
            sql,
            {
                "period_start": self.metadata["period_start"],
                "period_end": self.metadata["period_end"],
            },
        )
        columns = [item[0] for item in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        self.assertEqual(len(rows), 17)
        self.assertEqual(rows[0]["week_start"], "2026-08-03")
        self.assertEqual(rows[-1]["week_start"], "2026-11-23")
        self.assertEqual(rows[-1]["week_end"], "2026-11-29")
        self.assertIsNone(rows[0]["revenue_wow_pct"])
        self.assertIsNone(rows[0]["revenue_4w_avg"])
        self.assertIsNone(rows[2]["revenue_4w_avg"])
        self.assertAlmostEqual(rows[3]["revenue_4w_avg"], 67_643.54, places=2)
        weekly_revenue = round(sum(row["revenue"] for row in rows), 2)
        self.assertAlmostEqual(weekly_revenue, 1_342_543.70, places=2)
        outside = round(1_396_971.10 - weekly_revenue, 2)
        self.assertAlmostEqual(outside, 54_427.40, places=2)
        self.assertAlmostEqual(outside + weekly_revenue, 1_396_971.10, places=2)

    def test_quality_rules_and_rows(self):
        sql = (SQL_DIR / "queries" / "data_quality_issues.sql").read_text(encoding="utf-8")
        rows = self.db.execute(sql).fetchall()
        counts = {code: affected for code, _, affected in rows}
        expected = {
            "R01": 2, "R02": 1, "R03": 1, "R04": 0, "R05": 0, "R06": 1,
            "R07": 1, "R08": 1, "R09": 1, "R10": 1, "R11": 1, "R12": 1,
            "TOTAL": 11,
        }
        self.assertEqual(counts, expected)
        self.assertEqual(sum(value for key, value in counts.items() if key != "TOTAL"), 11)
        row_sql = (SQL_DIR / "queries" / "data_quality_rows.sql").read_text(encoding="utf-8")
        detail = self.db.execute(row_sql).fetchall()
        self.assertEqual(len(detail), 11)
        self.assertTrue(all(item[-1] for item in detail))

    def test_latest_month_slices_reconcile(self):
        month = "2026-11"
        for filename, key in (
            ("regional_summary.sql", "region"),
            ("category_summary.sql", "category"),
            ("manager_plan.sql", "manager"),
        ):
            sql = (SQL_DIR / "queries" / filename).read_text(encoding="utf-8")
            cursor = self.db.execute(sql, {"month": month})
            columns = [item[0] for item in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
            self.assertGreater(len(rows), 0, filename)
            self.assertAlmostEqual(sum(row["revenue"] for row in rows), 341_441.95, places=2, msg=filename)
            if key == "region":
                self.assertEqual(len(rows), 8)
                self.assertEqual(rows[0]["region"], "Москва")
            if key == "category":
                self.assertEqual(len(rows), 5)
                self.assertEqual(rows[0]["category"], "Офисная мебель")
            if key == "manager":
                self.assertEqual(len(rows), 8)
                self.assertAlmostEqual(sum(row["plan"] for row in rows), 381_000.0, places=2)
                self.assertEqual(sum(row["plan_completion_pct"] >= 100 for row in rows), 4)
                self.assertEqual(rows[0]["manager"], "Мария Лебедева")
                self.assertAlmostEqual(rows[0]["plan_completion_pct"], 133.5, places=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
