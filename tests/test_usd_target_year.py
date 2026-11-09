from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_adjusted_usd_tables as adjusted  # noqa: E402
import build_irpf_ccdfs as ccdfs  # noqa: E402
import build_irpf_analysis_inputs as analysis_inputs  # noqa: E402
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
            analysis_inputs.DEFAULT_NET_INCOME_VALUES,
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertIn("2024", path.name)
                self.assertNotIn("2025", path.name)

    def test_english_source_fields_receive_correct_units(self) -> None:
        row = {
            "currency": "Cr$",
            "aggregate_unit": "Cr$ thousand",
            "bracket_limit_unit": "Cr$ thousand",
        }
        self.assertEqual(
            adjusted.infer_multiplier("net_income_total_cr_thousand", row),
            Decimal("1000"),
        )
        self.assertEqual(
            adjusted.infer_multiplier("lower_bound_cr_thousand", row), Decimal("1000")
        )
        self.assertIsNone(adjusted.infer_multiplier("taxpayers", row))
        self.assertEqual(
            adjusted.infer_multiplier("estimated_brazil_net_income_total", row),
            Decimal("1000"),
        )


if __name__ == "__main__":
    unittest.main()
