"""Checks for the SQL → Power BI mart, TMDL model and PBIR report."""

from __future__ import annotations

import csv
import json
import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
BI = REPO_ROOT / "sql-reporting" / "bi"
MART = BI / "data" / "opportunities.csv"
PROJECT = BI / "crm-sales-dashboard"
MODEL = PROJECT / "CRM Sales Dashboard.SemanticModel" / "definition"
REPORT = PROJECT / "CRM Sales Dashboard.Report" / "definition"


class BiProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with MART.open(encoding="utf-8-sig", newline="") as fh:
            cls.rows = list(csv.DictReader(fh))

    def test_sql_export_is_complete_closed_deal_mart(self):
        self.assertEqual(len(self.rows), 6_711)
        self.assertEqual(
            list(self.rows[0]),
            ["opportunity_id", "close_date", "close_month", "regional_office", "manager",
             "product", "account", "sector", "deal_stage", "close_value", "won_revenue",
             "won_deal", "lost_deal", "cycle_days"],
        )
        self.assertEqual({row["deal_stage"] for row in self.rows}, {"Won", "Lost"})
        self.assertAlmostEqual(sum(float(row["won_revenue"]) for row in self.rows), 10_005_534)
        self.assertEqual(sum(int(row["won_deal"]) for row in self.rows), 4_238)
        self.assertEqual(sum(int(row["lost_deal"]) for row in self.rows), 2_473)
        self.assertEqual({row["close_month"] for row in self.rows}, {
            f"2017-{month:02d}" for month in range(3, 13)
        })

    def test_mart_december_slice(self):
        dec = [row for row in self.rows if row["close_month"] == "2017-12"]
        self.assertEqual(len(dec), 651)
        self.assertEqual(sum(int(row["won_deal"]) for row in dec), 511)
        self.assertEqual(sum(int(row["lost_deal"]) for row in dec), 140)
        self.assertAlmostEqual(sum(float(row["won_revenue"]) for row in dec), 1_131_573)
        offices = {}
        for row in dec:
            offices[row["regional_office"]] = offices.get(row["regional_office"], 0) + float(row["won_revenue"])
        self.assertEqual(offices, {"Central": 397_701, "West": 369_924, "East": 363_948})

    def test_tmdl_model_has_table_and_dax_measures(self):
        model = (MODEL / "tables" / "Opportunities.tmdl").read_text(encoding="utf-8")
        measures = {
            "Won Revenue": r"measure 'Won Revenue' = SUM \( Opportunities\[won_revenue\] \)",
            "Won Deals": r"measure 'Won Deals' = SUM \( Opportunities\[won_deal\] \)",
            "Lost Deals": r"measure 'Lost Deals' = SUM \( Opportunities\[lost_deal\] \)",
            "Win Rate": r"measure 'Win Rate' = DIVIDE \( \[Won Deals\], \[Won Deals\] \+ \[Lost Deals\] \)",
            "Avg Deal Size": r"measure 'Avg Deal Size' = DIVIDE \( \[Won Revenue\], \[Won Deals\] \)",
            "Closed Deals": r"measure 'Closed Deals' = \[Won Deals\] \+ \[Lost Deals\]",
        }
        for name, pattern in measures.items():
            self.assertRegex(model, pattern, name)
        self.assertIn("sourceColumn: won_revenue", model)
        self.assertIn("partition Opportunities = m", model)
        self.assertIn("Csv.Document", model)
        self.assertTrue((MODEL / "expressions.tmdl").exists())
        self.assertIn("DataFolder", (MODEL / "expressions.tmdl").read_text(encoding="utf-8"))

    def test_pbir_report_has_expected_visuals(self):
        pbip = PROJECT / "CRM Sales Dashboard.pbip"
        self.assertTrue(pbip.exists())
        self.assertIn("CRM Sales Dashboard.Report", pbip.read_text(encoding="utf-8"))
        visuals = []
        for path in (REPORT / "pages").rglob("visual.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            visuals.append((path.parent.name, data))
        self.assertEqual(len(visuals), 10)
        types = [data["visual"]["visualType"] for _, data in visuals]
        for expected in ("card", "slicer", "columnChart", "barChart", "tableEx", "textbox"):
            self.assertIn(expected, types)
        self.assertEqual(types.count("card"), 4)
        self.assertEqual(types.count("barChart"), 2)
        self.assertEqual(types.count("columnChart"), 1)
        self.assertEqual(types.count("tableEx"), 1)

    def test_month_slicer_default_and_trend_interaction(self):
        pages_root = REPORT / "pages"
        pages = json.loads((pages_root / "pages.json").read_text(encoding="utf-8"))
        self.assertEqual(pages["activePageName"], "a31ded3fa1b38866414e")
        page_dir = pages_root / pages["activePageName"]
        visuals = [json.loads(p.read_text(encoding="utf-8"))
                   for p in (page_dir / "visuals").glob("*/visual.json")]
        slicer = next(v for v in visuals if v["visual"]["visualType"] == "slicer")
        self.assertIn("2017-12", json.dumps(slicer))
        self.assertIn("Dropdown", json.dumps(slicer))
        trend = next(v for v in visuals
                     if v["visual"]["visualType"] == "columnChart"
                     and "close_month" in json.dumps(v))
        page = json.loads((page_dir / "page.json").read_text(encoding="utf-8"))
        interactions = page.get("visualInteractions", [])
        self.assertIn(
            {"source": slicer["name"], "target": trend["name"], "type": "NoFilter"},
            interactions,
        )
        self.assertTrue((BI / "dashboard-preview.png").is_file())
        self.assertGreater((BI / "dashboard-preview.png").stat().st_size, 50_000)

    def test_design_palette_is_single_royal_blue(self):
        report = json.loads((REPORT / "report.json").read_text(encoding="utf-8"))
        self.assertIn("themeCollection", report)
        combined = ""
        for path in (REPORT / "pages").rglob("visual.json"):
            combined += path.read_text(encoding="utf-8")
        self.assertIn("#1D4ED8", combined)
        self.assertIn("#EFF6FF", combined)
        # No decorative underline settings in visual JSON
        self.assertNotIn('"underline"', combined.lower())
        # the published project must not expose a local user path
        expression = (MODEL / "expressions.tmdl").read_text(encoding="utf-8")
        self.assertNotIn("C:/Users/", expression)
        self.assertNotIn("C:\\Users\\", expression)
        self.assertIn("C:/path/to/reporting-analyst-portfolio/sql-reporting/bi/data/", expression)
        self.assertTrue((BI / "set_data_folder.py").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
