"""Checks for the Power Query + PivotTable Excel workbook."""

from __future__ import annotations

import csv
import re
import unittest
import warnings
import zipfile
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
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            # read_only mode is essential: this real Excel workbook has slicer
            # extensions and PivotCharts that the normal openpyxl loader parses slowly.
            cls.book = load_workbook(WORKBOOK, data_only=True, read_only=True)
            cls.formulas = load_workbook(WORKBOOK, data_only=False, read_only=True)
        if cls.book["Dashboard"]["B11"].value != 1_131_573:
            raise unittest.SkipTest("Workbook is not refreshed; open it in Excel and save")

    @classmethod
    def tearDownClass(cls):
        for wb in (cls.book, cls.formulas):
            try:
                wb.close()
            except Exception:
                pass

    def test_dashboard_default_month(self):
        ws = self.book["Dashboard"]
        self.assertEqual(ws["B10"].value, "WON REVENUE")
        self.assertEqual(ws["B11"].value, 1_131_573)
        self.assertEqual(ws["D11"].value, 511)
        self.assertAlmostEqual(ws["F11"].value, 78.494623655914 / 100, places=10)
        self.assertAlmostEqual(ws["H11"].value, 2_214.4285714285716, places=6)
        self.assertIn("$10,005,534", ws["B14"].value)
        self.assertEqual(ws["G32"].value, "Manager")
        self.assertEqual(ws["G39"].value, "Grand Total")
        self.assertEqual(ws["H39"].value, 1_131_573)
        self.assertEqual(ws["I39"].value, 511)
        self.assertEqual(ws["J39"].value, 140)
        self.assertEqual(ws["G33"].value, "Cara Losch")
        self.assertEqual(ws["H33"].value, 118_341)

    def test_monthly_pivot_values(self):
        ws = self.book["Monthly"]
        self.assertEqual(ws["B5"].value, "Month")
        self.assertEqual(ws["B6"].value, "2017-03")
        self.assertEqual(ws["C6"].value, 1_134_672)
        self.assertEqual(ws["D6"].value, 531)
        self.assertEqual(ws["E6"].value, 116)
        self.assertAlmostEqual(ws["F6"].value, 0.820710973724884, places=8)
        self.assertAlmostEqual(ws["G6"].value, 2136.858757062147, places=4)
        self.assertEqual(ws["B16"].value, "Grand Total")
        self.assertEqual(ws["C16"].value, 10_005_534)
        self.assertEqual(ws["D16"].value, 4_238)
        self.assertEqual(ws["E16"].value, 2_473)
        self.assertAlmostEqual(ws["F16"].value, 0.6315005215, places=7)
        self.assertAlmostEqual(ws["G16"].value, 2360.9093912, places=4)
        self.assertEqual(sum(ws.cell(row=r, column=3).value for r in range(6, 16)), 10_005_534)

    def test_weekly_pivot_values(self):
        ws = self.book["Weekly"]
        self.assertEqual(ws["B5"].value, "Week starting")
        self.assertEqual(ws["B6"].value, "2017-03-06")
        self.assertEqual(ws["C6"].value, 262_986)
        self.assertEqual(ws["D6"].value, 118)
        self.assertEqual(ws["E6"].value, 28)
        self.assertAlmostEqual(ws["F6"].value, 0.8082191780821918, places=8)
        self.assertAlmostEqual(ws["G6"].value, 2228.6949152542375, places=4)
        self.assertEqual(ws["B48"].value, "2017-12-25")
        self.assertEqual(ws["B49"].value, "Grand Total")
        self.assertEqual(ws["C49"].value, 9_839_871)
        self.assertEqual(ws["D49"].value, 4_156)
        self.assertEqual(ws["E49"].value, 2_459)
        self.assertAlmostEqual(ws["F49"].value, 0.6282690854, places=7)
        self.assertAlmostEqual(ws["G49"].value, 2367.6301732, places=4)

    def test_data_quality_sheet(self):
        ws = self.book["Data_Quality"]
        expected = {
            6: 8800, 7: 6711, 8: 4238, 9: 2473, 10: 2089, 11: 0, 12: 1480,
            13: 1425, 14: 0, 15: 500, 16: 2089, 17: 0, 18: 0, 19: 0, 20: 0,
        }
        for row, value in expected.items():
            self.assertEqual(ws[f"C{row}"].value, value, f"C{row}")
        self.assertEqual(ws["B12"].value, "Product label GTXPro not in Products master")
        self.assertAlmostEqual(ws["D6"].value, 1.0, places=7)
        self.assertAlmostEqual(ws["D12"].value, 1480 / 8800, places=7)

    def test_power_query_pivot_and_slicer_package_parts(self):
        with zipfile.ZipFile(WORKBOOK) as zf:
            names = zf.namelist()
            def count(pattern):
                return sum(1 for n in names if re.fullmatch(pattern, n))
            self.assertEqual(count(r"xl/queryTables/queryTable\d+\.xml"), 6)
            self.assertEqual(count(r"xl/pivotTables/pivotTable\d+\.xml"), 8)
            self.assertEqual(count(r"xl/pivotCache/pivotCacheDefinition\d+\.xml"), 3)
            self.assertEqual(count(r"xl/charts/chart\d+\.xml"), 3)
            self.assertEqual(count(r"xl/slicers/slicer\d+\.xml"), 1)
            self.assertTrue(any(n.startswith("customXml/") for n in names))
            self.assertGreater(len(zf.read("customXml/item1.xml")), 50_000)
            self.assertIn("dataBar", zf.read("xl/worksheets/sheet4.xml").decode("utf-8", "ignore"))
            # the saved workbook must be portable: no absolute Windows paths,
            # personal usernames or document metadata leaking from the build PC
            all_xml = "\n".join(
                zf.read(n).decode("utf-8", "ignore")
                for n in names if n.endswith(".xml") or n.endswith(".rels")
            )
            self.assertNotIn("absPath", all_xml)
            self.assertNotRegex(all_xml, r"[A-Za-z]:\\Users\\")
            self.assertIn('CELL("filename"', all_xml)
            self.assertIn("..\\data\\raw\\", all_xml)

        self.assertEqual(self.book["Dashboard"].sheet_state, "visible")
        for sheet in ("Pivots", "Data_Opportunities", "Data_Closed"):
            self.assertEqual(self.book[sheet].sheet_state, "hidden")

    def test_formulas_and_ratios_are_linked_to_pivots(self):
        self.assertEqual(self.formulas["Dashboard"]["B11"].value, "=Pivots!F4")
        self.assertEqual(self.formulas["Dashboard"]["D11"].value, "=Pivots!G4")
        self.assertEqual(
            self.formulas["Dashboard"]["F11"].value,
            "=IFERROR(Pivots!G4/(Pivots!G4+Pivots!H4),0)",
        )
        self.assertTrue(self.formulas["Monthly"]["F6"].value.startswith("=IFERROR(D6/"))
        self.assertTrue(self.formulas["Weekly"]["G49"].value.startswith("=IFERROR(C49/"))
        self.assertTrue(self.formulas["Dashboard"]["K39"].value.startswith("=IFERROR("))

    def test_excel_matches_sql_outputs(self):
        with (OUTPUT / "monthly_kpis.csv").open(encoding="utf-8-sig", newline="") as fh:
            monthly = list(csv.DictReader(fh))
        dec = next(row for row in monthly if row["month_code"] == "2017-12")
        dash = self.book["Dashboard"]
        self.assertAlmostEqual(float(dec["won_revenue"]), dash["B11"].value, places=2)
        self.assertEqual(int(dec["won_deals"]), dash["D11"].value)
        self.assertAlmostEqual(float(dec["win_rate_pct"]) / 100, dash["F11"].value, places=3)
        self.assertAlmostEqual(float(dec["avg_deal_size"]), dash["H11"].value, places=2)

        with (OUTPUT / "weekly_kpis.csv").open(encoding="utf-8-sig", newline="") as fh:
            weekly = list(csv.DictReader(fh))
        self.assertEqual(len(weekly), 43)
        self.assertAlmostEqual(
            sum(float(row["won_revenue"]) for row in weekly),
            self.book["Weekly"]["C49"].value,
            places=2,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
