from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_adjusted_usd_tables as adjusted  # noqa: E402
import build_irpf_ccdfs as ccdfs  # noqa: E402
import filter_income_concept_compatibility as compatibility  # noqa: E402


class UsdTargetYearConfigurationTest(unittest.TestCase):
    def test_common_purchasing_power_year_is_2024(self) -> None:
        self.assertEqual(adjusted.DEFAULT_TARGET_YEAR, 2024)
        self.assertIn("field_value_usd_2024", adjusted.OUTPUT_FIELDS)
        self.assertNotIn("field_value_usd_2025", adjusted.OUTPUT_FIELDS)

    def test_derived_products_use_2024_contract(self) -> None:
        paths = (
            adjusted.DEFAULT_FACTORS_CSV,
            adjusted.DEFAULT_BRACKETS_OUTPUT,
            adjusted.DEFAULT_TOTALS_OUTPUT,
            compatibility.DEFAULT_COMPATIBLE_BRACKET_VALUES,
            compatibility.DEFAULT_COMPATIBLE_TOTAL_VALUES,
            ccdfs.DEFAULT_VALUES,
            ccdfs.DEFAULT_POINTS,
            ccdfs.DEFAULT_PDF,
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertIn("2024", path.name)
                self.assertNotIn("2025", path.name)


if __name__ == "__main__":
    unittest.main()
