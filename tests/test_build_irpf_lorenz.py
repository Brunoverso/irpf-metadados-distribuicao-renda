from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_irpf_lorenz import centered_square_bounds  # noqa: E402


class CenteredSquareBoundsTest(unittest.TestCase):
    def test_landscape_bounds_produce_centered_square(self) -> None:
        left, lower, right, upper = centered_square_bounds(0.0, 0.0, 10.0, 6.0)

        self.assertEqual(right - left, upper - lower)
        self.assertEqual((left, lower, right, upper), (2.0, 0.0, 8.0, 6.0))

    def test_portrait_bounds_produce_centered_square(self) -> None:
        left, lower, right, upper = centered_square_bounds(1.0, 2.0, 7.0, 12.0)

        self.assertEqual(right - left, upper - lower)
        self.assertEqual((left, lower, right, upper), (1.0, 4.0, 7.0, 10.0))


if __name__ == "__main__":
    unittest.main()
