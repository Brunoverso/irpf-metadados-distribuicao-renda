# IRPF Gini Series

This folder contains generated Gini-series assets derived from the compatible IRPF Lorenz curves.

## Files

- `irpf_gini_series.csv`: one row per generated Lorenz curve, with grouped Gini estimates, the area terms A and B, and a secondary PCHIP-interpolated estimate.
- `irpf_gini_series.pdf`: time-series chart of grouped Gini estimates by geographic scope for the compatible net-income series.
- `irpf_gini_series.svg`: SVG version of the time-series chart.

The main series is the grouped trapezoid Gini calculated from the published cumulative Lorenz points. The CSV also includes the Gini implied by the shape-preserving piecewise cubic interpolation used to draw the smooth Lorenz curves. This output intentionally follows the strict compatible net-income filter and does not mix the later gross-income series into the Gini trend.
