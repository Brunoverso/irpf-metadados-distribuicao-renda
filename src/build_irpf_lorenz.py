from __future__ import annotations

import argparse
import csv
import math
import textwrap
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfgen import canvas

from build_irpf_ccdfs import (
    FREQUENCY_FIELDS,
    ROOT,
    ascii_text,
    choose_bracket_label_field,
    choose_frequency_field,
    clean,
    draw_wrapped_pdf_text,
    english_scope,
    english_table_label,
    fallback_bracket_label,
    first_present,
    group_key,
    limited_ticks,
    linear_scale,
    number_or_none,
    read_csv,
    slugify,
    sort_key,
    svg_text,
    wrap_svg_text,
    write_csv,
)


DEFAULT_INPUT = ROOT / "data" / "trusted" / "irpf_distribution_brackets_analysis_net_income.csv"
DEFAULT_OUTPUT_DIR = ROOT / "assets" / "figures_analysis_trusted" / "lorenz"
DEFAULT_TABLES_DIR = ROOT / "assets" / "tables_analysis_trusted" / "lorenz"
DEFAULT_MANIFEST = DEFAULT_TABLES_DIR / "irpf_lorenz_manifest.csv"
DEFAULT_POINTS = DEFAULT_TABLES_DIR / "irpf_lorenz_points.csv"
DEFAULT_INTERPOLATED_POINTS = DEFAULT_TABLES_DIR / "irpf_lorenz_interpolated_points.csv"
DEFAULT_PDF = DEFAULT_OUTPUT_DIR / "irpf_distribution_lorenz_curves.pdf"

SVG_WIDTH = 1400
SVG_HEIGHT = 1400
PLOT_LEFT = 150
PLOT_RIGHT = 90
PLOT_TOP = 180
PLOT_BOTTOM = 190
PDF_GRID_COLUMNS = 3
PDF_GRID_ROWS = 2
INTERPOLATION_METHOD = "shape_preserving_piecewise_cubic_pchip_style"
INTERPOLATION_METHOD_LABEL = "shape-preserving piecewise cubic (PCHIP-style)"
INTERPOLATION_SAMPLES_PER_INTERVAL = 24
INTERPOLATION_TOLERANCE = 1e-9

INCOME_FIELDS = [
    ("estimated_brazil_net_income_total", "Estimated net income total"),
    ("net_income_total_cr_thousand", "Net income total"),
    ("renda_liquida_total_cr_mil", "Net income total"),
    ("renda_liquida_declarada_cr_mil", "Declared net income"),
    ("renda_liquida_cr_mil", "Net income"),
    ("renda_liquida_mil", "Net income"),
    ("renda_liquida_ncr_mil", "Net income"),
    ("renda_liquida_ncr", "Net income"),
]

MANIFEST_FIELDS = [
    "lorenz_id",
    "status",
    "calendar_year",
    "tax_return_year",
    "source_table_id",
    "geographic_scope",
    "source_block",
    "row_count",
    "point_count",
    "frequency_field",
    "frequency_label",
    "income_field",
    "income_label",
    "gini_grouped",
    "interpolation_method",
    "interpolated_point_count",
    "interpolation_status",
    "endnote_number",
    "figure_svg",
    "figure_pdf",
    "points_csv",
    "interpolated_points_csv",
    "source_citation",
    "pdf_page",
    "printed_page",
    "table_label",
    "note",
]

INTERPOLATED_POINT_FIELDS = [
    "lorenz_id",
    "calendar_year",
    "tax_return_year",
    "source_table_id",
    "geographic_scope",
    "source_block",
    "interpolation_method",
    "sample_order",
    "segment_index",
    "cumulative_population_share",
    "cumulative_income_share",
]

POINT_FIELDS = [
    "lorenz_id",
    "calendar_year",
    "tax_return_year",
    "source_table_id",
    "geographic_scope",
    "source_block",
    "source_row_number",
    "bracket_order",
    "bracket_label",
    "frequency_field",
    "frequency_count",
    "income_field",
    "income_value",
    "cumulative_count",
    "total_count",
    "cumulative_income",
    "total_income",
    "cumulative_population_share",
    "cumulative_income_share",
    "point_type",
]


@dataclass
class LorenzPoint:
    source_row_number: str
    bracket_order: float
    bracket_label: str
    frequency_count: float
    income_value: float
    cumulative_count: float
    total_count: float
    cumulative_income: float
    total_income: float
    population_share: float
    income_share: float
    point_type: str


@dataclass
class LorenzSpec:
    lorenz_id: str
    calendar_year: str
    tax_return_year: str
    source_table_id: str
    geographic_scope: str
    source_block: str
    frequency_field: str
    frequency_label: str
    income_field: str
    income_label: str
    gini_grouped: float
    title: str
    subtitle: str
    note: str
    fonte: str
    pagina_pdf: str
    pagina_impressa: str
    quadro: str
    points: list[LorenzPoint]
    interpolated_points: list[tuple[int, int, float, float]]
    interpolation_status: str
    svg_path: Path


def centered_square_bounds(
    left: float,
    lower: float,
    right: float,
    upper: float,
) -> tuple[float, float, float, float]:
    """Return the largest centered square inside the supplied bounds."""
    size = min(right - left, upper - lower)
    square_left = left + (right - left - size) / 2.0
    square_lower = lower + (upper - lower - size) / 2.0
    return square_left, square_lower, square_left + size, square_lower + size


def format_share_axis(value: float) -> str:
    return f"{value * 100:.0f}%"


def format_share_text(value: float) -> str:
    return f"{value * 100:.2f}%"


def format_decimal(value: float) -> str:
    return f"{value:.3f}"


def format_number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def choose_income_field(rows: list[dict[str, str]]) -> tuple[str, str] | None:
    minimum = max(3, math.ceil(len(rows) * 0.75))
    for field, label in INCOME_FIELDS:
        values = [number_or_none(row.get(field)) for row in rows]
        usable = [value for value in values if value is not None and value >= 0]
        if len(usable) >= minimum:
            return field, label
    return None


def gini_from_lorenz(points: list[LorenzPoint]) -> float:
    area_twice = 0.0
    previous_x = 0.0
    previous_y = 0.0
    for point in points[1:]:
        area_twice += (point.income_share + previous_y) * (point.population_share - previous_x)
        previous_x = point.population_share
        previous_y = point.income_share
    return max(0.0, min(1.0, 1.0 - area_twice))


def same_sign(left: float, right: float) -> bool:
    return (left < 0 and right < 0) or (left > 0 and right > 0)


def one_sided_pchip_slope(h0: float, h1: float, delta0: float, delta1: float) -> float:
    slope = ((2 * h0 + h1) * delta0 - h0 * delta1) / (h0 + h1)
    if not same_sign(slope, delta0):
        return 0.0
    if not same_sign(delta0, delta1) and abs(slope) > abs(3 * delta0):
        return 3 * delta0
    return slope


def unique_lorenz_xy(points: list[LorenzPoint]) -> list[tuple[float, float]]:
    xy: list[tuple[float, float]] = []
    for point in points:
        x_value = point.population_share
        y_value = point.income_share
        if xy and abs(x_value - xy[-1][0]) <= INTERPOLATION_TOLERANCE:
            xy[-1] = (x_value, max(xy[-1][1], y_value))
        else:
            xy.append((x_value, y_value))
    return xy


def pchip_derivatives(x_values: list[float], y_values: list[float]) -> list[float]:
    count = len(x_values)
    if count == 2:
        slope = (y_values[1] - y_values[0]) / (x_values[1] - x_values[0])
        return [slope, slope]

    h_values = [x_values[index + 1] - x_values[index] for index in range(count - 1)]
    slopes = [
        (y_values[index + 1] - y_values[index]) / h_values[index]
        for index in range(count - 1)
    ]
    derivatives = [0.0] * count
    derivatives[0] = one_sided_pchip_slope(h_values[0], h_values[1], slopes[0], slopes[1])
    derivatives[-1] = one_sided_pchip_slope(h_values[-1], h_values[-2], slopes[-1], slopes[-2])

    for index in range(1, count - 1):
        previous = slopes[index - 1]
        current = slopes[index]
        if previous == 0 or current == 0 or not same_sign(previous, current):
            derivatives[index] = 0.0
        else:
            w1 = 2 * h_values[index] + h_values[index - 1]
            w2 = h_values[index] + 2 * h_values[index - 1]
            derivatives[index] = (w1 + w2) / (w1 / previous + w2 / current)

    return derivatives


def shape_preserving_cubic_samples(
    points: list[LorenzPoint],
    samples_per_interval: int = INTERPOLATION_SAMPLES_PER_INTERVAL,
) -> list[tuple[int, int, float, float]]:
    xy = unique_lorenz_xy(points)
    if len(xy) < 2:
        return []
    x_values = [item[0] for item in xy]
    y_values = [item[1] for item in xy]
    derivatives = pchip_derivatives(x_values, y_values)

    samples: list[tuple[int, int, float, float]] = []
    sample_order = 0
    for segment_index in range(len(x_values) - 1):
        left_x = x_values[segment_index]
        right_x = x_values[segment_index + 1]
        left_y = y_values[segment_index]
        right_y = y_values[segment_index + 1]
        left_derivative = derivatives[segment_index]
        right_derivative = derivatives[segment_index + 1]
        width = right_x - left_x
        if width <= 0:
            continue

        for sample_index in range(samples_per_interval):
            t = sample_index / samples_per_interval
            h00 = 2 * t**3 - 3 * t**2 + 1
            h10 = t**3 - 2 * t**2 + t
            h01 = -2 * t**3 + 3 * t**2
            h11 = t**3 - t**2
            x_value = left_x + t * width
            y_value = (
                h00 * left_y
                + h10 * width * left_derivative
                + h01 * right_y
                + h11 * width * right_derivative
            )
            samples.append((sample_order, segment_index, x_value, y_value))
            sample_order += 1

    samples.append((sample_order, len(x_values) - 2, x_values[-1], y_values[-1]))
    return samples


def interpolation_status(samples: list[tuple[int, int, float, float]]) -> str:
    if not samples:
        return "not_available"
    below_zero = sum(1 for _order, _segment, _x, y_value in samples if y_value < -INTERPOLATION_TOLERANCE)
    above_one = sum(1 for _order, _segment, _x, y_value in samples if y_value > 1 + INTERPOLATION_TOLERANCE)
    above_equality = sum(
        1 for _order, _segment, x_value, y_value in samples if y_value - x_value > INTERPOLATION_TOLERANCE
    )
    nonmonotonic = sum(
        1
        for index in range(1, len(samples))
        if samples[index][3] + INTERPOLATION_TOLERANCE < samples[index - 1][3]
    )
    if below_zero or above_one or above_equality or nonmonotonic:
        return (
            "check_required:"
            f"below_zero={below_zero},above_one={above_one},"
            f"above_equality={above_equality},nonmonotonic={nonmonotonic}"
        )
    return "valid_lorenz_bounds"


def make_lorenz_spec(rows: list[dict[str, str]], output_dir: Path) -> tuple[LorenzSpec | None, str, str]:
    frequency = choose_frequency_field(rows)
    if frequency is None:
        return None, "skipped_no_direct_frequency", "No direct frequency column was identified."
    frequency_field, frequency_label = frequency

    income = choose_income_field(rows)
    if income is None:
        return None, "skipped_no_net_income_total", "No net-income total column was identified."
    income_field, income_label = income

    label_field = choose_bracket_label_field(rows)
    bracket_point_type = (
        "geographically_extrapolated_bracket"
        if first_present(rows, "estimation_status")
        else "published_bracket"
    )
    prepared: list[tuple[dict[str, str], str, float, float]] = []
    for row in sorted(rows, key=sort_key):
        frequency_count = number_or_none(row.get(frequency_field))
        income_value = number_or_none(row.get(income_field))
        if frequency_count is None or income_value is None:
            continue
        if frequency_count < 0 or income_value < 0:
            return None, "skipped_negative_values", "Lorenz curves require non-negative frequencies and incomes."
        label = clean(row.get(label_field)) if label_field else fallback_bracket_label(row)
        prepared.append((row, label, frequency_count, income_value))

    if len(prepared) < 3:
        return None, "skipped_too_few_bins", "Fewer than three usable income brackets were identified."

    total_count = sum(item[2] for item in prepared)
    total_income = sum(item[3] for item in prepared)
    if total_count <= 0:
        return None, "skipped_zero_frequency_total", "Total frequency is zero."
    if total_income <= 0:
        return None, "skipped_zero_income_total", "Total income is zero."

    points: list[LorenzPoint] = [
        LorenzPoint(
            source_row_number="",
            bracket_order=0.0,
            bracket_label="Origin",
            frequency_count=0.0,
            income_value=0.0,
            cumulative_count=0.0,
            total_count=total_count,
            cumulative_income=0.0,
            total_income=total_income,
            population_share=0.0,
            income_share=0.0,
            point_type="origin",
        )
    ]
    cumulative_count = 0.0
    cumulative_income = 0.0
    for row, label, frequency_count, income_value in prepared:
        cumulative_count += frequency_count
        cumulative_income += income_value
        points.append(
            LorenzPoint(
                source_row_number=clean(row.get("source_row_number")),
                bracket_order=sort_key(row)[0],
                bracket_label=ascii_text(label),
                frequency_count=frequency_count,
                income_value=income_value,
                cumulative_count=cumulative_count,
                total_count=total_count,
                cumulative_income=cumulative_income,
                total_income=total_income,
                population_share=cumulative_count / total_count,
                income_share=cumulative_income / total_income,
                point_type=bracket_point_type,
            )
        )

    year = clean(rows[0].get("calendar_year"))
    source_table_id = clean(rows[0].get("source_table_id"))
    scope = english_scope(first_present(rows, "geographic_scope") or first_present(rows, "unidade_geografica"))
    tax_return_year = clean(first_present(rows, "tax_return_year") or first_present(rows, "ano_exercicio"))
    source_block = clean(first_present(rows, "source_block") or first_present(rows, "fonte_bloco"))
    lorenz_id = f"irpf_lorenz_{year}_{slugify(source_table_id, 86)}"
    svg_path = output_dir / f"{lorenz_id}.svg"

    title_parts = [f"Lorenz curve IRPF {year}"]
    if scope:
        title_parts.append(scope)
    title_parts.append("Net income")
    title = " - ".join(title_parts)

    source = ascii_text(first_present(rows, "fonte"))
    subtitle = source[:167].rstrip() + "..." if len(source) > 170 else source
    gini_grouped = gini_from_lorenz(points)
    interpolated_points = shape_preserving_cubic_samples(points)
    interpolation_diagnostic = interpolation_status(interpolated_points)
    is_geographic_estimate = "geographically extrapolated" in scope.lower()
    source_description = (
        "geographically extrapolated grouped brackets derived from the published regional table"
        if is_geographic_estimate
        else "published grouped brackets"
    )
    point_description = "estimated bracket points" if is_geographic_estimate else "source-table points"
    estimate_note = (
        "The national level is an explicit geographic estimate, not a directly published Brazil distribution. "
        if is_geographic_estimate
        else ""
    )
    note = (
        f"Lorenz curve built from {source_description}. Markers show the cumulative {point_description}. "
        f"{estimate_note}"
        f"The displayed line uses {INTERPOLATION_METHOD_LABEL} interpolation: "
        f"x is the cumulative share of {frequency_label.lower()}, and y is the cumulative share of net income "
        f"from the source column {income_field}. Currency conversion is not used because income shares are "
        "invariant to a uniform currency multiplier. The reported Gini is a grouped trapezoid approximation, "
        "not a microdata estimate."
    )
    if not is_geographic_estimate and scope and scope.lower() != "brazil":
        note += f" Regional/local series: {scope}."
    if len(note) > 620:
        note = note[:617].rstrip() + "..."

    return (
        LorenzSpec(
            lorenz_id=lorenz_id,
            calendar_year=year,
            tax_return_year=tax_return_year,
            source_table_id=source_table_id,
            geographic_scope=scope,
            source_block=source_block,
            frequency_field=frequency_field,
            frequency_label=frequency_label,
            income_field=income_field,
            income_label=income_label,
            gini_grouped=gini_grouped,
            title=title,
            subtitle=subtitle,
            note=note,
            fonte=source,
            pagina_pdf=clean(first_present(rows, "pagina_pdf") or first_present(rows, "pagina_pdf_tabela")),
            pagina_impressa=clean(first_present(rows, "pagina_impressa") or first_present(rows, "pagina_impressa_tabela")),
            quadro=english_table_label(first_present(rows, "quadro") or first_present(rows, "tabela")),
            points=points,
            interpolated_points=interpolated_points,
            interpolation_status=interpolation_diagnostic,
            svg_path=svg_path,
        ),
        "generated",
        "",
    )


def write_svg(spec: LorenzSpec, endnote_number: int) -> None:
    plot_left, plot_top, plot_right, frame_bottom = centered_square_bounds(
        PLOT_LEFT,
        PLOT_TOP,
        SVG_WIDTH - PLOT_RIGHT,
        SVG_HEIGHT - PLOT_BOTTOM,
    )
    plot_width = plot_right - plot_left
    plot_height = frame_bottom - plot_top

    def x_pos(value: float) -> float:
        return linear_scale(value, 0.0, 1.0, plot_left, plot_right)

    def y_pos(value: float) -> float:
        return linear_scale(value, 0.0, 1.0, frame_bottom, plot_top)

    path_points = [
        f"{x_pos(population_share):.1f},{y_pos(income_share):.1f}"
        for _sample_order, _segment_index, population_share, income_share in spec.interpolated_points
    ]
    line_path = "M " + " L ".join(path_points)
    equality_path = (
        f"M {x_pos(0.0):.1f},{y_pos(0.0):.1f} "
        f"L {x_pos(1.0):.1f},{y_pos(1.0):.1f}"
    )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;fill:#202124}",
        ".title{font-size:48px;font-weight:700}",
        ".subtitle{font-size:30px;fill:#4a4f55}",
        ".axis{font-size:34px;fill:#30343a}",
        ".tick{font-size:30px;fill:#4a4f55}",
        ".note{font-size:27px;fill:#4a4f55}",
        ".line{fill:none;stroke:#2f6f9f;stroke-width:6;stroke-linejoin:round;stroke-linecap:round}",
        ".equality{fill:none;stroke:#7f8790;stroke-width:4;stroke-dasharray:18 14}",
        ".point{fill:#2f6f9f;stroke:#ffffff;stroke-width:2}",
        ".grid{stroke:#d8dde3;stroke-width:1}",
        ".frame{stroke:#7f8790;stroke-width:1;fill:none}",
        "</style>",
        f'<rect x="0" y="0" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" fill="#ffffff"/>',
        svg_text(50, 66, spec.title, class_="title"),
    ]
    for i, line in enumerate(wrap_svg_text(spec.subtitle, 106)[:2]):
        parts.append(svg_text(50, 110 + i * 38, line, class_="subtitle"))

    for tick in [0.0, 0.25, 0.50, 0.75, 1.0]:
        x = x_pos(tick)
        y = y_pos(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{plot_top:.1f}" x2="{x:.1f}" y2="{frame_bottom:.1f}" class="grid"/>')
        parts.append(f'<line x1="{plot_left:.1f}" y1="{y:.1f}" x2="{plot_right:.1f}" y2="{y:.1f}" class="grid"/>')
        parts.append(svg_text(x, frame_bottom + 42, format_share_axis(tick), class_="tick", text_anchor="middle"))
        parts.append(svg_text(plot_left - 18, y + 10, format_share_axis(tick), class_="tick", text_anchor="end"))

    parts.append(f'<rect x="{plot_left:.1f}" y="{plot_top:.1f}" width="{plot_width:.1f}" height="{plot_height:.1f}" class="frame"/>')
    parts.append(f'<path d="{equality_path}" class="equality"><title>Line of equality</title></path>')
    parts.append(f'<path d="{line_path}" class="line"/>')
    for point in spec.points:
        title = (
            f"{point.bracket_label}: cumulative people = {format_share_text(point.population_share)}; "
            f"cumulative income = {format_share_text(point.income_share)}"
        )
        parts.append(
            f'<circle class="point" cx="{x_pos(point.population_share):.1f}" '
            f'cy="{y_pos(point.income_share):.1f}" r="7"><title>{escape(title)}</title></circle>'
        )

    parts.append(svg_text(plot_right - 10, plot_top + 38, f"Grouped Gini = {format_decimal(spec.gini_grouped)}", class_="axis", text_anchor="end"))
    parts.append(svg_text(plot_left + plot_width / 2, SVG_HEIGHT - 92, "Cumulative share of people", class_="axis", text_anchor="middle"))
    parts.append(
        f'<text class="axis" transform="translate({plot_left - 112:.1f},{plot_top + plot_height / 2:.1f}) rotate(-90)" '
        f'text-anchor="middle">{escape("Cumulative share of income")}</text>'
    )
    parts.append(svg_text(50, SVG_HEIGHT - 44, f"Endnote [{endnote_number}] is listed in the PDF endnotes and manifest.", class_="note"))
    parts.append("</svg>")

    spec.svg_path.parent.mkdir(parents=True, exist_ok=True)
    spec.svg_path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def draw_lorenz_panel(
    pdf: canvas.Canvas,
    spec: LorenzSpec,
    endnote_number: int,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    title = f"{ascii_text(spec.title)} [{endnote_number}]"
    source = ascii_text(spec.subtitle)
    if len(source) > 98:
        source = source[:95].rstrip() + "..."

    title_y = y + height - 13
    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(x, title_y, title[:78])
    pdf.setFont("Helvetica", 6.4)
    draw_wrapped_pdf_text(pdf, x, title_y - 10, source, 86, 7.2)

    left, frame_bottom, right, frame_top = centered_square_bounds(
        x + 42,
        y + 41,
        x + width - 11,
        y + height - 62,
    )
    plot_width = right - left
    plot_height = frame_top - frame_bottom

    def x_pos(value: float) -> float:
        return linear_scale(value, 0.0, 1.0, left, right)

    def y_pos(value: float) -> float:
        return linear_scale(value, 0.0, 1.0, frame_bottom, frame_top)

    pdf.setStrokeColorRGB(0.85, 0.87, 0.90)
    pdf.setLineWidth(0.35)
    pdf.setFont("Helvetica", 6.8)
    for tick in [0.0, 0.25, 0.50, 0.75, 1.0]:
        tick_x = x_pos(tick)
        tick_y = y_pos(tick)
        pdf.line(tick_x, frame_bottom, tick_x, frame_top)
        pdf.line(left, tick_y, right, tick_y)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawCentredString(tick_x, frame_bottom - 8, format_share_axis(tick))
        pdf.drawRightString(left - 4, tick_y - 2, format_share_axis(tick))

    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)

    pdf.setStrokeColorRGB(0.50, 0.53, 0.56)
    pdf.setLineWidth(0.7)
    pdf.setDash(3, 3)
    pdf.line(x_pos(0.0), y_pos(0.0), x_pos(1.0), y_pos(1.0))
    pdf.setDash()

    pdf.setStrokeColorRGB(0.18, 0.44, 0.62)
    pdf.setLineWidth(1.2)
    previous: tuple[float, float] | None = None
    for _sample_order, _segment_index, population_share, income_share in spec.interpolated_points:
        current = (x_pos(population_share), y_pos(income_share))
        if previous is not None:
            pdf.line(previous[0], previous[1], current[0], current[1])
        previous = current

    pdf.setFillColorRGB(0.18, 0.44, 0.62)
    for point in spec.points:
        pdf.circle(x_pos(point.population_share), y_pos(point.income_share), 1.7, stroke=0, fill=1)

    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica", 7.4)
    pdf.drawCentredString(left + plot_width / 2, y + 9, "Cumulative share of people")
    pdf.saveState()
    pdf.translate(x + 8, frame_bottom + plot_height / 2)
    pdf.rotate(90)
    pdf.drawCentredString(0, 0, "Cumulative share of income")
    pdf.restoreState()

    pdf.setFont("Helvetica", 8.2)
    pdf.drawRightString(right, frame_top - 9, f"Grouped Gini = {format_decimal(spec.gini_grouped)}")


def draw_endnote_pages(
    pdf: canvas.Canvas,
    specs: list[LorenzSpec],
    page_width: float,
    page_height: float,
    title: str,
) -> None:
    margin_x = 42
    margin_top = 54
    column_gap = 32
    column_width = (page_width - 2 * margin_x - column_gap) / 2
    x_positions = [margin_x, margin_x + column_width + column_gap]
    column = 0
    y = page_height - margin_top

    def start_page() -> None:
        nonlocal column, y
        pdf.setFillColorRGB(0.12, 0.13, 0.15)
        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawString(margin_x, page_height - 32, title)
        column = 0
        y = page_height - margin_top

    start_page()
    for index, spec in enumerate(specs, start=1):
        details = []
        if spec.fonte:
            details.append(f"Source: {spec.fonte}.")
        if spec.quadro:
            details.append(f"Table: {spec.quadro}.")
        if spec.pagina_pdf:
            details.append(f"PDF page: {spec.pagina_pdf}.")
        if spec.pagina_impressa:
            details.append(f"Printed page: {spec.pagina_impressa}.")
        details.append(spec.note)
        text = f"[{index}] {spec.title}. " + " ".join(details)
        lines = textwrap.wrap(ascii_text(text), width=92, break_long_words=False)
        needed = len(lines) * 9 + 7
        if y - needed < 34:
            if column == 0:
                column = 1
                y = page_height - margin_top
            else:
                pdf.showPage()
                start_page()
        note_x = x_positions[column]
        pdf.setFont("Helvetica", 7.4)
        for line in lines:
            pdf.drawString(note_x, y, line)
            y -= 9
        y -= 7


def write_pdf(pdf_path: Path, specs: list[LorenzSpec]) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    page_size = landscape(A3)
    pdf = canvas.Canvas(str(pdf_path), pagesize=page_size, invariant=1)
    page_width, page_height = page_size
    margin_x = 28
    margin_top = 48
    margin_bottom = 26
    gap_x = 18
    gap_y = 18
    panel_width = (page_width - 2 * margin_x - (PDF_GRID_COLUMNS - 1) * gap_x) / PDF_GRID_COLUMNS
    panel_height = (page_height - margin_top - margin_bottom - (PDF_GRID_ROWS - 1) * gap_y) / PDF_GRID_ROWS
    panels_per_page = PDF_GRID_COLUMNS * PDF_GRID_ROWS

    for page_start in range(0, len(specs), panels_per_page):
        pdf.setFillColorRGB(0.12, 0.13, 0.15)
        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(margin_x, page_height - 25, "IRPF Lorenz curves - compatible net-income series")
        page_specs = specs[page_start : page_start + panels_per_page]
        for offset, spec in enumerate(page_specs):
            row = offset // PDF_GRID_COLUMNS
            col = offset % PDF_GRID_COLUMNS
            x = margin_x + col * (panel_width + gap_x)
            y = page_height - margin_top - (row + 1) * panel_height - row * gap_y
            draw_lorenz_panel(pdf, spec, page_start + offset + 1, x, y, panel_width, panel_height)
        pdf.showPage()

    draw_endnote_pages(pdf, specs, page_width, page_height, "Lorenz curve endnotes")
    pdf.save()


def point_rows(specs: list[LorenzSpec]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for spec in specs:
        for point in spec.points:
            rows.append(
                {
                    "lorenz_id": spec.lorenz_id,
                    "calendar_year": spec.calendar_year,
                    "tax_return_year": spec.tax_return_year,
                    "source_table_id": spec.source_table_id,
                    "geographic_scope": spec.geographic_scope,
                    "source_block": spec.source_block,
                    "source_row_number": point.source_row_number,
                    "bracket_order": format_number(point.bracket_order),
                    "bracket_label": point.bracket_label,
                    "frequency_field": spec.frequency_field,
                    "frequency_count": f"{point.frequency_count:.6f}",
                    "income_field": spec.income_field,
                    "income_value": f"{point.income_value:.6f}",
                    "cumulative_count": f"{point.cumulative_count:.6f}",
                    "total_count": f"{point.total_count:.6f}",
                    "cumulative_income": f"{point.cumulative_income:.6f}",
                    "total_income": f"{point.total_income:.6f}",
                    "cumulative_population_share": f"{point.population_share:.12f}",
                    "cumulative_income_share": f"{point.income_share:.12f}",
                    "point_type": point.point_type,
                }
            )
    return rows


def interpolated_point_rows(specs: list[LorenzSpec]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for spec in specs:
        for sample_order, segment_index, population_share, income_share in spec.interpolated_points:
            rows.append(
                {
                    "lorenz_id": spec.lorenz_id,
                    "calendar_year": spec.calendar_year,
                    "tax_return_year": spec.tax_return_year,
                    "source_table_id": spec.source_table_id,
                    "geographic_scope": spec.geographic_scope,
                    "source_block": spec.source_block,
                    "interpolation_method": INTERPOLATION_METHOD,
                    "sample_order": str(sample_order),
                    "segment_index": str(segment_index),
                    "cumulative_population_share": f"{population_share:.12f}",
                    "cumulative_income_share": f"{income_share:.12f}",
                }
            )
    return rows


def build_lorenz_curves(
    brackets_csv: Path = DEFAULT_INPUT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    manifest_csv: Path = DEFAULT_MANIFEST,
    points_csv: Path = DEFAULT_POINTS,
    interpolated_points_csv: Path = DEFAULT_INTERPOLATED_POINTS,
    output_pdf: Path = DEFAULT_PDF,
) -> dict[str, int]:
    bracket_rows = read_csv(brackets_csv)
    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = {}
    for row in bracket_rows:
        grouped.setdefault(group_key(row), []).append(row)

    output_dir.mkdir(parents=True, exist_ok=True)
    for old_svg in output_dir.glob("irpf_lorenz_*.svg"):
        old_svg.unlink()

    manifest_rows: list[dict[str, str]] = []
    generated_specs: list[LorenzSpec] = []

    def group_sort(item: tuple[tuple[str, str, str, str], list[dict[str, str]]]) -> tuple[int, str]:
        year = item[0][0]
        return (int(year) if year.isdigit() else 9999, item[0][1])

    for _key, group_rows in sorted(grouped.items(), key=group_sort):
        spec, status, skip_note = make_lorenz_spec(group_rows, output_dir)
        first = group_rows[0]
        if spec is not None:
            endnote_number = len(generated_specs) + 1
            write_svg(spec, endnote_number)
            generated_specs.append(spec)
            manifest_rows.append(
                {
                    "lorenz_id": spec.lorenz_id,
                    "status": status,
                    "calendar_year": spec.calendar_year,
                    "tax_return_year": spec.tax_return_year,
                    "source_table_id": spec.source_table_id,
                    "geographic_scope": spec.geographic_scope,
                    "source_block": spec.source_block,
                    "row_count": str(len(group_rows)),
                    "point_count": str(len(spec.points)),
                    "frequency_field": spec.frequency_field,
                    "frequency_label": spec.frequency_label,
                    "income_field": spec.income_field,
                    "income_label": spec.income_label,
                    "gini_grouped": f"{spec.gini_grouped:.12f}",
                    "interpolation_method": INTERPOLATION_METHOD,
                    "interpolated_point_count": str(len(spec.interpolated_points)),
                    "interpolation_status": spec.interpolation_status,
                    "endnote_number": str(endnote_number),
                    "figure_svg": spec.svg_path.relative_to(ROOT).as_posix(),
                    "figure_pdf": output_pdf.relative_to(ROOT).as_posix(),
                    "points_csv": points_csv.relative_to(ROOT).as_posix(),
                    "interpolated_points_csv": interpolated_points_csv.relative_to(ROOT).as_posix(),
                    "source_citation": spec.fonte,
                    "pdf_page": spec.pagina_pdf,
                    "printed_page": spec.pagina_impressa,
                    "table_label": spec.quadro,
                    "note": spec.note,
                }
            )
        else:
            manifest_rows.append(
                {
                    "lorenz_id": "",
                    "status": status,
                    "calendar_year": clean(first.get("calendar_year")),
                    "tax_return_year": clean(first.get("tax_return_year")),
                    "source_table_id": clean(first.get("source_table_id")),
                    "geographic_scope": ascii_text(first.get("geographic_scope")),
                    "source_block": clean(first.get("source_block")),
                    "row_count": str(len(group_rows)),
                    "point_count": "",
                    "frequency_field": "",
                    "frequency_label": "",
                    "income_field": "",
                    "income_label": "",
                    "gini_grouped": "",
                    "interpolation_method": "",
                    "interpolated_point_count": "",
                    "interpolation_status": "",
                    "endnote_number": "",
                    "figure_svg": "",
                    "figure_pdf": "",
                    "points_csv": "",
                    "interpolated_points_csv": "",
                    "source_citation": ascii_text(first_present(group_rows, "fonte")),
                    "pdf_page": clean(first_present(group_rows, "pagina_pdf")),
                    "printed_page": clean(first_present(group_rows, "pagina_impressa")),
                    "table_label": english_table_label(first_present(group_rows, "quadro") or first_present(group_rows, "tabela")),
                    "note": skip_note,
                }
            )

    write_csv(manifest_csv, MANIFEST_FIELDS, manifest_rows)
    write_csv(points_csv, POINT_FIELDS, point_rows(generated_specs))
    write_csv(interpolated_points_csv, INTERPOLATED_POINT_FIELDS, interpolated_point_rows(generated_specs))
    write_pdf(output_pdf, generated_specs)
    return {
        "source_groups": len(grouped),
        "lorenz_curves_generated": len(generated_specs),
        "manifest_rows": len(manifest_rows),
        "point_rows": sum(len(spec.points) for spec in generated_specs),
        "interpolated_point_rows": sum(len(spec.interpolated_points) for spec in generated_specs),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build Lorenz curves for strict liquid-income IRPF bracket distributions."
    )
    parser.add_argument("--brackets", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--points", type=Path, default=DEFAULT_POINTS)
    parser.add_argument("--interpolated-points", type=Path, default=DEFAULT_INTERPOLATED_POINTS)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = build_lorenz_curves(
        brackets_csv=args.brackets,
        output_dir=args.output_dir,
        manifest_csv=args.manifest,
        points_csv=args.points,
        interpolated_points_csv=args.interpolated_points,
        output_pdf=args.pdf,
    )
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
