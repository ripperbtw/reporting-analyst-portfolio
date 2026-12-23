"""Regression tests for the Kaggle CRM SQL reporting project."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = REPO_ROOT / "sql-reporting"
sys.path.insert(0, str(SQL_DIR))

import build_database  # noqa: E402


class CrmSqlReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db = build_database.build_database(Path(cls._tmp.name) / "test.db")

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls._tmp.cleanup()

    def rows(self, filename: str, params: dict | None = None):
        sql = (SQL_DIR / "queries" / filename).read_text(encoding="utf-8")
        cursor = self.db.execute(sql, params or {})
        columns = [item[0] for item in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def test_source_counts(self):
        raw = self.db.execute("SELECT COUNT(*) FROM sales_pipeline").fetchone()[0]
        won = self.db.execute("SELECT COUNT(*) FROM sales_pipeline WHERE deal_stage='Won'").fetchone()[0]
        lost = self.db.execute("SELECT COUNT(*) FROM sales_pipeline WHERE deal_stage='Lost'").fetchone()[0]
        open_deals = self.db.execute(
            "SELECT COUNT(*) FROM sales_pipeline WHERE deal_stage IN ('Engaging','Prospecting')"
        ).fetchone()[0]
        self.assertEqual(raw, 8800)
        self.assertEqual((won, lost, open_deals), (4238, 2473, 2089))
        self.assertEqual(won + lost, 6711)
        self.assertEqual(self.db.execute("SELECT COUNT(DISTINCT opportunity_id) FROM sales_pipeline").fetchone()[0], 8800)
        self.assertEqual(self.db.execute("SELECT COUNT(DISTINCT sales_agent) FROM sales_pipeline").fetchone()[0], 30)

    def test_full_year_metrics(self):
        revenue, avg_deal = self.db.execute(
            "SELECT ROUND(SUM(won_revenue),2), ROUND(SUM(won_revenue)/SUM(deal_stage='Won'),2) "
            "FROM v_opportunities WHERE deal_stage IN ('Won','Lost')"
        ).fetchone()
        win_rate, cycle = self.db.execute(
            "SELECT ROUND(100.0*SUM(deal_stage='Won')/COUNT(*),2), "
            "ROUND(AVG(CASE WHEN deal_stage='Won' THEN cycle_days END),2) "
            "FROM v_opportunities WHERE deal_stage IN ('Won','Lost')"
        ).fetchone()
        self.assertAlmostEqual(revenue, 10_005_534.00, places=2)
        self.assertAlmostEqual(avg_deal, 2_360.91, places=2)
        self.assertAlmostEqual(win_rate, 63.15, places=2)
        self.assertAlmostEqual(cycle, 51.78, places=2)

    def test_monthly_kpis(self):
        rows = self.rows("monthly_kpis.sql")
        self.assertEqual(len(rows), 10)
        by_month = {row["month_code"]: row for row in rows}
        self.assertEqual(list(by_month), ["2017-03", "2017-04", "2017-05", "2017-06", "2017-07",
                                          "2017-08", "2017-09", "2017-10", "2017-11", "2017-12"])
        march = by_month["2017-03"]
        self.assertEqual((march["closed_deals"], march["won_deals"], march["lost_deals"]), (647, 531, 116))
        self.assertAlmostEqual(march["won_revenue"], 1_134_672.0, places=2)
        self.assertAlmostEqual(march["win_rate_pct"], 82.1, places=1)
        self.assertIsNone(march["revenue_mom_pct"])
        december = by_month["2017-12"]
        self.assertEqual((december["closed_deals"], december["won_deals"], december["lost_deals"]), (651, 511, 140))
        self.assertAlmostEqual(december["won_revenue"], 1_131_573.0, places=2)
        self.assertAlmostEqual(december["win_rate_pct"], 78.5, places=1)
        self.assertAlmostEqual(december["avg_deal_size"], 2_214.43, places=2)
        self.assertAlmostEqual(december["revenue_mom_pct"], 20.5, places=1)
        self.assertAlmostEqual(sum(row["won_revenue"] for row in rows), 10_005_534.0, places=2)
        self.assertEqual(sum(row["won_deals"] for row in rows), 4238)
        self.assertEqual(sum(row["closed_deals"] for row in rows), 6711)

    def test_weekly_kpis_and_reconciliation(self):
        rows = self.rows(
            "weekly_kpis.sql",
            {"period_start": "2017-03-01", "period_end": "2017-12-31"},
        )
        self.assertEqual(len(rows), 43)
        self.assertEqual(rows[0]["week_start"], "2017-03-06")
        self.assertEqual(rows[0]["week_end"], "2017-03-12")
        self.assertEqual(rows[-1]["week_start"], "2017-12-25")
        self.assertEqual(rows[-1]["week_end"], "2017-12-31")
        self.assertEqual(rows[0]["won_revenue"], 262_986.0)
        self.assertIsNone(rows[0]["revenue_wow_pct"])
        self.assertIsNone(rows[0]["revenue_4w_avg"])
        self.assertIsNone(rows[2]["revenue_4w_avg"])
        self.assertEqual(rows[3]["week_start"], "2017-03-27")
        self.assertAlmostEqual(rows[3]["revenue_4w_avg"], 251_370.75, places=2)
        self.assertAlmostEqual(rows[-1]["won_revenue"], 299_803.0, places=2)
        self.assertAlmostEqual(rows[-1]["revenue_wow_pct"], 25.2, places=1)
        weekly_revenue = round(sum(row["won_revenue"] for row in rows), 2)
        self.assertAlmostEqual(weekly_revenue, 9_839_871.0, places=2)
        outside = round(10_005_534.0 - weekly_revenue, 2)
        self.assertAlmostEqual(outside, 165_663.0, places=2)
        self.assertAlmostEqual(weekly_revenue + outside, 10_005_534.0, places=2)

    def test_data_quality_counts(self):
        rows = self.rows("data_quality_checks.sql")
        counts = {row["check_name"]: row["affected_rows"] for row in rows}
        expected = {
            "Total opportunities": 8800,
            "Closed deals (Won or Lost)": 6711,
            "Open opportunities (Engaging or Prospecting)": 2089,
            "Duplicate opportunity_id": 0,
            "Product label GTXPro not in Products master": 1480,
            "Sales agent not in sales_teams": 0,
            "Missing account": 1425,
            "Missing account on closed deals": 0,
            "Nonblank account not in Accounts master": 0,
            "Missing engage_date": 500,
            "Missing close_date or close_value": 2089,
            "Won deals with missing close_date": 0,
            "Won deals with close_value <= 0 or missing": 0,
            "Lost deals with close_value > 0": 0,
            "Closed deals missing engage_date": 0,
            "Closed deals with close_date before engage_date": 0,
            "Closed deals outside 2017": 0,
        }
        self.assertEqual(counts, expected)

    def test_december_slices_reconcile(self):
        expected_rows = {"office_summary.sql": 3, "product_summary.sql": 7,
                         "manager_summary.sql": 6, "sector_summary.sql": 10}
        for filename, count in expected_rows.items():
            rows = self.rows(filename, {"month": "2017-12"})
            self.assertEqual(len(rows), count, filename)
            self.assertAlmostEqual(sum(row["won_revenue"] for row in rows), 1_131_573.0, places=2, msg=filename)
        products = self.rows("product_summary.sql", {"month": "2017-12"})
        self.assertEqual(products[0]["product"], "GTX Pro")
        self.assertAlmostEqual(products[0]["won_revenue"], 377_005.0, places=2)
        self.assertAlmostEqual(products[0]["avg_deal_size"], 4_833.40, places=2)
        managers = self.rows("manager_summary.sql", {"month": "2017-12"})
        self.assertEqual(managers[0]["manager"], "Melvin Marxen")
        self.assertAlmostEqual(managers[0]["won_revenue"], 255_530.0, places=2)
        offices = self.rows("office_summary.sql", {"month": "2017-12"})
        self.assertEqual(offices[0]["regional_office"], "Central")
        self.assertAlmostEqual(offices[0]["won_revenue"], 397_701.0, places=2)
        self.assertAlmostEqual(offices[0]["win_rate_pct"], 80.6, places=1)
        open_rows = self.rows("open_pipeline.sql")
        self.assertEqual({row["deal_stage"]: row["opportunities"] for row in open_rows},
                         {"Engaging": 1589, "Prospecting": 500})
        self.assertEqual(sum(row["missing_account"] for row in open_rows), 1425)

    def test_normalization_and_clean_view(self):
        product_missing = self.db.execute(
            "SELECT COUNT(*) FROM v_opportunities v LEFT JOIN products p "
            "ON p.product = v.product WHERE p.product IS NULL"
        ).fetchone()[0]
        self.assertEqual(product_missing, 0)
        raw_gtx = self.db.execute(
            "SELECT COUNT(*), ROUND(SUM(won_revenue),2) FROM v_opportunities WHERE product_raw='GTXPro'"
        ).fetchone()
        self.assertEqual(raw_gtx[0], 1480)
        self.assertAlmostEqual(raw_gtx[1], 3_510_578.0, places=2)
        mapped_gtx = self.db.execute(
            "SELECT COUNT(*), ROUND(SUM(won_revenue),2) FROM v_opportunities WHERE product='GTX Pro'"
        ).fetchone()
        self.assertEqual(mapped_gtx[0], 1480)
        self.assertAlmostEqual(mapped_gtx[1], 3_510_578.0, places=2)
        bad_closed = self.db.execute(
            "SELECT COUNT(*) FROM v_opportunities WHERE deal_stage IN ('Won','Lost') "
            "AND (account_raw IS NULL OR close_date IS NULL OR engage_date IS NULL OR manager IS NULL "
            "OR regional_office IS NULL OR (deal_stage='Won' AND (close_value IS NULL OR close_value<=0)) "
            "OR (deal_stage='Lost' AND close_value<>0) OR close_date<engage_date)"
        ).fetchone()[0]
        self.assertEqual(bad_closed, 0)
        unknown_open = self.db.execute(
            "SELECT COUNT(*) FROM v_opportunities WHERE account='Unknown' "
            "AND deal_stage IN ('Engaging','Prospecting')"
        ).fetchone()[0]
        self.assertEqual(unknown_open, 1425)


if __name__ == "__main__":
    unittest.main(verbosity=2)
