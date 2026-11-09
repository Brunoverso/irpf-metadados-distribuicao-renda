from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_irpf_analysis_inputs as analysis_inputs  # noqa: E402
import build_irpf_lorenz as lorenz  # noqa: E402


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


class IrpfAnalysisInputsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _fields, cls.adjusted_rows = analysis_inputs.read_csv(
            analysis_inputs.DEFAULT_GEOGRAPHICALLY_ADJUSTED_BRACKETS
        )

    def test_adjusted_rows_use_explicit_analysis_provenance(self) -> None:
        mapped = analysis_inputs.map_adjusted_row(self.adjusted_rows[0])
        self.assertEqual(mapped["source_table_id"], analysis_inputs.ANALYSIS_SOURCE_TABLE_ID)
        self.assertEqual(mapped["table_kind"], "bracket_distribution")
        self.assertEqual(mapped["geographic_scope"], "Brazil (geographically extrapolated)")
        self.assertEqual(mapped["compatibility_scope"], "estimated_national")
        self.assertTrue(mapped["fonte"])

    def test_combination_replaces_only_adjusted_calendar_years(self) -> None:
        _fields, compatible_rows = analysis_inputs.read_csv(
            analysis_inputs.DEFAULT_COMPATIBLE_BRACKETS
        )
        combined, replaced = analysis_inputs.combine_analysis_rows(
            compatible_rows, self.adjusted_rows
        )
        years = analysis_inputs.adjusted_years(self.adjusted_rows)
        early_rows = [row for row in combined if row["calendar_year"] in years]

        self.assertEqual(replaced, 212)
        self.assertEqual(len(early_rows), len(self.adjusted_rows))
        self.assertEqual(
            {row["source_table_id"] for row in early_rows},
            {analysis_inputs.ANALYSIS_SOURCE_TABLE_ID},
        )
        self.assertTrue(any(row["calendar_year"] == "1946" for row in combined))

    def test_1943_lorenz_curve_uses_four_state_aggregate_estimate(self) -> None:
        rows_1943 = [
            analysis_inputs.map_adjusted_row(row)
            for row in self.adjusted_rows
            if row["calendar_year"] == "1943"
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            spec, status, _note = lorenz.make_lorenz_spec(rows_1943, Path(temp_dir))

        self.assertEqual(status, "generated")
        self.assertIsNotNone(spec)
        assert spec is not None
        self.assertEqual(spec.geographic_scope, "Brazil (geographically extrapolated)")
        self.assertEqual(spec.frequency_field, "estimated_brazil_taxpayers")
        self.assertEqual(spec.income_field, "estimated_brazil_net_income_total")
        self.assertAlmostEqual(spec.gini_grouped, 0.584686127436, places=10)

    def test_uniform_scaling_preserves_1933_lorenz_gini(self) -> None:
        estimated = [
            analysis_inputs.map_adjusted_row(row)
            for row in self.adjusted_rows
            if row["calendar_year"] == "1933"
        ]
        published = []
        for row in estimated:
            copy = dict(row)
            copy["estimated_brazil_taxpayers"] = copy["published_taxpayers"]
            copy["estimated_brazil_net_income_total"] = copy["published_net_income_total"]
            published.append(copy)

        with tempfile.TemporaryDirectory() as temp_dir:
            estimated_spec, _status, _note = lorenz.make_lorenz_spec(
                estimated, Path(temp_dir)
            )
            published_spec, _status, _note = lorenz.make_lorenz_spec(
                published, Path(temp_dir)
            )

        assert estimated_spec is not None and published_spec is not None
        self.assertAlmostEqual(
            estimated_spec.gini_grouped, published_spec.gini_grouped, places=9
        )

    def test_builder_writes_both_analysis_views_and_usd_values(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            net_output = temp / "net.csv"
            all_output = temp / "all.csv"
            values_output = temp / "values.csv"
            stats = analysis_inputs.build_analysis_inputs(
                net_income_output=net_output,
                all_concepts_output=all_output,
                net_income_values_output=values_output,
            )
            net_rows = read_rows(net_output)
            value_rows = read_rows(values_output)

        self.assertEqual(stats["adjusted_years"], 13)
        self.assertEqual(stats["adjusted_bracket_rows"], 173)
        self.assertTrue(net_rows)
        self.assertTrue(
            any(
                row["calendar_year"] == "1943"
                and row["field_name"] == "estimated_brazil_net_income_total"
                and row["conversion_status"] == "ok"
                for row in value_rows
            )
        )


if __name__ == "__main__":
    unittest.main()
