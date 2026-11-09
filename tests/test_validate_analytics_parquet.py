from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import validate_analytics_parquet as validator  # noqa: E402


class ValidateAnalyticsParquetTest(unittest.TestCase):
    def test_equivalent_parquet_content_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            reference = root / "reference"
            generated = root / "generated"
            reference.mkdir()
            generated.mkdir()
            frame = pd.DataFrame({"calendar_year": ["1943"], "value": ["1.0"]})
            frame.to_parquet(reference / "sample.parquet", index=False)
            frame.to_parquet(generated / "sample.parquet", index=False)

            self.assertEqual(
                validator.validate_parquet_equivalence(reference, generated), 1
            )

    def test_different_parquet_content_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            reference = root / "reference"
            generated = root / "generated"
            reference.mkdir()
            generated.mkdir()
            pd.DataFrame({"value": ["1"]}).to_parquet(
                reference / "sample.parquet", index=False
            )
            pd.DataFrame({"value": ["2"]}).to_parquet(
                generated / "sample.parquet", index=False
            )

            with self.assertRaises(AssertionError):
                validator.validate_parquet_equivalence(reference, generated)


if __name__ == "__main__":
    unittest.main()
