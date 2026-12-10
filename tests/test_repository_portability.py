from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_data_package import normalize_extraction_table, raw_pdf_index  # noqa: E402

FORBIDDEN_TEXT = (
    "c:/users/",
    "c:\\users\\",
    "local-desktop:/",
    "local-user:/",
    "outputs/fontes-pedro-souza-irpf",
)


class RepositoryPortabilityTests(unittest.TestCase):
    def test_transcription_resolves_repository_reference_without_pdf_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "raw.csv"
            reference = "data/raw/pdfs/public/book.pdf"
            manifest.write_text(f"repository_path\n{reference}\n", encoding="utf-8")
            index = raw_pdf_index(manifest)
            fields = ["arquivo_fonte", "arquivo_ocr_xml", "valor", "pagina_pdf"]
            rows = [{"arquivo_fonte": "D:/private/BOOK.PDF", "arquivo_ocr_xml": "D:/private/book.xml",
                     "valor": "001,50", "pagina_pdf": "41"}]
            names, normalized = normalize_extraction_table(fields, rows, index)
            self.assertEqual(names, ["source_document", "valor", "pagina_pdf"])
            self.assertEqual(normalized, [{"source_document": reference, "valor": "001,50", "pagina_pdf": "41"}])
            self.assertEqual(normalize_extraction_table(names, normalized, index), (names, normalized))

    def test_published_text_data_has_no_machine_specific_paths(self) -> None:
        for base in (ROOT / "data", ROOT / "assets"):
            for path in base.rglob("*"):
                if path.suffix.lower() not in {".csv", ".md", ".json", ".txt"}:
                    continue
                text = path.read_text(encoding="utf-8-sig", errors="ignore").lower()
                for forbidden in FORBIDDEN_TEXT:
                    self.assertNotIn(forbidden, text, str(path.relative_to(ROOT)))

    def test_annual_metadata_uses_repository_pdf_paths(self) -> None:
        path = ROOT / "data" / "metadata" / "irpf_distribution_source_metadata_yearly.csv"
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=";")
            self.assertIn("repository_pdf", reader.fieldnames or [])
            self.assertNotIn("local_file", reader.fieldnames or [])
            for row in reader:
                value = (row.get("repository_pdf") or "").strip()
                if value:
                    self.assertTrue(value.startswith("data/raw/pdfs/"), value)

    def test_raw_manifest_uses_one_repository_path(self) -> None:
        path = ROOT / "data" / "raw" / "manifests" / "irpf_raw_pdf_manifest.csv"
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=";")
            fields = reader.fieldnames or []
            self.assertIn("repository_path", fields)
            self.assertNotIn("workspace_relative_path", fields)
            self.assertNotIn("source_root_relative_path", fields)
            for row in reader:
                value = (row.get("repository_path") or "").strip()
                self.assertTrue(value.startswith("data/raw/pdfs/"), value)


if __name__ == "__main__":
    unittest.main()
