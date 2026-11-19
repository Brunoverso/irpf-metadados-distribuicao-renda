from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_irpf_pnad_gini_comparison import build_comparison_frame  # noqa: E402


class IrpfPnadGiniComparisonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.frame = build_comparison_frame()

    def test_comparison_uses_only_the_shared_calendar_period(self) -> None:
        self.assertEqual(int(self.frame["calendar_year"].min()), 1976)
        self.assertEqual(int(self.frame["calendar_year"].max()), 2024)
        self.assertEqual(len(self.frame), 49)

    def test_pnad_values_and_gaps_match_the_external_series(self) -> None:
        indexed = self.frame.set_index("calendar_year")
        self.assertAlmostEqual(float(indexed.loc[1976, "pnad_gini"]), 0.6137)
        self.assertAlmostEqual(float(indexed.loc[2024, "pnad_gini"]), 0.5070)
        self.assertTrue(indexed.loc[1980, "pnad_gini"] != indexed.loc[1980, "pnad_gini"])
        self.assertEqual(indexed.loc[2015, "survey"], "PNAD")
        self.assertEqual(indexed.loc[2016, "survey"], "PNAD-C")

    def test_ipea_and_world_bank_values_match_beatriz_validation_table(self) -> None:
        indexed = self.frame.set_index("calendar_year")
        self.assertTrue(indexed.loc[1994, "ipea_gini"] != indexed.loc[1994, "ipea_gini"])
        self.assertAlmostEqual(float(indexed.loc[1995, "ipea_gini"]), 0.6150)
        self.assertAlmostEqual(float(indexed.loc[2024, "ipea_gini"]), 0.5040)
        self.assertAlmostEqual(float(indexed.loc[1981, "world_bank_gini"]), 0.5786)
        self.assertAlmostEqual(float(indexed.loc[2020, "world_bank_gini"]), 0.4882)
        self.assertAlmostEqual(float(indexed.loc[2024, "world_bank_gini"]), 0.5026)

    def test_differences_exist_only_for_common_observations(self) -> None:
        pairs = (
            ("irpf_pnad_both_available", "irpf_minus_pnad"),
            ("irpf_ipea_both_available", "irpf_minus_ipea"),
            ("irpf_world_bank_both_available", "irpf_minus_world_bank"),
        )
        for available_column, difference_column in pairs:
            common = self.frame[available_column] == 1
            self.assertTrue(self.frame.loc[common, difference_column].notna().all())
            self.assertTrue(self.frame.loc[~common, difference_column].isna().all())
            self.assertGreater(int(common.sum()), 15)


if __name__ == "__main__":
    unittest.main()
