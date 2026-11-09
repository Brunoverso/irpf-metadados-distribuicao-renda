from __future__ import annotations

from build_adjusted_usd_tables import build_adjusted_usd_tables
from build_historical_geographic_adjustments import build_historical_geographic_adjustments
from build_irpf_analysis_inputs import build_analysis_inputs
from filter_income_concept_compatibility import (
    DEFAULT_COMPATIBLE,
    DEFAULT_EXCLUDED,
    DEFAULT_METADATA,
    build_filters,
)


def main() -> None:
    geographic_stats = build_historical_geographic_adjustments()
    adjustment_stats = build_adjusted_usd_tables()
    filter_stats = build_filters(DEFAULT_METADATA, DEFAULT_COMPATIBLE, DEFAULT_EXCLUDED)
    analysis_input_stats = build_analysis_inputs()
    for prefix, stats in (
        ("geographic", geographic_stats),
        ("adjustment", adjustment_stats),
        ("compatibility", filter_stats),
        ("analysis_input", analysis_input_stats),
    ):
        for key, value in stats.items():
            print(f"{prefix}_{key}: {value}")


if __name__ == "__main__":
    main()
