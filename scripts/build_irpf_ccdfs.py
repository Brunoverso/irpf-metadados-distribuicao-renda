from __future__ import annotations

import argparse
import csv
import math
import re
import textwrap
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BRACKETS = ROOT / "data" / "trusted" / "irpf_distribution_brackets_renda_liquida_compatible.csv"
DEFAULT_VALUES = (
    ROOT / "data" / "trusted" / "irpf_distribution_bracket_values_usd_2026_renda_liquida_compatible.csv"
)
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "metadata" / "figures" / "ccdfs"
DEFAULT_MANIFEST = DEFAULT_OUTPUT_DIR / "irpf_ccdf_manifest.csv"
DEFAULT_POINTS = DEFAULT_OUTPUT_DIR / "irpf_ccdf_points_usd_2026.csv"
DEFAULT_PDF = DEFAULT_OUTPUT_DIR / "irpf_distribution_ccdfs_usd_2026.pdf"

SVG_WIDTH = 1800
SVG_HEIGHT = 1300
PLOT_LEFT = 180
PLOT_RIGHT = 90
PLOT_TOP = 180
PLOT_BOTTOM = 240

FREQUENCY_FIELDS = [
    ("pessoas_fisicas_notificadas", "Pessoas fisicas notificadas"),
    ("contribuintes_total", "Contribuintes"),
    ("declarantes", "Declarantes"),
    ("declarantes_total", "Declarantes"),
    ("numero_declarantes", "Declarantes"),
    ("numero_declaracoes", "Declaracoes"),
    ("quantidade_declarantes", "Declarantes"),
]

BRACKET_LABEL_FIELDS = [
    "faixa_renda_liquida_ncr_mil",
    "faixa_renda_liquida_ncr",
    "faixa_renda_liquida_cr_mil",
    "faixa_renda_liquida_cr",
    "faixa_renda_liquida",
]

LOWER_LIMIT_FIELDS = [
    "limite_inferior_ncr_mil",
    "limite_inferior_ncr",
    "limite_inferior_cr_mil",
    "limite_inferior_cr",
    "limite_inferior",
]

UPPER_LIMIT_FIELDS = [
    "limite_superior_ncr_mil",
    "limite_superior_ncr",
    "limite_superior_cr_mil",
    "limite_superior_cr",
    "limite_superior",
]

MANIFEST_FIELDS = [
    "ccdf_id",
    "status",
    "calendar_year",
    "tax_return_year",
    "source_table_id",
    "geographic_scope",
    "source_block",
    "row_count",
    "point_count",
    "plotted_point_count",
    "frequency_field",
    "frequency_label",
    "threshold_unit",
    "figure_svg",
    "figure_pdf",
    "points_csv",
    "fonte",
    "pagina_pdf",
    "pagina_impressa",
    "quadro",
    "note",
]

POINT_FIELDS = [
    "ccdf_id",
    "calendar_year",
    "tax_return_year",
    "source_table_id",
    "geographic_scope",
    "source_block",
    "source_row_number",
    "bracket_order",
    "bracket_label",
    "lower_limit_field",
    "lower_limit_original",
    "lower_limit_usd_2026",
    "frequency_field",
    "frequency_count",
    "cumulative_count_ge_lower",
    "total_count",
    "ccdf_share",
    "included_in_log_plot",
    "conversion_status",
]


@dataclass
class CCDFPoint:
    source_row_number: str
    bracket_order: float
    bracket_label: str
    lower_limit_field: str
    lower_limit_original: str
    lower_limit_usd_2026: float | None
    frequency_count: float
    cumulative_count: float
    total_count: float
    ccdf_share: float
    included_in_log_plot: bool
    conversion_status: str


@dataclass
class CCDFSpec:
    ccdf_id: str
    calendar_year: str
    tax_return_year: str
    source_table_id: str
    geographic_scope: str
    source_block: str
    frequency_field: str
    frequency_label: str
    title: str
    subtitle: str
    note: str
    fonte: str
    pagina_pdf: str
    pagina_impressa: str
    quadro: str
    points: list[CCDFPoint]
    svg_path: Path


def clean(value: str | None) -> str:
    if value is None:
        return ""
    return str(value).replace("\n", " ").strip()


def ascii_text(value: str | None) -> str:
    value = clean(value).replace("ï¿½", "")
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", value).strip()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames,
            delimiter=";",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def number_or_none(value: str | None) -> float | None:
    value = clean(value)
    if not value:
        return None
    value = value.replace(" ", "").replace(",", ".")
    try:
        return float(value)
    except ValueError:
        return None


def first_present(rows: list[dict[str, str]], field: str) -> str:
    for row in rows:
        value = clean(row.get(field))
        if value:
            return value
    return ""


def slugify(value: str, max_length: int = 120) -> str:
    value = ascii_text(value).lower()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    value = re.sub(r"-+", "-", value)
    return value[:max_length].strip("-") or "ccdf"


def group_key(row: dict[str, str]) -> tuple[str, str, str, str]:
    return (
        clean(row.get("calendar_year")),
        clean(row.get("source_table_id")),
        clean(row.get("source_block")),
        clean(row.get("geographic_scope")),
    )


def row_key(row: dict[str, str]) -> tuple[str, str, str]:
    return (
        clean(row.get("calendar_year")),
        clean(row.get("source_table_id")),
        clean(row.get("source_row_number")),
    )


def sort_key(row: dict[str, str]) -> tuple[float, float]:
    order = number_or_none(row.get("ordem_faixa"))
    if order is None:
        order = number_or_none(row.get("ordem_corte"))
    if order is None:
        order = number_or_none(row.get("source_row_number")) or 0
    row_number = number_or_none(row.get("source_row_number")) or 0
    return (order, row_number)


def choose_frequency_field(rows: list[dict[str, str]]) -> tuple[str, str] | None:
    for field, label in FREQUENCY_FIELDS:
        values = [number_or_none(row.get(field)) for row in rows]
        usable = [value for value in values if value is not None and value >= 0]
        if len(usable) >= max(3, math.ceil(len(rows) * 0.75)):
            return field, label
    return None


def choose_bracket_label_field(rows: list[dict[str, str]]) -> str:
    for field in BRACKET_LABEL_FIELDS:
        non_empty = sum(1 for row in rows if clean(row.get(field)))
        if non_empty >= max(3, math.ceil(len(rows) * 0.75)):
            return field
    return ""


def fallback_bracket_label(row: dict[str, str]) -> str:
    lower = first_nonempty(row, LOWER_LIMIT_FIELDS)
    upper = first_nonempty(row, UPPER_LIMIT_FIELDS)
    if lower and upper:
        return f"{lower}-{upper}"
    if lower and clean(row.get("faixa_topo_aberta")) == "1":
        return f">{lower}"
    if lower:
        return lower
    return clean(row.get("codigo_faixa")) or clean(row.get("source_row_number"))


def first_nonempty(row: dict[str, str], fields: list[str]) -> str:
    for field in fields:
        value = clean(row.get(field))
        if value:
            return value
    return ""


def value_lookup(
    value_rows: list[dict[str, str]],
) -> dict[tuple[str, str, str], dict[str, tuple[float, str, str]]]:
    lookup: dict[tuple[str, str, str], dict[str, tuple[float, str, str]]] = {}
    for row in value_rows:
        field = clean(row.get("field_name"))
        if field not in LOWER_LIMIT_FIELDS:
            continue
        usd_value = number_or_none(row.get("field_value_usd_2026"))
        if usd_value is None:
            continue
        lookup.setdefault(row_key(row), {})[field] = (
            usd_value,
            clean(row.get("field_value_original")),
            clean(row.get("conversion_status")),
        )
    return lookup


def lower_limit_for_row(
    row: dict[str, str],
    usd_lookup: dict[tuple[str, str, str], dict[str, tuple[float, str, str]]],
) -> tuple[str, str, float | None, str]:
    candidates = usd_lookup.get(row_key(row), {})
    for field in LOWER_LIMIT_FIELDS:
        original = clean(row.get(field))
        if original and field in candidates:
            usd_value, original_from_values, status = candidates[field]
            return field, original or original_from_values, usd_value, status
    for field in LOWER_LIMIT_FIELDS:
        if field in candidates:
            usd_value, original, status = candidates[field]
            return field, original, usd_value, status
    for field in LOWER_LIMIT_FIELDS:
        original = clean(row.get(field))
        if original:
            return field, original, None, "missing_usd_conversion"
    return "", "", None, "missing_lower_limit"


def format_count(value: float) -> str:
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M".replace(".0M", "M")
    if abs(value) >= 1_000:
        return f"{value / 1_000:.0f}k"
    if value == int(value):
        return str(int(value))
    return f"{value:.1f}"


def format_full_count(value: float) -> str:
    if value == int(value):
        return f"{int(value):,}".replace(",", ".")
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def format_usd(value: float) -> str:
    if value >= 1_000_000:
        return f"US$ {value / 1_000_000:.1f}M".replace(".0M", "M")
    if value >= 1_000:
        return f"US$ {value / 1_000:.0f}k"
    return f"US$ {value:.0f}"


def format_share(value: float) -> str:
    pct = value * 100
    if pct >= 10:
        return f"{pct:.0f}%"
    if pct >= 1:
        return f"{pct:.1f}%"
    if pct >= 0.1:
        return f"{pct:.2f}%"
    return f"{pct:.3f}%"


def wrap_svg_text(text: str, max_chars: int) -> list[str]:
    return textwrap.wrap(ascii_text(text), width=max_chars, break_long_words=False) or [""]


def log_ticks(min_value: float, max_value: float) -> list[float]:
    if min_value <= 0 or max_value <= 0:
        return []
    start = math.floor(math.log10(min_value))
    end = math.ceil(math.log10(max_value))
    ticks: list[float] = []
    for power in range(start, end + 1):
        for factor in (1, 2, 5):
            value = factor * (10**power)
            if min_value <= value <= max_value:
                ticks.append(float(value))
    return ticks


def y_ticks(min_share: float) -> list[float]:
    candidates = [1, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001, 0.0005, 0.0002, 0.0001]
    return [value for value in candidates if value >= min_share]


def log_scale(value: float, min_value: float, max_value: float, start: float, end: float) -> float:
    if min_value == max_value:
        return (start + end) / 2
    ratio = (math.log10(value) - math.log10(min_value)) / (math.log10(max_value) - math.log10(min_value))
    return start + ratio * (end - start)


def svg_text(x: float, y: float, text: str, **attrs: str) -> str:
    clean_attrs = {}
    for key, value in attrs.items():
        attr_name = key[:-1] if key.endswith("_") else key
        clean_attrs[attr_name.replace("_", "-")] = value
    attr_text = " ".join(f'{key}="{escape(str(value))}"' for key, value in clean_attrs.items())
    return f'<text x="{x:.1f}" y="{y:.1f}" {attr_text}>{escape(ascii_text(text))}</text>'


def make_ccdf_spec(
    rows: list[dict[str, str]],
    usd_lookup: dict[tuple[str, str, str], dict[str, tuple[float, str, str]]],
    output_dir: Path,
) -> tuple[CCDFSpec | None, str, str]:
    frequency = choose_frequency_field(rows)
    if frequency is None:
        return None, "skipped_no_direct_frequency", "No direct frequency column was identified."
    frequency_field, frequency_label = frequency

    label_field = choose_bracket_label_field(rows)
    prepared: list[tuple[dict[str, str], str, str, float | None, str, float]] = []
    for row in rows:
        count = number_or_none(row.get(frequency_field))
        if count is None or count < 0:
            continue
        lower_field, original, usd_value, status = lower_limit_for_row(row, usd_lookup)
        prepared.append((row, lower_field, original, usd_value, status, count))

    if len(prepared) < 3:
        return None, "skipped_too_few_bins", "Fewer than three rows with usable frequencies were identified."

    total_count = sum(item[5] for item in prepared)
    if total_count <= 0:
        return None, "skipped_zero_total", "Total frequency is zero."

    prepared.sort(
        key=lambda item: (
            item[3] if item[3] is not None else math.inf,
            sort_key(item[0])[0],
            sort_key(item[0])[1],
        )
    )
    cumulative = 0.0
    point_by_index: dict[int, tuple[float, float]] = {}
    for index in range(len(prepared) - 1, -1, -1):
        cumulative += prepared[index][5]
        point_by_index[index] = (cumulative, cumulative / total_count)

    points: list[CCDFPoint] = []
    for index, (row, lower_field, original, usd_value, status, count) in enumerate(prepared):
        cumulative_count, share = point_by_index[index]
        label = clean(row.get(label_field)) if label_field else fallback_bracket_label(row)
        points.append(
            CCDFPoint(
                source_row_number=clean(row.get("source_row_number")),
                bracket_order=sort_key(row)[0],
                bracket_label=ascii_text(label),
                lower_limit_field=lower_field,
                lower_limit_original=original,
                lower_limit_usd_2026=usd_value,
                frequency_count=count,
                cumulative_count=cumulative_count,
                total_count=total_count,
                ccdf_share=share,
                included_in_log_plot=bool(usd_value is not None and usd_value > 0 and share > 0),
                conversion_status=status,
            )
        )

    plotted_points = [point for point in points if point.included_in_log_plot]
    if len(plotted_points) < 3:
        return None, "skipped_no_positive_usd_thresholds", "Fewer than three positive USD 2026 thresholds were available."

    year = clean(rows[0].get("calendar_year"))
    source_table_id = clean(rows[0].get("source_table_id"))
    scope = ascii_text(first_present(rows, "geographic_scope") or first_present(rows, "unidade_geografica"))
    tax_return_year = clean(first_present(rows, "tax_return_year") or first_present(rows, "ano_exercicio"))
    source_block = clean(first_present(rows, "source_block") or first_present(rows, "fonte_bloco"))
    ccdf_id = f"irpf_ccdf_{year}_{slugify(source_table_id, 86)}"
    svg_path = output_dir / f"{ccdf_id}.svg"

    title_parts = [f"CCDF IRPF {year}"]
    if scope:
        title_parts.append(scope)
    title_parts.append("renda liquida")
    title = " - ".join(title_parts)
    source = ascii_text(first_present(rows, "fonte"))
    subtitle = source[:167].rstrip() + "..." if len(source) > 170 else source
    note = (
        "CCDF: proporcao acumulada de declarantes/contribuintes com renda >= limite inferior da faixa. "
        "Eixo X em US$ de 2026; limites iguais a zero entram no total, mas nao no eixo log."
    )
    if scope and scope.lower() != "brasil":
        note += f" Serie regional/local: {scope}."
    statuses = sorted({point.conversion_status for point in plotted_points if point.conversion_status})
    if any("partial" in status for status in statuses):
        note += " CPI de 2026 parcial."
    if len(note) > 390:
        note = note[:387].rstrip() + "..."

    return (
        CCDFSpec(
            ccdf_id=ccdf_id,
            calendar_year=year,
            tax_return_year=tax_return_year,
            source_table_id=source_table_id,
            geographic_scope=scope,
            source_block=source_block,
            frequency_field=frequency_field,
            frequency_label=frequency_label,
            title=title,
            subtitle=subtitle,
            note=note,
            fonte=source,
            pagina_pdf=clean(first_present(rows, "pagina_pdf") or first_present(rows, "pagina_pdf_tabela")),
            pagina_impressa=clean(first_present(rows, "pagina_impressa") or first_present(rows, "pagina_impressa_tabela")),
            quadro=clean(first_present(rows, "quadro") or first_present(rows, "tabela")),
            points=points,
            svg_path=svg_path,
        ),
        "generated",
        "",
    )


def plot_bounds(points: list[CCDFPoint]) -> tuple[float, float, float]:
    plotted = [point for point in points if point.included_in_log_plot and point.lower_limit_usd_2026]
    min_x = min(point.lower_limit_usd_2026 for point in plotted if point.lower_limit_usd_2026)
    max_x = max(point.lower_limit_usd_2026 for point in plotted if point.lower_limit_usd_2026)
    min_y = min(point.ccdf_share for point in plotted if point.ccdf_share > 0)
    floor_y = 10 ** math.floor(math.log10(min_y))
    return min_x, max_x, floor_y


def write_svg(spec: CCDFSpec) -> None:
    plot_width = SVG_WIDTH - PLOT_LEFT - PLOT_RIGHT
    plot_height = SVG_HEIGHT - PLOT_TOP - PLOT_BOTTOM
    min_x, max_x, min_y = plot_bounds(spec.points)
    frame_bottom = PLOT_TOP + plot_height
    plotted = [point for point in spec.points if point.included_in_log_plot and point.lower_limit_usd_2026]

    def x_pos(value: float) -> float:
        return log_scale(value, min_x, max_x, PLOT_LEFT, PLOT_LEFT + plot_width)

    def y_pos(value: float) -> float:
        return log_scale(value, min_y, 1, frame_bottom, PLOT_TOP)

    path_points = [
        f"{x_pos(point.lower_limit_usd_2026):.1f},{y_pos(point.ccdf_share):.1f}"
        for point in plotted
        if point.lower_limit_usd_2026 is not None
    ]
    line_path = "M " + " L ".join(path_points)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;fill:#202124}",
        ".title{font-size:48px;font-weight:700}",
        ".subtitle{font-size:30px;fill:#4a4f55}",
        ".axis{font-size:34px;fill:#30343a}",
        ".tick{font-size:28px;fill:#4a4f55}",
        ".note{font-size:27px;fill:#4a4f55}",
        ".line{fill:none;stroke:#2f6f9f;stroke-width:5;stroke-linejoin:round;stroke-linecap:round}",
        ".point{fill:#2f6f9f;stroke:#ffffff;stroke-width:2}",
        ".grid{stroke:#d8dde3;stroke-width:1}",
        ".frame{stroke:#7f8790;stroke-width:1;fill:none}",
        "</style>",
        f'<rect x="0" y="0" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" fill="#ffffff"/>',
        svg_text(50, 66, spec.title, class_="title"),
    ]
    for i, line in enumerate(wrap_svg_text(spec.subtitle, 106)[:2]):
        parts.append(svg_text(50, 110 + i * 38, line, class_="subtitle"))

    for tick in log_ticks(min_x, max_x):
        x = x_pos(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{PLOT_TOP}" x2="{x:.1f}" y2="{frame_bottom}" class="grid"/>')
        parts.append(svg_text(x, frame_bottom + 38, format_usd(tick), class_="tick", text_anchor="middle"))

    for tick in y_ticks(min_y):
        y = y_pos(tick)
        parts.append(f'<line x1="{PLOT_LEFT}" y1="{y:.1f}" x2="{PLOT_LEFT + plot_width}" y2="{y:.1f}" class="grid"/>')
        parts.append(svg_text(PLOT_LEFT - 18, y + 9, format_share(tick), class_="tick", text_anchor="end"))

    parts.append(f'<rect x="{PLOT_LEFT}" y="{PLOT_TOP}" width="{plot_width}" height="{plot_height}" class="frame"/>')
    parts.append(f'<path d="{line_path}" class="line"/>')
    for point in plotted:
        if point.lower_limit_usd_2026 is None:
            continue
        x = x_pos(point.lower_limit_usd_2026)
        y = y_pos(point.ccdf_share)
        title = (
            f"{point.bracket_label}: {format_full_count(point.cumulative_count)} "
            f"({format_share(point.ccdf_share)}) >= {format_usd(point.lower_limit_usd_2026)}"
        )
        parts.append(f'<circle class="point" cx="{x:.1f}" cy="{y:.1f}" r="7"><title>{escape(title)}</title></circle>')

    parts.append(svg_text(PLOT_LEFT + plot_width / 2, SVG_HEIGHT - 135, "Limite inferior da faixa (US$ de 2026, escala log)", class_="axis", text_anchor="middle"))
    parts.append(
        f'<text class="axis" transform="translate(56,{PLOT_TOP + plot_height / 2:.1f}) rotate(-90)" '
        f'text-anchor="middle">{escape("P(X >= x), escala log")}</text>'
    )
    for i, line in enumerate(wrap_svg_text(spec.note, 112)[:3]):
        parts.append(svg_text(50, SVG_HEIGHT - 82 + i * 34, line, class_="note"))
    parts.append("</svg>")

    spec.svg_path.parent.mkdir(parents=True, exist_ok=True)
    spec.svg_path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def draw_wrapped_pdf_text(pdf: canvas.Canvas, x: float, y: float, text: str, max_chars: int, leading: float) -> float:
    for line in textwrap.wrap(ascii_text(text), width=max_chars, break_long_words=False):
        pdf.drawString(x, y, line)
        y -= leading
    return y


def draw_pdf_page(pdf: canvas.Canvas, spec: CCDFSpec, page_width: float, page_height: float) -> None:
    left = 126
    right = 66
    top = 146
    bottom = 158
    plot_width = page_width - left - right
    plot_height = page_height - top - bottom
    frame_bottom = bottom
    frame_top = bottom + plot_height
    min_x, max_x, min_y = plot_bounds(spec.points)
    plotted = [point for point in spec.points if point.included_in_log_plot and point.lower_limit_usd_2026]

    def x_pos(value: float) -> float:
        return log_scale(value, min_x, max_x, left, left + plot_width)

    def y_pos(value: float) -> float:
        return log_scale(value, min_y, 1, frame_bottom, frame_top)

    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 27)
    pdf.drawString(34, page_height - 50, ascii_text(spec.title)[:150])
    pdf.setFont("Helvetica", 16)
    y = page_height - 83
    draw_wrapped_pdf_text(pdf, 34, y, spec.subtitle, 112, 19)

    pdf.setStrokeColorRGB(0.84, 0.86, 0.89)
    pdf.setLineWidth(0.5)
    pdf.setFont("Helvetica", 14)
    for tick in log_ticks(min_x, max_x):
        x = x_pos(tick)
        pdf.line(x, frame_bottom, x, frame_top)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawCentredString(x, frame_bottom - 23, format_usd(tick))
    for tick in y_ticks(min_y):
        tick_y = y_pos(tick)
        pdf.line(left, tick_y, left + plot_width, tick_y)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawRightString(left - 13, tick_y - 5, format_share(tick))

    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)

    pdf.setStrokeColorRGB(0.18, 0.44, 0.62)
    pdf.setLineWidth(2.2)
    previous: tuple[float, float] | None = None
    for point in plotted:
        if point.lower_limit_usd_2026 is None:
            continue
        current = (x_pos(point.lower_limit_usd_2026), y_pos(point.ccdf_share))
        if previous is not None:
            pdf.line(previous[0], previous[1], current[0], current[1])
        previous = current

    pdf.setFillColorRGB(0.18, 0.44, 0.62)
    for point in plotted:
        if point.lower_limit_usd_2026 is None:
            continue
        pdf.circle(x_pos(point.lower_limit_usd_2026), y_pos(point.ccdf_share), 3.2, stroke=0, fill=1)

    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica", 18)
    pdf.drawCentredString(left + plot_width / 2, 62, "Limite inferior da faixa (US$ de 2026, escala log)")
    pdf.saveState()
    pdf.translate(34, frame_bottom + plot_height / 2)
    pdf.rotate(90)
    pdf.drawCentredString(0, 0, "P(X >= x), escala log")
    pdf.restoreState()

    pdf.setFillColorRGB(0.29, 0.31, 0.34)
    pdf.setFont("Helvetica", 13)
    draw_wrapped_pdf_text(pdf, 34, 36, spec.note, 132, 15)


def write_pdf(pdf_path: Path, specs: list[CCDFSpec]) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    page_size = landscape(A3)
    pdf = canvas.Canvas(str(pdf_path), pagesize=page_size)
    page_width, page_height = page_size
    for spec in specs:
        draw_pdf_page(pdf, spec, page_width, page_height)
        pdf.showPage()
    pdf.save()


def point_rows(specs: list[CCDFSpec]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for spec in specs:
        for point in spec.points:
            rows.append(
                {
                    "ccdf_id": spec.ccdf_id,
                    "calendar_year": spec.calendar_year,
                    "tax_return_year": spec.tax_return_year,
                    "source_table_id": spec.source_table_id,
                    "geographic_scope": spec.geographic_scope,
                    "source_block": spec.source_block,
                    "source_row_number": point.source_row_number,
                    "bracket_order": f"{point.bracket_order:g}",
                    "bracket_label": point.bracket_label,
                    "lower_limit_field": point.lower_limit_field,
                    "lower_limit_original": point.lower_limit_original,
                    "lower_limit_usd_2026": "" if point.lower_limit_usd_2026 is None else f"{point.lower_limit_usd_2026:.6f}",
                    "frequency_field": spec.frequency_field,
                    "frequency_count": f"{point.frequency_count:.6f}",
                    "cumulative_count_ge_lower": f"{point.cumulative_count:.6f}",
                    "total_count": f"{point.total_count:.6f}",
                    "ccdf_share": f"{point.ccdf_share:.12f}",
                    "included_in_log_plot": "1" if point.included_in_log_plot else "0",
                    "conversion_status": point.conversion_status,
                }
            )
    return rows


def build_ccdfs(
    brackets_csv: Path = DEFAULT_BRACKETS,
    values_csv: Path = DEFAULT_VALUES,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    manifest_csv: Path = DEFAULT_MANIFEST,
    points_csv: Path = DEFAULT_POINTS,
    output_pdf: Path = DEFAULT_PDF,
) -> dict[str, int]:
    bracket_rows = read_csv(brackets_csv)
    value_rows = read_csv(values_csv)
    usd_lookup = value_lookup(value_rows)

    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = {}
    for row in bracket_rows:
        grouped.setdefault(group_key(row), []).append(row)

    output_dir.mkdir(parents=True, exist_ok=True)
    for old_svg in output_dir.glob("irpf_ccdf_*.svg"):
        old_svg.unlink()

    manifest_rows: list[dict[str, str]] = []
    generated_specs: list[CCDFSpec] = []

    def group_sort(item: tuple[tuple[str, str, str, str], list[dict[str, str]]]) -> tuple[int, str]:
        year = item[0][0]
        return (int(year) if year.isdigit() else 9999, item[0][1])

    for key, group_rows in sorted(grouped.items(), key=group_sort):
        spec, status, skip_note = make_ccdf_spec(group_rows, usd_lookup, output_dir)
        first = group_rows[0]
        if spec is not None:
            write_svg(spec)
            generated_specs.append(spec)
            plotted_count = sum(1 for point in spec.points if point.included_in_log_plot)
            manifest_rows.append(
                {
                    "ccdf_id": spec.ccdf_id,
                    "status": status,
                    "calendar_year": spec.calendar_year,
                    "tax_return_year": spec.tax_return_year,
                    "source_table_id": spec.source_table_id,
                    "geographic_scope": spec.geographic_scope,
                    "source_block": spec.source_block,
                    "row_count": str(len(group_rows)),
                    "point_count": str(len(spec.points)),
                    "plotted_point_count": str(plotted_count),
                    "frequency_field": spec.frequency_field,
                    "frequency_label": spec.frequency_label,
                    "threshold_unit": "US$ 2026",
                    "figure_svg": spec.svg_path.relative_to(ROOT).as_posix(),
                    "figure_pdf": output_pdf.relative_to(ROOT).as_posix(),
                    "points_csv": points_csv.relative_to(ROOT).as_posix(),
                    "fonte": spec.fonte,
                    "pagina_pdf": spec.pagina_pdf,
                    "pagina_impressa": spec.pagina_impressa,
                    "quadro": spec.quadro,
                    "note": spec.note,
                }
            )
        else:
            manifest_rows.append(
                {
                    "ccdf_id": "",
                    "status": status,
                    "calendar_year": clean(first.get("calendar_year")),
                    "tax_return_year": clean(first.get("tax_return_year")),
                    "source_table_id": clean(first.get("source_table_id")),
                    "geographic_scope": ascii_text(first.get("geographic_scope")),
                    "source_block": clean(first.get("source_block")),
                    "row_count": str(len(group_rows)),
                    "point_count": "",
                    "plotted_point_count": "",
                    "frequency_field": "",
                    "frequency_label": "",
                    "threshold_unit": "US$ 2026",
                    "figure_svg": "",
                    "figure_pdf": "",
                    "points_csv": "",
                    "fonte": ascii_text(first_present(group_rows, "fonte")),
                    "pagina_pdf": clean(first_present(group_rows, "pagina_pdf")),
                    "pagina_impressa": clean(first_present(group_rows, "pagina_impressa")),
                    "quadro": clean(first_present(group_rows, "quadro")),
                    "note": skip_note,
                }
            )

    write_csv(manifest_csv, MANIFEST_FIELDS, manifest_rows)
    write_csv(points_csv, POINT_FIELDS, point_rows(generated_specs))
    write_pdf(output_pdf, generated_specs)
    return {
        "source_groups": len(grouped),
        "ccdfs_generated": len(generated_specs),
        "manifest_rows": len(manifest_rows),
        "point_rows": sum(len(spec.points) for spec in generated_specs),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build CCDF plots for strict liquid-income IRPF bracket distributions."
    )
    parser.add_argument("--brackets", type=Path, default=DEFAULT_BRACKETS)
    parser.add_argument("--values", type=Path, default=DEFAULT_VALUES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--points", type=Path, default=DEFAULT_POINTS)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = build_ccdfs(
        brackets_csv=args.brackets,
        values_csv=args.values,
        output_dir=args.output_dir,
        manifest_csv=args.manifest,
        points_csv=args.points,
        output_pdf=args.pdf,
    )
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
