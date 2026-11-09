from __future__ import annotations

from pathlib import Path

import pandas as pd

from build_release_manifest import build_release_manifest, validate_release_manifest


ROOT = Path(__file__).resolve().parents[1]
TRUSTED_DIR = ROOT / "data" / "trusted"
METADATA_DIR = ROOT / "data" / "metadata"
ANALYTICS_DIR = ROOT / "data" / "analytics"

DATASETS = (
    (
        "brackets",
        TRUSTED_DIR / "irpf_distribution_brackets_all_sources.csv",
        ANALYTICS_DIR / "irpf_distribution_brackets.parquet",
        ANALYTICS_DIR / "irpf_distribution_brackets_schema.csv",
    ),
    (
        "totals",
        TRUSTED_DIR / "irpf_distribution_totals_all_sources.csv",
        ANALYTICS_DIR / "irpf_distribution_totals.parquet",
        ANALYTICS_DIR / "irpf_distribution_totals_schema.csv",
    ),
    (
        "brackets_analysis_net_income",
        TRUSTED_DIR / "irpf_distribution_brackets_analysis_net_income.csv",
        ANALYTICS_DIR / "irpf_distribution_brackets_analysis_net_income.parquet",
        ANALYTICS_DIR / "irpf_distribution_brackets_analysis_net_income_schema.csv",
    ),
    (
        "brackets_analysis_all_income_concepts",
        TRUSTED_DIR / "irpf_distribution_brackets_analysis_all_income_concepts.csv",
        ANALYTICS_DIR / "irpf_distribution_brackets_analysis_all_income_concepts.parquet",
        ANALYTICS_DIR / "irpf_distribution_brackets_analysis_all_income_concepts_schema.csv",
    ),
)


def read_semicolon_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, sep=";", dtype=str, keep_default_na=False, low_memory=False)


def write_schema(dataset_name: str, frame: pd.DataFrame, source: Path, output: Path) -> None:
    rows = []
    for column in frame.columns:
        series = frame[column]
        rows.append(
            {
                "dataset_name": dataset_name,
                "column_name": column,
                "storage_type": "string",
                "description": "See data/trusted/irpf_distribution_data_dictionary.csv.",
                "source": source.relative_to(ROOT).as_posix(),
                "nullable": False,
                "n": len(series),
                "n_missing": int((series == "").sum()),
                "n_unique": int(series.nunique(dropna=False)),
            }
        )
    pd.DataFrame(rows).to_csv(output, index=False, lineterminator="\n")


def build_dataset_metadata(records: list[dict[str, object]]) -> None:
    pd.DataFrame(records).to_csv(
        ANALYTICS_DIR / "irpf_datasets_metadata.csv",
        index=False,
        lineterminator="\n",
    )


def build_annual_metadata() -> None:
    source = METADATA_DIR / "irpf_distribution_source_metadata_yearly.csv"
    frame = read_semicolon_csv(source)
    frame.to_csv(
        ANALYTICS_DIR / "irpf_annual_metadata.csv",
        index=False,
        lineterminator="\n",
    )


def main() -> None:
    ANALYTICS_DIR.mkdir(parents=True, exist_ok=True)
    metadata_records: list[dict[str, object]] = []
    for dataset_name, source, parquet_path, schema_path in DATASETS:
        frame = read_semicolon_csv(source)
        frame.to_parquet(parquet_path, index=False, compression="snappy", engine="pyarrow")
        write_schema(dataset_name, frame, source, schema_path)
        years = pd.to_numeric(frame.get("calendar_year"), errors="coerce").dropna().astype(int)
        metadata_records.append(
            {
                "dataset_name": dataset_name,
                "processing_level": "analytics",
                "source_stage": "02",
                "source_file": source.relative_to(ROOT).as_posix(),
                "parquet_file": parquet_path.name,
                "schema_file": schema_path.name,
                "n_rows": len(frame),
                "n_columns": len(frame.columns),
                "n_years": int(years.nunique()),
                "first_year": int(years.min()),
                "last_year": int(years.max()),
                "compression": "snappy",
                "observation_unit": (
                    "IRPF income bracket"
                    if dataset_name.startswith("brackets")
                    else "published IRPF table total"
                ),
            }
        )
    build_annual_metadata()
    build_dataset_metadata(metadata_records)
    build_release_manifest()
    validate_release_manifest()
    print(f"analytics_datasets: {len(metadata_records)}")


if __name__ == "__main__":
    main()
