# Data

The `data` directory contains the empirical material used by the historical IRPF income-distribution pipeline. Its organization follows the same scientific layers used by `project_pnad`, with a versioned `raw/` layer retained because the source PDFs are central evidence for this project.

| Directory | Content | Produced or consumed by |
| --- | --- | --- |
| `raw/` | source PDFs, bibliographic links, checksums, and redistribution notes | consumed by Stages 00-01 |
| `metadata/` | yearly source inventory and annual exchange-rate/CPI factors | produced by Stages 00 and 02; consumed downstream |
| `refined/` | source-specific transcriptions and consolidated audit tables | produced by Stage 01; consumed by Stages 02-04 |
| `trusted/` | analysis-ready combined tables, conversions, and concept-compatible subsets | produced by Stage 02; consumed by Stages 03-04 |
| `analytics/` | consolidated Parquets, schemas, dataset metadata, annual metadata, and checksums | produced by Stage 04 |
| `auxiliary/` | Banco Central do Brasil exchange-rate series and FRED U.S. CPI series | consumed by Stage 02 |

## Dataset interpretation

The source inventory contains one row for each calendar year from 1927 through 2024. Located tables differ in geographic scope and income definition. Historical Distrito Federal and Guanabara observations are not silently promoted to national estimates, and net, gross, taxable, and total income series remain identified as distinct concepts.

The bracket files are grouped distributions, not individual tax-return microdata. Inequality estimates therefore depend on within-bracket and open-ended-top-bracket assumptions documented by the analysis scripts. Original published values remain in `refined/` and `trusted/`; converted monetary values are additional derived tables.

## Layer contract

`raw/` preserves evidence. `refined/` preserves source-specific transcriptions and heterogeneous schemas. `trusted/` publishes common tables and explicitly documented filters without overwriting the transcriptions. `analytics/` packages the cross-source products for scientific reuse and archival deposition.

The strict liquid-income-compatible subset is intentionally narrower than the all-available series. Analyses that cross income-concept boundaries must treat those transitions as methodological breaks.

## Auxiliary series

The conversion workflow uses Banco Central do Brasil exchange-rate series and U.S. Consumer Price Index series distributed by FRED. Conversion factors express monetary values in nominal U.S. dollars and in 2025 U.S. dollars. The 2025 target matches the endpoint chosen for this research; no 2026 inflation update is applied.
