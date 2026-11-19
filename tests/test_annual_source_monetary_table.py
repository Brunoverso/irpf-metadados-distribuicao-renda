from __future__ import annotations

import sys
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_annual_source_monetary_table import build_rows, tex_lines  # noqa: E402


class AnnualSourceMonetaryTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rows = build_rows()

    def test_one_row_per_calendar_year(self) -> None:
        self.assertEqual(len(self.rows), 98)
        self.assertEqual(self.rows[0]["calendar_year"], "1927")
        self.assertEqual(self.rows[-1]["calendar_year"], "2024")

    def test_status_counts_match_repository_layers(self) -> None:
        counts = Counter(row["data_status"] for row in self.rows)
        self.assertEqual(counts["extracted"], 78)
        self.assertEqual(counts["source_located"], 2)
        self.assertEqual(counts["no_data"], 18)

    def test_target_year_factor_is_one(self) -> None:
        row = next(row for row in self.rows if row["calendar_year"] == "2024")
        self.assertEqual(row["usd_inflation_factor_to_2024"], "1.0000")

    def test_latex_table_keeps_portrait_page_orientation(self) -> None:
        rendered = "\n".join(tex_lines(self.rows, "en"))
        self.assertNotIn(r"\begin{landscape}", rendered)
        self.assertNotIn(r"\end{landscape}", rendered)

    def test_english_caption_defines_table_abbreviations(self) -> None:
        rendered = "\n".join(tex_lines(self.rows, "en"))
        for definition in (
            "DF = Federal District",
            "GB = Guanabara",
            "BR = Brazil",
            "BR est. = Brazil estimate",
            "$N$ is the number of published income brackets",
            "FX rate is the number of domestic-currency units per U.S. dollar",
            "FX series is the Banco Central do Brasil series",
            "U.S. CPI is the annual average",
            "No data = unresolved year",
        ):
            self.assertIn(definition, rendered)

    def test_portuguese_caption_defines_table_abbreviations(self) -> None:
        rendered = "\n".join(tex_lines(self.rows, "pt"))
        for definition in (
            "DF = Distrito Federal",
            "GB = Guanabara",
            "BR = Brasil",
            "BR est. = estimativa do Brasil",
            r"$N$ \'e o n\'umero de faixas de renda publicadas",
            r"C\^ambio \'e o n\'umero de unidades da moeda nacional",
            r"S\'erie \'e a s\'erie do Banco Central do Brasil",
            r"Sem dados = ano ainda n\~ao resolvido",
        ):
            self.assertIn(definition, rendered)


if __name__ == "__main__":
    unittest.main()
