from __future__ import annotations

import csv

from build_metadata_reference_table import DEFAULT_INPUT_CSV, build_pdf
from build_raw_pdf_manifest import (
    DEFAULT_OUTPUT_CSV,
    DEFAULT_OUTPUT_SUMMARY,
    DEFAULT_SOURCE_ROOT,
    DEFAULT_TRUSTED_METADATA,
    build_manifest,
    write_manifest,
    write_summary,
)


REQUIRED_METADATA_FIELDS = {
    "calendar_year",
    "geographic_scope",
    "coverage_status",
    "project_has_data",
    "pedro_table4_has_data",
    "primary_source",
}


def validate_metadata() -> int:
    with DEFAULT_INPUT_CSV.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        fields = set(reader.fieldnames or [])
        if missing := REQUIRED_METADATA_FIELDS - fields:
            raise ValueError(f"metadata fields are missing: {sorted(missing)}")
        rows = list(reader)
    if not rows:
        raise ValueError("yearly metadata is empty")
    return len(rows)


def main() -> None:
    metadata_rows = validate_metadata()
    manifest_rows = build_manifest(DEFAULT_SOURCE_ROOT, DEFAULT_TRUSTED_METADATA)
    write_manifest(manifest_rows, DEFAULT_OUTPUT_CSV)
    write_summary(manifest_rows, DEFAULT_OUTPUT_SUMMARY)
    build_pdf()
    print(f"metadata_rows: {metadata_rows}")
    print(f"raw_pdf_manifest_rows: {len(manifest_rows)}")


if __name__ == "__main__":
    main()
