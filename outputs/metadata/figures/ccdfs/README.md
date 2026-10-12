# CCDF Figure Assets

This folder contains generated complementary cumulative distribution function (CCDF) figures for the strict liquid-income compatible IRPF bracket series.

## Files

- `irpf_distribution_ccdfs_ln_usd_2026_zero_floor.pdf`: combined A3 landscape PDF with up to six natural-log CCDF figures per page, arranged as three columns by two rows. Chart observations are referenced with numbered endnotes and listed on separate pages.
- `irpf_ccdf_manifest.csv`: manifest documenting every compatible source group considered for CCDF generation, including skipped groups and reasons.
- `irpf_ccdf_points_usd_2026.csv`: point-level CCDF data. The source threshold is converted to 2026 USD and the plotted X-axis value is its natural log. When the source lower threshold is zero, the source value remains zero and a separate plotted threshold is set to 1% of that series' smallest positive threshold.
- `irpf_ccdf_*.svg`: individual SVG CCDF assets.

## Interpretation

Each curve shows the share of declarations, taxpayers, contributors, or notified individuals with income greater than or equal to each lower bracket threshold. The plotted coordinates are `ln(plotted lower threshold in 2026 USD)` and `ln(P(X >= x))`. Thresholds equal to zero enter the denominator and are shown at 1% of the series' smallest positive threshold, while the source threshold remains documented as zero in the point-level CSV.

Regional or local series are generated for documentation, but they should not be compared directly with national Brazil series.

Regenerate these assets with:

```powershell
python scripts/build_irpf_ccdfs.py
```
