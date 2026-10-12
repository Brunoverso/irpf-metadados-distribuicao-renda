# IRPF Histogram Figures

This folder contains generated histogram assets for direct-frequency IRPF bracket series.

## Files

- `irpf_distribution_histograms_grid.pdf`: combined A3 landscape PDF with up to six histograms per page, arranged as three columns by two rows. Chart observations are referenced with numbered endnotes and listed on separate pages.
- `irpf_histogram_manifest.csv`: generation manifest with source metadata, chart paths, page references, frequency field, axis labels, and skipped-source notes.
- `irpf_histogram_*.svg`: individual SVG histograms.

The charts preserve the income brackets published by each source on the X axis. Currency, unit, and bracket definitions therefore vary across years and publications. The Y axis is the direct frequency field identified for each table, such as people notified, taxpayers, filers, returns, or notified individuals.

Regenerate these assets with:

```powershell
python scripts/build_irpf_histograms.py
```
