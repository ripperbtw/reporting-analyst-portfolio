"""Сверка пересчитанной Excel-книги с результатами SQL-проекта.

Тест рассчитан на готовую книгу из репозитория: она уже пересчитана.
После пересборки `build_workbook.py` откройте её в Excel/LibreOffice и
сохраните, иначе кэшированных значений формул не будет и тест будет пропущен.
"""

from __future__ import annotations

import csv
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = REPO_ROOT / "excel-report" / "vetra-reporting-dashboard.xlsx"
OUTPUT = REPO_ROOT / "sql-reporting" / "output"


class ExcelWorkbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover
            raise unittest.SkipTest("openpyxl не установлен") from exc
        if not WORKBOOK.exists():
            raise unittest.SkipTest("Нет собранной Excel-книги")
        cls.data_book = load_workbook(WORKBOOK, data_only=True)
        if cls.data_book["Дашборд"]["B7"].value is None:
            raise unittest.SkipTest("Книга не пересчитана: откройте её в Excel/LibreOffice и сохраните")
        cls.formula_book = load_workbook(WORKBOOK, data_only=False)

    def test_dashboard_default_month(self):
        ws = self.data_book["Дашборд"]
        self.assertEqual(ws["H4"].value, "2026-11")
        self.assertAlmostEqual(ws["B7"].value, 341_441.95, places=2)
        self.assertEqual(ws["D7"].value, 128)
        self.assertAlmostEqual(ws["F7"].value, 2667.52, places=2)
        self.assertAlmostEqual(ws["H7"].value, 0.8961730971, places=6)
        self.assertAlmostEqual(ws["H9"].value, 381_000, places=2)
        self.assertIn("11 строк", ws["B10"].value)
        # Итоги по менеджерам равны итогам месяца.
        self.assertAlmostEqual(ws["H36"].value, ws["B7"].value, places=2)
        self.assertEqual(ws["J36"].value, ws["D7"].value)

    def test_orders_qa_and_revenue(self):
        ws = self.data_book["Заказы"]
        qa = [ws.cell(row=r, column=15).value for r in range(2, 572)]
        self.assertEqual(qa.count("OK"), 559)
        self.assertEqual(qa.count("Ошибка"), 11)
        self.assertEqual(len(qa), 570)
        self.assertAlmostEqual(
            sum(ws.cell(row=r, column=17).value or 0 for r in range(2, 572)),
            1_396_971.10,
            places=2,
        )
        flagged_amount = sum(
            ws.cell(row=r, column=16).value or 0
            for r in range(2, 572)
            if ws.cell(row=r, column=15).value == "Ошибка"
        )
        self.assertAlmostEqual(flagged_amount, 13_112.00, places=2)

    def test_quality_rules_and_totals(self):
        ws = self.data_book["Проверка_данных"]
        self.assertEqual(ws["B7"].value, 570)
        self.assertEqual(ws["D7"].value, 11)
        self.assertAlmostEqual(ws["F7"].value, 11 / 570, places=6)
        self.assertEqual([ws[f"E{r}"].value for r in range(14, 27)], [2, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 11])
        self.assertEqual(ws["F26"].value, "Строк с ошибкой: 11")

    def test_weekly_report_reconciles(self):
        ws = self.data_book["Недельный_отчёт"]
        self.assertEqual([ws[f"B{r}"].value for r in range(6, 23)][0], "03.08–09.08")
        self.assertEqual(ws["B22"].value, "23.11–29.11")
        self.assertAlmostEqual(ws["E25"].value, 1_342_543.70, places=2)
        self.assertAlmostEqual(ws["E26"].value, 1_396_971.10, places=2)
        self.assertAlmostEqual(ws["E27"].value, 54_427.40, places=2)
        self.assertAlmostEqual(ws["E28"].value, 0, places=2)
        self.assertEqual(ws["E29"].value, "OK")
        self.assertEqual(ws["F6"].value, 26)
        self.assertEqual(ws["F22"].value, 25)

    def test_excel_matches_sql_outputs(self):
        with (OUTPUT / "monthly_kpi.csv").open(encoding="utf-8-sig", newline="") as fh:
            monthly = list(csv.DictReader(fh))
        nov = next(row for row in monthly if row["month_code"] == "2026-11")
        ws = self.data_book["Дашборд"]
        self.assertAlmostEqual(float(nov["revenue"]), ws["B7"].value, places=2)
        self.assertEqual(int(nov["delivered_orders"]), ws["D7"].value)
        self.assertAlmostEqual(float(nov["avg_order_value"]), ws["F7"].value, places=2)
        self.assertAlmostEqual(float(nov["plan_completion_pct"]) / 100, ws["H7"].value, places=3)
        with (OUTPUT / "weekly_kpi.csv").open(encoding="utf-8-sig", newline="") as fh:
            weekly = list(csv.DictReader(fh))
        self.assertEqual(len(weekly), 17)
        weekly_ws = self.data_book["Недельный_отчёт"]
        self.assertAlmostEqual(sum(float(row["revenue"]) for row in weekly), weekly_ws["E25"].value, places=2)

    def test_formulas_are_preserved_after_recalculation(self):
        self.assertTrue(str(self.formula_book["Расчёт"]["B11"].value).startswith("=SUMIFS("))
        self.assertTrue(str(self.formula_book["Заказы"]["O2"].value).startswith("=IF(OR("))
        self.assertTrue(str(self.formula_book["Дашборд"]["B7"].value).startswith("="))
        self.assertIn("SUMIFS", self.formula_book["Недельный_отчёт"]["E6"].value)


if __name__ == "__main__":
    unittest.main(verbosity=2)
