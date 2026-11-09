from __future__ import annotations

from build_adjusted_usd_tables import build_adjusted_usd_tables
from build_data_package import build_data_package
from build_historical_geographic_adjustments import build_historical_geographic_adjustments
from build_irpf_analysis_inputs import build_analysis_inputs
from build_irpf_ccdfs import build_ccdfs
from build_irpf_gini_series import build_gini_series
from build_irpf_lorenz import build_lorenz_curves
from filter_income_concept_compatibility import (
    DEFAULT_COMPATIBLE,
    DEFAULT_EXCLUDED,
    DEFAULT_METADATA,
    build_filters,
)
from build_irpf_histograms import build_histograms
from build_metadata_reference_table import build_pdf as build_metadata_reference_table


def main() -> None:
    build_data_package()
    build_historical_geographic_adjustments()
    build_adjusted_usd_tables()
    build_filters(DEFAULT_METADATA, DEFAULT_COMPATIBLE, DEFAULT_EXCLUDED)
    build_analysis_inputs()
    build_histograms()
    build_ccdfs()
    build_lorenz_curves()
    build_gini_series()
    build_metadata_reference_table()


if __name__ == "__main__":
    main()
