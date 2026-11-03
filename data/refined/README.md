# Refined data layer

This directory stores source-specific transcriptions and intermediate audit products before cross-source analytical filtering.

- `extractions/` contains sanitized copies of the extracted `irpf_*.csv` tables. Their source-specific schemas preserve the variables printed in each publication.
- `irpf_extracted_tables_manifest.csv` records table dimensions, calendar-year coverage, and SHA-256 checksums.
- `irpf_extracted_values_long.csv` provides a cell-level long representation for auditing heterogeneous tables without forcing every publication into one schema.

Stage 01 rebuilds this layer from the available extraction corpus:

```bash
python src/stage_01_build_refined_irpf.py
```

The common analysis tables are stored in `../trusted/`; the archival Parquets are stored in `../analytics/`.
