from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_annual_source_monetary_table import build_rows, tex_lines  # noqa: E402
from build_source_bibliography import (  # noqa: E402
    collect_source_records,
    write_source_bibliography,
)


class SourceBibliographyTest(unittest.TestCase):
    def test_every_located_source_has_a_bibliography_key(self) -> None:
        rows = build_rows()
        sourced = [row for row in rows if row["data_status"] != "no_data"]
        gaps = [row for row in rows if row["data_status"] == "no_data"]

        self.assertEqual(len(rows), 98)
        self.assertEqual(len(sourced), 80)
        self.assertTrue(all(row["source_citation_key"] for row in sourced))
        self.assertTrue(all(not row["source_citation_key"] for row in gaps))
        self.assertEqual(
            len({row["source_citation_key"] for row in sourced}),
            66,
        )

    def test_generated_table_cites_each_distinct_publication(self) -> None:
        rows = build_rows()
        source_keys = {
            row["source_citation_key"] for row in rows if row["source_citation_key"]
        }
        english_tex = "\n".join(tex_lines(rows, "en"))
        portuguese_tex = "\n".join(tex_lines(rows, "pt"))

        for key in source_keys:
            self.assertIn(rf"\cite{{{key}}}", english_tex)
            self.assertIn(rf"\cite{{{key}}}", portuguese_tex)

        self.assertNotIn("Souza Reis 1930 (38/33)", english_tex)
        self.assertNotIn("AEB 1946 (506/489)", english_tex)
        self.assertNotIn("Fonte dos dados (p", portuguese_tex)

    def test_generated_bibliography_matches_table_keys(self) -> None:
        records = collect_source_records()
        with tempfile.TemporaryDirectory() as directory:
            output_bib = Path(directory) / "sources.bib"
            output_map = Path(directory) / "sources.csv"
            write_source_bibliography(
                records,
                output_bib=output_bib,
                output_map=output_map,
            )

            bibliography_keys = {record["citation_key"] for record in records}
            table_keys = {
                row["source_citation_key"]
                for row in build_rows()
                if row["source_citation_key"]
            }
            self.assertEqual(len(records), 66)
            self.assertEqual(bibliography_keys, table_keys)
            self.assertEqual(
                output_bib.read_text(encoding="utf-8").count("\n@"),
                65,
            )

            with output_map.open(encoding="utf-8", newline="") as stream:
                mapping = list(csv.DictReader(stream))
            self.assertEqual(len(mapping), 66)
            self.assertEqual(
                {row["citation_key"] for row in mapping},
                bibliography_keys,
            )


if __name__ == "__main__":
    unittest.main()
