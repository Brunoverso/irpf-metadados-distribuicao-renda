# Metadata Figure Assets

This folder is reserved for generated figures associated with the source-metadata module.

## Files

- `histograms/irpf_distribution_histograms_grid.pdf`: multi-panel PDF collecting the generated direct-frequency bracket histograms, with numbered endnotes on separate pages.
- `histograms/irpf_histogram_manifest.csv`: manifest documenting every source group considered for histogram generation, including skipped groups and the reason they were skipped.
- `histograms/irpf_histogram_*.svg`: individual SVG histogram assets.
- `ccdfs/irpf_distribution_ccdfs_ln_usd_2026_zero_floor.pdf`: multi-panel PDF collecting the natural-log CCDF plots for the strict liquid-income compatible subset, with numbered endnotes on separate pages.
- `ccdfs/irpf_ccdf_manifest.csv`: manifest documenting every compatible source group considered for CCDF generation.
- `ccdfs/irpf_ccdf_points_usd_2026.csv`: point-level CCDF data with lower bracket thresholds converted to 2026 USD, plotted-threshold values for zero lower bounds, and natural-log plot coordinates.
- `ccdfs/irpf_ccdf_*.svg`: individual SVG CCDF assets.

The histogram script renders only bracket tables with one direct frequency column, such as people, taxpayers, filers, declarations, or declarants. Auxiliary tables that split several measures across columns, and cumulative "above threshold" tables, are listed in the manifest but not rendered as ordinary histograms.
