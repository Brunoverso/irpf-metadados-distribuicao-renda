from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IRPF_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "inequality"
    / "irpf_inequality_indices_all_available_income_concepts.csv"
)
DEFAULT_PNAD_INPUT = (
    ROOT / "data" / "refined" / "external" / "pnad_household_gini_1976_2024.csv"
)
DEFAULT_FIGURE_DIR = ROOT / "assets" / "figures_analysis_trusted" / "validation"
DEFAULT_TABLE_DIR = ROOT / "assets" / "tables_analysis_trusted" / "validation"
DEFAULT_FIGURE_PDF = DEFAULT_FIGURE_DIR / "irpf_pnad_gini_comparison.pdf"
DEFAULT_FIGURE_SVG = DEFAULT_FIGURE_DIR / "irpf_pnad_gini_comparison.svg"
DEFAULT_TABLE = DEFAULT_TABLE_DIR / "irpf_pnad_gini_comparison.csv"

BRAZIL_GREEN = "#009C3B"
BRAZIL_YELLOW = "#FFDF00"
BRAZIL_DARK_YELLOW = "#B88F00"
BRAZIL_BLUE = "#002776"

IRPF_STYLES = {
    "net_income": {"label": "IRPF - Net income", "linestyle": "-", "marker": "o"},
    "gross_income": {
        "label": "IRPF - Gross income",
        "linestyle": (0, (6, 2.5)),
        "marker": "s",
    },
    "taxable_income": {
        "label": "IRPF - Taxable income",
        "linestyle": (0, (1.5, 2.2)),
        "marker": "D",
    },
    "total_income": {
        "label": "IRPF - Total income",
        "linestyle": (0, (6, 2, 1.5, 2)),
        "marker": "^",
    },
}

PNAD_STYLES = {
    "PNAD": {"label": "PNAD household income", "linestyle": (0, (6, 2.5)), "marker": "P"},
    "PNAD-C": {
        "label": "PNAD-C household income",
        "linestyle": (0, (1.5, 2.2)),
        "marker": "X",
    },
}

def _contiguous_runs(frame: pd.DataFrame, group_columns: list[str]) -> list[pd.DataFrame]:
    runs: list[pd.DataFrame] = []
    for _key, group in frame.groupby(group_columns, sort=False, dropna=False):
        group = group.sort_values("calendar_year")
        start = 0
        years = group["calendar_year"].tolist()
        for index in range(1, len(group)):
            if years[index] != years[index - 1] + 1:
                runs.append(group.iloc[start:index])
                start = index
        runs.append(group.iloc[start:])
    return runs


def build_comparison_frame(
    irpf_path: Path = DEFAULT_IRPF_INPUT,
    pnad_path: Path = DEFAULT_PNAD_INPUT,
) -> pd.DataFrame:
    irpf = pd.read_csv(irpf_path, sep=";")
    pnad = pd.read_csv(pnad_path)
    irpf["calendar_year"] = pd.to_numeric(irpf["calendar_year"], errors="raise").astype(int)
    pnad["calendar_year"] = pd.to_numeric(pnad["calendar_year"], errors="raise").astype(int)
    for column in ("pnad_gini", "ipea_gini", "world_bank_gini"):
        pnad[column] = pd.to_numeric(pnad[column], errors="coerce")

    start_year = max(int(irpf["calendar_year"].min()), int(pnad["calendar_year"].min()))
    end_year = min(int(irpf["calendar_year"].max()), int(pnad["calendar_year"].max()))
    years = pd.DataFrame({"calendar_year": range(start_year, end_year + 1)})

    irpf_columns = irpf[
        [
            "calendar_year",
            "gini_grouped_trapezoid",
            "income_concept",
            "geographic_scope",
            "source_table_id",
        ]
    ].rename(columns={"gini_grouped_trapezoid": "irpf_gini_grouped"})
    pnad_columns = pnad[
        ["calendar_year", "survey", "pnad_gini", "ipea_gini", "world_bank_gini"]
    ]
    frame = years.merge(irpf_columns, on="calendar_year", how="left").merge(
        pnad_columns,
        on="calendar_year",
        how="left",
    )
    frame["irpf_pnad_both_available"] = (
        frame["irpf_gini_grouped"].notna() & frame["pnad_gini"].notna()
    ).astype(int)
    frame["irpf_ipea_both_available"] = (
        frame["irpf_gini_grouped"].notna() & frame["ipea_gini"].notna()
    ).astype(int)
    frame["irpf_world_bank_both_available"] = (
        frame["irpf_gini_grouped"].notna() & frame["world_bank_gini"].notna()
    ).astype(int)
    frame["both_available"] = frame["irpf_pnad_both_available"]
    frame["irpf_minus_pnad"] = frame["irpf_gini_grouped"] - frame["pnad_gini"]
    frame["irpf_minus_ipea"] = frame["irpf_gini_grouped"] - frame["ipea_gini"]
    frame["irpf_minus_world_bank"] = (
        frame["irpf_gini_grouped"] - frame["world_bank_gini"]
    )
    return frame


def write_comparison_table(frame: pd.DataFrame, path: Path = DEFAULT_TABLE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, float_format="%.12f", na_rep="")


def write_comparison_figure(
    frame: pd.DataFrame,
    pdf_path: Path = DEFAULT_FIGURE_PDF,
    svg_path: Path = DEFAULT_FIGURE_SVG,
) -> None:
    irpf = frame.loc[frame["irpf_gini_grouped"].notna()].copy()
    pnad = frame.loc[frame["pnad_gini"].notna()].copy()
    common_count = int(frame["irpf_pnad_both_available"].sum())

    with plt.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": 13,
            "axes.labelsize": 14,
            "xtick.labelsize": 11,
            "ytick.labelsize": 11,
            "legend.fontsize": 11.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.hashsalt": "irpf-pnad-gini-comparison",
        }
    ):
        fig, ax = plt.subplots(figsize=(13.5, 7.7))
        for segment in _contiguous_runs(irpf, ["income_concept", "geographic_scope"]):
            concept = str(segment.iloc[0]["income_concept"])
            style = IRPF_STYLES[concept]
            ax.plot(
                segment["calendar_year"],
                segment["irpf_gini_grouped"],
                color=BRAZIL_GREEN,
                linestyle=style["linestyle"],
                marker=style["marker"],
                markerfacecolor=BRAZIL_GREEN,
                markeredgecolor=BRAZIL_BLUE,
                markeredgewidth=0.5,
                linewidth=2.2,
                markersize=5.4,
                zorder=3,
            )

        for segment in _contiguous_runs(pnad, ["survey"]):
            survey = str(segment.iloc[0]["survey"])
            style = PNAD_STYLES[survey]
            ax.plot(
                segment["calendar_year"],
                segment["pnad_gini"],
                color=BRAZIL_DARK_YELLOW,
                linestyle=style["linestyle"],
                marker=style["marker"],
                markerfacecolor=BRAZIL_YELLOW,
                markeredgecolor=BRAZIL_BLUE,
                markeredgewidth=0.55,
                linewidth=2.1,
                markersize=5.5,
                zorder=2,
            )

        plotted_columns = [
            frame["irpf_gini_grouped"],
            frame["pnad_gini"],
        ]
        minimum = min(float(series.min()) for series in plotted_columns)
        maximum = max(float(series.max()) for series in plotted_columns)
        lower = math.floor((minimum - 0.015) / 0.05) * 0.05
        upper = math.ceil((maximum + 0.015) / 0.05) * 0.05
        ax.set_xlim(int(frame["calendar_year"].min()) - 1, int(frame["calendar_year"].max()) + 1)
        ax.set_ylim(lower, upper)
        ax.xaxis.set_major_locator(MultipleLocator(5))
        ax.xaxis.set_minor_locator(MultipleLocator(1))
        ax.yaxis.set_major_locator(MultipleLocator(0.05))
        ax.yaxis.set_minor_locator(MultipleLocator(0.01))
        ax.grid(which="major", color="#C5CDD4", linewidth=0.7, linestyle=(0, (2, 3)))
        ax.grid(which="minor", color="#E3E7EA", linewidth=0.35, linestyle=(0, (1, 5)))
        ax.set_axisbelow(True)
        ax.set_xlabel("Calendar year")
        ax.set_ylabel("Gini coefficient")
        ax.tick_params(axis="x", rotation=45)
        ax.text(
            0.012,
            0.975,
            f"Common years with IRPF: PNAD/PNAD-C {common_count}",
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=11.5,
            bbox={"facecolor": "white", "edgecolor": "#C1C8CE", "pad": 4.0},
        )

        handles: list[Line2D] = []
        for concept in ("net_income", "gross_income", "taxable_income", "total_income"):
            style = IRPF_STYLES[concept]
            handles.append(
                Line2D(
                    [0],
                    [0],
                    color=BRAZIL_GREEN,
                    linestyle=style["linestyle"],
                    marker=style["marker"],
                    markerfacecolor=BRAZIL_GREEN,
                    markeredgecolor=BRAZIL_BLUE,
                    markeredgewidth=0.5,
                    linewidth=2.2,
                    markersize=5.7,
                    label=style["label"],
                )
            )
        for survey in ("PNAD", "PNAD-C"):
            style = PNAD_STYLES[survey]
            handles.append(
                Line2D(
                    [0],
                    [0],
                    color=BRAZIL_DARK_YELLOW,
                    linestyle=style["linestyle"],
                    marker=style["marker"],
                    markerfacecolor=BRAZIL_YELLOW,
                    markeredgecolor=BRAZIL_BLUE,
                    markeredgewidth=0.55,
                    linewidth=2.1,
                    markersize=5.7,
                    label=style["label"],
                )
            )
        fig.legend(
            handles=handles,
            loc="lower center",
            ncol=3,
            frameon=True,
            facecolor="white",
            edgecolor="#C1C8CE",
            bbox_to_anchor=(0.5, 0.012),
        )
        fig.suptitle(
            "Grouped IRPF and PNAD/PNAD-C Gini series, 1976-2024",
            x=0.075,
            y=0.985,
            ha="left",
            fontsize=21,
            fontweight="bold",
        )
        fig.text(
            0.075,
            0.94,
            (
                "IRPF covers grouped tax-filer distributions; the PNAD/PNAD-C series reports "
                "household per-capita income."
            ),
            ha="left",
            va="top",
            fontsize=12.5,
            color="#4B535A",
        )
        fig.text(
            0.075,
            0.905,
            "Coverage, weighting, income definitions, and data treatment differ across sources.",
            ha="left",
            va="top",
            fontsize=11.5,
            color="#4B535A",
        )
        fig.subplots_adjust(left=0.08, right=0.985, bottom=0.20, top=0.85)
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(
            pdf_path,
            bbox_inches="tight",
            metadata={
                "Title": "Grouped IRPF and PNAD/PNAD-C Gini series, 1976-2024",
                "Author": "Bruno Freitas Lima",
                "Creator": "build_irpf_pnad_gini_comparison.py",
                "CreationDate": None,
            },
        )
        fig.savefig(
            svg_path,
            bbox_inches="tight",
            metadata={
                "Title": "Grouped IRPF and PNAD/PNAD-C Gini series, 1976-2024",
                "Creator": "build_irpf_pnad_gini_comparison.py",
                "Date": None,
            },
        )
        plt.close(fig)


def build_irpf_pnad_gini_comparison() -> dict[str, int]:
    frame = build_comparison_frame()
    write_comparison_table(frame)
    write_comparison_figure(frame)
    return {
        "calendar_years": len(frame),
        "irpf_observations": int(frame["irpf_gini_grouped"].notna().sum()),
        "pnad_observations": int(frame["pnad_gini"].notna().sum()),
        "ipea_observations": int(frame["ipea_gini"].notna().sum()),
        "world_bank_observations": int(frame["world_bank_gini"].notna().sum()),
        "common_observations": int(frame["irpf_pnad_both_available"].sum()),
        "irpf_ipea_common_observations": int(frame["irpf_ipea_both_available"].sum()),
        "irpf_world_bank_common_observations": int(
            frame["irpf_world_bank_both_available"].sum()
        ),
    }


def main() -> None:
    for key, value in build_irpf_pnad_gini_comparison().items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
