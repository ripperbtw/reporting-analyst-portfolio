"""Regression tests for the synthetic payment-reconciliation audit."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_DIR = REPO_ROOT / "reconciliation-audit"
sys.path.insert(0, str(PROJECT_DIR / "src"))

from build_reconciliation_database import build_database  # noqa: E402
from run_reconciliation import QUERIES, query_rows  # noqa: E402


class ReconciliationAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db = build_database(Path(cls._tmp.name) / "test.db")
        cls.manifest = json.loads(
            (PROJECT_DIR / "data" / "generation_manifest.json").read_text(encoding="utf-8")
        )
        cls.outputs = {stem: query_rows(cls.db, filename)[1] for stem, filename in QUERIES}

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls._tmp.cleanup()

    def test_manifest_counts_match_loaded_sources(self):
        self.assertEqual(self.manifest["rows"]["payments_provider"], 743)
        self.assertEqual(self.manifest["rows"]["internal_billing"], 728)
        self.assertEqual(self.manifest["business_order_count"], 732)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM payments_provider").fetchone()[0], 743)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM internal_billing").fetchone()[0], 728)

    def test_all_injected_statuses_are_recovered(self):
        actual = Counter(row["reconciliation_status"] for row in self.outputs["record_status"])
        self.assertEqual(dict(actual), self.manifest["expected_status_counts"])
        self.assertEqual(sum(actual.values()), 732)
        self.assertEqual(actual["MATCHED"] + actual["MATCHED_TIMING_DIFFERENCE"], 684)
        self.assertEqual(actual["MATCHED"] + actual["MATCHED_TIMING_DIFFERENCE"] + 48, 732)

    def test_structural_data_quality_is_clean(self):
        profile = {row["source"]: row for row in self.outputs["data_quality_profile"]}
        self.assertEqual(set(profile), {"PAYMENTS_PROVIDER", "INTERNAL_BILLING"})
        for row in profile.values():
            self.assertEqual(row["rows_with_missing_required_fields"], 0)
            self.assertEqual(row["nonpositive_amount_rows"], 0)
            self.assertEqual(row["arithmetic_failures"], 0)
        self.assertEqual(profile["PAYMENTS_PROVIDER"]["rows"], 743)
        self.assertEqual(profile["PAYMENTS_PROVIDER"]["distinct_record_ids"], 731)
        self.assertEqual(profile["INTERNAL_BILLING"]["rows"], 728)

    def test_missing_records_are_split_by_direction(self):
        counts = Counter(row["exception_type"] for row in self.outputs["missing_records"])
        self.assertEqual(counts["PAYMENT_WITHOUT_INTERNAL_ORDER"], 7)
        self.assertEqual(counts["INTERNAL_PAID_WITHOUT_PROVIDER_PAYMENT"], 5)
        exposure = {
            row["exception_type"]: sum(
                item["estimated_exposure_usd"]
                for item in self.outputs["missing_records"]
                if item["exception_type"] == row["exception_type"]
            )
            for row in self.outputs["missing_records"]
        }
        self.assertAlmostEqual(exposure["PAYMENT_WITHOUT_INTERNAL_ORDER"], 11325.42, places=2)
        self.assertAlmostEqual(exposure["INTERNAL_PAID_WITHOUT_PROVIDER_PAYMENT"], 3998.74, places=2)

    def test_duplicate_rules_find_exports_captures_and_postings(self):
        counts = Counter(row["issue_type"] for row in self.outputs["duplicate_checks"])
        self.assertEqual(
            counts,
            Counter(
                {
                    "PROVIDER_EXPORT_DUPLICATE": 12,
                    "DUPLICATE_PROVIDER_CAPTURE": 4,
                    "DUPLICATE_INTERNAL_ENTRY": 3,
                }
            ),
        )
        self.assertEqual(sum(row["extra_record_count"] for row in self.outputs["duplicate_checks"]), 19)
        self.assertTrue(all(row["duplicate_amount"] > 0 for row in self.outputs["duplicate_checks"]))

    def test_fee_and_unexplained_amount_cases_are_distinguished(self):
        rows = self.outputs["amount_mismatches"]
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(row["reconciliation_status"] == "AMOUNT_MISMATCH_FEE" for row in rows), 5)
        self.assertEqual(sum(row["reconciliation_status"] == "AMOUNT_MISMATCH_UNEXPLAINED" for row in rows), 3)
        fee_rows = [row for row in rows if row["reconciliation_status"] == "AMOUNT_MISMATCH_FEE"]
        self.assertTrue(
            all(abs(row["internal_booked_amount"] - row["provider_gross_amount"]) <= 0.01 for row in fee_rows)
        )
        self.assertAlmostEqual(sum(row["absolute_difference_usd"] for row in rows), 212.10, places=2)

    def test_currency_and_date_exceptions(self):
        rows = self.outputs["currency_date_exceptions"]
        self.assertEqual(sum(row["check_type"] == "CURRENCY_MISMATCH" for row in rows), 3)
        date_rows = [row for row in rows if row["check_type"] == "DATE_MISMATCH"]
        self.assertEqual(len(date_rows), 6)
        self.assertEqual(sorted(row["date_difference_days"] for row in date_rows), [2, 2, 2, 2, 3, 4])
        self.assertTrue(all(row["booked_equals_settlement_date"] == 1 for row in date_rows))
        self.assertTrue(all(row["provider_currency"] != row["internal_currency"] for row in rows if row["check_type"] == "CURRENCY_MISMATCH"))

    def test_unique_business_grain_and_financial_totals(self):
        count, distinct_orders = self.db.execute(
            "SELECT COUNT(*), COUNT(DISTINCT order_id) FROM v_reconciliation_results"
        ).fetchone()
        self.assertEqual((count, distinct_orders), (732, 732))
        row = self.db.execute(
            "SELECT ROUND(SUM(provider_net_usd), 2), ROUND(SUM(internal_booked_usd), 2), "
            "ROUND(SUM(estimated_exposure_usd), 2), SUM(requires_review) FROM v_reconciliation_results"
        ).fetchone()
        self.assertAlmostEqual(row[0], 876162.01, places=2)
        self.assertAlmostEqual(row[1], 869662.30, places=2)
        self.assertAlmostEqual(row[0] - row[1], 6499.71, places=2)
        self.assertAlmostEqual(row[2], 33724.55, places=2)
        self.assertEqual(row[3], 48)

    def test_financial_exposure_reconciles_to_the_order_view(self):
        summary = self.outputs["financial_exposure"]
        self.assertEqual(sum(row["order_count"] for row in summary), 732)
        self.assertEqual(sum(row["orders_requiring_review"] for row in summary), 48)
        self.assertAlmostEqual(sum(row["estimated_exposure_usd"] for row in summary), 33724.55, places=2)
        by_status = {row["reconciliation_status"]: row["estimated_exposure_usd"] for row in summary}
        self.assertAlmostEqual(by_status["PROVIDER_EXPORT_DUPLICATE"], 11793.63, places=2)
        self.assertAlmostEqual(by_status["AMOUNT_MISMATCH_FEE"], 151.12, places=2)
        self.assertEqual(by_status["DATE_MISMATCH"], 0.0)

    def test_action_queue_is_complete_and_ranked(self):
        rows = self.outputs["exception_action_queue"]
        self.assertEqual(len(rows), 48)
        self.assertTrue(all(row["recommended_action"] for row in rows))
        exposures = [row["estimated_exposure_usd"] for row in rows]
        self.assertEqual(exposures, sorted(exposures, reverse=True))
        self.assertEqual(rows[0]["order_id"], "ORD-2026-000430")

    def test_checked_in_metrics_match_current_run(self):
        stored = json.loads((PROJECT_DIR / "output" / "metrics.json").read_text(encoding="utf-8"))
        self.assertEqual(stored["status_counts"], self.manifest["expected_status_counts"])
        self.assertEqual(stored["review_required"], 48)
        self.assertAlmostEqual(stored["estimated_exposure_usd"], 33724.55, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
