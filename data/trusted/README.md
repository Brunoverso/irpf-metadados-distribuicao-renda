# Trusted data layer

This directory contains the analysis-ready tables generated from the refined transcriptions.

## Common tables

- `irpf_distribution_brackets_all_sources.csv`: combined bracket-level observations with repository provenance fields.
- `irpf_distribution_totals_all_sources.csv`: combined table-level totals.
- `irpf_distribution_data_dictionary.csv`: generated inventory of fields in the common tables.

## Monetary conversions

- `irpf_distribution_bracket_values_usd_2024.csv` and `irpf_distribution_total_values_usd_2024.csv` preserve nominal source values and add nominal U.S. dollar and 2024 U.S. dollar equivalents.
- Every converted row records its exchange-rate source, CPI source, method, target year, and conversion status.
- Rows lacking a defensible exchange-rate input remain present and are marked as unavailable rather than imputed.

## Income-concept compatibility

- `irpf_distribution_renda_liquida_compatible_years.csv` identifies years ordered by and reporting liquid income.
- `irpf_distribution_renda_liquida_excluded_years.csv` documents exclusions from the strict comparable subset.
- Files ending in `_renda_liquida_compatible.csv` contain the corresponding filtered observations.

## Historical geographic estimates

- `irpf_distribution_brackets_geographically_adjusted_1927_1943.csv` preserves every published regional bracket and adds the corresponding geographically extrapolated Brazil estimate.
- `irpf_distribution_totals_geographically_adjusted_1927_1943.csv` summarizes the published bracket sums and extrapolated totals by year.
- Calendar years 1927-1928 and 1933-1942 expand the Federal District table by the inverse of its national collection share.
- Calendar year 1943 first aggregates Sao Paulo, the Federal District, Rio Grande do Sul, and Minas Gerais, then applies Souza's reported factor of 1.216.

These are derived estimates, not directly published national distributions. The original regional transcriptions remain in `../refined/extractions/`.

## Analytical inputs

- `irpf_distribution_brackets_analysis_net_income.csv` is the main concept-compatible input for CCDF, Lorenz, Gini, and related inequality analyses.
- `irpf_distribution_brackets_analysis_all_income_concepts.csv` retains all usable income concepts for coverage figures and histograms.
- `irpf_distribution_bracket_values_usd_2024_analysis_net_income.csv` adds nominal and 2024 U.S. dollar values to the main analytical input.
- For calendar years 1927-1943, these files replace the regional analytical rows with the explicitly labeled geographically extrapolated Brazil estimates. They do not alter the source tables or the compatible-source subset.

Stage 02 rebuilds this layer:

```bash
python src/stage_02_build_trusted_irpf.py
```

The trusted tables do not replace the original transcriptions. They provide documented cross-source views for downstream analysis.
