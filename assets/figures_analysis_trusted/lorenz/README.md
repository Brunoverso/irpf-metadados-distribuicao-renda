# IRPF Lorenz Curves

This folder contains generated Lorenz-curve assets for the strict liquid-income compatible IRPF bracket series.

## Files

- `irpf_distribution_lorenz_curves.pdf`: multi-panel PDF with six Lorenz curves per page and numbered endnotes on separate pages.
- `irpf_lorenz_*.svg`: individual SVG assets, one per generated curve.

The source-group manifest, published cumulative points, and interpolated plotting points are stored in `assets/tables_analysis_trusted/lorenz/`.

The curves are built from published grouped brackets. The markers represent the original cumulative points, and the displayed line uses shape-preserving piecewise cubic interpolation through those points. The curves use the source table's original net-income totals by bracket and do not require exchange-rate or inflation conversion, because a uniform currency multiplier does not change income shares.

Every Lorenz plot uses a square plotting frame with a 1:1 axis aspect ratio. Because both axes are cumulative shares on the same 0 to 1 scale, equal numerical intervals have the same physical length horizontally and vertically.
