from __future__ import annotations

import csv
import math
import textwrap
from dataclasses import dataclass, replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator, PercentFormatter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from build_irpf_ccdfs import (
    ascii_text,
    choose_frequency_field,
    clean,
    group_key,
    linear_scale,
    read_csv,
    sort_key,
)
from build_irpf_gini_series import (
    CONCEPT_STYLES,
    DEFAULT_ALL_AVAILABLE_BRACKETS,
    DEFAULT_ALL_AVAILABLE_METADATA,
    DEFAULT_INEQUALITY_OUTPUT_DIR,
    DEFAULT_INEQUALITY_TABLES_DIR,
    GiniPoint,
    build_all_available_gini_rows,
    choose_all_available_income_field,
    number_or_none,
)
from build_irpf_histograms import (
    HistogramSpec,
    format_count,
    make_histogram_spec,
    nice_ticks,
)
from inequality_indices import InequalityIndices, calculate_inequality_indices
from lorenz_cubic import (
    CubicLorenzCurve,
    build_convex_cubic_lorenz,
    calculate_cubic_inequality_indices,
    pietra_point,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "assets" / "figures_analysis_trusted" / "publication"
DEFAULT_TABLE_DIR = ROOT / "assets" / "tables_analysis_trusted" / "publication"
DEFAULT_HISTOGRAM_ATLAS = DEFAULT_OUTPUT_DIR / "irpf_histogram_atlas_selected_years.pdf"
DEFAULT_LORENZ_ATLAS = DEFAULT_OUTPUT_DIR / "irpf_lorenz_indices_atlas_selected_years.pdf"
DEFAULT_INTERPOLATED_LORENZ_ATLAS = (
    DEFAULT_OUTPUT_DIR / "irpf_lorenz_indices_atlas_interpolated_selected_years.pdf"
)
DEFAULT_PIETRA_EXAMPLE = DEFAULT_OUTPUT_DIR / "irpf_pietra_interpolation_example.pdf"
DEFAULT_PIETRA_EXAMPLE_SVG = DEFAULT_OUTPUT_DIR / "irpf_pietra_interpolation_example.svg"
DEFAULT_INDICES_PDF_PATHS = (
    DEFAULT_OUTPUT_DIR / "irpf_inequality_indices_gini_zanardi.pdf",
    DEFAULT_OUTPUT_DIR / "irpf_inequality_indices_kolkata_pietra.pdf",
)
DEFAULT_INDICES_SVG_PATHS = (
    DEFAULT_OUTPUT_DIR / "irpf_inequality_indices_gini_zanardi.svg",
    DEFAULT_OUTPUT_DIR / "irpf_inequality_indices_kolkata_pietra.svg",
)
DEFAULT_STRATA_FIGURE = DEFAULT_OUTPUT_DIR / "irpf_income_strata_series.pdf"
DEFAULT_STRATA_SVG = DEFAULT_OUTPUT_DIR / "irpf_income_strata_series.svg"
DEFAULT_ATLAS_MANIFEST = DEFAULT_TABLE_DIR / "irpf_publication_atlas_manifest.csv"
DEFAULT_PIETRA_COMPARISON = DEFAULT_TABLE_DIR / "irpf_pietra_interpolation_comparison.csv"
DEFAULT_STRATA_TABLE = DEFAULT_TABLE_DIR / "irpf_income_strata_series.csv"
DEFAULT_ANNUAL_SOURCE_METADATA = (
    ROOT / "assets" / "tables_paper" / "table_08_annual_source_monetary_metadata.csv"
)
FIRST_IRPF_SOURCE_REFERENCE_NUMBER = 7
DEFAULT_INEQUALITY_CSV = (
    DEFAULT_INEQUALITY_TABLES_DIR / "irpf_inequality_indices_all_available_income_concepts.csv"
)

ATLAS_COLUMNS = 3
ATLAS_ROWS = 3
PANELS_PER_PAGE = ATLAS_COLUMNS * ATLAS_ROWS
HISTOGRAM_ATLAS_COLUMNS = 2
HISTOGRAM_ATLAS_ROWS = 2
HISTOGRAM_PANELS_PER_PAGE = HISTOGRAM_ATLAS_COLUMNS * HISTOGRAM_ATLAS_ROWS

MATPLOTLIB_MARKERS = {
    "circle": "o",
    "square": "s",
    "diamond": "D",
    "triangle": "^",
}

BRAZIL_GREEN = "#009C3B"
BRAZIL_YELLOW = "#FFDF00"
BRAZIL_DARK_YELLOW = "#B88F00"
BRAZIL_BLUE = "#002776"
BRAZIL_LIGHT_GREEN = "#57A639"

BRAZIL_CONCEPT_STYLES = {
    "net_income": {"color": BRAZIL_GREEN, "linestyle": "-", "marker": "o"},
    "gross_income": {
        "color": BRAZIL_DARK_YELLOW,
        "linestyle": (0, (6, 2.5)),
        "marker": "s",
    },
    "taxable_income": {
        "color": BRAZIL_GREEN,
        "linestyle": (0, (1.5, 2.2)),
        "marker": "D",
    },
    "total_income": {
        "color": BRAZIL_DARK_YELLOW,
        "linestyle": (0, (6, 2, 1.5, 2)),
        "marker": "^",
    },
}


@dataclass(frozen=True)
class AtlasRecord:
    point: GiniPoint
    histogram: HistogramSpec
    lorenz_samples: list[tuple[float, float]]
    cubic_curve: CubicLorenzCurve
    cubic_indices: InequalityIndices
    cubic_pietra_point: tuple[float, float, float]


def selected_group_lookup(
    brackets_csv: Path = DEFAULT_ALL_AVAILABLE_BRACKETS,
) -> dict[tuple[str, str, str], list[dict[str, str]]]:
    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = {}
    for row in read_csv(brackets_csv):
        grouped.setdefault(group_key(row), []).append(row)
    return {(key[0], key[1], key[2]): rows for key, rows in grouped.items()}


def grouped_lorenz_samples(rows: list[dict[str, str]]) -> list[tuple[float, float]]:
    frequency = choose_frequency_field(rows)
    income = choose_all_available_income_field(rows)
    if frequency is None or income is None:
        raise ValueError("Selected annual record lacks a usable frequency or income field.")

    frequency_field, _frequency_label = frequency
    income_field, _income_label, _income_concept = income
    prepared: list[tuple[float, float]] = []
    for row in sorted(rows, key=sort_key):
        frequency_count = number_or_none(row.get(frequency_field))
        income_value = number_or_none(row.get(income_field))
        if frequency_count is None or income_value is None:
            continue
        if frequency_count < 0 or income_value < 0:
            raise ValueError("Lorenz inputs must be non-negative.")
        prepared.append((frequency_count, income_value))

    if len(prepared) < 3:
        raise ValueError("At least three usable brackets are required.")
    total_count = sum(value[0] for value in prepared)
    total_income = sum(value[1] for value in prepared)
    if total_count <= 0 or total_income <= 0:
        raise ValueError("Lorenz totals must be positive.")

    samples = [(0.0, 0.0)]
    cumulative_count = 0.0
    cumulative_income = 0.0
    for frequency_count, income_value in prepared:
        cumulative_count += frequency_count
        cumulative_income += income_value
        samples.append((cumulative_count / total_count, cumulative_income / total_income))
    samples[-1] = (1.0, 1.0)
    return samples


def build_selected_records(
    brackets_csv: Path = DEFAULT_ALL_AVAILABLE_BRACKETS,
    metadata_csv: Path = DEFAULT_ALL_AVAILABLE_METADATA,
) -> list[AtlasRecord]:
    points = build_all_available_gini_rows(
        brackets_csv,
        metadata_csv,
        DEFAULT_INEQUALITY_OUTPUT_DIR,
    )
    groups = selected_group_lookup(brackets_csv)
    records: list[AtlasRecord] = []
    for point in points:
        key = (str(point.calendar_year), point.source_table_id, point.source_block)
        rows = groups.get(key)
        if rows is None:
            raise KeyError(f"Selected bracket group not found: {key}")
        histogram, status, note = make_histogram_spec(rows, DEFAULT_OUTPUT_DIR)
        if histogram is None:
            raise ValueError(
                f"Histogram could not be generated for {point.calendar_year}: {status}: {note}"
            )
        samples = grouped_lorenz_samples(rows)
        recalculated = calculate_inequality_indices(samples)
        if not math.isclose(recalculated.gini, point.gini_grouped, abs_tol=1e-9):
            raise ValueError(f"Gini mismatch in graphical atlas for {point.calendar_year}.")
        cubic_curve = build_convex_cubic_lorenz(samples)
        cubic_indices = calculate_cubic_inequality_indices(cubic_curve)
        records.append(
            AtlasRecord(
                point=point,
                histogram=histogram,
                lorenz_samples=samples,
                cubic_curve=cubic_curve,
                cubic_indices=cubic_indices,
                cubic_pietra_point=pietra_point(cubic_curve),
            )
        )
    return records


def _atlas_geometry(
    page_width: float,
    page_height: float,
    columns: int = ATLAS_COLUMNS,
    rows: int = ATLAS_ROWS,
) -> tuple[float, ...]:
    margin_x = 20.0
    margin_top = 52.0
    margin_bottom = 34.0
    gap_x = 8.0
    gap_y = 8.0
    panel_width = (
        page_width - 2 * margin_x - (columns - 1) * gap_x
    ) / columns
    panel_height = (
        page_height - margin_top - margin_bottom - (rows - 1) * gap_y
    ) / rows
    return margin_x, margin_top, margin_bottom, gap_x, gap_y, panel_width, panel_height


def _start_atlas_page(
    pdf: canvas.Canvas,
    page_width: float,
    page_height: float,
    title: str,
    subtitle: str,
    page_number: int,
    page_count: int,
) -> None:
    pdf.setFillColorRGB(0.10, 0.12, 0.14)
    pdf.setFont("Helvetica-Bold", 13.5)
    pdf.drawString(20, page_height - 24, title)
    pdf.setFillColorRGB(0.30, 0.33, 0.36)
    pdf.setFont("Helvetica", 7.2)
    pdf.drawString(20, page_height - 37, subtitle)
    pdf.drawRightString(page_width - 20, page_height - 24, f"Atlas page {page_number}/{page_count}")


def source_reference_numbers(
    path: Path = DEFAULT_ANNUAL_SOURCE_METADATA,
) -> dict[int, int]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    citation_numbers: dict[str, int] = {}
    year_numbers: dict[int, int] = {}
    for row in rows:
        citation_key = clean(row.get("source_citation_key"))
        if not citation_key:
            continue
        if citation_key not in citation_numbers:
            citation_numbers[citation_key] = (
                FIRST_IRPF_SOURCE_REFERENCE_NUMBER + len(citation_numbers)
            )
        year_numbers[int(row["calendar_year"])] = citation_numbers[citation_key]
    return year_numbers


def _fitted_font_size(
    pdf: canvas.Canvas,
    text: str,
    available_width: float,
    preferred: float,
    minimum: float,
) -> float:
    size = preferred
    while size > minimum and pdf.stringWidth(text, "Helvetica", size) > available_width:
        size -= 0.2
    return max(size, minimum)


def _exact_frequency(value: float) -> str:
    if math.isclose(value, round(value), abs_tol=1e-9):
        return f"{int(round(value)):,}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def draw_horizontal_histogram_panel(
    pdf: canvas.Canvas,
    spec: HistogramSpec,
    reference_number: int,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    title = f"{ascii_text(spec.title)} [{reference_number}]"
    source = ascii_text(spec.subtitle)
    if len(source) > 92:
        source = source[:89].rstrip() + "..."

    title_y = y + height - 13
    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 9.2)
    pdf.drawString(x, title_y, title[:82])
    pdf.setFont("Helvetica", 6.2)
    pdf.drawString(x, title_y - 10, source)

    label_width = min(119.0, width * 0.45)
    left = x + label_width
    right = x + width - 9
    frame_bottom = y + 32
    frame_top = y + height - 42
    plot_width = right - left
    plot_height = frame_top - frame_bottom

    max_value = max(point.value for point in spec.points)
    ticks = nice_ticks(max_value, count=4)
    x_top = ticks[-1] if ticks else max_value
    band = plot_height / len(spec.points)
    bar_height = max(2.1, min(12.0, band * 0.72))

    pdf.setStrokeColorRGB(0.84, 0.87, 0.90)
    pdf.setLineWidth(0.35)
    pdf.setFont("Helvetica", 5.7)
    for tick in ticks:
        tick_x = left + (tick / x_top) * plot_width if x_top else left
        pdf.line(tick_x, frame_bottom, tick_x, frame_top)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        if tick == ticks[-1]:
            pdf.drawRightString(tick_x, frame_bottom - 8, format_count(tick))
        elif tick == 0:
            pdf.drawString(tick_x, frame_bottom - 8, format_count(tick))
        else:
            pdf.drawCentredString(tick_x, frame_bottom - 8, format_count(tick))

    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)

    label_space = label_width - 6
    preferred_label_size = min(7.0, max(5.2, band * 0.62))
    value_size = min(6.4, max(4.9, band * 0.54))
    for index, point in enumerate(spec.points):
        center_y = frame_top - (index + 0.5) * band
        bar_width = (point.value / x_top) * plot_width if x_top else 0
        bar_end = left + bar_width

        label = ascii_text(point.full_label)
        label_size = _fitted_font_size(
            pdf,
            label,
            label_space,
            preferred_label_size,
            4.7,
        )
        pdf.setFillColorRGB(0.18, 0.19, 0.21)
        pdf.setFont("Helvetica", label_size)
        pdf.drawRightString(left - 4, center_y - label_size * 0.34, label)

        pdf.setFillColorRGB(0.95, 0.74, 0.22)
        pdf.rect(
            left,
            center_y - bar_height / 2,
            bar_width,
            bar_height,
            stroke=0,
            fill=1,
        )

        value_label = _exact_frequency(point.value)
        pdf.setFont("Helvetica-Bold", value_size)
        value_width = pdf.stringWidth(value_label, "Helvetica-Bold", value_size)
        outside_x = bar_end + 2
        pdf.setFillColorRGB(0.12, 0.13, 0.15)
        if outside_x + value_width <= right - 1:
            pdf.drawString(outside_x, center_y - value_size * 0.34, value_label)
        else:
            pdf.drawRightString(right - 2, center_y - value_size * 0.34, value_label)

    axis_label = f"Bar-end values: {ascii_text(spec.y_axis_label)}"
    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica-Bold", 6.5)
    pdf.drawCentredString(left + plot_width / 2, y + 8, axis_label)
    bracket_axis = ascii_text(spec.x_axis_label)
    bracket_lines = textwrap.wrap(
        bracket_axis,
        width=39,
        break_long_words=False,
        break_on_hyphens=False,
    )[:2]
    bracket_center = x + (label_width - 4) / 2
    for line_index, line in enumerate(bracket_lines):
        bracket_size = _fitted_font_size(pdf, line, label_space, 5.8, 4.8)
        pdf.setFont("Helvetica", bracket_size)
        pdf.drawCentredString(
            bracket_center,
            y + 11 - line_index * 6,
            line,
        )


def write_histogram_atlas(path: Path, records: list[AtlasRecord]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    page_width, page_height = A4
    reference_numbers = source_reference_numbers()
    missing_reference_years = sorted(
        record.point.calendar_year
        for record in records
        if record.point.calendar_year not in reference_numbers
    )
    if missing_reference_years:
        raise ValueError(
            "Bibliographic reference number missing for calendar years: "
            + ", ".join(str(year) for year in missing_reference_years)
        )
    margin_x, margin_top, _margin_bottom, gap_x, gap_y, panel_width, panel_height = (
        _atlas_geometry(
            page_width,
            page_height,
            HISTOGRAM_ATLAS_COLUMNS,
            HISTOGRAM_ATLAS_ROWS,
        )
    )
    page_count = math.ceil(len(records) / HISTOGRAM_PANELS_PER_PAGE)

    for page_index, page_start in enumerate(
        range(0, len(records), HISTOGRAM_PANELS_PER_PAGE), start=1
    ):
        _start_atlas_page(
            pdf,
            page_width,
            page_height,
            "Annual IRPF direct-frequency histograms",
            "Bar-end values report bracket frequencies; decimals indicate derived or extrapolated estimates.",
            page_index,
            page_count,
        )
        for offset, record in enumerate(
            records[page_start : page_start + HISTOGRAM_PANELS_PER_PAGE]
        ):
            row = offset // HISTOGRAM_ATLAS_COLUMNS
            column = offset % HISTOGRAM_ATLAS_COLUMNS
            x = margin_x + column * (panel_width + gap_x)
            y = page_height - margin_top - (row + 1) * panel_height - row * gap_y
            point = record.point
            source_parts: list[str] = []
            if point.printed_page:
                source_parts.append(f"Source page: {point.printed_page}")
            elif point.pdf_page:
                source_parts.append(f"Source PDF page: {point.pdf_page}")
            compact_histogram = replace(
                record.histogram,
                title=(
                    f"{point.calendar_year} | "
                    f"{CONCEPT_STYLES[point.income_concept]['label']} | "
                    f"{_scope_abbreviation(point.geographic_scope)}"
                ),
                subtitle=" | ".join(source_parts),
            )
            draw_horizontal_histogram_panel(
                pdf,
                compact_histogram,
                reference_numbers[point.calendar_year],
                x,
                y,
                panel_width,
                panel_height,
            )
        pdf.showPage()
    pdf.setTitle("Annual IRPF direct-frequency histograms")
    pdf.setAuthor("Bruno Freitas Lima")
    pdf.setSubject("Selected annual grouped Brazilian personal income tax distributions")
    pdf.save()
    return page_count


def _scope_label(scope: str) -> str:
    return {
        "Brazil (geographically extrapolated)": "Brazil estimate",
        "Distrito Federal": "Federal District",
    }.get(scope, scope)


def _scope_abbreviation(scope: str) -> str:
    return {
        "Brazil": "BR",
        "Brazil (geographically extrapolated)": "BR est.",
        "Distrito Federal": "DF",
        "Guanabara": "GB",
    }.get(scope, scope[:8])


def draw_lorenz_indices_panel(
    pdf: canvas.Canvas,
    record: AtlasRecord,
    panel_number: int,
    x: float,
    y: float,
    width: float,
    height: float,
    interpolated: bool = False,
) -> None:
    point = record.point
    indices = record.cubic_indices if interpolated else point.grouped_indices
    curve_samples = (
        record.cubic_curve.samples(samples_per_segment=48)
        if interpolated
        else record.lorenz_samples
    )
    concept = str(CONCEPT_STYLES[point.income_concept]["label"])
    title = f"{point.calendar_year} | {concept} | {_scope_label(point.geographic_scope)} [{panel_number}]"
    source = textwrap.shorten(ascii_text(point.source_citation), width=72, placeholder="...")

    pdf.setFillColorRGB(0.10, 0.12, 0.14)
    pdf.setFont("Helvetica-Bold", 7.5)
    pdf.drawString(x, y + height - 10, title[:74])
    pdf.setFillColorRGB(0.34, 0.37, 0.40)
    pdf.setFont("Helvetica", 4.9)
    pdf.drawString(x, y + height - 19, source)

    left = x + 28
    right = x + width - 8
    bottom = y + (48 if interpolated else 42)
    top = y + height - 34
    side = min(right - left, top - bottom)
    left += ((right - left) - side) / 2
    right = left + side
    bottom += ((top - bottom) - side) / 2
    top = bottom + side

    def x_pos(value: float) -> float:
        return linear_scale(value, 0.0, 1.0, left, right)

    def y_pos(value: float) -> float:
        return linear_scale(value, 0.0, 1.0, bottom, top)

    area_a_color = (0.98, 0.87, 0.47)
    area_b_color = (0.60, 0.80, 0.62)

    area_b_path = pdf.beginPath()
    area_b_path.moveTo(x_pos(0.0), y_pos(0.0))
    for population_share, income_share in curve_samples:
        area_b_path.lineTo(x_pos(population_share), y_pos(income_share))
    area_b_path.lineTo(x_pos(1.0), y_pos(0.0))
    area_b_path.close()
    pdf.setFillColorRGB(*area_b_color)
    pdf.drawPath(area_b_path, stroke=0, fill=1)

    area_a_path = pdf.beginPath()
    area_a_path.moveTo(x_pos(0.0), y_pos(0.0))
    area_a_path.lineTo(x_pos(1.0), y_pos(1.0))
    for population_share, income_share in reversed(curve_samples):
        area_a_path.lineTo(x_pos(population_share), y_pos(income_share))
    area_a_path.close()
    pdf.setFillColorRGB(*area_a_color)
    pdf.drawPath(area_a_path, stroke=0, fill=1)

    pdf.setLineWidth(0.35)
    pdf.setFont("Helvetica", 5.0)
    for tick in (0.0, 0.25, 0.50, 0.75, 1.0):
        tick_x = x_pos(tick)
        tick_y = y_pos(tick)
        pdf.setStrokeColorRGB(0.86, 0.88, 0.90)
        pdf.line(tick_x, bottom, tick_x, top)
        pdf.line(left, tick_y, right, tick_y)
        pdf.setFillColorRGB(0.30, 0.33, 0.36)
        pdf.drawCentredString(tick_x, bottom - 7, f"{100 * tick:.0f}")
        pdf.drawRightString(left - 3, tick_y - 2, f"{100 * tick:.0f}")

    pdf.setStrokeColorRGB(0.50, 0.54, 0.57)
    pdf.rect(left, bottom, side, side, stroke=1, fill=0)
    pdf.setDash(3, 2)
    pdf.line(left, bottom, right, top)
    pdf.setDash(1, 2)
    pdf.setStrokeColorRGB(0.70, 0.48, 0.35)
    pdf.line(left, top, right, bottom)
    pdf.setDash()

    pdf.setStrokeColorRGB(0.18, 0.44, 0.62)
    pdf.setLineWidth(1.15)
    for index in range(1, len(curve_samples)):
        left_sample = curve_samples[index - 1]
        right_sample = curve_samples[index]
        pdf.line(
            x_pos(left_sample[0]),
            y_pos(left_sample[1]),
            x_pos(right_sample[0]),
            y_pos(right_sample[1]),
        )
    pdf.setFillColorRGB(0.18, 0.44, 0.62)
    point_radius = 0.85 if interpolated else 1.15
    for population_share, income_share in record.lorenz_samples:
        pdf.circle(x_pos(population_share), y_pos(income_share), point_radius, stroke=0, fill=1)

    if interpolated:
        pietra_population, pietra_income, _pietra = record.cubic_pietra_point
    else:
        pietra_population, pietra_income = max(
            record.lorenz_samples,
            key=lambda sample: sample[0] - sample[1],
        )
    pdf.setStrokeColorRGB(0.42, 0.24, 0.58)
    pdf.setLineWidth(1.0)
    pdf.line(
        x_pos(pietra_population),
        y_pos(pietra_income),
        x_pos(pietra_population),
        y_pos(pietra_population),
    )

    kolkata = indices.kolkata
    kolkata_x = x_pos(kolkata)
    kolkata_y = y_pos(1.0 - kolkata)
    pdf.setStrokeColorRGB(0.86, 0.16, 0.13)
    pdf.setFillColorRGB(0.86, 0.16, 0.13)
    pdf.setLineWidth(0.65)
    pdf.setDash(1.2, 1.4)
    pdf.line(kolkata_x, bottom, kolkata_x, kolkata_y)
    pdf.line(left, kolkata_y, kolkata_x, kolkata_y)
    pdf.setDash()
    pdf.setFont("Helvetica-Bold", 4.8)
    pdf.drawString(kolkata_x + 2.0, bottom + 2.5, "k")
    pdf.drawString(left + 2.0, kolkata_y + 2.5, "100-k")
    pdf.setFillColorRGB(0.75, 0.35, 0.16)
    pdf.circle(kolkata_x, kolkata_y, 2.3, stroke=0, fill=1)

    displayed_zanardi = 0.0 if abs(indices.zanardi) < 0.0005 else indices.zanardi
    metrics_width = min(62.0, side * 0.48)
    metrics_height = 22.0
    metrics_left = left + 4.0
    metrics_bottom = top - metrics_height - 4.0
    pdf.setFillColorRGB(1.0, 1.0, 1.0)
    pdf.setStrokeColorRGB(0.46, 0.50, 0.53)
    pdf.setLineWidth(0.4)
    pdf.roundRect(
        metrics_left,
        metrics_bottom,
        metrics_width,
        metrics_height,
        1.8,
        stroke=1,
        fill=1,
    )
    pdf.setFillColorRGB(0.12, 0.14, 0.16)
    pdf.setFont("Helvetica-Bold", 4.8)
    pdf.drawString(
        metrics_left + 4.0,
        metrics_bottom + 13.2,
        f"G={indices.gini:.3f}  k={100 * indices.kolkata:.1f}%",
    )
    pdf.drawString(
        metrics_left + 4.0,
        metrics_bottom + 5.2,
        f"P={100 * indices.pietra:.1f}%  Z={displayed_zanardi:.3f}",
    )

    legend_width = min(42.0, side * 0.35)
    legend_height = 22.0
    legend_left = right - legend_width - 4.0
    legend_bottom = top - legend_height - 4.0
    pdf.setFillColorRGB(1.0, 1.0, 1.0)
    pdf.setStrokeColorRGB(0.46, 0.50, 0.53)
    pdf.roundRect(
        legend_left,
        legend_bottom,
        legend_width,
        legend_height,
        1.8,
        stroke=1,
        fill=1,
    )
    swatch_size = 5.5
    first_x = legend_left + 4.0
    pdf.setFillColorRGB(*area_a_color)
    pdf.rect(first_x, legend_bottom + 13.0, swatch_size, swatch_size, stroke=0, fill=1)
    pdf.setFillColorRGB(*area_b_color)
    pdf.rect(first_x, legend_bottom + 4.0, swatch_size, swatch_size, stroke=0, fill=1)
    pdf.setFillColorRGB(0.12, 0.14, 0.16)
    pdf.setFont("Helvetica-Bold", 5.0)
    pdf.drawString(first_x + 7.5, legend_bottom + 13.8, "Area A")
    pdf.drawString(first_x + 7.5, legend_bottom + 4.8, "Area B")

    pdf.setFillColorRGB(0.16, 0.18, 0.20)
    pdf.setFont("Helvetica", 5.7)
    pdf.drawCentredString(
        left + side / 2,
        y + (30 if interpolated else 24),
        "Cumulative population share (%)",
    )
    pdf.saveState()
    pdf.translate(x + 7, bottom + side / 2)
    pdf.rotate(90)
    pdf.drawCentredString(0, 0, "Cumulative income share (%)")
    pdf.restoreState()

def write_lorenz_atlas(
    path: Path,
    records: list[AtlasRecord],
    interpolated: bool = False,
) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    page_width, page_height = A4
    margin_x, margin_top, _margin_bottom, gap_x, gap_y, panel_width, panel_height = (
        _atlas_geometry(page_width, page_height)
    )
    page_count = math.ceil(len(records) / PANELS_PER_PAGE)
    title = (
        "Annual IRPF interpolated Lorenz curves and inequality indices"
        if interpolated
        else "Annual IRPF Lorenz curves and inequality indices"
    )
    subtitle = (
        "Yellow: area A; green: area B; blue: cubic Lorenz; purple: Pietra; red guides and orange point: Kolkata."
        if interpolated
        else "Yellow: area A; green: area B; blue: grouped Lorenz; purple: Pietra; red guides and orange point: Kolkata."
    )

    for page_index, page_start in enumerate(range(0, len(records), PANELS_PER_PAGE), start=1):
        _start_atlas_page(
            pdf,
            page_width,
            page_height,
            title,
            subtitle,
            page_index,
            page_count,
        )
        for offset, record in enumerate(records[page_start : page_start + PANELS_PER_PAGE]):
            row = offset // ATLAS_COLUMNS
            column = offset % ATLAS_COLUMNS
            x = margin_x + column * (panel_width + gap_x)
            y = page_height - margin_top - (row + 1) * panel_height - row * gap_y
            draw_lorenz_indices_panel(
                pdf,
                record,
                page_start + offset + 1,
                x,
                y,
                panel_width,
                panel_height,
                interpolated=interpolated,
            )
        pdf.showPage()
    pdf.setTitle(title)
    pdf.setAuthor("Bruno Freitas Lima")
    pdf.setSubject(
        "Convex cubic sensitivity estimates by calendar year"
        if interpolated
        else "Grouped Gini, Kolkata, Pietra, and Zanardi estimates by calendar year"
    )
    pdf.save()
    return page_count


def largest_pietra_difference_record(records: list[AtlasRecord]) -> AtlasRecord:
    if not records:
        raise ValueError("At least one annual record is required.")
    return max(
        records,
        key=lambda record: (
            record.cubic_indices.pietra - record.point.grouped_indices.pietra
        ),
    )


def write_pietra_interpolation_example(
    pdf_path: Path,
    svg_path: Path,
    records: list[AtlasRecord],
) -> dict[str, int | float]:
    record = largest_pietra_difference_record(records)
    linear_pietra = record.point.grouped_indices.pietra
    cubic_pietra = record.cubic_indices.pietra
    difference = cubic_pietra - linear_pietra

    linear_population, linear_income = max(
        record.lorenz_samples,
        key=lambda sample: sample[0] - sample[1],
    )
    cubic_population, cubic_income, _cubic_gap = record.cubic_pietra_point
    cubic_samples = record.cubic_curve.samples(samples_per_segment=64)

    with plt.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 12,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "legend.fontsize": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.hashsalt": "irpf-pietra-interpolation-example",
        }
    ):
        fig, axes = plt.subplots(1, 2, figsize=(9.8, 5.8), sharex=True, sharey=True)
        panel_data = (
            (
                axes[0],
                record.lorenz_samples,
                linear_population,
                linear_income,
                "A. Piecewise-linear estimate",
                f"P = {100 * linear_pietra:.2f}%",
            ),
            (
                axes[1],
                cubic_samples,
                cubic_population,
                cubic_income,
                "B. Convex piecewise-cubic estimate",
                f"P = {100 * cubic_pietra:.2f}%  ({100 * difference:+.2f} pp)",
            ),
        )
        for ax, samples, pietra_population, pietra_income, title, annotation in panel_data:
            populations = [100 * population for population, _income in samples]
            incomes = [100 * income for _population, income in samples]
            knots_x = [100 * population for population, _income in record.lorenz_samples]
            knots_y = [100 * income for _population, income in record.lorenz_samples]

            ax.fill_between(populations, 0, incomes, color="#9CCC9F", alpha=0.95, zorder=0.4)
            ax.fill_between(populations, incomes, populations, color="#F6D86B", alpha=0.95, zorder=0.5)
            ax.plot([0, 100], [0, 100], color="#777F86", linestyle=(0, (4, 3)), linewidth=1.2)
            ax.plot(populations, incomes, color="#2F6F9F", linewidth=2.2)
            ax.scatter(
                knots_x,
                knots_y,
                s=24,
                color="#2F6F9F",
                edgecolor="white",
                linewidth=0.6,
                zorder=3,
            )
            ax.vlines(
                100 * pietra_population,
                100 * pietra_income,
                100 * pietra_population,
                color="#6B3D91",
                linewidth=2.4,
                zorder=2,
            )
            ax.set_xlim(0, 100)
            ax.set_ylim(0, 100)
            ax.set_aspect("equal", adjustable="box")
            ax.set_xticks((0, 25, 50, 75, 100))
            ax.set_yticks((0, 25, 50, 75, 100))
            ax.grid(color="#D8DEE3", linewidth=0.7, linestyle=(0, (2, 3)))
            ax.set_axisbelow(True)
            ax.set_title(title, loc="left", fontweight="bold", pad=9)
            ax.text(
                4,
                94,
                annotation,
                ha="left",
                va="top",
                fontsize=11,
                fontweight="bold",
                bbox={"facecolor": "white", "edgecolor": "#C7CDD2", "pad": 4.0},
            )
            ax.set_xlabel("Cumulative population share (%)")
        axes[0].set_ylabel("Cumulative income share (%)")

        legend_handles = [
            Patch(facecolor="#F6D86B", edgecolor="none", label="Area A"),
            Patch(facecolor="#9CCC9F", edgecolor="none", label="Area B"),
            Line2D([0], [0], color="#2F6F9F", linewidth=2.2, label="Lorenz curve"),
            Line2D(
                [0],
                [0],
                color="#2F6F9F",
                marker="o",
                linestyle="None",
                markeredgecolor="white",
                label="Published cumulative knots",
            ),
            Line2D(
                [0],
                [0],
                color="#777F86",
                linestyle=(0, (4, 3)),
                linewidth=1.2,
                label="Equality line",
            ),
            Line2D([0], [0], color="#6B3D91", linewidth=2.4, label="Pietra distance"),
        ]
        fig.legend(
            handles=legend_handles,
            loc="lower center",
            ncol=3,
            frameon=False,
            bbox_to_anchor=(0.5, 0.005),
        )
        fig.suptitle(
            f"Largest Pietra interpolation difference: calendar year {record.point.calendar_year}",
            x=0.08,
            y=0.985,
            ha="left",
            fontsize=17,
            fontweight="bold",
        )
        fig.subplots_adjust(left=0.08, right=0.985, bottom=0.22, top=0.86, wspace=0.17)

        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(
            pdf_path,
            bbox_inches="tight",
            metadata={
                "Title": "Largest Pietra interpolation difference",
                "Author": "Bruno Freitas Lima",
                "Creator": "build_irpf_publication_atlases.py",
                "CreationDate": None,
            },
        )
        fig.savefig(
            svg_path,
            bbox_inches="tight",
            metadata={
                "Title": "Largest Pietra interpolation difference",
                "Creator": "build_irpf_publication_atlases.py",
                "Date": None,
            },
        )
        plt.close(fig)

    return {
        "year": record.point.calendar_year,
        "linear_pietra_percent": 100 * linear_pietra,
        "cubic_pietra_percent": 100 * cubic_pietra,
        "difference_pp": 100 * difference,
    }


def _contiguous_segments(frame: pd.DataFrame) -> list[pd.DataFrame]:
    segments: list[pd.DataFrame] = []
    for (_concept, _scope), group in frame.groupby(
        ["income_concept", "geographic_scope"],
        sort=False,
    ):
        group = group.sort_values("calendar_year")
        start = 0
        years = group["calendar_year"].tolist()
        for index in range(1, len(group)):
            if years[index] != years[index - 1] + 1:
                segments.append(group.iloc[start:index])
                start = index
        segments.append(group.iloc[start:])
    return segments


def write_indices_figure(
    csv_path: Path = DEFAULT_INEQUALITY_CSV,
    pdf_paths: tuple[Path, Path] = DEFAULT_INDICES_PDF_PATHS,
    svg_paths: tuple[Path, Path] = DEFAULT_INDICES_SVG_PATHS,
) -> None:
    frame = pd.read_csv(csv_path, sep=";")
    frame["calendar_year"] = pd.to_numeric(frame["calendar_year"], errors="raise").astype(int)
    metrics = (
        ("gini_grouped_trapezoid", "Gini coefficient, $G$", 1.0, None),
        ("zanardi_grouped_piecewise_linear", "Zanardi asymmetry index, $Z$", 1.0, None),
        ("kolkata_grouped_piecewise_linear", "Kolkata coordinate, $k$", 100.0, "percent"),
        ("pietra_grouped_piecewise_linear", "Pietra index, $P$", 100.0, "percent"),
    )

    with plt.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": 14,
            "axes.titlesize": 17,
            "axes.labelsize": 15,
            "xtick.labelsize": 11,
            "ytick.labelsize": 12,
            "legend.fontsize": 14,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.hashsalt": "irpf-publication-indices",
        }
    ):
        handles = []
        for concept in ("net_income", "gross_income", "taxable_income", "total_income"):
            style = BRAZIL_CONCEPT_STYLES[concept]
            handles.append(
                Line2D(
                    [0],
                    [0],
                    color=str(style["color"]),
                    linestyle=style["linestyle"],
                    marker=str(style["marker"]),
                    markerfacecolor=(
                        BRAZIL_YELLOW
                        if concept in {"gross_income", "total_income"}
                        else BRAZIL_GREEN
                    ),
                    markeredgecolor=BRAZIL_BLUE,
                    markeredgewidth=0.45,
                    linewidth=2.1,
                    markersize=5.8,
                    label=str(CONCEPT_STYLES[concept]["label"]),
                )
            )
        metric_groups = (
            (metrics[:2], "Gini and Zanardi indices"),
            (metrics[2:], "Kolkata and Pietra indices"),
        )
        for page_number, ((page_metrics, page_title), pdf_path, svg_path) in enumerate(
            zip(metric_groups, pdf_paths, svg_paths),
            start=1,
        ):
            fig, axes = plt.subplots(2, 1, figsize=(12.5, 9.0), sharex=True)
            for ax, (column, title, multiplier, formatter) in zip(axes, page_metrics):
                ax.set_xlim(1925, 2030)
                ax.xaxis.set_major_locator(MultipleLocator(5))
                ax.xaxis.set_minor_locator(MultipleLocator(1))
                ax.grid(
                    which="major",
                    color="#C5CDD4",
                    linewidth=0.7,
                    linestyle=(0, (2, 3)),
                )
                ax.grid(
                    which="minor",
                    color="#E3E7EA",
                    linewidth=0.35,
                    linestyle=(0, (1, 5)),
                )
                ax.set_axisbelow(True)
                for segment in _contiguous_segments(frame):
                    concept = str(segment.iloc[0]["income_concept"])
                    style = BRAZIL_CONCEPT_STYLES[concept]
                    ax.plot(
                        segment["calendar_year"],
                        pd.to_numeric(segment[column], errors="raise") * multiplier,
                        color=str(style["color"]),
                        linestyle=style["linestyle"],
                        marker=str(style["marker"]),
                        markerfacecolor=(
                            BRAZIL_YELLOW
                            if concept in {"gross_income", "total_income"}
                            else BRAZIL_GREEN
                        ),
                        markeredgecolor=BRAZIL_BLUE,
                        markeredgewidth=0.45,
                        linewidth=2.1,
                        markersize=5.2,
                    )
                ax.set_title(title, loc="left", fontweight="bold")
                ax.set_xlabel("Calendar year")
                ax.set_ylabel("Percent" if formatter == "percent" else "Index value")
                if formatter == "percent":
                    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
                ax.tick_params(axis="x", rotation=45, labelbottom=True)

            fig.legend(
                handles=handles,
                loc="lower center",
                ncol=4,
                frameon=True,
                facecolor="white",
                edgecolor="#C1C8CE",
                bbox_to_anchor=(0.5, 0.0),
                borderaxespad=0.0,
            )
            fig.suptitle(
                f"Annual grouped IRPF inequality indices: {page_title}",
                x=0.07,
                y=0.985,
                ha="left",
                fontsize=23,
                fontweight="bold",
            )
            fig.text(
                0.07,
                0.947,
                "Lines connect only consecutive years with unchanged income concept and geographic scope.",
                ha="left",
                va="top",
                fontsize=14,
                color="#4B535A",
            )
            fig.subplots_adjust(
                left=0.08,
                right=0.985,
                bottom=0.15,
                top=0.88,
                hspace=0.43,
            )
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(
                pdf_path,
                bbox_inches="tight",
                metadata={
                    "Title": f"Annual grouped IRPF inequality indices, part {page_number}",
                    "Author": "Bruno Freitas Lima",
                    "Creator": "build_irpf_publication_atlases.py",
                    "CreationDate": None,
                },
            )
            fig.savefig(
                svg_path,
                bbox_inches="tight",
                metadata={
                    "Title": f"Annual grouped IRPF inequality indices, part {page_number}",
                    "Creator": "build_irpf_publication_atlases.py",
                    "Date": None,
                },
            )
            plt.close(fig)


def piecewise_linear_lorenz_value(
    samples: list[tuple[float, float]],
    population_share: float,
) -> float:
    population_share = max(0.0, min(1.0, float(population_share)))
    for (left_population, left_income), (right_population, right_income) in zip(
        samples,
        samples[1:],
    ):
        if population_share <= right_population + 1e-12:
            width = right_population - left_population
            if width <= 0:
                return right_income
            weight = (population_share - left_population) / width
            return left_income + weight * (right_income - left_income)
    return 1.0


def build_income_strata_rows(records: list[AtlasRecord]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for record in records:
        linear_value = lambda share: piecewise_linear_lorenz_value(  # noqa: E731
            record.lorenz_samples,
            share,
        )
        cubic_value = record.cubic_curve.value
        row: dict[str, object] = {
            "calendar_year": record.point.calendar_year,
            "geographic_scope": record.point.geographic_scope,
            "income_concept": record.point.income_concept,
            "source_table_id": record.point.source_table_id,
            "linear_method": "piecewise_linear_between_grouped_lorenz_knots",
            "cubic_method": record.cubic_curve.method,
            "source_citation": record.point.source_citation,
            "pdf_page": record.point.pdf_page,
            "printed_page": record.point.printed_page,
        }
        for suffix, evaluator in (("linear", linear_value), ("cubic", cubic_value)):
            row[f"bottom_50_{suffix}_percent"] = 100.0 * evaluator(0.50)
            row[f"top_10_{suffix}_percent"] = 100.0 * (1.0 - evaluator(0.90))
            row[f"top_1_{suffix}_percent"] = 100.0 * (1.0 - evaluator(0.99))
            row[f"top_0_1_{suffix}_percent"] = 100.0 * (1.0 - evaluator(0.999))
        rows.append(row)
    return rows


def write_income_strata_table(
    path: Path,
    rows: list[dict[str, object]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "calendar_year",
        "geographic_scope",
        "income_concept",
        "source_table_id",
        "bottom_50_linear_percent",
        "bottom_50_cubic_percent",
        "top_10_linear_percent",
        "top_10_cubic_percent",
        "top_1_linear_percent",
        "top_1_cubic_percent",
        "top_0_1_linear_percent",
        "top_0_1_cubic_percent",
        "linear_method",
        "cubic_method",
        "source_citation",
        "pdf_page",
        "printed_page",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            output = dict(row)
            for field in fieldnames:
                if field.endswith("_percent"):
                    output[field] = f"{float(row[field]):.8f}"
            writer.writerow(output)


def write_income_strata_figure(
    rows: list[dict[str, object]],
    pdf_path: Path = DEFAULT_STRATA_FIGURE,
    svg_path: Path = DEFAULT_STRATA_SVG,
) -> None:
    frame = pd.DataFrame(rows)
    frame["calendar_year"] = pd.to_numeric(
        frame["calendar_year"], errors="raise"
    ).astype(int)
    strata = (
        ("top_10_cubic_percent", "Top 10%", BRAZIL_GREEN, "-", "o"),
        (
            "top_1_cubic_percent",
            "Top 1%",
            BRAZIL_DARK_YELLOW,
            (0, (6, 2.5)),
            "s",
        ),
        (
            "top_0_1_cubic_percent",
            "Top 0.1%",
            BRAZIL_BLUE,
            (0, (6, 2, 1.5, 2)),
            "D",
        ),
        (
            "bottom_50_cubic_percent",
            "Bottom 50%",
            BRAZIL_LIGHT_GREEN,
            (0, (1.5, 2.2)),
            "^",
        ),
    )

    with plt.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": 13,
            "axes.titlesize": 16,
            "axes.labelsize": 14,
            "xtick.labelsize": 11,
            "ytick.labelsize": 11,
            "legend.fontsize": 12,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.hashsalt": "irpf-income-strata-series",
        }
    ):
        fig, ax = plt.subplots(figsize=(12.5, 7.2))
        for segment in _contiguous_segments(frame):
            for column, _label, color, linestyle, marker in strata:
                ax.plot(
                    segment["calendar_year"],
                    pd.to_numeric(segment[column], errors="raise"),
                    color=color,
                    linestyle=linestyle,
                    marker=marker,
                    markerfacecolor=(
                        BRAZIL_YELLOW if color == BRAZIL_DARK_YELLOW else color
                    ),
                    markeredgecolor=BRAZIL_BLUE,
                    markeredgewidth=0.45,
                    linewidth=2.0,
                    markersize=5.0,
                )

        ax.set_xlim(1925, 2030)
        maximum = max(float(frame[column].max()) for column, *_rest in strata)
        ax.set_ylim(0, math.ceil((maximum + 4.0) / 5.0) * 5.0)
        ax.xaxis.set_major_locator(MultipleLocator(5))
        ax.xaxis.set_minor_locator(MultipleLocator(1))
        ax.yaxis.set_major_locator(MultipleLocator(10))
        ax.yaxis.set_minor_locator(MultipleLocator(5))
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        ax.grid(which="major", color="#C5CDD4", linewidth=0.7, linestyle=(0, (2, 3)))
        ax.grid(which="minor", color="#E3E7EA", linewidth=0.35, linestyle=(0, (1, 5)))
        ax.set_axisbelow(True)
        ax.set_xlabel("Calendar year")
        ax.set_ylabel("Estimated income share (%)")
        ax.tick_params(axis="x", rotation=45)

        handles = [
            Line2D(
                [0],
                [0],
                color=color,
                linestyle=linestyle,
                marker=marker,
                markerfacecolor=(BRAZIL_YELLOW if color == BRAZIL_DARK_YELLOW else color),
                markeredgecolor=BRAZIL_BLUE,
                markeredgewidth=0.45,
                linewidth=2.0,
                markersize=5.8,
                label=label,
            )
            for _column, label, color, linestyle, marker in strata
        ]
        fig.legend(
            handles=handles,
            loc="lower center",
            ncol=4,
            frameon=True,
            facecolor="white",
            edgecolor="#C1C8CE",
            bbox_to_anchor=(0.5, 0.015),
        )
        fig.suptitle(
            "Estimated income shares within grouped IRPF distributions",
            x=0.075,
            y=0.985,
            ha="left",
            fontsize=22,
            fontweight="bold",
        )
        fig.text(
            0.075,
            0.94,
            (
                "Convex piecewise-cubic Lorenz interpolation; lines break at changes in income concept "
                "or geographic scope."
            ),
            ha="left",
            va="top",
            fontsize=13,
            color="#4B535A",
        )
        fig.text(
            0.075,
            0.905,
            "Derived estimates, not source-published shares; the top 0.1% is most sensitive to interpolation.",
            ha="left",
            va="top",
            fontsize=11.5,
            color="#4B535A",
        )
        fig.subplots_adjust(left=0.08, right=0.985, bottom=0.19, top=0.86)
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(
            pdf_path,
            bbox_inches="tight",
            metadata={
                "Title": "Estimated income shares within grouped IRPF distributions",
                "Author": "Bruno Freitas Lima",
                "Creator": "build_irpf_publication_atlases.py",
                "CreationDate": None,
            },
        )
        fig.savefig(
            svg_path,
            bbox_inches="tight",
            metadata={
                "Title": "Estimated income shares within grouped IRPF distributions",
                "Creator": "build_irpf_publication_atlases.py",
                "Date": None,
            },
        )
        plt.close(fig)


def write_manifest(path: Path, records: list[AtlasRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "panel_number",
        "calendar_year",
        "geographic_scope",
        "income_concept",
        "source_table_id",
        "histogram_page",
        "interpolated_lorenz_page",
        "gini_linear",
        "gini_cubic",
        "kolkata_linear_percent",
        "kolkata_cubic_percent",
        "pietra_linear_percent",
        "pietra_cubic_percent",
        "pietra_difference_cubic_minus_linear_pp",
        "zanardi_linear",
        "zanardi_cubic",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for panel_number, record in enumerate(records, start=1):
            indices = record.point.grouped_indices
            cubic = record.cubic_indices
            writer.writerow(
                {
                    "panel_number": panel_number,
                    "calendar_year": record.point.calendar_year,
                    "geographic_scope": record.point.geographic_scope,
                    "income_concept": record.point.income_concept,
                    "source_table_id": record.point.source_table_id,
                    "histogram_page": math.ceil(
                        panel_number / HISTOGRAM_PANELS_PER_PAGE
                    ),
                    "interpolated_lorenz_page": math.ceil(panel_number / PANELS_PER_PAGE),
                    "gini_linear": f"{indices.gini:.12f}",
                    "gini_cubic": f"{cubic.gini:.12f}",
                    "kolkata_linear_percent": f"{100 * indices.kolkata:.8f}",
                    "kolkata_cubic_percent": f"{100 * cubic.kolkata:.8f}",
                    "pietra_linear_percent": f"{100 * indices.pietra:.8f}",
                    "pietra_cubic_percent": f"{100 * cubic.pietra:.8f}",
                    "pietra_difference_cubic_minus_linear_pp": (
                        f"{100 * (cubic.pietra - indices.pietra):.8f}"
                    ),
                    "zanardi_linear": f"{indices.zanardi:.12f}",
                    "zanardi_cubic": f"{cubic.zanardi:.12f}",
                }
            )


def write_pietra_comparison(path: Path, records: list[AtlasRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "calendar_year",
        "geographic_scope",
        "income_concept",
        "source_table_id",
        "pietra_linear",
        "pietra_cubic",
        "difference_cubic_minus_linear",
        "pietra_population_share_cubic",
        "pietra_income_share_cubic",
        "interpolation_method",
        "validation_status",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for record in records:
            linear = record.point.grouped_indices.pietra
            cubic = record.cubic_indices.pietra
            population_share, income_share, _gap = record.cubic_pietra_point
            writer.writerow(
                {
                    "calendar_year": record.point.calendar_year,
                    "geographic_scope": record.point.geographic_scope,
                    "income_concept": record.point.income_concept,
                    "source_table_id": record.point.source_table_id,
                    "pietra_linear": f"{linear:.12f}",
                    "pietra_cubic": f"{cubic:.12f}",
                    "difference_cubic_minus_linear": f"{cubic - linear:.12f}",
                    "pietra_population_share_cubic": f"{population_share:.12f}",
                    "pietra_income_share_cubic": f"{income_share:.12f}",
                    "interpolation_method": record.cubic_curve.method,
                    "validation_status": "valid_monotone_convex_lorenz_curve",
                }
            )


def build_publication_atlases() -> dict[str, int | float]:
    records = build_selected_records()
    histogram_pages = write_histogram_atlas(DEFAULT_HISTOGRAM_ATLAS, records)
    example_stats = write_pietra_interpolation_example(
        DEFAULT_PIETRA_EXAMPLE,
        DEFAULT_PIETRA_EXAMPLE_SVG,
        records,
    )
    interpolated_lorenz_pages = write_lorenz_atlas(
        DEFAULT_INTERPOLATED_LORENZ_ATLAS,
        records,
        interpolated=True,
    )
    write_indices_figure()
    strata_rows = build_income_strata_rows(records)
    write_income_strata_table(DEFAULT_STRATA_TABLE, strata_rows)
    write_income_strata_figure(strata_rows)
    write_manifest(DEFAULT_ATLAS_MANIFEST, records)
    write_pietra_comparison(DEFAULT_PIETRA_COMPARISON, records)
    return {
        "annual_records": len(records),
        "histogram_pages": histogram_pages,
        "interpolated_lorenz_pages": interpolated_lorenz_pages,
        "income_strata_rows": len(strata_rows),
        "pietra_example_year": example_stats["year"],
        "pietra_example_difference_pp": example_stats["difference_pp"],
    }


def main() -> None:
    for key, value in build_publication_atlases().items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
