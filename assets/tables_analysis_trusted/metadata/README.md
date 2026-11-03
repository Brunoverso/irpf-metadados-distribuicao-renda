# Metadata table assets

- `irpf_distribution_metadata_reference_table.csv` is the compact reviewer-facing source inventory.
- `irpf_distribution_metadata_reference_table.pdf` is its academic-layout rendering.

Both files are generated from `data/metadata/irpf_distribution_source_metadata_yearly.csv` by:

```bash
python src/stage_00_build_metadata.py
```
