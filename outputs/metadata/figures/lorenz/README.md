# IRPF Lorenz Curves

This folder contains generated Lorenz-curve assets for the strict liquid-income compatible IRPF bracket series.

## Files

- `irpf_distribution_lorenz_curves.pdf`: multi-panel PDF with six Lorenz curves per page and numbered endnotes on separate pages.
- `irpf_lorenz_manifest.csv`: source-group manifest with generation status, selected frequency and income fields, grouped Gini estimates, source citations, and notes.
- `irpf_lorenz_points.csv`: point-level Lorenz data with cumulative population shares and cumulative income shares.
- `irpf_lorenz_interpolated_points.csv`: sampled points from the shape-preserving piecewise cubic interpolation used to draw each curve.
- `irpf_lorenz_*.svg`: individual SVG assets, one per generated curve.

The curves are built from published grouped brackets. The markers represent the original cumulative points, and the displayed line uses shape-preserving piecewise cubic interpolation through those points. The curves use the source table's original net-income totals by bracket and do not require exchange-rate or inflation conversion, because a uniform currency multiplier does not change income shares.
