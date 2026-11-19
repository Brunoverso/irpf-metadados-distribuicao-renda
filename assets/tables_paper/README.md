# Publication tables

Stage 05 copies selected manuscript-facing tables to this directory and generates a compact metadata table describing their role and provenance. The annual source and monetary metadata are provided as CSV and as English and Portuguese LaTeX long tables.

`irpf_source_references.bib` contains one bibliographic record for each distinct publication cited in the annual data-source column. `irpf_source_reference_map.csv` maps the short source labels and BibTeX keys to their full citations and public URLs when available.

`table_09_pietra_interpolation_comparison.csv` provides the annual piecewise-linear and convex piecewise-cubic Pietra estimates used by the graphical appendices.

`table_10_income_strata.csv` provides annual bottom-50, top-10, top-1, and top-0.1 income-share estimates under both piecewise-linear and convex piecewise-cubic Lorenz interpolation. These are derived estimates within each selected IRPF distribution, not source-published population-wide shares.

`table_11_irpf_pnad_gini_comparison.csv` aligns the grouped IRPF Gini estimates with the record-weighted PNAD/PNAD-C series and the IPEA and World Bank references reproduced by Queiroz-Santos et al. over 1976-2024. It preserves missing years and reports source-specific differences only for common calendar-year observations.

`table_12_irpf_annual_metrics.csv` is the compact one-row-per-year research table used for annual comparisons. It joins source and monetary metadata, histogram and Lorenz counts, grouped and convex-cubic inequality estimates, cubic income-share strata, comparable consecutive-year changes, and PNAD, IPEA, and World Bank Gini references. `table_12_irpf_annual_metrics.xlsx` provides the same values as a filtered, frozen-header Excel table for manual review. The CSV remains the canonical machine-readable version. Detailed bracket frequencies and Lorenz coordinates remain in the long-form analytical tables.
