from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_historical_geographic_adjustments as geographic  # noqa: E402
import build_data_package as data_package  # noqa: E402
import filter_income_concept_compatibility as compatibility  # noqa: E402


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


class HistoricalGeographicAdjustmentTest(unittest.TestCase):
    def test_english_bracket_suffix_is_classified_as_distribution(self) -> None:
        path = Path("irpf_aeb1946_1943_four_states_brackets.csv")
        self.assertEqual(data_package.classify_table(path), "bracket_distribution")
        self.assertEqual(
            data_package.classify_table(Path("irpf_aeb1946_1943_four_states_totals.csv")),
            "total",
        )

    def test_geographic_unit_maps_to_canonical_scope(self) -> None:
        self.assertEqual(
            data_package.geographic_scope({"geographic_unit": "Minas Gerais"}),
            "Minas Gerais",
        )

    def test_english_net_income_and_multiple_scopes_are_compatible(self) -> None:
        row = {
            "calendar_year": "1943",
            "ordering_concept": "net income",
            "reported_incomes": "net income; tax liability; taxpayers",
            "geographic_scope": (
                "Sao Paulo; Federal District; Rio Grande do Sul; Minas Gerais; estimated Brazil"
            ),
        }
        self.assertTrue(compatibility.is_renda_liquida_compatible(row))
        self.assertEqual(
            compatibility.metadata_year_scope_keys(row),
            [
                ("1943", "sao paulo"),
                ("1943", "federal district"),
                ("1943", "rio grande do sul"),
                ("1943", "minas gerais"),
            ],
        )

    def test_1933_factor_is_reciprocal_of_collection_share(self) -> None:
        rows = geographic.load_scaling_metadata(geographic.DEFAULT_SCALING_METADATA)
        row = rows[1933]
        expected = Decimal(row["revenue_denominator_cr_thousand"]) / Decimal(
            row["revenue_numerator_cr_thousand"]
        )
        actual = Decimal(row["pedro_replication_factor"])
        self.assertLess(abs(expected - actual), Decimal("0.000000001"))

    def test_1928_geographic_factor_points_to_quadro_15(self) -> None:
        row = geographic.load_scaling_metadata(geographic.DEFAULT_SCALING_METADATA)[1928]
        self.assertEqual(row["tax_return_year"], "1929")
        self.assertEqual(row["weight_source_file"], "data/raw/pdfs/public/impostrenda1924souz.pdf")
        self.assertEqual((row["pdf_page"], row["printed_page"]), ("41", "37"))
        self.assertTrue(row["source_table"].startswith("Quadro 15"))
        self.assertEqual(row["pedro_replication_factor"], "2.792516057")

    def test_scaling_metadata_rejects_a_shifted_row(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "scaling.csv"
            original = geographic.DEFAULT_SCALING_METADATA.read_text(encoding="utf-8")
            path.write_text(original.replace(";data/raw/pdfs/public/impostrenda1924souz.pdf;41", ";41", 1), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "misaligned scaling metadata"):
                geographic.load_scaling_metadata(path)

    def test_1943_source_table_closes_to_published_four_state_totals(self) -> None:
        bracket_source_rows = geographic.read_csv(geographic.DEFAULT_AEB_FOUR_STATES_BRACKETS)
        total_source_rows = geographic.read_csv(geographic.DEFAULT_AEB_FOUR_STATES_TOTALS)
        geographic.validate_four_state_totals(bracket_source_rows, total_source_rows)
        rows = geographic.aggregate_four_state_rows(bracket_source_rows)
        self.assertEqual(len(rows), 13)
        self.assertEqual(
            sum(Decimal(row["published_taxpayers"]) for row in rows), Decimal(104211)
        )
        self.assertEqual(
            sum(Decimal(row["published_net_income_total"]) for row in rows),
            Decimal(6879156),
        )

    def test_builder_preserves_source_values_and_uses_reported_1943_factor(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            brackets = temp / "brackets.csv"
            totals = temp / "totals.csv"
            stats = geographic.build_historical_geographic_adjustments(
                brackets_output=brackets,
                totals_output=totals,
            )

            self.assertEqual(stats["scaling_years"], 13)
            self.assertEqual(stats["four_state_source_rows"], 52)
            self.assertEqual(stats["four_state_total_rows"], 4)
            bracket_rows = read_csv(brackets)
            total_rows = read_csv(totals)
            rows_1943 = [row for row in bracket_rows if row["calendar_year"] == "1943"]
            total_1943 = next(row for row in total_rows if row["calendar_year"] == "1943")

            self.assertEqual(len(rows_1943), 13)
            self.assertEqual(
                {row["geographic_scaling_factor"] for row in rows_1943},
                {"1.216000000"},
            )
            self.assertEqual(total_1943["published_bracket_sum_taxpayers"], "104211")
            self.assertEqual(total_1943["published_bracket_sum_net_income"], "6879156")
            self.assertEqual(total_1943["estimated_brazil_taxpayers"], "126720.576000")
            self.assertEqual(
                total_1943["estimated_brazil_net_income_total"], "8365053.696000"
            )

    def test_each_year_uses_one_uniform_factor_across_brackets(self) -> None:
        rows = read_csv(geographic.DEFAULT_BRACKETS_OUTPUT)
        by_year: dict[str, set[str]] = {}
        for row in rows:
            by_year.setdefault(row["calendar_year"], set()).add(
                row["geographic_scaling_factor"]
            )
        self.assertEqual(set(map(int, by_year)), geographic.EXPECTED_YEARS)
        self.assertTrue(all(len(factors) == 1 for factors in by_year.values()))


if __name__ == "__main__":
    unittest.main()
