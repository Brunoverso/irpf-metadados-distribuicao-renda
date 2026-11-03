# Source modules

The `src` directory contains the canonical scientific workflow. Its stage organization mirrors `project_pnad` while retaining the source-specific extraction and grouped-distribution methods required by the historical IRPF material.

## Pipeline

| Stage | Module | Scientific role |
| ---: | --- | --- |
| 00 | `stage_00_build_metadata.py` | validate source metadata, inventory raw PDFs, and build the metadata reference table |
| 01 | `stage_01_build_refined_irpf.py` | consolidate source-specific transcriptions and extraction audits |
| 02 | `stage_02_build_trusted_irpf.py` | build currency conversions and liquid-income-compatible subsets |
| 03 | `stage_03_irpf_analysis.py` | build histograms, CCDFs, Lorenz curves, and inequality-index series |
| 04 | `stage_04_build_analytic_irpf.py` | create consolidated Parquets, schemas, metadata, and checksums |
| 05 | `stage_05_publication.py` | select and format publication-facing figures and tables |

## Statistical analysis

The analysis operates on grouped distributions. Histograms preserve published bracket frequencies. CCDFs use published lower bracket thresholds converted to 2024 U.S. dollars when conversion inputs are available. Lorenz coordinates are built from cumulative population and income shares; plots use square frames with identical axis scales.

Inequality outputs include the Gini coefficient, Zanardi asymmetry index, Kolkata index, Pietra index, and area under the Lorenz curve. Primary estimates use straight segments between published cumulative Lorenz points. Shape-preserving cubic interpolation is retained as a sensitivity representation where applicable; it does not replace the published points.

Income concepts are never silently harmonized. The strict comparable series uses liquid-income-compatible tables, while the broader figures retain gross, taxable, and total income as labeled methodological segments.

## Execution

The repository targets Python 3.12.

```bash
pip install -r requirements.txt
python src/stage_00_build_metadata.py
python src/stage_01_build_refined_irpf.py
python src/stage_02_build_trusted_irpf.py
python src/stage_03_irpf_analysis.py
python src/stage_04_build_analytic_irpf.py
python src/stage_05_publication.py
python src/build_release_manifest.py
```

Individual builders remain callable for focused reconstruction, including `build_irpf_histograms.py`, `build_irpf_ccdfs.py`, `build_irpf_lorenz.py`, `build_irpf_gini_series.py`, and `build_metadata_reference_table.py`.

## Automated workflows

The `.github/workflows/` directory uses the same eight workflow roles as `project_pnad`:

- `build_metadata.yml` runs Stage 00;
- `sanitize_refined.yml` runs Stage 01;
- `build_trusted.yml` runs Stage 02;
- `run_analysis.yml` runs Stage 03;
- `build_analytics.yml` runs Stage 04;
- `build_paper_assets.yml` runs Stage 05;
- `tests.yml` compiles the source and runs the test suite;
- `release.yml` validates and packages archival products.

## Tests

```bash
python -m unittest discover -s tests -v
```

The current tests cover grouped Lorenz geometry, square plotting frames, and the pure inequality-index calculations. Pipeline stages also validate required files, schemas, checksums, and deterministic generated outputs.
