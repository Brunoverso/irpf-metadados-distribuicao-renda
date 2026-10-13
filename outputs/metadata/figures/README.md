# Metadata Figure Assets

This folder is reserved for generated figures associated with the source-metadata module.

## Files

- `histograms/irpf_distribution_histograms_grid.pdf`: multi-panel PDF collecting the generated direct-frequency bracket histograms, with numbered endnotes on separate pages.
- `histograms/irpf_histogram_manifest.csv`: manifest documenting every source group considered for histogram generation, including skipped groups and the reason they were skipped.
- `histograms/irpf_histogram_*.svg`: individual SVG histogram assets.
- `ccdfs/irpf_distribution_ccdfs_ln_usd_2025_zero_floor.pdf`: multi-panel PDF collecting the natural-log CCDF plots for the strict liquid-income compatible subset, with numbered endnotes on separate pages.
- `ccdfs/irpf_ccdf_manifest.csv`: manifest documenting every compatible source group considered for CCDF generation.
- `ccdfs/irpf_ccdf_points_usd_2025.csv`: point-level CCDF data with lower bracket thresholds converted to 2025 USD, plotted-threshold values for zero lower bounds, and natural-log plot coordinates.
- `ccdfs/irpf_ccdf_*.svg`: individual SVG CCDF assets.
- `lorenz/irpf_distribution_lorenz_curves.pdf`: multi-panel PDF collecting Lorenz curves for the strict liquid-income compatible subset, with numbered endnotes on separate pages.
- `lorenz/irpf_lorenz_manifest.csv`: manifest documenting every compatible source group considered for Lorenz-curve generation.
- `lorenz/irpf_lorenz_points.csv`: point-level Lorenz data with cumulative population and income shares.
- `lorenz/irpf_lorenz_interpolated_points.csv`: sampled points from the shape-preserving piecewise cubic interpolation used to draw the curves.
- `lorenz/irpf_lorenz_*.svg`: individual SVG Lorenz-curve assets.
- `gini/irpf_gini_series.csv`: grouped Gini estimates by year and source, including the area terms A, B, and A+B.
- `gini/irpf_gini_series.pdf`: time-series chart of grouped Gini estimates by geographic scope for the compatible net-income series.
- `gini/irpf_gini_series.svg`: SVG version of the Gini time-series chart.
- `gini/irpf_gini_all_available_income_concepts.csv`: grouped Gini estimates for one usable source per year and geographic scope across all available income concepts.
- `gini/irpf_gini_all_available_income_concepts.pdf`: coverage chart of grouped Gini estimates across net, gross, taxable, and total-income source concepts.
- `gini/irpf_gini_all_available_income_concepts.svg`: SVG version of the all-concepts Gini coverage chart.

The histogram script renders only bracket tables with one direct frequency column, such as people, taxpayers, filers, declarations, or declarants. Auxiliary tables that split several measures across columns, and cumulative "above threshold" tables, are listed in the manifest but not rendered as ordinary histograms.

The Lorenz-curve script renders only compatible net-income bracket tables that contain both a direct frequency column and a net-income total column in the same table. The displayed line uses shape-preserving piecewise cubic interpolation through the published cumulative points, while the original grouped points remain in the point-level CSV. Currency conversion is not used for Lorenz curves because cumulative income shares are invariant to a uniform currency multiplier.

The Gini script calculates the main grouped Gini by trapezoidal integration over the published Lorenz points in the compatible net-income series: `Gini = A / (A + B)`, where `A + B = 0.5`. It also records a secondary Gini estimate based on the shape-preserving cubic interpolation used for the displayed Lorenz curves. The all-available Gini output extends coverage using each source table's own income concept, so concept changes are methodological breaks rather than a single fully comparable series.
