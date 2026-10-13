# IRPF Gini Series

This folder contains generated Gini-series assets derived from IRPF bracket tables.

## Files

- `irpf_gini_series.csv`: one row per generated Lorenz curve, with grouped Gini estimates, the area terms A and B, and a secondary PCHIP-interpolated estimate.
- `irpf_gini_series.pdf`: time-series chart of grouped Gini estimates by geographic scope for the compatible net-income series.
- `irpf_gini_series.svg`: SVG version of the time-series chart.
- `irpf_gini_all_available_income_concepts.csv`: one row per usable year/source after selecting one source table per year and geographic scope, with the income concept used in the calculation.
- `irpf_gini_all_available_income_concepts.pdf`: coverage chart of grouped Gini estimates for all available income concepts.
- `irpf_gini_all_available_income_concepts.svg`: SVG version of the all-concepts coverage chart.

The main series is the grouped trapezoid Gini calculated from the published cumulative Lorenz points. The CSV also includes the Gini implied by the shape-preserving piecewise cubic interpolation used to draw the smooth Lorenz curves. This output intentionally follows the strict compatible net-income filter and does not mix the later gross-income series into the Gini trend.

The all-available output extends coverage to the later source tables by using each table's own ordering concept: net income, gross income, taxable income, or total income. Concept changes are methodological breaks and should not be read as a single fully comparable net-income trend.
