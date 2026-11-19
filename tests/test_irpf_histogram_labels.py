from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_irpf_histograms import english_bracket_label, english_unit  # noqa: E402


class HistogramLabelTranslationTest(unittest.TestCase):
    def test_historical_milreis_notation_is_rendered_in_decimal_milreis(self) -> None:
        self.assertEqual(english_bracket_label("Ate 6:000$000"), "Up to 6,000")
        self.assertEqual(
            english_bracket_label("De 900:000$000 a 1.000:000$000"),
            "900,000 to 1,000,000",
        )

    def test_historical_open_intervals_are_translated_completely(self) -> None:
        self.assertEqual(
            english_bracket_label("De mais de 12 a 20"),
            "Over 12 up to 20",
        )

    def test_modern_open_intervals_are_translated_completely(self) -> None:
        self.assertEqual(
            english_bracket_label("Mais de R$ 7.500.000,00 ate R$ 10.000.000,00"),
            "Over R$ 7.500.000,00 up to R$ 10.000.000,00",
        )

    def test_closed_and_top_open_brackets_are_translated(self) -> None:
        self.assertEqual(english_bracket_label("Até 1/2 Salário Mín."), "Up to 1/2")
        self.assertEqual(english_bracket_label("Mais de 160"), "Over 160")
        self.assertEqual(english_bracket_label("Acima 71.000,00"), "Over 71.000,00")
        self.assertEqual(
            english_bracket_label("De R$ 1.000,00 até R$ 1.500,00"),
            "R$ 1.000,00 to R$ 1.500,00",
        )
        self.assertEqual(
            english_bracket_label("1.371.101 e mais"),
            "1.371.101 and over",
        )

    def test_source_unit_notes_are_translated_and_shortened(self) -> None:
        self.assertEqual(
            english_unit("R$ 1,00; fonte rotula faixas em R$ 1.000 anuais"),
            "annual R$ 1; source brackets in R$ 1,000",
        )
        self.assertEqual(
            english_unit("R$ 1,00 mensais na fonte; limites anuais derivados x12"),
            "monthly R$ 1; annual limits derived x12",
        )


if __name__ == "__main__":
    unittest.main()
