from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from inequality_indices import calculate_inequality_indices  # noqa: E402


class InequalityIndicesTest(unittest.TestCase):
    def test_perfect_equality(self) -> None:
        indices = calculate_inequality_indices([(0.0, 0.0), (1.0, 1.0)])

        self.assertAlmostEqual(indices.gini, 0.0)
        self.assertAlmostEqual(indices.zanardi, 0.0)
        self.assertAlmostEqual(indices.kolkata, 0.5)
        self.assertAlmostEqual(indices.kolkata_normalized, 0.0)
        self.assertAlmostEqual(indices.pietra, 0.0)
        self.assertAlmostEqual(indices.area_a, 0.0)
        self.assertAlmostEqual(indices.area_b, 0.5)

    def test_piecewise_linear_example(self) -> None:
        indices = calculate_inequality_indices([(0.0, 0.0), (0.5, 0.25), (1.0, 1.0)])

        self.assertAlmostEqual(indices.gini, 0.25)
        self.assertAlmostEqual(indices.pietra, 0.25)
        self.assertAlmostEqual(indices.kolkata, 0.6)
        self.assertAlmostEqual(indices.kolkata_normalized, 0.2)
        self.assertAlmostEqual(indices.area_b, 0.375)
        self.assertAlmostEqual(indices.poor_segment_gini, 5.0 / 12.0)
        self.assertAlmostEqual(indices.rich_segment_gini, 0.0)
        self.assertAlmostEqual(indices.zanardi, -0.4)

    def test_gini_area_identity_and_zanardi_symmetry(self) -> None:
        symmetric_curve = [
            (0.0, 0.0),
            (0.35, 0.15),
            (0.65, 0.35),
            (0.85, 0.65),
            (1.0, 1.0),
        ]
        indices = calculate_inequality_indices(symmetric_curve)

        self.assertAlmostEqual(indices.gini, 1.0 - 2.0 * indices.area_b)
        self.assertAlmostEqual(indices.area_a + indices.area_b, 0.5)
        self.assertAlmostEqual(indices.poor_segment_gini, indices.rich_segment_gini)
        self.assertAlmostEqual(indices.zanardi, 0.0)


if __name__ == "__main__":
    unittest.main()
