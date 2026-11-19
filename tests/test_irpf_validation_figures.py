from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_irpf_validation_figures import (  # noqa: E402
    CENTRAL_CHANGE_LIMIT,
    CENTRAL_KOLKATA_CHANGE_LIMIT_PERCENTAGE_POINTS,
    DEFAULT_INPUT,
    GINI_COLUMN,
    KOLKATA_COLUMN,
    consecutive_changes,
    historical_period_rows,
    read_indices,
    relationship_summary,
)


class IrpfValidationFiguresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.frame = read_indices(DEFAULT_INPUT)
        cls.changes = consecutive_changes(cls.frame)
        cls.summary = relationship_summary(cls.frame, cls.changes).iloc[0]

    def test_historical_periods_use_current_revised_values(self) -> None:
        periods = historical_period_rows(self.frame)
        early = periods.loc[
            (periods["start_year"] == 1937) & (periods["end_year"] == 1943)
        ].iloc[0]

        self.assertAlmostEqual(early["start_gini"], 0.487567325828)
        self.assertAlmostEqual(early["end_gini"], 0.584686127436)

    def test_changes_do_not_cross_methodological_breaks(self) -> None:
        self.assertTrue(
            (
                self.changes["calendar_year"] - self.changes["previous_year"]
            ).eq(1).all()
        )
        self.assertFalse(
            (
                (self.changes["previous_year"] == 1977)
                & (self.changes["calendar_year"] == 1978)
            ).any()
        )

    def test_gini_and_kolkata_summary_is_reproducible(self) -> None:
        self.assertEqual(len(self.frame), 78)
        self.assertEqual(len(self.changes), 65)
        self.assertEqual(int(self.summary["same_direction_pairs"]), 61)
        self.assertAlmostEqual(self.summary["same_direction_share"], 61 / 65)
        self.assertAlmostEqual(self.summary["change_pearson_correlation"], 0.9647076352704265)
        self.assertGreater(self.frame[GINI_COLUMN].corr(self.frame[KOLKATA_COLUMN]), 0.9)

    def test_central_zoom_contains_dense_core_only(self) -> None:
        central = self.changes.loc[
            self.changes["delta_gini"].abs().le(CENTRAL_CHANGE_LIMIT)
            & (100.0 * self.changes["delta_kolkata"])
            .abs()
            .le(CENTRAL_KOLKATA_CHANGE_LIMIT_PERCENTAGE_POINTS)
        ]
        self.assertEqual(CENTRAL_CHANGE_LIMIT, 0.04)
        self.assertEqual(CENTRAL_KOLKATA_CHANGE_LIMIT_PERCENTAGE_POINTS, 2.0)
        self.assertEqual(len(central), 56)


if __name__ == "__main__":
    unittest.main()
