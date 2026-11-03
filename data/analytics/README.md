# Analytics

Stage 04 publishes the canonical cross-source data package in this directory.

- `irpf_distribution_brackets.parquet`: consolidated bracket-level observations.
- `irpf_distribution_totals.parquet`: consolidated table-level totals.
- `irpf_distribution_brackets_schema.csv`: variable-level schema for the bracket product.
- `irpf_distribution_totals_schema.csv`: variable-level schema for the totals product.
- `irpf_annual_metadata.csv`: yearly source coverage and methodological metadata.
- `irpf_datasets_metadata.csv`: file-level properties, row counts, year coverage, and provenance.
- `SHA256SUMS.txt`: integrity manifest for the archival files.

Stage 04 performs packaging, schema description, and validation. It does not alter the source values or estimate inequality measures. All columns are serialized conservatively so heterogeneous historical fields remain auditable.

```bash
python src/stage_04_build_analytic_irpf.py
python src/build_release_manifest.py
```

The intended archival upload set is documented in `RELEASE.md`.
