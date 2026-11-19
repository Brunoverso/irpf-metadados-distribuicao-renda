from __future__ import annotations

from pathlib import Path

import pandas as pd

from build_irpf_publication_atlases import build_selected_records


ROOT = Path(__file__).resolve().parents[1]

INEQUALITY_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "inequality"
    / "irpf_inequality_indices_all_available_income_concepts.csv"
)
SOURCE_METADATA_INPUT = (
    ROOT / "assets" / "tables_paper" / "table_08_annual_source_monetary_metadata.csv"
)
ATLAS_MANIFEST_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "publication"
    / "irpf_publication_atlas_manifest.csv"
)
PIETRA_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "publication"
    / "irpf_pietra_interpolation_comparison.csv"
)
STRATA_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "publication"
    / "irpf_income_strata_series.csv"
)
YEARLY_CHANGES_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "validation"
    / "irpf_gini_kolkata_yearly_changes.csv"
)
EXTERNAL_GINI_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "validation"
    / "irpf_pnad_gini_comparison.csv"
)
ANALYSIS_OUTPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "publication"
    / "irpf_annual_metrics.csv"
)
PAPER_OUTPUT = ROOT / "assets" / "tables_paper" / "table_12_irpf_annual_metrics.csv"


OUTPUT_COLUMNS = [
    "year",
    "tax_return_year",
    "geographic_scope",
    "income_concept",
    "income_label",
    "source_table_id",
    "data_status",
    "number_of_brackets",
    "histogram_bracket_count",
    "frequency_total",
    "frequency_label",
    "lorenz_knot_count",
    "currency",
    "exchange_rate_domestic_currency_per_usd",
    "exchange_rate_series_id",
    "us_cpi_annual_average",
    "usd_inflation_factor_to_2024",
    "gini_grouped",
    "zanardi_grouped",
    "kolkata_grouped",
    "kolkata_normalized_grouped",
    "pietra_grouped",
    "area_a_grouped",
    "area_b_grouped",
    "discriminant_population_share_grouped",
    "discriminant_income_share_grouped",
    "poor_segment_gini_grouped",
    "rich_segment_gini_grouped",
    "gini_convex_cubic",
    "zanardi_convex_cubic",
    "kolkata_convex_cubic",
    "pietra_convex_cubic",
    "pietra_population_share_convex_cubic",
    "pietra_income_share_convex_cubic",
    "pietra_difference_cubic_minus_grouped",
    "bottom_50_income_share_cubic_pct",
    "top_10_income_share_cubic_pct",
    "top_1_income_share_cubic_pct",
    "top_0_1_income_share_cubic_pct",
    "delta_gini_grouped",
    "delta_kolkata_grouped",
    "gini_kolkata_same_direction",
    "survey",
    "pnad_gini",
    "ipea_gini",
    "world_bank_gini",
    "primary_estimator",
    "convex_cubic_interpolation_method",
    "convex_cubic_validation_status",
    "source_short",
    "source_citation_key",
    "source_pages",
]


def _require_unique_years(frame: pd.DataFrame, label: str) -> None:
    if frame["calendar_year"].duplicated().any():
        duplicates = sorted(
            frame.loc[frame["calendar_year"].duplicated(False), "calendar_year"]
            .astype(int)
            .unique()
            .tolist()
        )
        raise ValueError(f"{label} has duplicate calendar years: {duplicates}")


def _histogram_and_lorenz_summary() -> pd.DataFrame:
    rows = []
    for record in build_selected_records():
        rows.append(
            {
                "calendar_year": record.point.calendar_year,
                "histogram_bracket_count": len(record.histogram.points),
                "frequency_total": sum(point.value for point in record.histogram.points),
                "frequency_label": record.histogram.frequency_label,
                "lorenz_knot_count": len(record.lorenz_samples),
            }
        )
    frame = pd.DataFrame(rows)
    _require_unique_years(frame, "Histogram and Lorenz summary")
    return frame


def build_annual_metrics_frame() -> pd.DataFrame:
    inequality = pd.read_csv(INEQUALITY_INPUT, sep=";")
    source = pd.read_csv(SOURCE_METADATA_INPUT)
    atlas = pd.read_csv(ATLAS_MANIFEST_INPUT)
    pietra = pd.read_csv(PIETRA_INPUT)
    strata = pd.read_csv(STRATA_INPUT)
    changes = pd.read_csv(YEARLY_CHANGES_INPUT)
    external = pd.read_csv(EXTERNAL_GINI_INPUT)

    for label, frame in (
        ("Inequality table", inequality),
        ("Source metadata", source),
        ("Atlas manifest", atlas),
        ("Pietra comparison", pietra),
        ("Income strata", strata),
        ("Yearly changes", changes),
        ("External Gini comparison", external),
    ):
        frame["calendar_year"] = pd.to_numeric(
            frame["calendar_year"], errors="raise"
        ).astype(int)
        _require_unique_years(frame, label)

    annual = inequality[
        [
            "calendar_year",
            "tax_return_year",
            "geographic_scope",
            "income_concept",
            "income_label",
            "source_table_id",
            "primary_estimator",
            "gini_grouped_trapezoid",
            "zanardi_grouped_piecewise_linear",
            "kolkata_grouped_piecewise_linear",
            "kolkata_normalized_grouped_piecewise_linear",
            "pietra_grouped_piecewise_linear",
            "area_a_grouped",
            "area_b_grouped",
            "discriminant_population_share_grouped",
            "discriminant_income_share_grouped",
            "poor_segment_gini_grouped",
            "rich_segment_gini_grouped",
        ]
    ].rename(
        columns={
            "gini_grouped_trapezoid": "gini_grouped",
            "zanardi_grouped_piecewise_linear": "zanardi_grouped",
            "kolkata_grouped_piecewise_linear": "kolkata_grouped",
            "kolkata_normalized_grouped_piecewise_linear": (
                "kolkata_normalized_grouped"
            ),
            "pietra_grouped_piecewise_linear": "pietra_grouped",
        }
    )

    source_columns = source[
        [
            "calendar_year",
            "data_status",
            "number_of_brackets",
            "currency",
            "exchange_rate_domestic_currency_per_usd",
            "exchange_rate_series_id",
            "us_cpi_annual_average",
            "usd_inflation_factor_to_2024",
            "source_short",
            "source_citation_key",
            "source_pages",
        ]
    ]
    cubic_columns = atlas[
        [
            "calendar_year",
            "gini_cubic",
            "zanardi_cubic",
            "kolkata_cubic_percent",
            "pietra_cubic_percent",
        ]
    ].rename(
        columns={
            "gini_cubic": "gini_convex_cubic",
            "zanardi_cubic": "zanardi_convex_cubic",
            "kolkata_cubic_percent": "kolkata_convex_cubic",
            "pietra_cubic_percent": "pietra_convex_cubic",
        }
    )
    cubic_columns["kolkata_convex_cubic"] /= 100.0
    cubic_columns["pietra_convex_cubic"] /= 100.0

    pietra_columns = pietra[
        [
            "calendar_year",
            "pietra_population_share_cubic",
            "pietra_income_share_cubic",
            "difference_cubic_minus_linear",
            "interpolation_method",
            "validation_status",
        ]
    ].rename(
        columns={
            "pietra_population_share_cubic": (
                "pietra_population_share_convex_cubic"
            ),
            "pietra_income_share_cubic": "pietra_income_share_convex_cubic",
            "difference_cubic_minus_linear": (
                "pietra_difference_cubic_minus_grouped"
            ),
            "interpolation_method": "convex_cubic_interpolation_method",
            "validation_status": "convex_cubic_validation_status",
        }
    )

    strata_columns = strata[
        [
            "calendar_year",
            "bottom_50_cubic_percent",
            "top_10_cubic_percent",
            "top_1_cubic_percent",
            "top_0_1_cubic_percent",
        ]
    ].rename(
        columns={
            "bottom_50_cubic_percent": "bottom_50_income_share_cubic_pct",
            "top_10_cubic_percent": "top_10_income_share_cubic_pct",
            "top_1_cubic_percent": "top_1_income_share_cubic_pct",
            "top_0_1_cubic_percent": "top_0_1_income_share_cubic_pct",
        }
    )

    change_columns = changes[
        ["calendar_year", "delta_gini", "delta_kolkata", "same_direction"]
    ].rename(
        columns={
            "delta_gini": "delta_gini_grouped",
            "delta_kolkata": "delta_kolkata_grouped",
            "same_direction": "gini_kolkata_same_direction",
        }
    )
    external_columns = external[
        ["calendar_year", "survey", "pnad_gini", "ipea_gini", "world_bank_gini"]
    ]

    for addition in (
        source_columns,
        _histogram_and_lorenz_summary(),
        cubic_columns,
        pietra_columns,
        strata_columns,
        change_columns,
        external_columns,
    ):
        annual = annual.merge(
            addition,
            on="calendar_year",
            how="left",
            validate="one_to_one",
        )

    annual = annual.rename(columns={"calendar_year": "year"})
    annual = annual[OUTPUT_COLUMNS].sort_values("year").reset_index(drop=True)
    for column in (
        "year",
        "tax_return_year",
        "number_of_brackets",
        "histogram_bracket_count",
        "lorenz_knot_count",
    ):
        annual[column] = pd.to_numeric(annual[column], errors="raise").astype("Int64")

    required = [
        "gini_grouped",
        "zanardi_grouped",
        "kolkata_grouped",
        "pietra_grouped",
        "gini_convex_cubic",
        "zanardi_convex_cubic",
        "kolkata_convex_cubic",
        "pietra_convex_cubic",
        "bottom_50_income_share_cubic_pct",
        "top_10_income_share_cubic_pct",
        "top_1_income_share_cubic_pct",
        "top_0_1_income_share_cubic_pct",
    ]
    if len(annual) != 78 or annual["year"].nunique() != 78:
        raise ValueError("The annual metrics table must contain 78 unique annual records.")
    if annual[required].isna().any().any():
        missing = annual.loc[annual[required].isna().any(axis=1), "year"].tolist()
        raise ValueError(f"Annual analytical metrics are incomplete for years: {missing}")
    if not annual["frequency_total"].gt(0).all():
        raise ValueError("Every selected annual distribution must have positive frequency.")
    return annual


def write_annual_metrics_table(frame: pd.DataFrame) -> None:
    ANALYSIS_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    PAPER_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    for path in (ANALYSIS_OUTPUT, PAPER_OUTPUT):
        frame.to_csv(path, index=False, float_format="%.12f", na_rep="")


def build_irpf_annual_metrics_table() -> dict[str, int]:
    frame = build_annual_metrics_frame()
    write_annual_metrics_table(frame)
    return {
        "rows": len(frame),
        "columns": len(frame.columns),
        "comparable_year_changes": int(frame["delta_gini_grouped"].notna().sum()),
        "pnad_common_years": int(
            (frame["gini_grouped"].notna() & frame["pnad_gini"].notna()).sum()
        ),
    }


def main() -> None:
    for key, value in build_irpf_annual_metrics_table().items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
