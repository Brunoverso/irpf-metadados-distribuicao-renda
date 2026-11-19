from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_irpf_annual_metrics_table import build_annual_metrics_frame  # noqa: E402


class IrpfAnnualMetricsTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.frame = build_annual_metrics_frame()

    def test_one_record_per_available_year(self) -> None:
        self.assertEqual(len(self.frame), 78)
        self.assertEqual(self.frame["year"].nunique(), 78)
        self.assertEqual(int(self.frame["year"].min()), 1927)
        self.assertEqual(int(self.frame["year"].max()), 2024)

    def test_primary_and_cubic_indices_are_complete(self) -> None:
        columns = [
            "gini_grouped",
            "zanardi_grouped",
            "kolkata_grouped",
            "pietra_grouped",
            "gini_convex_cubic",
            "zanardi_convex_cubic",
            "kolkata_convex_cubic",
            "pietra_convex_cubic",
        ]
        self.assertFalse(self.frame[columns].isna().any().any())

    def test_frequency_and_lorenz_counts_are_valid(self) -> None:
        self.assertTrue(self.frame["frequency_total"].gt(0).all())
        self.assertTrue(self.frame["histogram_bracket_count"].ge(3).all())
        self.assertTrue(self.frame["lorenz_knot_count"].ge(4).all())

    def test_comparison_fields_preserve_missing_years(self) -> None:
        self.assertEqual(int(self.frame["delta_gini_grouped"].notna().sum()), 65)
        self.assertGreater(int(self.frame["pnad_gini"].notna().sum()), 0)
        self.assertGreater(int(self.frame["world_bank_gini"].notna().sum()), 0)


if __name__ == "__main__":
    unittest.main()
