# Trusted analytical tables

This directory contains reusable numerical outputs from Stages 00-03. Module subdirectories separate histograms, complementary cumulative distributions, Lorenz curves, Gini estimates, the wider inequality-index series, validation statistics, compact source metadata, and publication manifests.

These CSV files are authoritative for numerical reuse; figures in `../figures_analysis_trusted/` are presentation layers.

The `publication/irpf_publication_atlas_manifest.csv` file maps every annual atlas panel to its calendar year, source table, geographic scope, income concept, atlas pages, and Gini, Kolkata, Pietra, and Zanardi estimates.

The `publication/irpf_pietra_interpolation_comparison.csv` file reports the linear and convex-cubic Pietra values, their difference, the continuous cubic maximizing point, interpolation method, and validation status for all 78 selected records.

The `publication/irpf_annual_metrics.csv` file provides one row per selected calendar year and gathers the annual scalar values used by the publication figures. Per-bracket histogram data and full Lorenz coordinates remain in their dedicated long-form tables.
