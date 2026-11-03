from __future__ import annotations

import csv
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIGURES_ANALYSIS = ROOT / "assets" / "figures_analysis_trusted"
TABLES_ANALYSIS = ROOT / "assets" / "tables_analysis_trusted"
FIGURES_PAPER = ROOT / "assets" / "figures_paper"
TABLES_PAPER = ROOT / "assets" / "tables_paper"

FIGURES = {
    FIGURES_ANALYSIS / "histograms" / "irpf_distribution_histograms_grid.pdf": "figure_01_histograms.pdf",
    FIGURES_ANALYSIS / "ccdfs" / "irpf_distribution_ccdfs_ln_usd_2025_zero_floor.pdf": "figure_02_ccdfs.pdf",
    FIGURES_ANALYSIS / "lorenz" / "irpf_distribution_lorenz_curves.pdf": "figure_03_lorenz_curves.pdf",
    FIGURES_ANALYSIS / "gini" / "irpf_gini_all_available_income_concepts.pdf": "figure_04_gini_series.pdf",
    FIGURES_ANALYSIS / "inequality" / "irpf_inequality_indices_all_available_income_concepts_one_page.pdf": "figure_05_inequality_indices.pdf",
}

TABLES = {
    TABLES_ANALYSIS / "metadata" / "irpf_distribution_metadata_reference_table.csv": "table_01_source_metadata.csv",
    TABLES_ANALYSIS / "gini" / "irpf_gini_all_available_income_concepts.csv": "table_02_gini_series.csv",
    TABLES_ANALYSIS / "inequality" / "irpf_inequality_indices_all_available_income_concepts.csv": "table_03_inequality_indices.csv",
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
        )
    ]
    with (TABLES_PAPER / "table_04_metadata.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    copy_assets(FIGURES, FIGURES_PAPER)
    copy_assets(TABLES, TABLES_PAPER)
    write_table_metadata()
    print(f"paper_figures: {len(FIGURES)}")
    print(f"paper_tables: {len(TABLES) + 1}")


if __name__ == "__main__":
    main()
