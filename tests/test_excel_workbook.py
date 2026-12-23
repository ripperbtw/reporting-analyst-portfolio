"""Checks for the recalculated Excel CRM dashboard and its consistency with SQL."""

from __future__ import annotations

import csv
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = REPO_ROOT / "excel-report" / "crm-sales-dashboard.xlsx"
OUTPUT = REPO_ROOT / "sql-reporting" / "output"


class ExcelWorkbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover
            raise unittest.SkipTest("openpyxl is not installed") from exc
        if not WORKBOOK.exists():
            raise unittest.SkipTest("Excel workbook has not been built")
        cls.book = load_workbook(WORKBOOK, data_only=True)
        if cls.book["Dashboard"]["B6"].value is None:
            raise unittest.SkipTest("Workbook is not recalculated; open it in Excel/LibreOffice and save")
        cls.formulas = load_workbook(WORKBOOK, data_only=False)

    def test_dashboard_default_month(self):
        ws = self.book["Dashboard"]
        self.assertEqual(ws["H4"].value, "2017-12")
        self.assertAlmostEqual(ws["B6"].value, 1_131_573.0, places=2)
        self.assertEqual(ws["D6"].value, 511)
        self.assertAlmostEqual(ws["F6"].value, 0.78494623655914, places=6)
        self.assertAlmostEqual(ws["H6"].value, 2_214.42857142857, places=4)
        self.assertAlmostEqual(ws["B9"].value, 0.20515622354, places=5)
        self.assertAlmostEqual(ws["D9"].value, 0.258620689655, places=5)
        self.assertAlmostEqual(ws["F9"].value, 25.6300403226, places=4)
        self.assertAlmostEqual(ws["H9"].value, -0.0424786169, places=5)
        self.assertEqual(ws["G39"].value, "Total")
        self.assertAlmostEqual(ws["H39"].value, 1_131_573.0, places=2)
        self.assertEqual(ws["I39"].value, 511)
        self.assertAlmostEqual(ws["J39"].value, ws["F6"].value, places=6)
        self.assertEqual(len(ws._charts), 3)

    def test_monthly_and_full_year_calculations(self):
        ws = self.book["Calc"]
        self.assertAlmostEqual(ws["E11"].value, 1_134_672.0, places=2)
        self.assertEqual(ws["F11"].value, 531)
        self.assertAlmostEqual(ws["I11"].value, 0.820710973724884, places=6)
        self.assertAlmostEqual(ws["E20"].value, 1_131_573.0, places=2)
        self.assertEqual(ws["F20"].value, 511)
        self.assertEqual(ws["B34"].value, 10_005_534.0)
        self.assertEqual(ws["B35"].value, 4_238)
        self.assertEqual(ws["B37"].value, 6_711)
        self.assertAlmostEqual(ws["B38"].value, 0.631500521532, places=7)
        self.assertAlmostEqual(ws["B39"].value, 2_360.909391222, places=4)
        self.assertAlmostEqual(ws["B40"].value, 51.7819726286, places=4)
        self.assertEqual(sum(ws.cell(row=r, column=5).value for r in range(11, 21)), 10_005_534.0)
        self.assertEqual(sum(ws.cell(row=r, column=6).value for r in range(11, 21)), 4_238)

    def test_weekly_reconciliation_and_counts(self):
        ws = self.book["Weekly"]
        self.assertEqual(ws["B6"].value, "Mar 06–12")
        self.assertEqual(ws["B48"].value, "Dec 25–31")
        self.assertEqual(ws["E6"].value, 262_986.0)
        self.assertEqual(ws["F6"].value, 118)
        self.assertEqual(ws["G6"].value, 28)
        self.assertAlmostEqual(ws["K9"].value, 251_370.75, places=2)
        self.assertEqual(ws["E48"].value, 299_803.0)
        self.assertAlmostEqual(ws["K48"].value, 265_738.0, places=2)
        self.assertEqual(ws["E51"].value, 9_839_871.0)
        self.assertEqual(ws["E52"].value, 10_005_534.0)
        self.assertEqual(ws["E53"].value, 165_663.0)
        self.assertEqual(ws["E54"].value, 0)
        self.assertEqual(ws["E55"].value, "OK")

    def test_data_quality_sheet(self):
        ws = self.book["Data_Quality"]
        expected = {
            7: 8800, 8: 6711, 9: 4238, 10: 2473, 11: 2089, 12: 0, 13: 1480,
            14: 1425, 15: 0, 16: 500, 17: 2089, 18: 0, 19: 0, 20: 0, 21: 0,
        }
        for row, value in expected.items():
            self.assertEqual(ws[f"C{row}"].value, value, f"C{row}")
        self.assertAlmostEqual(ws["D7"].value, 1.0, places=7)
        self.assertAlmostEqual(ws["D13"].value, 1480 / 8800, places=7)

    def test_opportunities_sheet_integrity(self):
        ws = self.book["Opportunities"]
        self.assertEqual(ws.max_row, 8801)
        self.assertEqual(ws["I1"].value, "product_clean")
        # All source opportunities are present; the visible raw scenario counts are checked in SQL too.
        stages = {}
        null_manager = 0
        gtx_load = 0
        for r in range(2, 8802):
            stage = ws.cell(r, 5).value
            stages[stage] = stages.get(stage, 0) + 1
            if ws.cell(r, 10).value is None:
                null_manager += 1
            if ws.cell(r, 9).value == "GTX Pro":
                gtx_load += 1
        self.assertEqual(stages, {"Won": 4238, "Lost": 2473, "Engaging": 1589, "Prospecting": 500})
        self.assertEqual(null_manager, 0)
        self.assertEqual(gtx_load, 1480)

    def test_excel_matches_sql_outputs(self):
        with (OUTPUT / "monthly_kpis.csv").open(encoding="utf-8-sig", newline="") as fh:
            monthly = list(csv.DictReader(fh))
        dec = next(row for row in monthly if row["month_code"] == "2017-12")
        dash = self.book["Dashboard"]
        self.assertAlmostEqual(float(dec["won_revenue"]), dash["B6"].value, places=2)
        self.assertEqual(int(dec["won_deals"]), dash["D6"].value)
        self.assertAlmostEqual(float(dec["win_rate_pct"]) / 100, dash["F6"].value, places=3)
        self.assertAlmostEqual(float(dec["avg_deal_size"]), dash["H6"].value, places=2)
        with (OUTPUT / "weekly_kpis.csv").open(encoding="utf-8-sig", newline="") as fh:
            weekly = list(csv.DictReader(fh))
        self.assertEqual(len(weekly), 43)
        self.assertAlmostEqual(sum(float(row["won_revenue"]) for row in weekly), 9_839_871.0, places=2)

    def test_formulas_preserved(self):
        self.assertTrue(self.formulas["Calc"]["B24"].value.startswith("=SUMIFS("))
        self.assertEqual(self.formulas["Dashboard"]["B6"].value, "=Calc!B24")
        self.assertEqual(self.formulas["Dashboard"]["H4"].value, "2017-12")
        self.assertTrue(self.formulas["Weekly"]["E6"].value.startswith("=SUMIFS("))
        self.assertEqual(self.formulas["Data_Quality"]["C13"].value, '=COUNTIF(Opportunities!$C$2:$C$8801,"GTXPro")')


if __name__ == "__main__":
    unittest.main(verbosity=2)
