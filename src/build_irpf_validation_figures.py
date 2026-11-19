from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from textwrap import fill

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import MultipleLocator


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = (
    ROOT
    / "assets"
    / "tables_analysis_trusted"
    / "inequality"
    / "irpf_inequality_indices_all_available_income_concepts.csv"
)
DEFAULT_FIGURE_DIR = ROOT / "assets" / "figures_analysis_trusted" / "validation"
DEFAULT_TABLE_DIR = ROOT / "assets" / "tables_analysis_trusted" / "validation"

HISTORICAL_FIGURE_STEM = "irpf_gini_historical_context"
RELATIONSHIP_FIGURE_STEM = "irpf_gini_kolkata_relationship"
HISTORICAL_PERIODS_CSV = "irpf_gini_historical_periods.csv"
RELATIONSHIP_CHANGES_CSV = "irpf_gini_kolkata_yearly_changes.csv"
RELATIONSHIP_SUMMARY_CSV = "irpf_gini_kolkata_summary.csv"

GINI_COLUMN = "gini_grouped_trapezoid"
KOLKATA_COLUMN = "kolkata_grouped_piecewise_linear"
SERIES_KEYS = ["geographic_scope", "income_concept"]
CENTRAL_CHANGE_LIMIT = 0.04
CENTRAL_KOLKATA_CHANGE_LIMIT_PERCENTAGE_POINTS = 2.0

CONCEPT_STYLES = {
    "net_income": {
        "label": "Net income",
        "color": "#2F6F9F",
        "marker": "o",
        "linestyle": "-",
    },
    "gross_income": {
        "label": "Gross income",
        "color": "#C65D2E",
        "marker": "s",
        "linestyle": "--",
    },
    "taxable_income": {
        "label": "Taxable income",
        "color": "#6B55A3",
        "marker": "D",
        "linestyle": "-.",
    },
    "total_income": {
        "label": "Total income",
        "color": "#3D7D4A",
        "marker": "^",
        "linestyle": ":",
    },
}


@dataclass(frozen=True)
class HistoricalPeriod:
    start_year: int
    end_year: int
    comparison: str


@dataclass(frozen=True)
class HistoricalEvent:
    number: int
    start_year: int
    end_year: int
    label: str
    color: str


HISTORICAL_PERIODS = (
    HistoricalPeriod(
        1937,
        1943,
        "The endpoint increase is broadly aligned with Souza's chronology for the Estado Novo and World War II; these observations are geographically extrapolated.",
    ),
    HistoricalPeriod(
        1946,
        1960,
        "The endpoint decline, concentrated in the late 1950s, is broadly aligned with Souza's post-war chronology.",
    ),
    HistoricalPeriod(
        1963,
        1974,
        "The large endpoint increase follows the 1964 military coup, although its magnitude is sensitive to grouped brackets and intervening source discontinuities.",
    ),
    HistoricalPeriod(
        1975,
        1977,
        "The modest endpoint decline is directionally aligned with the easing reported for the late 1970s.",
    ),
    HistoricalPeriod(
        1978,
        1988,
        "The near-flat endpoint decline does not reproduce the 1980s rise in top-income concentration reported by Souza; this block is organized by gross income.",
    ),
    HistoricalPeriod(
        2007,
        2020,
        "The series declines through 2013 and then partially reverses; this block is organized by total declared income.",
    ),
    HistoricalPeriod(
        2021,
        2024,
        "The series remains on a high plateau after the 2021 increase, unlike the falling PNAD household-income Gini; the populations and income concepts are not equivalent.",
    ),
)

HISTORICAL_EVENTS = (
    HistoricalEvent(1, 1937, 1945, "Estado Novo (1937-1945)", "#E5E0C8"),
    HistoricalEvent(2, 1939, 1945, "World War II (1939-1945)", "#D7E5EC"),
    HistoricalEvent(3, 1964, 1964, "Military coup (1964)", "#E8D6D0"),
    HistoricalEvent(4, 1968, 1973, "High-growth dictatorship (1968-1973)", "#DCE7D8"),
    HistoricalEvent(5, 1982, 1989, "Debt crisis and high inflation (1982-1989)", "#E7DDEB"),
    HistoricalEvent(6, 1994, 1994, "Real Plan (1994)", "#E9E2CF"),
    HistoricalEvent(7, 2008, 2008, "Global financial crisis (2008)", "#DCE5ED"),
    HistoricalEvent(8, 2014, 2016, "Brazilian recession (2014-2016)", "#E9DDD2"),
    HistoricalEvent(9, 2020, 2020, "COVID-19 pandemic (2020)", "#DDE8DD"),
)

HISTORICAL_YEAR_LABEL_OFFSETS = {
    1927: (12, -18),
    1943: (10, 14),
    1960: (-34, -18),
    1963: (12, 14),
    1974: (10, 13),
    1978: (-34, 13),
    1988: (11, 12),
    1996: (-34, 13),
    2002: (11, -18),
    2006: (10, 13),
    2024: (10, 12),
}


def configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 17,
            "axes.titlesize": 20,
            "axes.labelsize": 19,
            "xtick.labelsize": 16,
            "ytick.labelsize": 16,
            "legend.fontsize": 17,
            "figure.titlesize": 25,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.hashsalt": "irpf-validation-figures",
        }
    )


def read_indices(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, sep=";")
    required = {
        "calendar_year",
        "geographic_scope",
        "income_concept",
        GINI_COLUMN,
        KOLKATA_COLUMN,
    }
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    frame = frame.copy()
    frame["calendar_year"] = pd.to_numeric(frame["calendar_year"], errors="raise").astype(int)
    frame[GINI_COLUMN] = pd.to_numeric(frame[GINI_COLUMN], errors="raise")
    frame[KOLKATA_COLUMN] = pd.to_numeric(frame[KOLKATA_COLUMN], errors="raise")
    if frame["calendar_year"].duplicated().any():
        duplicates = frame.loc[frame["calendar_year"].duplicated(), "calendar_year"].tolist()
        raise ValueError(f"Expected one selected observation per calendar year; duplicates: {duplicates}")
    unknown_concepts = set(frame["income_concept"]) - set(CONCEPT_STYLES)
    if unknown_concepts:
        raise ValueError(f"Unknown income concepts: {sorted(unknown_concepts)}")
    return frame.sort_values("calendar_year").reset_index(drop=True)


def contiguous_segments(frame: pd.DataFrame) -> list[pd.DataFrame]:
    segments: list[pd.DataFrame] = []
    for _, group in frame.groupby(SERIES_KEYS, sort=False):
        group = group.sort_values("calendar_year")
        break_id = group["calendar_year"].diff().fillna(1).ne(1).cumsum()
        segments.extend(part.copy() for _, part in group.groupby(break_id, sort=False))
    return segments


def historical_period_rows(frame: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    indexed = frame.set_index("calendar_year")
    for period in HISTORICAL_PERIODS:
        if period.start_year not in indexed.index or period.end_year not in indexed.index:
            raise ValueError(
                f"Historical period endpoints are missing: {period.start_year}-{period.end_year}"
            )
        block = frame.loc[
            frame["calendar_year"].between(period.start_year, period.end_year)
        ]
        rows.append(
            {
                "start_year": period.start_year,
                "end_year": period.end_year,
                "start_gini": float(indexed.loc[period.start_year, GINI_COLUMN]),
                "end_gini": float(indexed.loc[period.end_year, GINI_COLUMN]),
                "minimum_gini": float(block[GINI_COLUMN].min()),
                "maximum_gini": float(block[GINI_COLUMN].max()),
                "income_concepts": "|".join(sorted(block["income_concept"].unique())),
                "geographic_scopes": "|".join(sorted(block["geographic_scope"].unique())),
                "historical_comparison": period.comparison,
            }
        )
    return pd.DataFrame(rows)


def consecutive_changes(frame: pd.DataFrame) -> pd.DataFrame:
    ordered = frame.sort_values(SERIES_KEYS + ["calendar_year"]).copy()
    groups = ordered.groupby(SERIES_KEYS, sort=False)
    ordered["previous_year"] = groups["calendar_year"].shift(1)
    ordered["previous_gini"] = groups[GINI_COLUMN].shift(1)
    ordered["previous_kolkata"] = groups[KOLKATA_COLUMN].shift(1)
    ordered["delta_gini"] = ordered[GINI_COLUMN] - ordered["previous_gini"]
    ordered["delta_kolkata"] = ordered[KOLKATA_COLUMN] - ordered["previous_kolkata"]
    ordered = ordered.loc[
        ordered["calendar_year"].sub(ordered["previous_year"]).eq(1)
    ].copy()
    ordered["previous_year"] = ordered["previous_year"].astype(int)
    ordered["same_direction"] = ordered["delta_gini"] * ordered["delta_kolkata"] > 0
    columns = [
        "previous_year",
        "calendar_year",
        "geographic_scope",
        "income_concept",
        "previous_gini",
        GINI_COLUMN,
        "previous_kolkata",
        KOLKATA_COLUMN,
        "delta_gini",
        "delta_kolkata",
        "same_direction",
    ]
    return ordered[columns].sort_values("calendar_year").reset_index(drop=True)


def relationship_summary(frame: pd.DataFrame, changes: pd.DataFrame) -> pd.DataFrame:
    level_pearson = frame[GINI_COLUMN].corr(frame[KOLKATA_COLUMN], method="pearson")
    level_spearman = frame[GINI_COLUMN].rank(method="average").corr(
        frame[KOLKATA_COLUMN].rank(method="average"), method="pearson"
    )
    change_pearson = changes["delta_gini"].corr(changes["delta_kolkata"], method="pearson")
    change_spearman = changes["delta_gini"].rank(method="average").corr(
        changes["delta_kolkata"].rank(method="average"), method="pearson"
    )
    same_direction_pairs = int(changes["same_direction"].sum())
    pair_count = len(changes)
    slope, intercept = np.polyfit(changes["delta_gini"], changes["delta_kolkata"], 1)
    return pd.DataFrame(
        [
            {
                "level_observations": len(frame),
                "annual_change_pairs": pair_count,
                "level_pearson_correlation": level_pearson,
                "level_spearman_correlation": level_spearman,
                "change_pearson_correlation": change_pearson,
                "change_spearman_correlation": change_spearman,
                "same_direction_pairs": same_direction_pairs,
                "same_direction_share": same_direction_pairs / pair_count,
                "opposite_direction_pairs": pair_count - same_direction_pairs,
                "change_regression_slope": slope,
                "change_regression_intercept": intercept,
            }
        ]
    )


def save_figure(fig: plt.Figure, pdf_path: Path, svg_path: Path, title: str) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    fixed_date = datetime(2024, 1, 1)
    fig.savefig(
        pdf_path,
        bbox_inches="tight",
        metadata={
            "Title": title,
            "Author": "Bruno Freitas Lima",
            "Subject": "Historical Brazilian IRPF grouped inequality estimates",
            "Creator": "build_irpf_validation_figures.py",
            "Producer": "Matplotlib",
            "CreationDate": fixed_date,
            "ModDate": fixed_date,
        },
    )
    fig.savefig(
        svg_path,
        bbox_inches="tight",
        metadata={
            "Title": title,
            "Creator": "build_irpf_validation_figures.py",
            "Date": None,
            "Description": "Historical Brazilian IRPF grouped inequality estimates",
        },
    )
    plt.close(fig)


def style_time_axis(ax: plt.Axes, *, x_major: int = 5) -> None:
    ax.set_xlim(1925, 2030)
    ax.xaxis.set_major_locator(MultipleLocator(x_major))
    ax.xaxis.set_minor_locator(MultipleLocator(1))
    ax.yaxis.set_major_locator(MultipleLocator(0.05))
    ax.yaxis.set_minor_locator(MultipleLocator(0.025))
    ax.grid(which="major", color="#BBC4CC", linewidth=0.7, linestyle=(0, (2, 3)))
    ax.grid(which="minor", color="#E0E4E8", linewidth=0.45, linestyle=(0, (1, 4)))
    ax.set_axisbelow(True)


def historical_figure(frame: pd.DataFrame, output_dir: Path) -> None:
    fig = plt.figure(figsize=(13.2, 13.0))
    grid = fig.add_gridspec(4, 1, height_ratios=(8.0, 0.65, 1.0, 1.7))
    ax = fig.add_subplot(grid[0, 0])
    spacer_ax = fig.add_subplot(grid[1, 0])
    legend_ax = fig.add_subplot(grid[2, 0])
    key_ax = fig.add_subplot(grid[3, 0])
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.05, top=0.87, hspace=0.06)
    spacer_ax.axis("off")
    legend_ax.axis("off")
    key_ax.axis("off")

    ax.set_ylim(0.30, 0.76)
    style_time_axis(ax, x_major=5)
    ax.set_xlabel("Calendar year", labelpad=8)
    ax.set_ylabel("Grouped Gini coefficient")
    ax.tick_params(axis="x", which="major", labelrotation=45, pad=5)
    for label in ax.get_xticklabels():
        label.set_horizontalalignment("right")

    for event in HISTORICAL_EVENTS:
        if event.start_year == event.end_year:
            ax.axvline(event.start_year, color=event.color, linewidth=2.3, zorder=0)
            event_x = event.start_year
        else:
            ax.axvspan(event.start_year, event.end_year, color=event.color, alpha=0.58, zorder=0)
            event_x = (event.start_year + event.end_year) / 2
        marker_y = 0.731 if event.number == 2 else 0.748
        ax.text(
            event_x,
            marker_y,
            str(event.number),
            ha="center",
            va="top",
            fontsize=14.5,
            fontweight="bold",
            color="#343A40",
            bbox={"boxstyle": "circle,pad=0.18", "facecolor": "white", "edgecolor": "#7B848C"},
            zorder=5,
        )

    for segment in contiguous_segments(frame):
        concept = str(segment["income_concept"].iloc[0])
        scope = str(segment["geographic_scope"].iloc[0])
        style = CONCEPT_STYLES[concept]
        marker_face = style["color"] if scope == "Brazil" else "white"
        ax.plot(
            segment["calendar_year"],
            segment[GINI_COLUMN],
            color=style["color"],
            linestyle=style["linestyle"],
            linewidth=2.4,
            marker=style["marker"],
            markersize=6.5,
            markerfacecolor=marker_face,
            markeredgecolor=style["color"],
            markeredgewidth=1.3,
            zorder=3,
        )

    indexed = frame.set_index("calendar_year")
    for year, offset in HISTORICAL_YEAR_LABEL_OFFSETS.items():
        if year not in indexed.index:
            continue
        ax.annotate(
            str(year),
            (year, float(indexed.loc[year, GINI_COLUMN])),
            xytext=offset,
            textcoords="offset points",
            ha="left" if offset[0] >= 0 else "right",
            va="bottom" if offset[1] >= 0 else "top",
            fontsize=11.5,
            color="#343A40",
            bbox={
                "boxstyle": "round,pad=0.16",
                "facecolor": "white",
                "edgecolor": "#A9B2BA",
                "alpha": 0.94,
            },
            arrowprops={"arrowstyle": "-", "color": "#7B848C", "lw": 0.75},
            zorder=6,
        )

    concept_handles = [
        Line2D(
            [0],
            [0],
            color=style["color"],
            linestyle=style["linestyle"],
            marker=style["marker"],
            markersize=7,
            linewidth=2.4,
            label=style["label"],
        )
        for style in CONCEPT_STYLES.values()
    ]
    concept_handles.append(
        Line2D(
            [0],
            [0],
            color="#555D65",
            linestyle="none",
            marker="o",
            markerfacecolor="white",
            markeredgecolor="#555D65",
            label="Regional or geographically extrapolated",
        )
    )
    legend_ax.legend(
        handles=concept_handles,
        loc="center",
        ncol=3,
        frameon=True,
        facecolor="white",
        edgecolor="#C1C8CE",
        framealpha=1.0,
        title="Series key",
        title_fontsize=18,
        fontsize=16.5,
        columnspacing=1.8,
        handlelength=2.4,
        borderpad=0.75,
    )

    for index, event in enumerate(HISTORICAL_EVENTS):
        column = index % 3
        row = index // 3
        x = 0.01 + column * 0.335
        y = 0.83 - row * 0.32
        key_ax.text(
            x,
            y,
            f"{event.number}",
            transform=key_ax.transAxes,
            fontsize=16.5,
            fontweight="bold",
            ha="left",
            va="center",
            bbox={"boxstyle": "circle,pad=0.18", "facecolor": event.color, "edgecolor": "#7B848C"},
        )
        key_ax.text(
            x + 0.035,
            y,
            fill(event.label, width=25),
            transform=key_ax.transAxes,
            fontsize=16.5,
            ha="left",
            va="center",
            linespacing=1.1,
            color="#2C3237",
        )

    fig.suptitle(
        "Grouped IRPF Gini estimates and selected historical events",
        x=0.07,
        y=0.985,
        ha="left",
        fontweight="bold",
    )
    fig.text(
        0.07,
        0.946,
        "Income concepts and geographic scopes are not interchangeable; historical markers provide context rather than causal attribution.",
        ha="left",
        va="top",
        fontsize=16.5,
        color="#4B535A",
    )
    save_figure(
        fig,
        output_dir / f"{HISTORICAL_FIGURE_STEM}.pdf",
        output_dir / f"{HISTORICAL_FIGURE_STEM}.svg",
        "Grouped IRPF Gini estimates and selected historical events",
    )


def relationship_figure(
    frame: pd.DataFrame,
    changes: pd.DataFrame,
    summary: pd.DataFrame,
    output_dir: Path,
) -> None:
    fig = plt.figure(figsize=(13.6, 17.4))
    outer_grid = fig.add_gridspec(2, 1, height_ratios=(1.10, 1.55))
    upper_grid = outer_grid[0, 0].subgridspec(
        1,
        2,
        width_ratios=(4.25, 1.55),
        wspace=0.28,
    )
    level_ax = fig.add_subplot(upper_grid[0, 0])
    level_key_ax = fig.add_subplot(upper_grid[0, 1])
    level_key_ax.axis("off")
    lower_grid = outer_grid[1, 0].subgridspec(
        1,
        2,
        width_ratios=(4.25, 1.55),
        wspace=0.28,
    )
    change_ax = fig.add_subplot(lower_grid[0, 0])
    side_grid = lower_grid[0, 1].subgridspec(
        2,
        1,
        height_ratios=(1.0, 1.45),
        hspace=0.13,
    )
    full_ax = fig.add_subplot(side_grid[0, 0])
    key_ax = fig.add_subplot(side_grid[1, 0])
    key_ax.axis("off")
    fig.subplots_adjust(left=0.09, right=0.985, bottom=0.060, top=0.90, hspace=0.34)

    row = summary.iloc[0]

    gini_level_min = float(np.floor(frame[GINI_COLUMN].min() * 20) / 20)
    gini_level_max = float(np.ceil(frame[GINI_COLUMN].max() * 20) / 20)
    kolkata_percent = 100.0 * frame[KOLKATA_COLUMN]
    kolkata_level_min = float(np.floor(kolkata_percent.min() / 5.0) * 5.0)
    kolkata_level_max = float(np.ceil(kolkata_percent.max() / 5.0) * 5.0)
    level_ax.set_xlim(gini_level_min, gini_level_max)
    level_ax.set_ylim(kolkata_level_min, kolkata_level_max)
    level_slope, level_intercept = np.polyfit(frame[GINI_COLUMN], kolkata_percent, 1)
    level_regression_x = np.linspace(gini_level_min, gini_level_max, 200)
    level_ax.plot(
        level_regression_x,
        level_slope * level_regression_x + level_intercept,
        color="#20252A",
        linewidth=2.0,
        linestyle="--",
        zorder=2,
    )

    for segment in contiguous_segments(frame):
        concept = str(segment.iloc[0]["income_concept"])
        style = CONCEPT_STYLES[concept]
        level_ax.plot(
            segment[GINI_COLUMN],
            100.0 * segment[KOLKATA_COLUMN],
            color=style["color"],
            linewidth=1.25,
            alpha=0.42,
            zorder=2,
        )
    for concept, group in frame.groupby("income_concept", sort=False):
        style = CONCEPT_STYLES[str(concept)]
        level_ax.scatter(
            group[GINI_COLUMN],
            100.0 * group[KOLKATA_COLUMN],
            color=style["color"],
            marker=style["marker"],
            s=105,
            edgecolor="white",
            linewidth=0.85,
            zorder=4,
        )

    level_ax.xaxis.set_major_locator(MultipleLocator(0.10))
    level_ax.xaxis.set_minor_locator(MultipleLocator(0.05))
    level_ax.yaxis.set_major_locator(MultipleLocator(5.0))
    level_ax.yaxis.set_minor_locator(MultipleLocator(1.0))
    level_ax.grid(which="major", color="#C5CDD4", linewidth=0.7, linestyle=(0, (2, 3)))
    level_ax.grid(which="minor", color="#E1E5E9", linewidth=0.45, linestyle=(0, (1, 4)))
    level_ax.set_axisbelow(True)
    level_ax.set_xlabel("Gini coefficient, $G$")
    level_ax.set_ylabel("Kolkata index, $k$ (%)")
    level_ax.set_title("A. Index levels: Gini versus Kolkata", loc="left", fontweight="bold")
    level_ax.text(
        0.03,
        0.97,
        (
            f"Linear fit: k (%) = {level_slope:.2f} G + {level_intercept:.2f}\n"
            f"Pearson r = {row['level_pearson_correlation']:.3f}\n"
            f"Spearman rho = {row['level_spearman_correlation']:.3f}"
        ),
        transform=level_ax.transAxes,
        ha="left",
        va="top",
        fontsize=17.5,
        color="#343A40",
        bbox={
            "boxstyle": "round,pad=0.25",
            "facecolor": "white",
            "edgecolor": "#C1C8CE",
            "alpha": 0.96,
        },
    )

    level_handles = [
        Line2D(
            [0],
            [0],
            color=style["color"],
            marker=style["marker"],
            linestyle="None",
            markersize=9,
            markeredgecolor="white",
            label=style["label"],
        )
        for style in CONCEPT_STYLES.values()
    ]
    level_handles.extend(
        [
            Line2D(
                [0],
                [0],
                color="#20252A",
                linestyle="--",
                linewidth=2.0,
                label="Linear fit",
            ),
            Line2D(
                [0],
                [0],
                color="#7B848C",
                linestyle="-",
                alpha=0.5,
                linewidth=1.25,
                label="Consecutive compatible years",
            ),
        ]
    )
    level_key_ax.text(
        0.0,
        0.985,
        "Levels key",
        transform=level_key_ax.transAxes,
        ha="left",
        va="top",
        fontsize=19,
        fontweight="bold",
    )
    level_key_ax.legend(
        level_handles,
        [handle.get_label() for handle in level_handles],
        loc="upper left",
        bbox_to_anchor=(-0.03, 0.91),
        ncol=1,
        frameon=True,
        facecolor="white",
        edgecolor="#C1C8CE",
        framealpha=1.0,
        fontsize=16.5,
        handlelength=2.2,
        labelspacing=0.75,
        borderpad=0.65,
    )
    level_key_ax.text(
        0.0,
        0.025,
        fill(
            f"Each point is one annual observation (n={len(frame)}). Lines connect only "
            "consecutive years with unchanged income concept and geographic scope.",
            width=28,
        ),
        transform=level_key_ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=15.5,
        linespacing=1.2,
        color="#4B535A",
    )

    full_gini_delta_limit = float(changes["delta_gini"].abs().max() * 1.16)
    full_kolkata_delta_limit = float(changes["delta_kolkata"].abs().max() * 100.0 * 1.16)
    zoom_gini_limit = CENTRAL_CHANGE_LIMIT
    zoom_kolkata_limit = CENTRAL_KOLKATA_CHANGE_LIMIT_PERCENTAGE_POINTS
    change_ax.set_xlim(-zoom_gini_limit, zoom_gini_limit)
    change_ax.set_ylim(-zoom_kolkata_limit, zoom_kolkata_limit)
    change_ax.axvspan(
        0, zoom_gini_limit, ymin=0.5, ymax=1.0, color="#DDEBDD", alpha=0.55, zorder=0
    )
    change_ax.axvspan(
        -zoom_gini_limit, 0, ymin=0.0, ymax=0.5, color="#DDEBDD", alpha=0.55, zorder=0
    )
    change_ax.axvspan(
        -zoom_gini_limit, 0, ymin=0.5, ymax=1.0, color="#F0DEDA", alpha=0.42, zorder=0
    )
    change_ax.axvspan(
        0, zoom_gini_limit, ymin=0.0, ymax=0.5, color="#F0DEDA", alpha=0.42, zorder=0
    )
    change_ax.axhline(0, color="#68727A", linewidth=1.1)
    change_ax.axvline(0, color="#68727A", linewidth=1.1)
    regression_x = np.linspace(-zoom_gini_limit, zoom_gini_limit, 200)
    change_ax.plot(
        regression_x,
        100.0
        * (
            row["change_regression_slope"] * regression_x
            + row["change_regression_intercept"]
        ),
        color="#20252A",
        linewidth=1.8,
        linestyle="--",
        label="Linear fit",
        zorder=2,
    )

    for concept, group in changes.groupby("income_concept", sort=False):
        style = CONCEPT_STYLES[str(concept)]
        change_ax.scatter(
            group["delta_gini"],
            100.0 * group["delta_kolkata"],
            color=style["color"],
            marker=style["marker"],
            s=125,
            edgecolor="white",
            linewidth=0.9,
            label=style["label"],
            zorder=4,
        )

    exceptions = changes.loc[~changes["same_direction"]]
    offsets = {
        (1968, 1969): (-98, 28),
        (1971, 1972): (25, -38),
        (2006, 2007): (-112, -34),
        (2009, 2010): (-112, 23),
    }
    for _, point in exceptions.iterrows():
        pair = (int(point["previous_year"]), int(point["calendar_year"]))
        change_ax.annotate(
            f"{pair[0]}-{pair[1]}",
            (point["delta_gini"], 100.0 * point["delta_kolkata"]),
            xytext=offsets[pair],
            textcoords="offset points",
            fontsize=16.5,
            color="#343A40",
            arrowprops={"arrowstyle": "-", "color": "#7B848C", "lw": 0.9},
        )

    change_ax.xaxis.set_major_locator(MultipleLocator(0.01))
    change_ax.xaxis.set_minor_locator(MultipleLocator(0.005))
    change_ax.yaxis.set_major_locator(MultipleLocator(0.5))
    change_ax.yaxis.set_minor_locator(MultipleLocator(0.25))
    change_ax.grid(which="major", color="#C5CDD4", linewidth=0.7, linestyle=(0, (2, 3)))
    change_ax.grid(which="minor", color="#E1E5E9", linewidth=0.45, linestyle=(0, (1, 4)))
    change_ax.set_axisbelow(True)
    change_ax.set_xlabel("Annual change in Gini, $\\Delta G$")
    change_ax.set_ylabel("Annual change in Kolkata, $\\Delta k$ (percentage points)")
    change_ax.set_title(
        "B. Consecutive-year changes, central region",
        loc="left",
        fontweight="bold",
    )
    change_ax.text(
        0.03,
        0.97,
        (
            f"Linear fit: $\\Delta k$ (pp) = "
            f"{100 * row['change_regression_slope']:.2f} $\\Delta G$ "
            f"{100 * row['change_regression_intercept']:+.3f}\n"
            f"Pearson r = {row['change_pearson_correlation']:.3f}\n"
            f"Same direction = {int(row['same_direction_pairs'])}/{int(row['annual_change_pairs'])} "
            f"({100 * row['same_direction_share']:.1f}%)"
        ),
        transform=change_ax.transAxes,
        ha="left",
        va="top",
        fontsize=17.5,
        color="#343A40",
        bbox={
            "boxstyle": "round,pad=0.25",
            "facecolor": "white",
            "edgecolor": "#C1C8CE",
            "alpha": 0.96,
        },
    )

    full_ax.set_xlim(-full_gini_delta_limit, full_gini_delta_limit)
    full_ax.set_ylim(-full_kolkata_delta_limit, full_kolkata_delta_limit)
    full_ax.axhline(0, color="#7B848C", linewidth=0.75)
    full_ax.axvline(0, color="#7B848C", linewidth=0.75)
    full_regression_x = np.linspace(-full_gini_delta_limit, full_gini_delta_limit, 200)
    full_ax.plot(
        full_regression_x,
        100.0
        * (
            row["change_regression_slope"] * full_regression_x
            + row["change_regression_intercept"]
        ),
        color="#20252A",
        linewidth=1.0,
        linestyle="--",
        zorder=2,
    )
    for concept, group in changes.groupby("income_concept", sort=False):
        style = CONCEPT_STYLES[str(concept)]
        full_ax.scatter(
            group["delta_gini"],
            100.0 * group["delta_kolkata"],
            color=style["color"],
            marker=style["marker"],
            s=44,
            edgecolor="white",
            linewidth=0.45,
            zorder=4,
        )
    full_ax.add_patch(
        Rectangle(
            (-zoom_gini_limit, -zoom_kolkata_limit),
            2 * zoom_gini_limit,
            2 * zoom_kolkata_limit,
            fill=False,
            edgecolor="#B23A2B",
            linewidth=1.3,
            linestyle="-",
            zorder=5,
        )
    )
    full_ax.set_title("Full-range context", fontsize=17.5, pad=7, fontweight="bold")
    full_ax.set_xlabel("$\\Delta G$", fontsize=15)
    full_ax.set_ylabel("$\\Delta k$ (pp)", fontsize=15)
    full_ax.tick_params(axis="both", labelsize=13.5, length=3, pad=2)
    full_ax.grid(color="#E1E5E9", linewidth=0.4, linestyle=(0, (2, 4)))
    full_ax.set_axisbelow(True)

    handles, labels = change_ax.get_legend_handles_labels()
    key_ax.text(
        0.0,
        0.985,
        "Series key",
        transform=key_ax.transAxes,
        ha="left",
        va="top",
        fontsize=19,
        fontweight="bold",
    )
    key_ax.legend(
        handles,
        labels,
        loc="upper left",
        bbox_to_anchor=(-0.03, 0.92),
        ncol=1,
        frameon=True,
        facecolor="white",
        edgecolor="#C1C8CE",
        framealpha=1.0,
        fontsize=16.5,
        handlelength=2.2,
        labelspacing=0.75,
        borderpad=0.65,
    )
    central_pairs = int(
        (
            changes["delta_gini"].abs().le(zoom_gini_limit)
            & (100.0 * changes["delta_kolkata"]).abs().le(zoom_kolkata_limit)
        ).sum()
    )
    key_ax.text(
        0.0,
        0.025,
        fill(
            f"Central panel: {central_pairs} of {len(changes)} comparable pairs. "
            "The red square marks this region in the full-range panel.",
            width=28,
        ),
        transform=key_ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=15.5,
        linespacing=1.2,
        color="#4B535A",
    )

    fig.suptitle(
        "Correlation between the Gini and Kolkata indices",
        x=0.06,
        y=0.985,
        ha="left",
        fontweight="bold",
    )
    fig.text(
        0.06,
        0.94,
        "Kolkata is reported as the original k-index in percent; annual changes use compatible consecutive years.",
        ha="left",
        va="top",
        fontsize=16.5,
        color="#4B535A",
    )
    save_figure(
        fig,
        output_dir / f"{RELATIONSHIP_FIGURE_STEM}.pdf",
        output_dir / f"{RELATIONSHIP_FIGURE_STEM}.svg",
        "Correlation between the Gini and Kolkata indices",
    )


def write_tables(
    periods: pd.DataFrame,
    changes: pd.DataFrame,
    summary: pd.DataFrame,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    periods.to_csv(output_dir / HISTORICAL_PERIODS_CSV, index=False, float_format="%.12f")
    changes.to_csv(output_dir / RELATIONSHIP_CHANGES_CSV, index=False, float_format="%.12f")
    summary.to_csv(output_dir / RELATIONSHIP_SUMMARY_CSV, index=False, float_format="%.12f")


def build_validation_figures(
    input_csv: Path = DEFAULT_INPUT,
    figure_dir: Path = DEFAULT_FIGURE_DIR,
    table_dir: Path = DEFAULT_TABLE_DIR,
) -> dict[str, int | float]:
    configure_matplotlib()
    frame = read_indices(input_csv)
    periods = historical_period_rows(frame)
    changes = consecutive_changes(frame)
    summary = relationship_summary(frame, changes)
    historical_figure(frame, figure_dir)
    relationship_figure(frame, changes, summary, figure_dir)
    write_tables(periods, changes, summary, table_dir)
    row = summary.iloc[0]
    return {
        "historical_periods": len(periods),
        "index_observations": len(frame),
        "annual_change_pairs": len(changes),
        "same_direction_pairs": int(row["same_direction_pairs"]),
        "change_pearson_correlation": float(row["change_pearson_correlation"]),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build historical-context and Gini-Kolkata validation figures."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--figure-dir", type=Path, default=DEFAULT_FIGURE_DIR)
    parser.add_argument("--table-dir", type=Path, default=DEFAULT_TABLE_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = build_validation_figures(args.input, args.figure_dir, args.table_dir)
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
