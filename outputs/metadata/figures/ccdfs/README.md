# CCDF Figure Assets

This folder contains generated complementary cumulative distribution function (CCDF) figures for the strict liquid-income compatible IRPF bracket series.

## Files

- `irpf_distribution_ccdfs_usd_2026.pdf`: combined A3 landscape PDF with up to six CCDF figures per page, arranged as three columns by two rows. Chart observations are referenced with numbered endnotes and listed on separate pages.
- `irpf_ccdf_manifest.csv`: manifest documenting every compatible source group considered for CCDF generation, including skipped groups and reasons.
- `irpf_ccdf_points_usd_2026.csv`: point-level CCDF data. The X-axis value is the lower bracket threshold converted to 2026 USD.
- `irpf_ccdf_*.svg`: individual SVG CCDF assets.

## Interpretation

Each curve shows the share of declarations, taxpayers, contributors, or notified individuals with income greater than or equal to each lower bracket threshold. Thresholds equal to zero enter the denominator but are omitted from the log-scale X-axis.

Regional or local series are generated for documentation, but they should not be compared directly with national Brazil series.

Regenerate these assets with:

```powershell
python scripts/build_irpf_ccdfs.py
```
