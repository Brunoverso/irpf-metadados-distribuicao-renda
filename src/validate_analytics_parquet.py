from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GENERATED_DIR = ROOT / "data" / "analytics"


def parquet_files(directory: Path) -> dict[str, Path]:
    return {path.name: path for path in sorted(directory.glob("*.parquet"))}


def validate_parquet_equivalence(reference_dir: Path, generated_dir: Path) -> int:
    reference_files = parquet_files(reference_dir)
    generated_files = parquet_files(generated_dir)
    if reference_files.keys() != generated_files.keys():
        missing = sorted(reference_files.keys() - generated_files.keys())
        unexpected = sorted(generated_files.keys() - reference_files.keys())
        raise ValueError(
            f"Parquet file set differs: missing={missing}, unexpected={unexpected}"
        )

    for name in reference_files:
        reference = pd.read_parquet(reference_files[name])
        generated = pd.read_parquet(generated_files[name])
        pd.testing.assert_frame_equal(
            reference,
            generated,
            check_dtype=True,
            check_exact=True,
            check_like=False,
        )
        print(f"parquet_equivalent: {name} ({len(generated)} rows)")
    return len(reference_files)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compare committed and regenerated Parquet datasets semantically, allowing "
            "platform-specific binary serialization differences."
        )
    )
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--generated-dir", type=Path, default=DEFAULT_GENERATED_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    count = validate_parquet_equivalence(args.reference_dir, args.generated_dir)
    print(f"parquet_files_validated: {count}")


if __name__ == "__main__":
    main()
