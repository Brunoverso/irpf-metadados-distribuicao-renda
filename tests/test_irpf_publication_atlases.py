from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_irpf_publication_atlases import (  # noqa: E402
    HISTOGRAM_PANELS_PER_PAGE,
    PANELS_PER_PAGE,
    build_income_strata_rows,
    build_selected_records,
    largest_pietra_difference_record,
    source_reference_numbers,
)


class IrpfPublicationAtlasesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.records = build_selected_records()

    def test_atlases_follow_the_annual_inequality_selection(self) -> None:
        self.assertEqual(len(self.records), 78)
        self.assertEqual(len({record.point.calendar_year for record in self.records}), 78)
        self.assertEqual(math.ceil(len(self.records) / PANELS_PER_PAGE), 9)
        self.assertEqual(math.ceil(len(self.records) / HISTOGRAM_PANELS_PER_PAGE), 20)

    def test_every_panel_has_a_valid_lorenz_curve_and_histogram(self) -> None:
        for record in self.records:
            self.assertGreaterEqual(len(record.histogram.points), 3)
            self.assertEqual(record.lorenz_samples[0], (0.0, 0.0))
            self.assertEqual(record.lorenz_samples[-1], (1.0, 1.0))
            self.assertAlmostEqual(
                record.point.gini_grouped,
                record.point.grouped_indices.gini,
            )

    def test_all_four_income_concepts_are_represented(self) -> None:
        self.assertEqual(
            {record.point.income_concept for record in self.records},
            {"net_income", "gross_income", "taxable_income", "total_income"},
        )

    def test_histogram_labels_use_bibliographic_reference_numbers(self) -> None:
        references = source_reference_numbers()
        self.assertEqual(references[1927], 7)
        self.assertEqual(references[1928], 7)
        self.assertEqual(references[1933], 8)
        self.assertEqual(references[1934], 8)
        self.assertEqual(references[1935], 9)
        self.assertTrue(
            all(record.point.calendar_year in references for record in self.records)
        )

    def test_interpolated_curves_are_valid_and_recalculate_pietra(self) -> None:
        differences = []
        for record in self.records:
            curve = record.cubic_curve
            samples = curve.samples(samples_per_segment=12)
            self.assertEqual(samples[0], (0.0, 0.0))
            self.assertEqual(samples[-1], (1.0, 1.0))
            self.assertTrue(all(0.0 <= income <= population + 1e-8 for population, income in samples))
            self.assertTrue(
                all(samples[index][1] <= samples[index + 1][1] + 1e-8 for index in range(len(samples) - 1))
            )
            pietra_population, pietra_income, pietra_value = record.cubic_pietra_point
            self.assertAlmostEqual(pietra_population - pietra_income, pietra_value, places=10)
            kolkata = record.cubic_indices.kolkata
            self.assertAlmostEqual(
                record.cubic_curve.value(kolkata),
                1.0 - kolkata,
                places=9,
            )
            difference = record.cubic_indices.pietra - record.point.grouped_indices.pietra
            self.assertGreaterEqual(difference, -1e-10)
            differences.append(difference)

        self.assertEqual(sum(difference > 1e-10 for difference in differences), 78)
        self.assertGreater(max(differences), 0.04)

    def test_1927_is_the_single_largest_pietra_interpolation_example(self) -> None:
        record = largest_pietra_difference_record(self.records)
        difference = record.cubic_indices.pietra - record.point.grouped_indices.pietra
        self.assertEqual(record.point.calendar_year, 1927)
        self.assertAlmostEqual(difference, 0.049739449451, places=10)

    def test_income_strata_are_valid_and_preserve_nesting(self) -> None:
        rows = build_income_strata_rows(self.records)
        self.assertEqual(len(rows), 78)
        for row in rows:
            for suffix in ("linear", "cubic"):
                bottom_50 = float(row[f"bottom_50_{suffix}_percent"])
                top_10 = float(row[f"top_10_{suffix}_percent"])
                top_1 = float(row[f"top_1_{suffix}_percent"])
                top_0_1 = float(row[f"top_0_1_{suffix}_percent"])
                self.assertTrue(0.0 <= bottom_50 <= 50.0 + 1e-8)
                self.assertTrue(0.0 <= top_0_1 <= top_1 <= top_10 <= 100.0)
                self.assertLessEqual(bottom_50 + top_10, 100.0 + 1e-8)

        first = rows[0]
        self.assertAlmostEqual(
            float(first["bottom_50_cubic_percent"]),
            100.0 * self.records[0].cubic_curve.value(0.5),
            places=10,
        )


if __name__ == "__main__":
    unittest.main()
