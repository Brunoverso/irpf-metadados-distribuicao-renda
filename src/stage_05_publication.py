from __future__ import annotations

import csv
import shutil
from pathlib import Path

from build_annual_source_monetary_table import build_annual_source_monetary_table
from build_irpf_annual_metrics_table import build_irpf_annual_metrics_table
from build_irpf_publication_atlases import build_publication_atlases
from build_irpf_pnad_gini_comparison import build_irpf_pnad_gini_comparison
from build_source_bibliography import build_source_bibliography


ROOT = Path(__file__).resolve().parents[1]
FIGURES_ANALYSIS = ROOT / "assets" / "figures_analysis_trusted"
TABLES_ANALYSIS = ROOT / "assets" / "tables_analysis_trusted"
FIGURES_PAPER = ROOT / "assets" / "figures_paper"
TABLES_PAPER = ROOT / "assets" / "tables_paper"

FIGURES = {
    FIGURES_ANALYSIS / "histograms" / "irpf_distribution_histograms_grid.pdf": "figure_01_histograms.pdf",
    FIGURES_ANALYSIS / "ccdfs" / "irpf_distribution_ccdfs_ln_usd_2024_zero_floor.pdf": "figure_02_ccdfs.pdf",
    FIGURES_ANALYSIS / "lorenz" / "irpf_distribution_lorenz_curves.pdf": "figure_03_lorenz_curves.pdf",
    FIGURES_ANALYSIS / "gini" / "irpf_gini_all_available_income_concepts.pdf": "figure_04_gini_series.pdf",
    FIGURES_ANALYSIS / "inequality" / "irpf_inequality_indices_all_available_income_concepts_one_page.pdf": "figure_05_inequality_indices.pdf",
    FIGURES_ANALYSIS / "validation" / "irpf_gini_historical_context.pdf": "figure_06_gini_historical_context.pdf",
    FIGURES_ANALYSIS / "validation" / "irpf_gini_kolkata_relationship.pdf": "figure_07_gini_kolkata_relationship.pdf",
    FIGURES_ANALYSIS / "publication" / "irpf_inequality_indices_gini_zanardi.pdf": "figure_08a_inequality_indices_gini_zanardi.pdf",
    FIGURES_ANALYSIS / "publication" / "irpf_inequality_indices_kolkata_pietra.pdf": "figure_08b_inequality_indices_kolkata_pietra.pdf",
    FIGURES_ANALYSIS / "publication" / "irpf_pietra_interpolation_example.pdf": "figure_09_pietra_interpolation_example.pdf",
    FIGURES_ANALYSIS / "publication" / "irpf_income_strata_series.pdf": "figure_10_income_strata.pdf",
    FIGURES_ANALYSIS / "validation" / "irpf_pnad_gini_comparison.pdf": "figure_11_irpf_pnad_gini_comparison.pdf",
    FIGURES_ANALYSIS / "publication" / "irpf_histogram_atlas_selected_years.pdf": "appendix_a_histogram_atlas.pdf",
    FIGURES_ANALYSIS / "publication" / "irpf_lorenz_indices_atlas_interpolated_selected_years.pdf": "appendix_b_lorenz_indices_interpolated_atlas.pdf",
}

TABLES = {
    TABLES_ANALYSIS / "metadata" / "irpf_distribution_metadata_reference_table.csv": "table_01_source_metadata.csv",
    TABLES_ANALYSIS / "gini" / "irpf_gini_all_available_income_concepts.csv": "table_02_gini_series.csv",
    TABLES_ANALYSIS / "inequality" / "irpf_inequality_indices_all_available_income_concepts.csv": "table_03_inequality_indices.csv",
    TABLES_ANALYSIS / "validation" / "irpf_gini_historical_periods.csv": "table_04_gini_historical_periods.csv",
    TABLES_ANALYSIS / "validation" / "irpf_gini_kolkata_yearly_changes.csv": "table_05_gini_kolkata_yearly_changes.csv",
    TABLES_ANALYSIS / "validation" / "irpf_gini_kolkata_summary.csv": "table_06_gini_kolkata_summary.csv",
    TABLES_ANALYSIS / "publication" / "irpf_pietra_interpolation_comparison.csv": "table_09_pietra_interpolation_comparison.csv",
    TABLES_ANALYSIS / "publication" / "irpf_income_strata_series.csv": "table_10_income_strata.csv",
    TABLES_ANALYSIS / "validation" / "irpf_pnad_gini_comparison.csv": "table_11_irpf_pnad_gini_comparison.csv",
}


def copy_assets(mapping: dict[Path, str], destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for source, name in mapping.items():
        if not source.exists():
            raise FileNotFoundError(source)
        shutil.copyfile(source, destination / name)


def write_table_metadata() -> None:
    rows = [
        {
            "table_name": name,
            "description": description,
            "source_stage": "03",
        }
        for name, description in (
            ("table_01_source_metadata.csv", "Annual source, coverage, and extraction metadata."),
            ("table_02_gini_series.csv", "Grouped Gini estimates for all available income concepts."),
            ("table_03_inequality_indices.csv", "Lorenz-based inequality indices for all available income concepts."),
            ("table_04_gini_historical_periods.csv", "Selected period endpoints and cautious historical comparisons."),
            ("table_05_gini_kolkata_yearly_changes.csv", "Consecutive-year Gini and original Kolkata changes within compatible runs."),
            ("table_06_gini_kolkata_summary.csv", "Descriptive Gini-Kolkata correlations and direction agreement."),
            ("table_09_pietra_interpolation_comparison.csv", "Annual linear and convex-cubic Pietra estimates and their differences."),
            ("table_10_income_strata.csv", "Annual bottom-50, top-10, top-1, and top-0.1 income-share estimates under linear and convex-cubic Lorenz interpolation."),
            ("table_11_irpf_pnad_gini_comparison.csv", "Calendar-year comparison of grouped IRPF Gini estimates with the Queiroz-Santos et al. PNAD/PNAD-C series and their IPEA and World Bank reference values for 1976-2024."),
            ("table_12_irpf_annual_metrics.csv", "One-row-per-year analytical table joining source metadata, grouped and convex-cubic inequality metrics, income strata, yearly changes, and external Gini references."),
        )
    ]
    rows.append(
        {
            "table_name": "table_08_annual_source_monetary_metadata.csv",
            "description": (
                "Annual source, extraction-status, exchange-rate, U.S. CPI, "
                "and 2024-dollar conversion metadata."
            ),
            "source_stage": "05",
        }
    )
    with (TABLES_PAPER / "table_07_metadata.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    annual_table_stats = build_annual_source_monetary_table()
    bibliography_stats = build_source_bibliography()
    atlas_stats = build_publication_atlases()
    comparison_stats = build_irpf_pnad_gini_comparison()
    annual_metrics_stats = build_irpf_annual_metrics_table()
    copy_assets(FIGURES, FIGURES_PAPER)
    copy_assets(TABLES, TABLES_PAPER)
    write_table_metadata()
    print(f"paper_figures: {len(FIGURES)}")
    print(f"paper_tables: {len(TABLES) + 3}")
    print(f"annual_metadata_rows: {annual_table_stats['rows']}")
    print(f"annual_source_references: {bibliography_stats['references']}")
    print(f"atlas_annual_records: {atlas_stats['annual_records']}")
    print(f"atlas_histogram_pages: {atlas_stats['histogram_pages']}")
    print(f"atlas_interpolated_lorenz_pages: {atlas_stats['interpolated_lorenz_pages']}")
    print(f"pietra_example_year: {atlas_stats['pietra_example_year']}")
    print(f"pietra_example_difference_pp: {atlas_stats['pietra_example_difference_pp']:.4f}")
    print(f"income_strata_rows: {atlas_stats['income_strata_rows']}")
    print(f"irpf_pnad_common_observations: {comparison_stats['common_observations']}")
    print(f"irpf_ipea_common_observations: {comparison_stats['irpf_ipea_common_observations']}")
    print(
        "irpf_world_bank_common_observations: "
        f"{comparison_stats['irpf_world_bank_common_observations']}"
    )
    print(f"annual_metrics_rows: {annual_metrics_stats['rows']}")
    print(f"annual_metrics_columns: {annual_metrics_stats['columns']}")


if __name__ == "__main__":
    main()
