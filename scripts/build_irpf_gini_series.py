from __future__ import annotations

import argparse
import math
import textwrap
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from build_irpf_ccdfs import (
    ROOT,
    ascii_text,
    choose_frequency_field,
    clean,
    english_table_label,
    english_scope,
    first_present,
    group_key,
    linear_scale,
    read_csv,
    slugify,
    sort_key,
    write_csv,
)
from build_irpf_lorenz import (
    INTERPOLATION_METHOD,
    LorenzPoint,
    interpolation_status,
    shape_preserving_cubic_samples,
)


DEFAULT_LORENZ_MANIFEST = ROOT / "outputs" / "metadata" / "figures" / "lorenz" / "irpf_lorenz_manifest.csv"
DEFAULT_INTERPOLATED_POINTS = (
    ROOT / "outputs" / "metadata" / "figures" / "lorenz" / "irpf_lorenz_interpolated_points.csv"
)
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "metadata" / "figures" / "gini"
DEFAULT_GINI_CSV = DEFAULT_OUTPUT_DIR / "irpf_gini_series.csv"
DEFAULT_GINI_PDF = DEFAULT_OUTPUT_DIR / "irpf_gini_series.pdf"
DEFAULT_GINI_SVG = DEFAULT_OUTPUT_DIR / "irpf_gini_series.svg"
DEFAULT_ALL_AVAILABLE_BRACKETS = ROOT / "data" / "trusted" / "irpf_distribution_brackets_all_sources.csv"
DEFAULT_ALL_AVAILABLE_METADATA = ROOT / "data" / "trusted" / "irpf_distribution_source_metadata_yearly.csv"
DEFAULT_ALL_AVAILABLE_GINI_CSV = DEFAULT_OUTPUT_DIR / "irpf_gini_all_available_income_concepts.csv"
DEFAULT_ALL_AVAILABLE_GINI_PDF = DEFAULT_OUTPUT_DIR / "irpf_gini_all_available_income_concepts.pdf"
DEFAULT_ALL_AVAILABLE_GINI_SVG = DEFAULT_OUTPUT_DIR / "irpf_gini_all_available_income_concepts.svg"

SVG_WIDTH = 1800
SVG_HEIGHT = 1100
PLOT_LEFT = 155
PLOT_RIGHT = 100
PLOT_TOP = 150
PLOT_BOTTOM = 230

SCOPE_STYLES = {
    "Brazil": {"label": "Brazil", "color": (0.18, 0.44, 0.62), "hex": "#2f6f9f"},
    "Distrito Federal": {"label": "Distrito Federal", "color": (0.75, 0.35, 0.16), "hex": "#bf5928"},
    "Guanabara": {"label": "Guanabara", "color": (0.22, 0.50, 0.28), "hex": "#397f47"},
}

CONCEPT_STYLES = {
    "net_income": {"label": "Net income", "color": (0.18, 0.44, 0.62), "hex": "#2f6f9f"},
    "gross_income": {"label": "Gross income", "color": (0.75, 0.35, 0.16), "hex": "#bf5928"},
    "taxable_income": {"label": "Taxable income", "color": (0.45, 0.38, 0.68), "hex": "#735fac"},
    "total_income": {"label": "Total income", "color": (0.22, 0.50, 0.28), "hex": "#397f47"},
}

ALL_AVAILABLE_INCOME_FIELDS = [
    ("renda_liquida_total_cr_mil", "Net income total", "net_income"),
    ("renda_liquida_declarada_cr_mil", "Declared net income", "net_income"),
    ("renda_liquida_cr_mil", "Net income", "net_income"),
    ("renda_liquida_mil", "Net income", "net_income"),
    ("renda_liquida_ncr_mil", "Net income", "net_income"),
    ("renda_liquida_ncr", "Net income", "net_income"),
    ("rendimento_bruto_total_cr_mil", "Gross income", "gross_income"),
    ("rendimento_bruto_total_cz_mil", "Gross income", "gross_income"),
    ("rendimento_bruto_total_cz", "Gross income", "gross_income"),
    ("rendimento_bruto_total_ncz_mil", "Gross income", "gross_income"),
    ("renda_bruta_total_rs_milhoes", "Gross total income", "gross_income"),
    ("renda_bruta_total_rs", "Gross total income", "gross_income"),
    ("renda_bruta_cr_mil", "Gross income", "gross_income"),
    ("renda_bruta_ncr_mil", "Gross income", "gross_income"),
    ("renda_bruta_ncr", "Gross income", "gross_income"),
    ("renda_bruta_calculada_cr_mil", "Calculated gross income", "gross_income"),
    ("renda_bruta_calculada_cz_mil", "Calculated gross income", "gross_income"),
    ("renda_bruta_calculada_cz", "Calculated gross income", "gross_income"),
    ("renda_bruta_calculada_ncz_mil", "Calculated gross income", "gross_income"),
    ("rendimento_total_rtot_rs_milhoes", "Total income", "total_income"),
    ("rendimento_total_rtot_rs", "Total income", "total_income"),
    ("rendimento_tributavel_rs_milhoes", "Taxable income", "taxable_income"),
    ("rendimento_tributavel_rs_mil", "Taxable income", "taxable_income"),
    ("rendimento_tributavel_bruto_rs_milhoes", "Gross taxable income", "taxable_income"),
    ("rendimento_tributavel_bruto_rs_mil", "Gross taxable income", "taxable_income"),
    ("rendimento_tributavel_bruto_rs", "Gross taxable income", "taxable_income"),
]

ALL_AVAILABLE_SKIP_MARKERS = [
    "_renda_liquida_por_rendimento_bruto",
    "_rendimento_tributavel_acima",
]

GINI_FIELDS = [
    "gini_id",
    "calendar_year",
    "tax_return_year",
    "geographic_scope",
    "source_table_id",
    "source_block",
    "income_concept",
    "income_label",
    "gini_grouped_trapezoid",
    "area_a_grouped",
    "area_b_grouped",
    "area_a_plus_b",
    "gini_pchip_interpolated",
    "area_a_pchip",
    "area_b_pchip",
    "gini_difference_pchip_minus_grouped",
    "interpolation_method",
    "interpolation_status",
    "source_citation",
    "pdf_page",
    "printed_page",
    "table_label",
    "note",
]


@dataclass
class GiniPoint:
    gini_id: str
    calendar_year: int
    tax_return_year: str
    geographic_scope: str
    source_table_id: str
    source_block: str
    income_concept: str
    income_label: str
    gini_grouped: float
    area_a_grouped: float
    area_b_grouped: float
    gini_pchip: float
    area_a_pchip: float
    area_b_pchip: float
    interpolation_method: str
    interpolation_status: str
    source_citation: str
    pdf_page: str
    printed_page: str
    table_label: str
    note: str


def number_or_none(value: str | None) -> float | None:
    value = clean(value)
    if not value:
        return None
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


def area_under_curve(samples: list[tuple[float, float]]) -> float:
    samples = sorted(samples)
    area = 0.0
    previous_x: float | None = None
    previous_y: float | None = None
    for x_value, y_value in samples:
        if previous_x is not None and previous_y is not None:
            width = x_value - previous_x
            if width > 0:
                area += width * (y_value + previous_y) / 2
        previous_x = x_value
        previous_y = y_value
    return max(0.0, min(0.5, area))


def gini_from_area_b(area_b: float) -> float:
    return max(0.0, min(1.0, 1.0 - 2.0 * area_b))


def read_interpolated_lookup(path: Path) -> dict[str, list[tuple[float, float]]]:
    lookup: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for row in read_csv(path):
        lorenz_id = clean(row.get("lorenz_id"))
        x_value = number_or_none(row.get("cumulative_population_share"))
        y_value = number_or_none(row.get("cumulative_income_share"))
        if lorenz_id and x_value is not None and y_value is not None:
            lookup[lorenz_id].append((x_value, y_value))
    return lookup


def build_gini_rows(manifest_csv: Path, interpolated_points_csv: Path) -> list[GiniPoint]:
    interpolated = read_interpolated_lookup(interpolated_points_csv)
    points: list[GiniPoint] = []
    for row in read_csv(manifest_csv):
        if clean(row.get("status")) != "generated":
            continue
        lorenz_id = clean(row.get("lorenz_id"))
        calendar_year = clean(row.get("calendar_year"))
        gini_grouped = number_or_none(row.get("gini_grouped"))
        if not lorenz_id or not calendar_year.isdigit() or gini_grouped is None:
            continue
        samples = interpolated.get(lorenz_id, [])
        area_b_pchip = area_under_curve(samples) if samples else (1.0 - gini_grouped) / 2.0
        gini_pchip = gini_from_area_b(area_b_pchip)
        area_b_grouped = (1.0 - gini_grouped) / 2.0
        points.append(
            GiniPoint(
                gini_id=f"irpf_gini_{calendar_year}_{clean(row.get('source_table_id'))}",
                calendar_year=int(calendar_year),
                tax_return_year=clean(row.get("tax_return_year")),
                geographic_scope=clean(row.get("geographic_scope")),
                source_table_id=clean(row.get("source_table_id")),
                source_block=clean(row.get("source_block")),
                income_concept="net_income",
                income_label=clean(row.get("income_label")) or "Net income",
                gini_grouped=gini_grouped,
                area_a_grouped=gini_grouped / 2.0,
                area_b_grouped=area_b_grouped,
                gini_pchip=gini_pchip,
                area_a_pchip=0.5 - area_b_pchip,
                area_b_pchip=area_b_pchip,
                interpolation_method=clean(row.get("interpolation_method")),
                interpolation_status=clean(row.get("interpolation_status")),
                source_citation=ascii_text(row.get("source_citation")),
                pdf_page=clean(row.get("pdf_page")),
                printed_page=clean(row.get("printed_page")),
                table_label=clean(row.get("table_label")),
                note=ascii_text(row.get("note")),
            )
        )
    return sorted(points, key=lambda item: (item.calendar_year, item.geographic_scope, item.source_table_id))


def gini_rows_for_csv(points: list[GiniPoint]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for point in points:
        rows.append(
            {
                "gini_id": point.gini_id,
                "calendar_year": str(point.calendar_year),
                "tax_return_year": point.tax_return_year,
                "geographic_scope": point.geographic_scope,
                "source_table_id": point.source_table_id,
                "source_block": point.source_block,
                "income_concept": point.income_concept,
                "income_label": point.income_label,
                "gini_grouped_trapezoid": f"{point.gini_grouped:.12f}",
                "area_a_grouped": f"{point.area_a_grouped:.12f}",
                "area_b_grouped": f"{point.area_b_grouped:.12f}",
                "area_a_plus_b": "0.500000000000",
                "gini_pchip_interpolated": f"{point.gini_pchip:.12f}",
                "area_a_pchip": f"{point.area_a_pchip:.12f}",
                "area_b_pchip": f"{point.area_b_pchip:.12f}",
                "gini_difference_pchip_minus_grouped": f"{point.gini_pchip - point.gini_grouped:.12f}",
                "interpolation_method": point.interpolation_method,
                "interpolation_status": point.interpolation_status,
                "source_citation": point.source_citation,
                "pdf_page": point.pdf_page,
                "printed_page": point.printed_page,
                "table_label": point.table_label,
                "note": point.note,
            }
        )
    return rows


def compact_identifier(value: str | None) -> str:
    normalized = unicodedata.normalize("NFKD", clean(value))
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return "".join(character for character in ascii_value if character.isalnum())


def concept_style(concept: str) -> dict[str, object]:
    return CONCEPT_STYLES.get(
        concept,
        {"label": concept or "Unclassified", "color": (0.35, 0.35, 0.35), "hex": "#595959"},
    )


def source_is_all_available_auxiliary(source_table_id: str) -> bool:
    lowered = source_table_id.lower()
    return any(marker in lowered for marker in ALL_AVAILABLE_SKIP_MARKERS)


def choose_all_available_income_field(rows: list[dict[str, str]]) -> tuple[str, str, str] | None:
    minimum = max(3, math.ceil(len(rows) * 0.75))
    for field, label, concept in ALL_AVAILABLE_INCOME_FIELDS:
        values = [number_or_none(row.get(field)) for row in rows]
        usable = [value for value in values if value is not None and value >= 0]
        if len(usable) >= minimum:
            return field, label, concept
    return None


def metadata_by_year_scope(metadata_csv: Path) -> dict[tuple[str, str], list[dict[str, str]]]:
    lookup: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in read_csv(metadata_csv):
        if clean(row.get("project_has_data")) != "1":
            continue
        lookup[(clean(row.get("calendar_year")), clean(row.get("geographic_scope")))].append(row)
    return lookup


def metadata_match_score(
    metadata_lookup: dict[tuple[str, str], list[dict[str, str]]],
    year: str,
    geographic_scope: str,
    source_table_id: str,
    source_block: str,
) -> int:
    source_table_compact = compact_identifier(source_table_id)
    source_block_compact = compact_identifier(source_block)
    score = 0
    for row in metadata_lookup.get((year, geographic_scope), []):
        wanted_source_block = compact_identifier(row.get("source_block"))
        if wanted_source_block and (
            wanted_source_block in source_table_compact or wanted_source_block in source_block_compact
        ):
            score = max(score, 4)

        related = [
            compact_identifier(value)
            for value in clean(row.get("related_sqlite_tables")).split(";")
            if clean(value)
        ]
        if any(
            value and (value == source_table_compact or value in source_table_compact or source_table_compact in value)
            for value in related
        ):
            score = max(score, 2)
    return score


def source_preference_key(point: GiniPoint, metadata_score: int, row_count: int) -> tuple[int, int, int]:
    source_table_id = point.source_table_id.lower()
    bracket_like = int("faixas" in source_table_id or "intervalos" in source_table_id)
    return (metadata_score, bracket_like, row_count)


def area_b_from_lorenz_points(points: list[LorenzPoint]) -> float:
    area = 0.0
    previous_x = 0.0
    previous_y = 0.0
    for point in points[1:]:
        area += (point.income_share + previous_y) * (point.population_share - previous_x) / 2.0
        previous_x = point.population_share
        previous_y = point.income_share
    return max(0.0, min(0.5, area))


def make_all_available_gini_point(
    rows: list[dict[str, str]],
    output_dir: Path,
) -> tuple[GiniPoint | None, int]:
    first = rows[0]
    source_table_id = clean(first.get("source_table_id"))
    if source_is_all_available_auxiliary(source_table_id):
        return None, 0

    frequency = choose_frequency_field(rows)
    income = choose_all_available_income_field(rows)
    if frequency is None or income is None:
        return None, 0

    frequency_field, _frequency_label = frequency
    income_field, income_label, income_concept = income
    prepared: list[tuple[dict[str, str], float, float]] = []
    for row in sorted(rows, key=sort_key):
        frequency_count = number_or_none(row.get(frequency_field))
        income_value = number_or_none(row.get(income_field))
        if frequency_count is None or income_value is None:
            continue
        if frequency_count < 0 or income_value < 0:
            return None, 0
        prepared.append((row, frequency_count, income_value))

    if len(prepared) < 3:
        return None, 0

    total_count = sum(item[1] for item in prepared)
    total_income = sum(item[2] for item in prepared)
    if total_count <= 0 or total_income <= 0:
        return None, 0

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
    for row, frequency_count, income_value in prepared:
        cumulative_count += frequency_count
        cumulative_income += income_value
        points.append(
            LorenzPoint(
                source_row_number=clean(row.get("source_row_number")),
                bracket_order=sort_key(row)[0],
                bracket_label=clean(row.get("codigo_faixa")) or clean(row.get("source_row_number")),
                frequency_count=frequency_count,
                income_value=income_value,
                cumulative_count=cumulative_count,
                total_count=total_count,
                cumulative_income=cumulative_income,
                total_income=total_income,
                population_share=cumulative_count / total_count,
                income_share=cumulative_income / total_income,
                point_type="published_bracket",
            )
        )

    area_b_grouped = area_b_from_lorenz_points(points)
    gini_grouped = gini_from_area_b(area_b_grouped)
    interpolated_samples = shape_preserving_cubic_samples(points)
    sample_xy = [(sample[2], sample[3]) for sample in interpolated_samples]
    area_b_pchip = area_under_curve(sample_xy) if sample_xy else area_b_grouped
    gini_pchip = gini_from_area_b(area_b_pchip)

    year = clean(first.get("calendar_year"))
    geographic_scope = english_scope(clean(first.get("geographic_scope")))
    source_block = clean(first_present(rows, "source_block") or first_present(rows, "fonte_bloco"))
    note = (
        f"Grouped Gini calculated from the source table using {income_label.lower()} "
        f"from the source column {income_field}. This all-available series changes income concept over time; "
        "use it for coverage, not as a fully comparable net-income trend."
    )
    if geographic_scope and geographic_scope.lower() != "brazil":
        note += f" Regional/local series: {geographic_scope}."
    if len(note) > 620:
        note = note[:617].rstrip() + "..."

    point = GiniPoint(
        gini_id=f"irpf_gini_all_{year}_{slugify(source_table_id, 86)}",
        calendar_year=int(year),
        tax_return_year=clean(first_present(rows, "tax_return_year") or first_present(rows, "ano_exercicio")),
        geographic_scope=geographic_scope,
        source_table_id=source_table_id,
        source_block=source_block,
        income_concept=income_concept,
        income_label=income_label,
        gini_grouped=gini_grouped,
        area_a_grouped=gini_grouped / 2.0,
        area_b_grouped=area_b_grouped,
        gini_pchip=gini_pchip,
        area_a_pchip=0.5 - area_b_pchip,
        area_b_pchip=area_b_pchip,
        interpolation_method=INTERPOLATION_METHOD,
        interpolation_status=interpolation_status(interpolated_samples),
        source_citation=ascii_text(first_present(rows, "fonte")),
        pdf_page=clean(first_present(rows, "pagina_pdf") or first_present(rows, "pagina_pdf_tabela")),
        printed_page=clean(first_present(rows, "pagina_impressa") or first_present(rows, "pagina_impressa_tabela")),
        table_label=english_table_label(first_present(rows, "quadro") or first_present(rows, "tabela")),
        note=ascii_text(note),
    )
    return point, len(prepared)


def build_all_available_gini_rows(
    brackets_csv: Path,
    metadata_csv: Path,
    output_dir: Path,
) -> list[GiniPoint]:
    metadata_lookup = metadata_by_year_scope(metadata_csv)
    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in read_csv(brackets_csv):
        grouped[group_key(row)].append(row)

    candidates: list[tuple[GiniPoint, int, int]] = []
    for key, rows in grouped.items():
        year, source_table_id, source_block, geographic_scope = key
        point, row_count = make_all_available_gini_point(rows, output_dir)
        if point is None:
            continue
        score = metadata_match_score(
            metadata_lookup,
            year,
            geographic_scope,
            source_table_id,
            source_block,
        )
        candidates.append((point, score, row_count))

    selected: dict[tuple[int, str], tuple[GiniPoint, int, int]] = {}
    for point, score, row_count in candidates:
        key = (point.calendar_year, point.geographic_scope)
        current = selected.get(key)
        if current is None:
            selected[key] = (point, score, row_count)
            continue
        if source_preference_key(point, score, row_count) > source_preference_key(*current):
            selected[key] = (point, score, row_count)

    return sorted(
        (item[0] for item in selected.values()),
        key=lambda point: (point.calendar_year, point.geographic_scope, point.source_table_id),
    )


def nice_y_domain(points: list[GiniPoint]) -> tuple[float, float, list[float]]:
    values = [point.gini_grouped for point in points]
    lower = max(0.0, math.floor((min(values) - 0.025) * 20) / 20)
    upper = min(1.0, math.ceil((max(values) + 0.025) * 20) / 20)
    ticks: list[float] = []
    current = lower
    while current <= upper + 1e-9:
        ticks.append(round(current, 2))
        current += 0.05
    return lower, upper, ticks


def x_ticks(min_year: int, max_year: int, step: int = 5) -> list[int]:
    start = (min_year // step) * step
    if start < min_year:
        start += step
    return list(range(start, max_year + 1, step))


def group_by_scope(points: list[GiniPoint]) -> dict[str, list[GiniPoint]]:
    grouped: dict[str, list[GiniPoint]] = defaultdict(list)
    for point in points:
        grouped[point.geographic_scope].append(point)
    return {key: sorted(value, key=lambda item: item.calendar_year) for key, value in grouped.items()}


def group_by_scope_and_concept(points: list[GiniPoint]) -> dict[tuple[str, str], list[GiniPoint]]:
    grouped: dict[tuple[str, str], list[GiniPoint]] = defaultdict(list)
    for point in points:
        grouped[(point.geographic_scope, point.income_concept)].append(point)
    return {key: sorted(value, key=lambda item: item.calendar_year) for key, value in grouped.items()}


def scope_style(scope: str) -> dict[str, object]:
    return SCOPE_STYLES.get(scope, {"label": scope, "color": (0.35, 0.35, 0.35), "hex": "#595959"})


def format_gini(value: float) -> str:
    return f"{value:.3f}"


def svg_text(x: float, y: float, text: str, **attrs: str) -> str:
    clean_attrs = {}
    for key, value in attrs.items():
        attr_name = key[:-1] if key.endswith("_") else key
        clean_attrs[attr_name.replace("_", "-")] = value
    attr_text = " ".join(f'{key}="{escape(str(value))}"' for key, value in clean_attrs.items())
    return f'<text x="{x:.1f}" y="{y:.1f}" {attr_text}>{escape(ascii_text(text))}</text>'


def write_svg(path: Path, points: list[GiniPoint]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    min_year = min(point.calendar_year for point in points)
    max_year = max(point.calendar_year for point in points)
    min_y, max_y, y_ticks = nice_y_domain(points)
    plot_width = SVG_WIDTH - PLOT_LEFT - PLOT_RIGHT
    plot_height = SVG_HEIGHT - PLOT_TOP - PLOT_BOTTOM
    frame_bottom = PLOT_TOP + plot_height

    def x_pos(year: int) -> float:
        return linear_scale(year, min_year, max_year, PLOT_LEFT, PLOT_LEFT + plot_width)

    def y_pos(value: float) -> float:
        return linear_scale(value, min_y, max_y, frame_bottom, PLOT_TOP)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;fill:#202124}",
        ".title{font-size:52px;font-weight:700}",
        ".subtitle{font-size:30px;fill:#4a4f55}",
        ".axis{font-size:34px;fill:#30343a}",
        ".tick{font-size:28px;fill:#4a4f55}",
        ".note{font-size:26px;fill:#4a4f55}",
        ".grid{stroke:#d8dde3;stroke-width:1}",
        ".frame{stroke:#7f8790;stroke-width:1;fill:none}",
        "</style>",
        f'<rect x="0" y="0" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" fill="#ffffff"/>',
        svg_text(50, 70, "IRPF compatible net-income Gini series", class_="title"),
        svg_text(
            50,
            116,
            "Gini = A / (A + B), with A + B = 0.5. Main line uses grouped trapezoids from published Lorenz points.",
            class_="subtitle",
        ),
    ]

    for tick in x_ticks(min_year, max_year):
        x = x_pos(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{PLOT_TOP}" x2="{x:.1f}" y2="{frame_bottom}" class="grid"/>')
        parts.append(svg_text(x, frame_bottom + 42, str(tick), class_="tick", text_anchor="middle"))
    for tick in y_ticks:
        y = y_pos(tick)
        parts.append(f'<line x1="{PLOT_LEFT}" y1="{y:.1f}" x2="{PLOT_LEFT + plot_width}" y2="{y:.1f}" class="grid"/>')
        parts.append(svg_text(PLOT_LEFT - 18, y + 10, format_gini(tick), class_="tick", text_anchor="end"))

    parts.append(f'<rect x="{PLOT_LEFT}" y="{PLOT_TOP}" width="{plot_width}" height="{plot_height}" class="frame"/>')

    grouped = group_by_scope(points)
    legend_x = PLOT_LEFT + 18
    legend_y = PLOT_TOP + 34
    for legend_index, scope in enumerate(["Brazil", "Distrito Federal", "Guanabara"]):
        if scope not in grouped:
            continue
        style = scope_style(scope)
        color = str(style["hex"])
        lx = legend_x + legend_index * 300
        parts.append(f'<circle cx="{lx:.1f}" cy="{legend_y - 8:.1f}" r="8" fill="{color}"/>')
        parts.append(svg_text(lx + 16, legend_y, str(style["label"]), class_="tick"))

    for scope, scope_points in grouped.items():
        style = scope_style(scope)
        color = str(style["hex"])
        current_path: list[str] = []
        previous_year: int | None = None
        for point in scope_points:
            command = "M" if not current_path or previous_year is None or point.calendar_year - previous_year > 1 else "L"
            if command == "M" and len(current_path) > 1:
                parts.append(
                    f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
                )
                current_path = []
            current_path.append(f"{command} {x_pos(point.calendar_year):.1f},{y_pos(point.gini_grouped):.1f}")
            previous_year = point.calendar_year
        if len(current_path) > 1:
            parts.append(
                f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
            )
        for point in scope_points:
            title = (
                f"{point.calendar_year} {scope}: grouped Gini = {point.gini_grouped:.6f}; "
                f"PCHIP Gini = {point.gini_pchip:.6f}"
            )
            parts.append(
                f'<circle cx="{x_pos(point.calendar_year):.1f}" cy="{y_pos(point.gini_grouped):.1f}" r="8" fill="{color}">'
                f"<title>{escape(title)}</title></circle>"
            )

    parts.append(svg_text(PLOT_LEFT + plot_width / 2, SVG_HEIGHT - 110, "Calendar year", class_="axis", text_anchor="middle"))
    parts.append(
        f'<text class="axis" transform="translate(56,{PLOT_TOP + plot_height / 2:.1f}) rotate(-90)" '
        f'text-anchor="middle">Grouped Gini coefficient</text>'
    )
    note = (
        "Compatible net-income series only. Lines connect adjacent available years within the same geographic scope. "
        "Regional series are not directly comparable with Brazil. PCHIP-smoothed Gini values are included in the CSV."
    )
    for index, line in enumerate(textwrap.wrap(note, width=130, break_long_words=False)):
        parts.append(svg_text(50, SVG_HEIGHT - 58 + index * 32, line, class_="note"))
    parts.append("</svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def draw_pdf_chart(pdf: canvas.Canvas, points: list[GiniPoint], page_width: float, page_height: float) -> None:
    min_year = min(point.calendar_year for point in points)
    max_year = max(point.calendar_year for point in points)
    min_y, max_y, y_ticks = nice_y_domain(points)
    left = 78
    right = 48
    top = 104
    bottom = 112
    plot_width = page_width - left - right
    plot_height = page_height - top - bottom
    frame_bottom = bottom
    frame_top = bottom + plot_height

    def x_pos(year: int) -> float:
        return linear_scale(year, min_year, max_year, left, left + plot_width)

    def y_pos(value: float) -> float:
        return linear_scale(value, min_y, max_y, frame_bottom, frame_top)

    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(34, page_height - 38, "IRPF compatible net-income Gini series")
    pdf.setFont("Helvetica", 10.5)
    pdf.drawString(
        34,
        page_height - 58,
        "Gini = A / (A + B), with A + B = 0.5. Main line uses grouped trapezoids from published Lorenz points.",
    )

    pdf.setStrokeColorRGB(0.84, 0.86, 0.89)
    pdf.setLineWidth(0.45)
    pdf.setFont("Helvetica", 8.5)
    for tick in x_ticks(min_year, max_year):
        tick_x = x_pos(tick)
        pdf.line(tick_x, frame_bottom, tick_x, frame_top)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawCentredString(tick_x, frame_bottom - 16, str(tick))
    for tick in y_ticks:
        tick_y = y_pos(tick)
        pdf.line(left, tick_y, left + plot_width, tick_y)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawRightString(left - 9, tick_y - 3, format_gini(tick))

    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)

    grouped = group_by_scope(points)
    legend_x = left + 12
    legend_y = frame_top - 18
    legend_index = 0
    for scope in ["Brazil", "Distrito Federal", "Guanabara"]:
        if scope not in grouped:
            continue
        style = scope_style(scope)
        red, green, blue = style["color"]  # type: ignore[misc]
        lx = legend_x + legend_index * 122
        pdf.setFillColorRGB(red, green, blue)
        pdf.circle(lx, legend_y, 4, stroke=0, fill=1)
        pdf.setFillColorRGB(0.18, 0.19, 0.21)
        pdf.setFont("Helvetica", 8.6)
        pdf.drawString(lx + 8, legend_y - 3, str(style["label"]))
        legend_index += 1

    for scope, scope_points in grouped.items():
        style = scope_style(scope)
        red, green, blue = style["color"]  # type: ignore[misc]
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.8)
        previous: GiniPoint | None = None
        for point in scope_points:
            if previous is not None and point.calendar_year - previous.calendar_year <= 1:
                pdf.line(
                    x_pos(previous.calendar_year),
                    y_pos(previous.gini_grouped),
                    x_pos(point.calendar_year),
                    y_pos(point.gini_grouped),
                )
            previous = point
        pdf.setFillColorRGB(red, green, blue)
        for point in scope_points:
            pdf.circle(x_pos(point.calendar_year), y_pos(point.gini_grouped), 3.0, stroke=0, fill=1)

    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica", 11.5)
    pdf.drawCentredString(left + plot_width / 2, 52, "Calendar year")
    pdf.saveState()
    pdf.translate(28, frame_bottom + plot_height / 2)
    pdf.rotate(90)
    pdf.drawCentredString(0, 0, "Grouped Gini coefficient")
    pdf.restoreState()

    note = (
        "Compatible net-income series only. Lines connect adjacent available years within the same geographic scope. "
        "Regional series are not directly comparable with Brazil. PCHIP-smoothed Gini values are included in the CSV."
    )
    pdf.setFillColorRGB(0.29, 0.31, 0.34)
    pdf.setFont("Helvetica", 8.3)
    y = 28
    for line in textwrap.wrap(note, width=140, break_long_words=False):
        pdf.drawString(34, y, line)
        y -= 10


def write_pdf(path: Path, points: list[GiniPoint]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    page_size = landscape(A4)
    pdf = canvas.Canvas(str(path), pagesize=page_size)
    draw_pdf_chart(pdf, points, page_size[0], page_size[1])
    pdf.save()


def write_all_available_svg(path: Path, points: list[GiniPoint]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    min_year = min(point.calendar_year for point in points)
    max_year = max(point.calendar_year for point in points)
    min_y, max_y, y_ticks = nice_y_domain(points)
    plot_width = SVG_WIDTH - PLOT_LEFT - PLOT_RIGHT
    plot_height = SVG_HEIGHT - PLOT_TOP - PLOT_BOTTOM
    frame_bottom = PLOT_TOP + plot_height

    def x_pos(year: int) -> float:
        return linear_scale(year, min_year, max_year, PLOT_LEFT, PLOT_LEFT + plot_width)

    def y_pos(value: float) -> float:
        return linear_scale(value, min_y, max_y, frame_bottom, PLOT_TOP)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;fill:#202124}",
        ".title{font-size:52px;font-weight:700}",
        ".subtitle{font-size:30px;fill:#4a4f55}",
        ".axis{font-size:34px;fill:#30343a}",
        ".tick{font-size:28px;fill:#4a4f55}",
        ".note{font-size:26px;fill:#4a4f55}",
        ".grid{stroke:#d8dde3;stroke-width:1}",
        ".frame{stroke:#7f8790;stroke-width:1;fill:none}",
        "</style>",
        f'<rect x="0" y="0" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" fill="#ffffff"/>',
        svg_text(50, 70, "IRPF Gini series - all available income concepts", class_="title"),
        svg_text(
            50,
            116,
            "Grouped trapezoid Gini estimates. Color marks the income concept used in each source table.",
            class_="subtitle",
        ),
    ]

    for tick in x_ticks(min_year, max_year, step=10):
        x = x_pos(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{PLOT_TOP}" x2="{x:.1f}" y2="{frame_bottom}" class="grid"/>')
        parts.append(svg_text(x, frame_bottom + 42, str(tick), class_="tick", text_anchor="middle"))
    for tick in y_ticks:
        y = y_pos(tick)
        parts.append(f'<line x1="{PLOT_LEFT}" y1="{y:.1f}" x2="{PLOT_LEFT + plot_width}" y2="{y:.1f}" class="grid"/>')
        parts.append(svg_text(PLOT_LEFT - 18, y + 10, format_gini(tick), class_="tick", text_anchor="end"))

    parts.append(f'<rect x="{PLOT_LEFT}" y="{PLOT_TOP}" width="{plot_width}" height="{plot_height}" class="frame"/>')

    legend_x = PLOT_LEFT + 18
    legend_y = PLOT_TOP + 34
    visible_concepts = [concept for concept in CONCEPT_STYLES if any(point.income_concept == concept for point in points)]
    for legend_index, concept in enumerate(visible_concepts):
        style = concept_style(concept)
        color = str(style["hex"])
        lx = legend_x + legend_index * 300
        parts.append(f'<circle cx="{lx:.1f}" cy="{legend_y - 8:.1f}" r="8" fill="{color}"/>')
        parts.append(svg_text(lx + 16, legend_y, str(style["label"]), class_="tick"))

    grouped = group_by_scope_and_concept(points)
    for (_scope, concept), series_points in grouped.items():
        style = concept_style(concept)
        color = str(style["hex"])
        current_path: list[str] = []
        previous_year: int | None = None
        for point in series_points:
            command = "M" if not current_path or previous_year is None or point.calendar_year - previous_year > 1 else "L"
            if command == "M" and len(current_path) > 1:
                parts.append(
                    f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
                )
                current_path = []
            current_path.append(f"{command} {x_pos(point.calendar_year):.1f},{y_pos(point.gini_grouped):.1f}")
            previous_year = point.calendar_year
        if len(current_path) > 1:
            parts.append(
                f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
            )
        for point in series_points:
            title = (
                f"{point.calendar_year} {point.geographic_scope}: grouped Gini = {point.gini_grouped:.6f}; "
                f"{point.income_label}"
            )
            parts.append(
                f'<circle cx="{x_pos(point.calendar_year):.1f}" cy="{y_pos(point.gini_grouped):.1f}" r="8" fill="{color}">'
                f"<title>{escape(title)}</title></circle>"
            )

    parts.append(svg_text(PLOT_LEFT + plot_width / 2, SVG_HEIGHT - 110, "Calendar year", class_="axis", text_anchor="middle"))
    parts.append(
        f'<text class="axis" transform="translate(56,{PLOT_TOP + plot_height / 2:.1f}) rotate(-90)" '
        f'text-anchor="middle">Grouped Gini coefficient</text>'
    )
    note = (
        "This coverage chart includes all usable source concepts. Lines connect adjacent years only within the same "
        "geographic scope and income concept; concept changes are methodological breaks."
    )
    for index, line in enumerate(textwrap.wrap(note, width=132, break_long_words=False)):
        parts.append(svg_text(50, SVG_HEIGHT - 58 + index * 32, line, class_="note"))
    parts.append("</svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def draw_all_available_pdf_chart(pdf: canvas.Canvas, points: list[GiniPoint], page_width: float, page_height: float) -> None:
    min_year = min(point.calendar_year for point in points)
    max_year = max(point.calendar_year for point in points)
    min_y, max_y, y_ticks = nice_y_domain(points)
    left = 78
    right = 48
    top = 104
    bottom = 112
    plot_width = page_width - left - right
    plot_height = page_height - top - bottom
    frame_bottom = bottom
    frame_top = bottom + plot_height

    def x_pos(year: int) -> float:
        return linear_scale(year, min_year, max_year, left, left + plot_width)

    def y_pos(value: float) -> float:
        return linear_scale(value, min_y, max_y, frame_bottom, frame_top)

    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(34, page_height - 38, "IRPF Gini series - all available income concepts")
    pdf.setFont("Helvetica", 10.5)
    pdf.drawString(
        34,
        page_height - 58,
        "Grouped trapezoid Gini estimates. Color marks the income concept used in each source table.",
    )

    pdf.setStrokeColorRGB(0.84, 0.86, 0.89)
    pdf.setLineWidth(0.45)
    pdf.setFont("Helvetica", 8.5)
    for tick in x_ticks(min_year, max_year, step=10):
        tick_x = x_pos(tick)
        pdf.line(tick_x, frame_bottom, tick_x, frame_top)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawCentredString(tick_x, frame_bottom - 16, str(tick))
    for tick in y_ticks:
        tick_y = y_pos(tick)
        pdf.line(left, tick_y, left + plot_width, tick_y)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawRightString(left - 9, tick_y - 3, format_gini(tick))

    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)

    visible_concepts = [concept for concept in CONCEPT_STYLES if any(point.income_concept == concept for point in points)]
    legend_x = left + 12
    legend_y = frame_top - 18
    for legend_index, concept in enumerate(visible_concepts):
        style = concept_style(concept)
        red, green, blue = style["color"]  # type: ignore[misc]
        lx = legend_x + legend_index * 112
        pdf.setFillColorRGB(red, green, blue)
        pdf.circle(lx, legend_y, 4, stroke=0, fill=1)
        pdf.setFillColorRGB(0.18, 0.19, 0.21)
        pdf.setFont("Helvetica", 8.6)
        pdf.drawString(lx + 8, legend_y - 3, str(style["label"]))

    for (_scope, concept), series_points in group_by_scope_and_concept(points).items():
        style = concept_style(concept)
        red, green, blue = style["color"]  # type: ignore[misc]
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.8)
        previous: GiniPoint | None = None
        for point in series_points:
            if previous is not None and point.calendar_year - previous.calendar_year <= 1:
                pdf.line(
                    x_pos(previous.calendar_year),
                    y_pos(previous.gini_grouped),
                    x_pos(point.calendar_year),
                    y_pos(point.gini_grouped),
                )
            previous = point
        pdf.setFillColorRGB(red, green, blue)
        for point in series_points:
            pdf.circle(x_pos(point.calendar_year), y_pos(point.gini_grouped), 3.0, stroke=0, fill=1)

    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica", 11.5)
    pdf.drawCentredString(left + plot_width / 2, 52, "Calendar year")
    pdf.saveState()
    pdf.translate(28, frame_bottom + plot_height / 2)
    pdf.rotate(90)
    pdf.drawCentredString(0, 0, "Grouped Gini coefficient")
    pdf.restoreState()

    note = (
        "This coverage chart includes all usable source concepts. Lines connect adjacent years only within the same "
        "geographic scope and income concept; concept changes are methodological breaks."
    )
    pdf.setFillColorRGB(0.29, 0.31, 0.34)
    pdf.setFont("Helvetica", 8.3)
    y = 28
    for line in textwrap.wrap(note, width=140, break_long_words=False):
        pdf.drawString(34, y, line)
        y -= 10


def write_all_available_pdf(path: Path, points: list[GiniPoint]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    page_size = landscape(A4)
    pdf = canvas.Canvas(str(path), pagesize=page_size)
    draw_all_available_pdf_chart(pdf, points, page_size[0], page_size[1])
    pdf.save()


def build_gini_series(
    lorenz_manifest_csv: Path = DEFAULT_LORENZ_MANIFEST,
    interpolated_points_csv: Path = DEFAULT_INTERPOLATED_POINTS,
    all_available_brackets_csv: Path = DEFAULT_ALL_AVAILABLE_BRACKETS,
    all_available_metadata_csv: Path = DEFAULT_ALL_AVAILABLE_METADATA,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    output_csv: Path = DEFAULT_GINI_CSV,
    output_pdf: Path = DEFAULT_GINI_PDF,
    output_svg: Path = DEFAULT_GINI_SVG,
    all_available_output_csv: Path = DEFAULT_ALL_AVAILABLE_GINI_CSV,
    all_available_output_pdf: Path = DEFAULT_ALL_AVAILABLE_GINI_PDF,
    all_available_output_svg: Path = DEFAULT_ALL_AVAILABLE_GINI_SVG,
) -> dict[str, int]:
    points = build_gini_rows(lorenz_manifest_csv, interpolated_points_csv)
    all_available_points = build_all_available_gini_rows(
        all_available_brackets_csv,
        all_available_metadata_csv,
        output_dir,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_csv, GINI_FIELDS, gini_rows_for_csv(points))
    write_svg(output_svg, points)
    write_pdf(output_pdf, points)
    write_csv(all_available_output_csv, GINI_FIELDS, gini_rows_for_csv(all_available_points))
    write_all_available_svg(all_available_output_svg, all_available_points)
    write_all_available_pdf(all_available_output_pdf, all_available_points)
    return {
        "gini_rows": len(points),
        "calendar_years": len({point.calendar_year for point in points}),
        "geographic_scopes": len({point.geographic_scope for point in points}),
        "all_available_gini_rows": len(all_available_points),
        "all_available_calendar_years": len({point.calendar_year for point in all_available_points}),
        "all_available_geographic_scopes": len({point.geographic_scope for point in all_available_points}),
        "all_available_income_concepts": len({point.income_concept for point in all_available_points}),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build grouped Gini series from generated IRPF Lorenz curves.")
    parser.add_argument("--lorenz-manifest", type=Path, default=DEFAULT_LORENZ_MANIFEST)
    parser.add_argument("--interpolated-points", type=Path, default=DEFAULT_INTERPOLATED_POINTS)
    parser.add_argument("--all-available-brackets", type=Path, default=DEFAULT_ALL_AVAILABLE_BRACKETS)
    parser.add_argument("--all-available-metadata", type=Path, default=DEFAULT_ALL_AVAILABLE_METADATA)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_GINI_CSV)
    parser.add_argument("--output-pdf", type=Path, default=DEFAULT_GINI_PDF)
    parser.add_argument("--output-svg", type=Path, default=DEFAULT_GINI_SVG)
    parser.add_argument("--all-available-output-csv", type=Path, default=DEFAULT_ALL_AVAILABLE_GINI_CSV)
    parser.add_argument("--all-available-output-pdf", type=Path, default=DEFAULT_ALL_AVAILABLE_GINI_PDF)
    parser.add_argument("--all-available-output-svg", type=Path, default=DEFAULT_ALL_AVAILABLE_GINI_SVG)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = build_gini_series(
        lorenz_manifest_csv=args.lorenz_manifest,
        interpolated_points_csv=args.interpolated_points,
        all_available_brackets_csv=args.all_available_brackets,
        all_available_metadata_csv=args.all_available_metadata,
        output_dir=args.output_dir,
        output_csv=args.output_csv,
        output_pdf=args.output_pdf,
        output_svg=args.output_svg,
        all_available_output_csv=args.all_available_output_csv,
        all_available_output_pdf=args.all_available_output_pdf,
        all_available_output_svg=args.all_available_output_svg,
    )
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
