# IRPF Gini Series

This folder contains generated Gini-series figures derived from IRPF bracket tables.

The broader set of Lorenz-based measures is stored in the sibling `inequality/` module. The Gini files remain here for backward compatibility and for figures focused on the Gini coefficient alone.

## Files

- `irpf_gini_series.pdf`: time-series chart of grouped Gini estimates by geographic scope for the compatible net-income series.
- `irpf_gini_series.svg`: SVG version of the time-series chart.
- `irpf_gini_all_available_income_concepts.pdf`: coverage chart of grouped Gini estimates for all available income concepts.
- `irpf_gini_all_available_income_concepts.svg`: SVG version of the all-concepts coverage chart.

The numerical CSV files are stored in `assets/tables_analysis_trusted/gini/`.

The main series is the grouped trapezoid Gini calculated from the published cumulative Lorenz points. The CSV also includes the Gini implied by the shape-preserving piecewise cubic interpolation used to draw the smooth Lorenz curves. This output intentionally follows the strict compatible net-income filter and does not mix the later gross-income series into the Gini trend.

The all-available output extends coverage to the later source tables by using each table's own ordering concept: net income, gross income, taxable income, or total income. Concept changes are methodological breaks and should not be read as a single fully comparable net-income trend.
