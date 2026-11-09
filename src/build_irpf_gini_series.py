from __future__ import annotations

import argparse
import math
import textwrap
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A3, A4, landscape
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
from inequality_indices import InequalityIndices, calculate_inequality_indices


DEFAULT_LORENZ_TABLES_DIR = ROOT / "assets" / "tables_analysis_trusted" / "lorenz"
DEFAULT_LORENZ_MANIFEST = DEFAULT_LORENZ_TABLES_DIR / "irpf_lorenz_manifest.csv"
DEFAULT_LORENZ_POINTS = DEFAULT_LORENZ_TABLES_DIR / "irpf_lorenz_points.csv"
DEFAULT_INTERPOLATED_POINTS = (
    DEFAULT_LORENZ_TABLES_DIR / "irpf_lorenz_interpolated_points.csv"
)
DEFAULT_OUTPUT_DIR = ROOT / "assets" / "figures_analysis_trusted" / "gini"
DEFAULT_GINI_TABLES_DIR = ROOT / "assets" / "tables_analysis_trusted" / "gini"
DEFAULT_GINI_CSV = DEFAULT_GINI_TABLES_DIR / "irpf_gini_series.csv"
DEFAULT_GINI_PDF = DEFAULT_OUTPUT_DIR / "irpf_gini_series.pdf"
DEFAULT_GINI_SVG = DEFAULT_OUTPUT_DIR / "irpf_gini_series.svg"
DEFAULT_ALL_AVAILABLE_BRACKETS = (
    ROOT / "data" / "trusted" / "irpf_distribution_brackets_analysis_all_income_concepts.csv"
)
DEFAULT_ALL_AVAILABLE_METADATA = ROOT / "data" / "metadata" / "irpf_distribution_source_metadata_yearly.csv"
DEFAULT_ALL_AVAILABLE_GINI_CSV = DEFAULT_GINI_TABLES_DIR / "irpf_gini_all_available_income_concepts.csv"
DEFAULT_ALL_AVAILABLE_GINI_PDF = DEFAULT_OUTPUT_DIR / "irpf_gini_all_available_income_concepts.pdf"
DEFAULT_ALL_AVAILABLE_GINI_SVG = DEFAULT_OUTPUT_DIR / "irpf_gini_all_available_income_concepts.svg"
DEFAULT_INEQUALITY_OUTPUT_DIR = ROOT / "assets" / "figures_analysis_trusted" / "inequality"
DEFAULT_INEQUALITY_TABLES_DIR = ROOT / "assets" / "tables_analysis_trusted" / "inequality"
DEFAULT_INEQUALITY_CSV = DEFAULT_INEQUALITY_TABLES_DIR / "irpf_inequality_indices_series.csv"
DEFAULT_INEQUALITY_PDF = DEFAULT_INEQUALITY_OUTPUT_DIR / "irpf_inequality_indices_series.pdf"
DEFAULT_INEQUALITY_SVG = DEFAULT_INEQUALITY_OUTPUT_DIR / "irpf_inequality_indices_series.svg"
DEFAULT_ALL_AVAILABLE_INEQUALITY_CSV = (
    DEFAULT_INEQUALITY_TABLES_DIR / "irpf_inequality_indices_all_available_income_concepts.csv"
)
DEFAULT_ALL_AVAILABLE_INEQUALITY_PDF = (
    DEFAULT_INEQUALITY_OUTPUT_DIR / "irpf_inequality_indices_all_available_income_concepts.pdf"
)
DEFAULT_ALL_AVAILABLE_INEQUALITY_ONE_PAGE_PDF = (
    DEFAULT_INEQUALITY_OUTPUT_DIR / "irpf_inequality_indices_all_available_income_concepts_one_page.pdf"
)
DEFAULT_ALL_AVAILABLE_INEQUALITY_SVG = (
    DEFAULT_INEQUALITY_OUTPUT_DIR / "irpf_inequality_indices_all_available_income_concepts.svg"
)

SVG_WIDTH = 1800
SVG_HEIGHT = 1100
PLOT_LEFT = 155
PLOT_RIGHT = 100
PLOT_TOP = 150
PLOT_BOTTOM = 230
ALL_AVAILABLE_X_MIN = 1925
ALL_AVAILABLE_X_MAX = 2030
ALL_AVAILABLE_X_LABEL_STEP = 5
Y_MINOR_GRID_STEP = 0.025
INEQUALITY_SVG_WIDTH = 2400
INEQUALITY_SVG_HEIGHT = 1600

INEQUALITY_METRICS = [
    ("gini", "Gini coefficient [1]", 0.0, 1.0, 0.05),
    ("zanardi", "Zanardi asymmetry index [2]", -1.0, 1.0, 0.10),
    ("kolkata", "Kolkata index k [3]", 0.5, 1.0, 0.05),
    ("pietra", "Pietra index P [4]", 0.0, 1.0, 0.05),
    ("area_b", "Area B under the Lorenz curve [5]", 0.0, 0.5, 0.025),
]

SCOPE_STYLES = {
    "Brazil": {
        "label": "Brazil",
        "color": (0.18, 0.44, 0.62),
        "hex": "#2f6f9f",
        "svg_dash": "",
        "pdf_dash": (),
        "marker": "circle",
    },
    "Brazil (geographically extrapolated)": {
        "label": "Brazil estimate",
        "color": (0.42, 0.36, 0.62),
        "hex": "#6b5c9e",
        "svg_dash": "12 7",
        "pdf_dash": (6, 3.5),
        "marker": "triangle",
    },
    "Distrito Federal": {
        "label": "Distrito Federal",
        "color": (0.75, 0.35, 0.16),
        "hex": "#bf5928",
        "svg_dash": "18 10",
        "pdf_dash": (9, 5),
        "marker": "square",
    },
    "Guanabara": {
        "label": "Guanabara",
        "color": (0.22, 0.50, 0.28),
        "hex": "#397f47",
        "svg_dash": "18 8 3 8",
        "pdf_dash": (9, 4, 1.5, 4),
        "marker": "diamond",
    },
}

CONCEPT_STYLES = {
    "net_income": {
        "label": "Net income",
        "color": (0.18, 0.44, 0.62),
        "hex": "#2f6f9f",
        "svg_dash": "",
        "pdf_dash": (),
        "marker": "circle",
    },
    "gross_income": {
        "label": "Gross income",
        "color": (0.75, 0.35, 0.16),
        "hex": "#bf5928",
        "svg_dash": "18 10",
        "pdf_dash": (9, 5),
        "marker": "square",
    },
    "taxable_income": {
        "label": "Taxable income",
        "color": (0.45, 0.38, 0.68),
        "hex": "#735fac",
        "svg_dash": "18 8 3 8",
        "pdf_dash": (9, 4, 1.5, 4),
        "marker": "diamond",
    },
    "total_income": {
        "label": "Total income",
        "color": (0.22, 0.50, 0.28),
        "hex": "#397f47",
        "svg_dash": "3 7",
        "pdf_dash": (1.5, 3.5),
        "marker": "triangle",
    },
}

ALL_AVAILABLE_INCOME_FIELDS = [
    ("estimated_brazil_net_income_total", "Estimated net income total", "net_income"),
    ("net_income_total_cr_thousand", "Net income total", "net_income"),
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
    ("renda_bruta_total_rs_milhoes", "Total income", "total_income"),
    ("renda_bruta_total_rs", "Total income", "total_income"),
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

INEQUALITY_FIELDS = [
    "inequality_id",
    "calendar_year",
    "tax_return_year",
    "geographic_scope",
    "source_table_id",
    "source_block",
    "income_concept",
    "income_label",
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
    "gini_pchip_interpolated",
    "zanardi_pchip_interpolated",
    "kolkata_pchip_interpolated",
    "kolkata_normalized_pchip_interpolated",
    "pietra_pchip_interpolated",
    "area_a_pchip",
    "area_b_pchip",
    "discriminant_population_share_pchip",
    "discriminant_income_share_pchip",
    "poor_segment_gini_pchip",
    "rich_segment_gini_pchip",
    "gini_difference_pchip_minus_grouped",
    "zanardi_difference_pchip_minus_grouped",
    "kolkata_difference_pchip_minus_grouped",
    "pietra_difference_pchip_minus_grouped",
    "area_b_difference_pchip_minus_grouped",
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
    primary_gini_grouped: float
    grouped_indices: InequalityIndices
    pchip_indices: InequalityIndices
    interpolation_method: str
    interpolation_status: str
    source_citation: str
    pdf_page: str
    printed_page: str
    table_label: str
    note: str

    @property
    def gini_grouped(self) -> float:
        return self.primary_gini_grouped

    @property
    def area_a_grouped(self) -> float:
        return self.primary_gini_grouped / 2.0

    @property
    def area_b_grouped(self) -> float:
        return (1.0 - self.primary_gini_grouped) / 2.0

    @property
    def gini_pchip(self) -> float:
        return self.pchip_indices.gini

    @property
    def area_a_pchip(self) -> float:
        return self.pchip_indices.area_a

    @property
    def area_b_pchip(self) -> float:
        return self.pchip_indices.area_b


def number_or_none(value: str | None) -> float | None:
    value = clean(value)
    if not value:
        return None
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


def read_lorenz_lookup(path: Path) -> dict[str, list[tuple[float, float]]]:
    lookup: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for row in read_csv(path):
        lorenz_id = clean(row.get("lorenz_id"))
        x_value = number_or_none(row.get("cumulative_population_share"))
        y_value = number_or_none(row.get("cumulative_income_share"))
        if lorenz_id and x_value is not None and y_value is not None:
            lookup[lorenz_id].append((x_value, y_value))
    return lookup


def build_gini_rows(
    manifest_csv: Path,
    grouped_points_csv: Path,
    interpolated_points_csv: Path,
) -> list[GiniPoint]:
    grouped = read_lorenz_lookup(grouped_points_csv)
    interpolated = read_lorenz_lookup(interpolated_points_csv)
    points: list[GiniPoint] = []
    for row in read_csv(manifest_csv):
        if clean(row.get("status")) != "generated":
            continue
        lorenz_id = clean(row.get("lorenz_id"))
        calendar_year = clean(row.get("calendar_year"))
        gini_grouped = number_or_none(row.get("gini_grouped"))
        if not lorenz_id or not calendar_year.isdigit() or gini_grouped is None:
            continue
        grouped_samples = grouped.get(lorenz_id, [])
        if not grouped_samples:
            continue
        grouped_indices = calculate_inequality_indices(grouped_samples)
        if abs(grouped_indices.gini - gini_grouped) > 1e-8:
            raise ValueError(
                f"Grouped Gini mismatch for {lorenz_id}: "
                f"manifest={gini_grouped:.12f}, recalculated={grouped_indices.gini:.12f}"
            )
        pchip_samples = interpolated.get(lorenz_id, [])
        pchip_indices = (
            calculate_inequality_indices(pchip_samples)
            if pchip_samples
            else grouped_indices
        )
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
                primary_gini_grouped=gini_grouped,
                grouped_indices=grouped_indices,
                pchip_indices=pchip_indices,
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


def inequality_rows_for_csv(points: list[GiniPoint]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for point in points:
        grouped = point.grouped_indices
        pchip = point.pchip_indices
        rows.append(
            {
                "inequality_id": point.gini_id.replace("irpf_gini", "irpf_inequality", 1),
                "calendar_year": str(point.calendar_year),
                "tax_return_year": point.tax_return_year,
                "geographic_scope": point.geographic_scope,
                "source_table_id": point.source_table_id,
                "source_block": point.source_block,
                "income_concept": point.income_concept,
                "income_label": point.income_label,
                "primary_estimator": "grouped_piecewise_linear_from_analysis_brackets",
                "gini_grouped_trapezoid": f"{grouped.gini:.12f}",
                "zanardi_grouped_piecewise_linear": f"{grouped.zanardi:.12f}",
                "kolkata_grouped_piecewise_linear": f"{grouped.kolkata:.12f}",
                "kolkata_normalized_grouped_piecewise_linear": f"{grouped.kolkata_normalized:.12f}",
                "pietra_grouped_piecewise_linear": f"{grouped.pietra:.12f}",
                "area_a_grouped": f"{grouped.area_a:.12f}",
                "area_b_grouped": f"{grouped.area_b:.12f}",
                "discriminant_population_share_grouped": (
                    f"{grouped.discriminant_population_share:.12f}"
                ),
                "discriminant_income_share_grouped": f"{grouped.discriminant_income_share:.12f}",
                "poor_segment_gini_grouped": f"{grouped.poor_segment_gini:.12f}",
                "rich_segment_gini_grouped": f"{grouped.rich_segment_gini:.12f}",
                "gini_pchip_interpolated": f"{pchip.gini:.12f}",
                "zanardi_pchip_interpolated": f"{pchip.zanardi:.12f}",
                "kolkata_pchip_interpolated": f"{pchip.kolkata:.12f}",
                "kolkata_normalized_pchip_interpolated": f"{pchip.kolkata_normalized:.12f}",
                "pietra_pchip_interpolated": f"{pchip.pietra:.12f}",
                "area_a_pchip": f"{pchip.area_a:.12f}",
                "area_b_pchip": f"{pchip.area_b:.12f}",
                "discriminant_population_share_pchip": (
                    f"{pchip.discriminant_population_share:.12f}"
                ),
                "discriminant_income_share_pchip": f"{pchip.discriminant_income_share:.12f}",
                "poor_segment_gini_pchip": f"{pchip.poor_segment_gini:.12f}",
                "rich_segment_gini_pchip": f"{pchip.rich_segment_gini:.12f}",
                "gini_difference_pchip_minus_grouped": f"{pchip.gini - grouped.gini:.12f}",
                "zanardi_difference_pchip_minus_grouped": f"{pchip.zanardi - grouped.zanardi:.12f}",
                "kolkata_difference_pchip_minus_grouped": f"{pchip.kolkata - grouped.kolkata:.12f}",
                "pietra_difference_pchip_minus_grouped": f"{pchip.pietra - grouped.pietra:.12f}",
                "area_b_difference_pchip_minus_grouped": f"{pchip.area_b - grouped.area_b:.12f}",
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
        {
            "label": concept or "Unclassified",
            "color": (0.35, 0.35, 0.35),
            "hex": "#595959",
            "svg_dash": "6 6",
            "pdf_dash": (3, 3),
            "marker": "circle",
        },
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
    bracket_like = int(
        "faixas" in source_table_id
        or "intervalos" in source_table_id
        or "brackets" in source_table_id
        or "geographically_adjusted" in source_table_id
    )
    return (metadata_score, bracket_like, row_count)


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

    grouped_samples = [(point.population_share, point.income_share) for point in points]
    grouped_indices = calculate_inequality_indices(grouped_samples)
    interpolated_samples = shape_preserving_cubic_samples(points)
    sample_xy = [(sample[2], sample[3]) for sample in interpolated_samples]
    pchip_indices = calculate_inequality_indices(sample_xy) if sample_xy else grouped_indices

    year = clean(first.get("calendar_year"))
    geographic_scope = english_scope(clean(first.get("geographic_scope")))
    source_block = clean(first_present(rows, "source_block") or first_present(rows, "fonte_bloco"))
    note = (
        f"Grouped Gini calculated from the source table using {income_label.lower()} "
        f"from the source column {income_field}. This all-available series changes income concept over time; "
        "use it for coverage, not as a fully comparable net-income trend."
    )
    if "geographically extrapolated" in geographic_scope.lower():
        note += " National estimate obtained by geographic extrapolation; not a directly published Brazil distribution."
    elif geographic_scope and geographic_scope.lower() != "brazil":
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
        primary_gini_grouped=grouped_indices.gini,
        grouped_indices=grouped_indices,
        pchip_indices=pchip_indices,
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


def numeric_ticks(minimum: float, maximum: float, step: float) -> list[float]:
    start = math.ceil((minimum - 1e-9) / step) * step
    ticks: list[float] = []
    current = start
    while current <= maximum + 1e-9:
        ticks.append(round(current, 6))
        current += step
    return ticks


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
    return SCOPE_STYLES.get(
        scope,
        {
            "label": scope,
            "color": (0.35, 0.35, 0.35),
            "hex": "#595959",
            "svg_dash": "6 6",
            "pdf_dash": (3, 3),
            "marker": "circle",
        },
    )


def svg_dash_attribute(style: dict[str, object]) -> str:
    dash = str(style.get("svg_dash", "")).strip()
    return f' stroke-dasharray="{dash}"' if dash else ""


def svg_series_marker(
    x: float,
    y: float,
    color: str,
    style: dict[str, object],
    *,
    size: float = 8,
    title: str = "",
) -> str:
    marker = str(style.get("marker", "circle"))
    title_element = f"<title>{escape(title)}</title>" if title else ""
    if marker == "square":
        return (
            f'<rect x="{x - size:.1f}" y="{y - size:.1f}" width="{2 * size:.1f}" height="{2 * size:.1f}" '
            f'fill="{color}">{title_element}</rect>'
        )
    if marker == "diamond":
        points = f"{x:.1f},{y - size:.1f} {x + size:.1f},{y:.1f} {x:.1f},{y + size:.1f} {x - size:.1f},{y:.1f}"
        return f'<polygon points="{points}" fill="{color}">{title_element}</polygon>'
    if marker == "triangle":
        points = f"{x:.1f},{y - size:.1f} {x + size:.1f},{y + size:.1f} {x - size:.1f},{y + size:.1f}"
        return f'<polygon points="{points}" fill="{color}">{title_element}</polygon>'
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size:.1f}" fill="{color}">{title_element}</circle>'


def set_pdf_series_dash(pdf: canvas.Canvas, style: dict[str, object]) -> None:
    dash = style.get("pdf_dash", ())
    if isinstance(dash, tuple) and dash:
        pdf.setDash(list(dash), 0)
    else:
        pdf.setDash()


def draw_pdf_series_marker(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    style: dict[str, object],
    *,
    size: float = 3,
) -> None:
    marker = str(style.get("marker", "circle"))
    if marker == "square":
        pdf.rect(x - size, y - size, 2 * size, 2 * size, stroke=0, fill=1)
        return
    if marker == "diamond":
        path = pdf.beginPath()
        path.moveTo(x, y + size)
        path.lineTo(x + size, y)
        path.lineTo(x, y - size)
        path.lineTo(x - size, y)
        path.close()
        pdf.drawPath(path, stroke=0, fill=1)
        return
    if marker == "triangle":
        path = pdf.beginPath()
        path.moveTo(x, y + size)
        path.lineTo(x + size, y - size)
        path.lineTo(x - size, y - size)
        path.close()
        pdf.drawPath(path, stroke=0, fill=1)
        return
    pdf.circle(x, y, size, stroke=0, fill=1)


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
            "Gini = A / (A + B), with A + B = 0.5. Main line uses grouped trapezoids from cumulative Lorenz points.",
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
    legend_index = 0
    for scope in ["Brazil (geographically extrapolated)", "Brazil", "Distrito Federal", "Guanabara"]:
        if scope not in grouped:
            continue
        style = scope_style(scope)
        color = str(style["hex"])
        lx = legend_x + legend_index * 300
        dash_attribute = svg_dash_attribute(style)
        parts.append(
            f'<line x1="{lx:.1f}" y1="{legend_y - 8:.1f}" x2="{lx + 64:.1f}" y2="{legend_y - 8:.1f}" '
            f'stroke="{color}" stroke-width="5" stroke-linecap="round"{dash_attribute}/>'
        )
        parts.append(svg_series_marker(lx + 32, legend_y - 8, color, style, size=7))
        parts.append(svg_text(lx + 78, legend_y, str(style["label"]), class_="tick"))
        legend_index += 1

    for scope, scope_points in grouped.items():
        style = scope_style(scope)
        color = str(style["hex"])
        dash_attribute = svg_dash_attribute(style)
        current_path: list[str] = []
        previous_year: int | None = None
        for point in scope_points:
            command = "M" if not current_path or previous_year is None or point.calendar_year - previous_year > 1 else "L"
            if command == "M" and len(current_path) > 1:
                parts.append(
                    f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" '
                    f'stroke-linecap="round" stroke-linejoin="round"{dash_attribute}/>'
                )
                current_path = []
            current_path.append(f"{command} {x_pos(point.calendar_year):.1f},{y_pos(point.gini_grouped):.1f}")
            previous_year = point.calendar_year
        if len(current_path) > 1:
            parts.append(
                f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" '
                f'stroke-linecap="round" stroke-linejoin="round"{dash_attribute}/>'
            )
        for point in scope_points:
            title = (
                f"{point.calendar_year} {scope}: grouped Gini = {point.gini_grouped:.6f}; "
                f"PCHIP Gini = {point.gini_pchip:.6f}"
            )
            parts.append(
                svg_series_marker(
                    x_pos(point.calendar_year),
                    y_pos(point.gini_grouped),
                    color,
                    style,
                    title=title,
                )
            )

    parts.append(svg_text(PLOT_LEFT + plot_width / 2, SVG_HEIGHT - 110, "Calendar year", class_="axis", text_anchor="middle"))
    parts.append(
        f'<text class="axis" transform="translate(56,{PLOT_TOP + plot_height / 2:.1f}) rotate(-90)" '
        f'text-anchor="middle">Grouped Gini coefficient</text>'
    )
    note = (
        "Compatible net-income series only. Lines connect adjacent available years within the same geographic scope. "
        "Brazil estimate denotes geographic extrapolation, not directly published national totals. Regional series are "
        "not directly comparable with Brazil. PCHIP-smoothed Gini values are included in the CSV."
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
        "Gini = A / (A + B), with A + B = 0.5. Main line uses grouped trapezoids from cumulative Lorenz points.",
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
    for scope in ["Brazil (geographically extrapolated)", "Brazil", "Distrito Federal", "Guanabara"]:
        if scope not in grouped:
            continue
        style = scope_style(scope)
        red, green, blue = style["color"]  # type: ignore[misc]
        lx = legend_x + legend_index * 122
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.8)
        set_pdf_series_dash(pdf, style)
        pdf.line(lx, legend_y, lx + 28, legend_y)
        pdf.setFillColorRGB(red, green, blue)
        draw_pdf_series_marker(pdf, lx + 14, legend_y, style, size=3.5)
        pdf.setDash()
        pdf.setFillColorRGB(0.18, 0.19, 0.21)
        pdf.setFont("Helvetica", 8.6)
        pdf.drawString(lx + 36, legend_y - 3, str(style["label"]))
        legend_index += 1

    for scope, scope_points in grouped.items():
        style = scope_style(scope)
        red, green, blue = style["color"]  # type: ignore[misc]
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.8)
        set_pdf_series_dash(pdf, style)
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
        pdf.setDash()
        pdf.setFillColorRGB(red, green, blue)
        for point in scope_points:
            draw_pdf_series_marker(
                pdf,
                x_pos(point.calendar_year),
                y_pos(point.gini_grouped),
                style,
                size=3.0,
            )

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
        "Brazil estimate denotes geographic extrapolation, not directly published national totals. Regional series are "
        "not directly comparable with Brazil. PCHIP-smoothed Gini values are included in the CSV."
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
    pdf = canvas.Canvas(str(path), pagesize=page_size, invariant=1)
    draw_pdf_chart(pdf, points, page_size[0], page_size[1])
    pdf.save()


def write_all_available_svg(path: Path, points: list[GiniPoint]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    min_year = ALL_AVAILABLE_X_MIN
    max_year = ALL_AVAILABLE_X_MAX
    min_y, max_y, y_ticks = nice_y_domain(points)
    y_tick_keys = {round(tick, 6) for tick in y_ticks}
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
        ".grid-major{stroke:#cbd2da;stroke-width:1.2;stroke-dasharray:4 5}",
        ".grid-minor{stroke:#e1e6eb;stroke-width:0.8;stroke-dasharray:2 6}",
        ".frame{stroke:#7f8790;stroke-width:1;fill:none}",
        "</style>",
        f'<rect x="0" y="0" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" fill="#ffffff"/>',
        svg_text(50, 70, "IRPF Gini series - all available income concepts", class_="title"),
        svg_text(
            50,
            116,
            "Grouped trapezoid Gini estimates. Color, line style, and marker identify the income concept.",
            class_="subtitle",
        ),
    ]

    for tick in range(min_year, max_year + 1):
        x = x_pos(tick)
        grid_class = "grid-major" if tick % ALL_AVAILABLE_X_LABEL_STEP == 0 else "grid-minor"
        parts.append(
            f'<line x1="{x:.1f}" y1="{PLOT_TOP}" x2="{x:.1f}" y2="{frame_bottom}" class="{grid_class}"/>'
        )
        if tick % ALL_AVAILABLE_X_LABEL_STEP == 0:
            parts.append(svg_text(x, frame_bottom + 42, str(tick), class_="tick", text_anchor="middle"))
    for tick in numeric_ticks(min_y, max_y, Y_MINOR_GRID_STEP):
        if round(tick, 6) in y_tick_keys:
            continue
        y = y_pos(tick)
        parts.append(
            f'<line x1="{PLOT_LEFT}" y1="{y:.1f}" x2="{PLOT_LEFT + plot_width}" y2="{y:.1f}" class="grid-minor"/>'
        )
    for tick in y_ticks:
        y = y_pos(tick)
        parts.append(
            f'<line x1="{PLOT_LEFT}" y1="{y:.1f}" x2="{PLOT_LEFT + plot_width}" y2="{y:.1f}" class="grid-major"/>'
        )
        parts.append(svg_text(PLOT_LEFT - 18, y + 10, format_gini(tick), class_="tick", text_anchor="end"))

    parts.append(f'<rect x="{PLOT_LEFT}" y="{PLOT_TOP}" width="{plot_width}" height="{plot_height}" class="frame"/>')

    visible_concepts = [concept for concept in CONCEPT_STYLES if any(point.income_concept == concept for point in points)]
    grouped = group_by_scope_and_concept(points)
    for (_scope, concept), series_points in grouped.items():
        style = concept_style(concept)
        color = str(style["hex"])
        dash_attribute = svg_dash_attribute(style)
        current_path: list[str] = []
        previous_year: int | None = None
        for point in series_points:
            command = "M" if not current_path or previous_year is None or point.calendar_year - previous_year > 1 else "L"
            if command == "M" and len(current_path) > 1:
                parts.append(
                    f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" '
                    f'stroke-linecap="round" stroke-linejoin="round"{dash_attribute}/>'
                )
                current_path = []
            current_path.append(f"{command} {x_pos(point.calendar_year):.1f},{y_pos(point.gini_grouped):.1f}")
            previous_year = point.calendar_year
        if len(current_path) > 1:
            parts.append(
                f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" stroke-width="5" '
                f'stroke-linecap="round" stroke-linejoin="round"{dash_attribute}/>'
            )
        for point in series_points:
            title = (
                f"{point.calendar_year} {point.geographic_scope}: grouped Gini = {point.gini_grouped:.6f}; "
                f"{point.income_label}"
            )
            parts.append(
                svg_series_marker(
                    x_pos(point.calendar_year),
                    y_pos(point.gini_grouped),
                    color,
                    style,
                    title=title,
                )
            )

    legend_item_width = 280
    legend_width = len(visible_concepts) * legend_item_width
    legend_x = PLOT_LEFT + plot_width - legend_width - 18
    legend_y = frame_bottom - 28
    parts.append(
        f'<rect x="{legend_x - 14:.1f}" y="{legend_y - 31:.1f}" width="{legend_width + 22:.1f}" height="50" '
        'fill="#ffffff" fill-opacity="0.92"/>'
    )
    for legend_index, concept in enumerate(visible_concepts):
        style = concept_style(concept)
        color = str(style["hex"])
        dash_attribute = svg_dash_attribute(style)
        lx = legend_x + legend_index * legend_item_width
        parts.append(
            f'<line x1="{lx:.1f}" y1="{legend_y - 8:.1f}" x2="{lx + 64:.1f}" y2="{legend_y - 8:.1f}" '
            f'stroke="{color}" stroke-width="5" stroke-linecap="round"{dash_attribute}/>'
        )
        parts.append(svg_series_marker(lx + 32, legend_y - 8, color, style, size=7))
        parts.append(svg_text(lx + 78, legend_y, str(style["label"]), class_="tick"))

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
    min_year = ALL_AVAILABLE_X_MIN
    max_year = ALL_AVAILABLE_X_MAX
    min_y, max_y, y_ticks = nice_y_domain(points)
    y_tick_keys = {round(tick, 6) for tick in y_ticks}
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
        "Grouped trapezoid Gini estimates. Color, line style, and marker identify the income concept.",
    )

    pdf.setFont("Helvetica", 8.5)
    pdf.setStrokeColorRGB(0.89, 0.91, 0.93)
    pdf.setLineWidth(0.3)
    pdf.setDash(1, 3)
    for tick in range(min_year, max_year + 1):
        if tick % ALL_AVAILABLE_X_LABEL_STEP == 0:
            continue
        tick_x = x_pos(tick)
        pdf.line(tick_x, frame_bottom, tick_x, frame_top)
    for tick in numeric_ticks(min_y, max_y, Y_MINOR_GRID_STEP):
        if round(tick, 6) in y_tick_keys:
            continue
        tick_y = y_pos(tick)
        pdf.line(left, tick_y, left + plot_width, tick_y)

    pdf.setStrokeColorRGB(0.80, 0.83, 0.86)
    pdf.setLineWidth(0.45)
    pdf.setDash(2, 2.5)
    for tick in x_ticks(min_year, max_year, step=ALL_AVAILABLE_X_LABEL_STEP):
        tick_x = x_pos(tick)
        pdf.line(tick_x, frame_bottom, tick_x, frame_top)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawCentredString(tick_x, frame_bottom - 16, str(tick))
    for tick in y_ticks:
        tick_y = y_pos(tick)
        pdf.line(left, tick_y, left + plot_width, tick_y)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawRightString(left - 9, tick_y - 3, format_gini(tick))

    pdf.setDash()
    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)

    visible_concepts = [concept for concept in CONCEPT_STYLES if any(point.income_concept == concept for point in points)]
    for (_scope, concept), series_points in group_by_scope_and_concept(points).items():
        style = concept_style(concept)
        red, green, blue = style["color"]  # type: ignore[misc]
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.8)
        set_pdf_series_dash(pdf, style)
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
        pdf.setDash()
        pdf.setFillColorRGB(red, green, blue)
        for point in series_points:
            draw_pdf_series_marker(
                pdf,
                x_pos(point.calendar_year),
                y_pos(point.gini_grouped),
                style,
                size=3.0,
            )

    legend_item_width = 118
    legend_width = len(visible_concepts) * legend_item_width
    legend_x = left + plot_width - legend_width - 10
    legend_y = frame_bottom + 18
    pdf.setFillColorRGB(1, 1, 1)
    pdf.rect(legend_x - 6, legend_y - 9, legend_width + 10, 19, stroke=0, fill=1)
    for legend_index, concept in enumerate(visible_concepts):
        style = concept_style(concept)
        red, green, blue = style["color"]  # type: ignore[misc]
        lx = legend_x + legend_index * legend_item_width
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.8)
        set_pdf_series_dash(pdf, style)
        pdf.line(lx, legend_y, lx + 26, legend_y)
        pdf.setFillColorRGB(red, green, blue)
        draw_pdf_series_marker(pdf, lx + 13, legend_y, style, size=3.2)
        pdf.setDash()
        pdf.setFillColorRGB(0.18, 0.19, 0.21)
        pdf.setFont("Helvetica", 8.4)
        pdf.drawString(lx + 32, legend_y - 3, str(style["label"]))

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
    pdf = canvas.Canvas(str(path), pagesize=page_size, invariant=1)
    draw_all_available_pdf_chart(pdf, points, page_size[0], page_size[1])
    pdf.save()


def inequality_metric_value(point: GiniPoint, metric: str) -> float:
    return float(getattr(point.grouped_indices, metric))


def inequality_metric_domain(
    points: list[GiniPoint],
    metric: str,
    theoretical_minimum: float,
    theoretical_maximum: float,
    step: float,
) -> tuple[float, float, list[float]]:
    values = [inequality_metric_value(point, metric) for point in points]
    observed_minimum = min(values)
    observed_maximum = max(values)
    lower = math.floor((observed_minimum - step * 0.6) / step) * step
    upper = math.ceil((observed_maximum + step * 0.6) / step) * step
    if metric == "zanardi":
        lower = min(lower, 0.0)
        upper = max(upper, 0.0)
    lower = max(theoretical_minimum, lower)
    upper = min(theoretical_maximum, upper)
    if upper - lower < 2.0 * step:
        lower = max(theoretical_minimum, lower - step)
        upper = min(theoretical_maximum, upper + step)
    return lower, upper, numeric_ticks(lower, upper, step)


def inequality_chart_groups(
    points: list[GiniPoint],
    all_available: bool,
) -> list[tuple[str, dict[str, object], list[GiniPoint]]]:
    groups: list[tuple[str, dict[str, object], list[GiniPoint]]] = []
    if all_available:
        for (scope, concept), series_points in sorted(group_by_scope_and_concept(points).items()):
            style = concept_style(concept)
            groups.append((f"{style['label']} - {scope}", style, series_points))
    else:
        for scope, series_points in sorted(group_by_scope(points).items()):
            style = scope_style(scope)
            groups.append((str(style["label"]), style, series_points))
    return groups


def inequality_legend_entries(
    points: list[GiniPoint],
    all_available: bool,
) -> list[tuple[str, dict[str, object]]]:
    if all_available:
        concepts = sorted({point.income_concept for point in points})
        return [(str(concept_style(concept)["label"]), concept_style(concept)) for concept in concepts]
    scopes = sorted({point.geographic_scope for point in points})
    return [(str(scope_style(scope)["label"]), scope_style(scope)) for scope in scopes]


def write_inequality_svg(path: Path, points: list[GiniPoint], *, all_available: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    width = INEQUALITY_SVG_WIDTH
    height = INEQUALITY_SVG_HEIGHT
    margin_left = 70
    margin_right = 55
    margin_top = 190
    margin_bottom = 80
    horizontal_gap = 38
    vertical_gap = 54
    panel_width = (width - margin_left - margin_right - 2 * horizontal_gap) / 3
    panel_height = (height - margin_top - margin_bottom - vertical_gap) / 2
    min_year = ALL_AVAILABLE_X_MIN
    max_year = ALL_AVAILABLE_X_MAX
    groups = inequality_chart_groups(points, all_available)

    title = (
        "IRPF inequality indices - all available income concepts"
        if all_available
        else "IRPF inequality indices - compatible net-income series"
    )
    subtitle = (
        "Grouped estimates from source-published or geographically extrapolated brackets. Income-concept changes are methodological breaks."
        if all_available
        else "Grouped estimates from source-published or geographically extrapolated brackets; interpolation-based estimates are retained in the CSV."
    )
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<style>",
        ".title{font:700 45px Arial,sans-serif;fill:#25292e}",
        ".subtitle{font:28px Arial,sans-serif;fill:#4b5158}",
        ".panel-title{font:700 25px Arial,sans-serif;fill:#25292e}",
        ".axis{font:21px Arial,sans-serif;fill:#30343a}",
        ".tick{font:17px Arial,sans-serif;fill:#4a4f55}",
        ".small{font:18px Arial,sans-serif;fill:#4a4f55}",
        ".legend-title{font:700 27px Arial,sans-serif;fill:#25292e}",
        ".grid-major{stroke:#cbd2da;stroke-width:1;stroke-dasharray:4 5}",
        ".grid-minor{stroke:#e7eaee;stroke-width:0.7;stroke-dasharray:2 7}",
        ".frame{stroke:#7f8790;stroke-width:1.2;fill:none}",
        "</style>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
        svg_text(margin_left, 70, title, class_="title"),
        svg_text(margin_left, 118, subtitle, class_="subtitle"),
    ]

    for metric_index, (metric, metric_title, theoretical_minimum, theoretical_maximum, step) in enumerate(
        INEQUALITY_METRICS
    ):
        row = metric_index // 3
        column = metric_index % 3
        panel_x = margin_left + column * (panel_width + horizontal_gap)
        panel_y = margin_top + row * (panel_height + vertical_gap)
        plot_left = panel_x + 88
        plot_right = panel_x + panel_width - 24
        plot_top = panel_y + 58
        plot_bottom = panel_y + panel_height - 86
        plot_width = plot_right - plot_left
        plot_height = plot_bottom - plot_top
        minimum, maximum, y_ticks = inequality_metric_domain(
            points,
            metric,
            theoretical_minimum,
            theoretical_maximum,
            step,
        )

        def x_pos(year: int) -> float:
            return linear_scale(year, min_year, max_year, plot_left, plot_right)

        def y_pos(value: float) -> float:
            return linear_scale(value, minimum, maximum, plot_bottom, plot_top)

        parts.append(svg_text(panel_x + 8, panel_y + 31, metric_title, class_="panel-title"))
        for year in range(min_year, max_year + 1):
            x_value = x_pos(year)
            grid_class = "grid-major" if year % 5 == 0 else "grid-minor"
            parts.append(
                f'<line x1="{x_value:.1f}" y1="{plot_top:.1f}" x2="{x_value:.1f}" '
                f'y2="{plot_bottom:.1f}" class="{grid_class}"/>'
            )
            if year % 5 == 0:
                label_y = plot_bottom + 28
                parts.append(
                    svg_text(
                        x_value - 2,
                        label_y,
                        str(year),
                        class_="tick",
                        text_anchor="end",
                        transform=f"rotate(-55 {x_value - 2:.1f} {label_y:.1f})",
                    )
                )
        for tick in y_ticks:
            y_value = y_pos(tick)
            parts.append(
                f'<line x1="{plot_left:.1f}" y1="{y_value:.1f}" x2="{plot_right:.1f}" '
                f'y2="{y_value:.1f}" class="grid-major"/>'
            )
            parts.append(
                svg_text(plot_left - 10, y_value + 6, f"{tick:.3f}", class_="tick", text_anchor="end")
            )
        for left_tick, right_tick in zip(y_ticks, y_ticks[1:]):
            middle = (left_tick + right_tick) / 2.0
            y_value = y_pos(middle)
            parts.append(
                f'<line x1="{plot_left:.1f}" y1="{y_value:.1f}" x2="{plot_right:.1f}" '
                f'y2="{y_value:.1f}" class="grid-minor"/>'
            )
        parts.append(
            f'<rect x="{plot_left:.1f}" y="{plot_top:.1f}" width="{plot_width:.1f}" '
            f'height="{plot_height:.1f}" class="frame"/>'
        )

        for _label, style, series_points in groups:
            color = str(style["hex"])
            dash_attribute = svg_dash_attribute(style)
            current_path: list[str] = []
            previous_year: int | None = None
            for point in series_points:
                command = (
                    "M"
                    if not current_path or previous_year is None or point.calendar_year - previous_year > 1
                    else "L"
                )
                if command == "M" and len(current_path) > 1:
                    parts.append(
                        f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" '
                        f'stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"{dash_attribute}/>'
                    )
                    current_path = []
                value = inequality_metric_value(point, metric)
                current_path.append(f"{command} {x_pos(point.calendar_year):.1f},{y_pos(value):.1f}")
                previous_year = point.calendar_year
            if len(current_path) > 1:
                parts.append(
                    f'<path d="{" ".join(current_path)}" fill="none" stroke="{color}" '
                    f'stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"{dash_attribute}/>'
                )
            for point in series_points:
                value = inequality_metric_value(point, metric)
                marker_title = (
                    f"{point.calendar_year} | {point.geographic_scope} | {point.income_label} | "
                    f"{metric} = {value:.6f}"
                )
                parts.append(
                    svg_series_marker(
                        x_pos(point.calendar_year),
                        y_pos(value),
                        color,
                        style,
                        size=4.5,
                        title=marker_title,
                    )
                )
        parts.append(
            svg_text(
                plot_left + plot_width / 2,
                panel_y + panel_height - 12,
                "Calendar year",
                class_="axis",
                text_anchor="middle",
            )
        )

    legend_x = margin_left + 2 * (panel_width + horizontal_gap)
    legend_y = margin_top + panel_height + vertical_gap
    parts.append(svg_text(legend_x + 20, legend_y + 45, "Series key", class_="legend-title"))
    for index, (label, style) in enumerate(inequality_legend_entries(points, all_available)):
        item_y = legend_y + 94 + index * 54
        color = str(style["hex"])
        parts.append(
            f'<line x1="{legend_x + 22:.1f}" y1="{item_y:.1f}" x2="{legend_x + 94:.1f}" '
            f'y2="{item_y:.1f}" stroke="{color}" stroke-width="4"{svg_dash_attribute(style)}/>'
        )
        parts.append(svg_series_marker(legend_x + 58, item_y, color, style, size=6))
        parts.append(svg_text(legend_x + 112, item_y + 7, label, class_="small"))
    note_y = legend_y + 340
    notes = [
        "Primary estimates use straight segments between grouped Lorenz points.",
        "The PDF contains numbered methodological endnotes and references.",
        "The CSV also reports PCHIP-interpolated sensitivity estimates.",
    ]
    for index, note in enumerate(notes):
        parts.append(svg_text(legend_x + 20, note_y + index * 32, note, class_="small"))

    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def draw_inequality_pdf_panel(
    pdf: canvas.Canvas,
    points: list[GiniPoint],
    groups: list[tuple[str, dict[str, object], list[GiniPoint]]],
    metric_spec: tuple[str, str, float, float, float],
    x: float,
    y: float,
    width: float,
    height: float,
    font_scale: float = 1.0,
) -> None:
    metric, metric_title, theoretical_minimum, theoretical_maximum, step = metric_spec
    minimum, maximum, y_ticks = inequality_metric_domain(
        points,
        metric,
        theoretical_minimum,
        theoretical_maximum,
        step,
    )
    plot_left = x + 47 + 8 * (font_scale - 1.0)
    plot_right = x + width - 10
    plot_bottom = y + 43 + 5 * (font_scale - 1.0)
    plot_top = y + height - 27
    min_year = ALL_AVAILABLE_X_MIN
    max_year = ALL_AVAILABLE_X_MAX

    def x_pos(year: int) -> float:
        return linear_scale(year, min_year, max_year, plot_left, plot_right)

    def y_pos(value: float) -> float:
        return linear_scale(value, minimum, maximum, plot_bottom, plot_top)

    pdf.setFillColorRGB(0.15, 0.16, 0.18)
    pdf.setFont("Helvetica-Bold", 11.2 * font_scale)
    pdf.drawString(x + 2, y + height - 13, metric_title)

    for year in range(min_year, max_year + 1):
        year_x = x_pos(year)
        if year % 5 == 0:
            pdf.setStrokeColorRGB(0.79, 0.82, 0.85)
            pdf.setLineWidth(0.45)
            pdf.setDash(2, 2.5)
        else:
            pdf.setStrokeColorRGB(0.90, 0.92, 0.94)
            pdf.setLineWidth(0.3)
            pdf.setDash(1, 3)
        pdf.line(year_x, plot_bottom, year_x, plot_top)
        if year % 5 == 0:
            pdf.saveState()
            pdf.translate(year_x - 1, plot_bottom - 6)
            pdf.rotate(55)
            pdf.setFillColorRGB(0.30, 0.32, 0.35)
            pdf.setFont("Helvetica", 7.2 * font_scale)
            pdf.drawRightString(0, 0, str(year))
            pdf.restoreState()

    for tick in y_ticks:
        tick_y = y_pos(tick)
        pdf.setStrokeColorRGB(0.79, 0.82, 0.85)
        pdf.setLineWidth(0.45)
        pdf.setDash(2, 2.5)
        pdf.line(plot_left, tick_y, plot_right, tick_y)
        pdf.setFillColorRGB(0.30, 0.32, 0.35)
        pdf.setFont("Helvetica", 7.2 * font_scale)
        pdf.drawRightString(plot_left - 4, tick_y - 2, f"{tick:.3f}")
    for left_tick, right_tick in zip(y_ticks, y_ticks[1:]):
        middle_y = y_pos((left_tick + right_tick) / 2.0)
        pdf.setStrokeColorRGB(0.90, 0.92, 0.94)
        pdf.setLineWidth(0.3)
        pdf.setDash(1, 3)
        pdf.line(plot_left, middle_y, plot_right, middle_y)

    pdf.setDash()
    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.setLineWidth(0.6)
    pdf.rect(plot_left, plot_bottom, plot_right - plot_left, plot_top - plot_bottom, stroke=1, fill=0)

    for _label, style, series_points in groups:
        red, green, blue = style["color"]  # type: ignore[misc]
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.2)
        set_pdf_series_dash(pdf, style)
        previous: GiniPoint | None = None
        for point in series_points:
            if previous is not None and point.calendar_year - previous.calendar_year <= 1:
                pdf.line(
                    x_pos(previous.calendar_year),
                    y_pos(inequality_metric_value(previous, metric)),
                    x_pos(point.calendar_year),
                    y_pos(inequality_metric_value(point, metric)),
                )
            previous = point
        pdf.setDash()
        pdf.setFillColorRGB(red, green, blue)
        for point in series_points:
            draw_pdf_series_marker(
                pdf,
                x_pos(point.calendar_year),
                y_pos(inequality_metric_value(point, metric)),
                style,
                size=1.8,
            )

    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica", 8.8 * font_scale)
    pdf.drawCentredString((plot_left + plot_right) / 2, y + 4, "Calendar year")


def draw_inequality_pdf_legend(
    pdf: canvas.Canvas,
    points: list[GiniPoint],
    all_available: bool,
    x: float,
    y: float,
    width: float,
    height: float,
    font_scale: float = 1.0,
    show_notes: bool = True,
) -> None:
    pdf.setStrokeColorRGB(0.78, 0.81, 0.84)
    pdf.setLineWidth(0.6)
    pdf.rect(x, y, width, height, stroke=1, fill=0)
    pdf.setFillColorRGB(0.15, 0.16, 0.18)
    pdf.setFont("Helvetica-Bold", 11 * font_scale)
    pdf.drawString(x + 16, y + height - 28, "Series key")
    for index, (label, style) in enumerate(inequality_legend_entries(points, all_available)):
        item_y = y + height - 57 - 8 * (font_scale - 1.0) - index * 27 * font_scale
        red, green, blue = style["color"]  # type: ignore[misc]
        pdf.setStrokeColorRGB(red, green, blue)
        pdf.setLineWidth(1.5)
        set_pdf_series_dash(pdf, style)
        pdf.line(x + 17, item_y, x + 57, item_y)
        pdf.setDash()
        pdf.setFillColorRGB(red, green, blue)
        draw_pdf_series_marker(pdf, x + 37, item_y, style, size=2.8)
        pdf.setFillColorRGB(0.18, 0.19, 0.21)
        pdf.setFont("Helvetica", 9.8 * font_scale)
        pdf.drawString(x + 68, item_y - 3, label)

    if show_notes:
        note_y = y + height - 195
        notes = [
            "Primary estimator: piecewise linear integration",
            "between the grouped cumulative points.",
            "PCHIP estimates are retained in the CSV",
            "as a sensitivity analysis.",
            "See the next page for definitions and references.",
        ]
        pdf.setFillColorRGB(0.27, 0.29, 0.32)
        pdf.setFont("Helvetica", 9.5)
        for line in notes:
            pdf.drawString(x + 16, note_y, line)
            note_y -= 13


def draw_inequality_endnotes(pdf: canvas.Canvas, page_width: float, page_height: float) -> None:
    margin = 54
    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 24)
    pdf.drawString(margin, page_height - 48, "Methodological endnotes")
    entries = [
        (
            "[1] Gini coefficient",
            "Let L(p) be the Lorenz curve, A the area between the equality line and L(p), and B the area below L(p). "
            "Because A + B = 0.5 in the unit square, G = A / (A + B) = 2A = 1 - 2B.",
        ),
        (
            "[2] Zanardi asymmetry index",
            "The discriminant point D(p_d, q_d) satisfies p_d + q_d = 1. It separates the poor and rich segments. "
            "After the Gini transformation x = p + L(p), y = p - L(p), the net areas on the poor and rich sides "
            "define G_p and G_r. With K_D = p_d q_d / 2, G_p = A_0p / K_D, G_r = A_0r / K_D, and "
            "Z = 2 K_D (G_r - G_p) / G. Positive values indicate greater concentration on the rich side; "
            "negative values indicate greater concentration on the poor side.",
        ),
        (
            "[3] Kolkata index",
            "The Kolkata index k is the unique solution of L(k) = 1 - k. The richest share 1 - k receives the "
            "income share k. The CSV also reports the normalized value K = 2k - 1.",
        ),
        (
            "[4] Pietra index",
            "The Pietra index is the maximum vertical distance between the equality line and the Lorenz curve: "
            "P = max_p[p - L(p)]. It is also known as the Robin Hood index.",
        ),
        (
            "[5] Area B",
            "Area B is the area below the Lorenz curve, B = integral from 0 to 1 of L(p) dp. It is not independent "
            "of the Gini coefficient because B = (1 - G) / 2.",
        ),
        (
            "[6] Estimation from grouped IRPF tables",
            "The primary estimates connect the grouped cumulative points with straight segments. "
            "They are grouped-data approximations and do not recover inequality within an income bracket. "
            "The accompanying CSV includes secondary estimates from the shape-preserving PCHIP-style curve.",
        ),
        (
            "References",
            "Clementi, F. et al. (2019), Mis-measurement of inequality: a critical reflection and new insights, "
            "Journal of Economic Interaction and Coordination, DOI 10.1007/s11403-019-00257-2. Banerjee, S. et al. "
            "(2020), Inequality Measures: The Kolkata Index in Comparison With Other Measures, Frontiers in Physics, "
            "DOI 10.3389/fphy.2020.562182. Ribeiro, M. B. (2020), Income Distribution Dynamics of Economic Systems, "
            "Cambridge University Press.",
        ),
    ]
    y_position = page_height - 84
    for heading, body in entries:
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(margin, y_position, heading)
        y_position -= 20
        pdf.setFont("Helvetica", 11)
        for line in textwrap.wrap(body, width=126, break_long_words=False):
            pdf.drawString(margin, y_position, line)
            y_position -= 15
        y_position -= 14


def write_inequality_pdf(
    path: Path,
    points: list[GiniPoint],
    *,
    all_available: bool,
    include_endnotes: bool = True,
    legend_notes: bool = True,
    font_scale: float = 1.0,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    page_size = landscape(A3)
    pdf = canvas.Canvas(str(path), pagesize=page_size, invariant=1)
    page_width, page_height = page_size
    margin_x = 30
    margin_top = 55
    margin_bottom = 25
    horizontal_gap = 18
    vertical_gap = 20
    panel_width = (page_width - 2 * margin_x - 2 * horizontal_gap) / 3
    panel_height = (page_height - margin_top - margin_bottom - vertical_gap) / 2
    groups = inequality_chart_groups(points, all_available)

    title = (
        "IRPF inequality indices - all available income concepts"
        if all_available
        else "IRPF inequality indices - compatible net-income series"
    )
    subtitle = (
        "Grouped estimates; income-concept changes are methodological breaks."
        if all_available
        else "Grouped estimates from source-published or geographically extrapolated cumulative points."
    )
    pdf.setTitle(title if include_endnotes else f"{title} - one-page figure")
    pdf.setAuthor("Bruno Freitas Lima")
    pdf.setSubject("Lorenz-based inequality indices calculated from historical Brazilian IRPF tables")
    pdf.setCreator("build_irpf_gini_series.py")
    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 17 * font_scale)
    pdf.drawString(margin_x, page_height - 25, title)
    pdf.setFont("Helvetica", 10 * font_scale)
    pdf.setFillColorRGB(0.28, 0.30, 0.33)
    pdf.drawString(margin_x, page_height - 39, subtitle)

    for metric_index, metric_spec in enumerate(INEQUALITY_METRICS):
        row = metric_index // 3
        column = metric_index % 3
        panel_x = margin_x + column * (panel_width + horizontal_gap)
        panel_y = page_height - margin_top - (row + 1) * panel_height - row * vertical_gap
        draw_inequality_pdf_panel(
            pdf,
            points,
            groups,
            metric_spec,
            panel_x,
            panel_y,
            panel_width,
            panel_height,
            font_scale,
        )

    legend_x = margin_x + 2 * (panel_width + horizontal_gap)
    legend_y = page_height - margin_top - 2 * panel_height - vertical_gap
    draw_inequality_pdf_legend(
        pdf,
        points,
        all_available,
        legend_x,
        legend_y,
        panel_width,
        panel_height,
        font_scale,
        legend_notes,
    )
    if include_endnotes:
        pdf.showPage()
        draw_inequality_endnotes(pdf, page_width, page_height)
    pdf.save()


def build_gini_series(
    lorenz_manifest_csv: Path = DEFAULT_LORENZ_MANIFEST,
    lorenz_points_csv: Path = DEFAULT_LORENZ_POINTS,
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
    inequality_output_csv: Path = DEFAULT_INEQUALITY_CSV,
    inequality_output_pdf: Path = DEFAULT_INEQUALITY_PDF,
    inequality_output_svg: Path = DEFAULT_INEQUALITY_SVG,
    all_available_inequality_output_csv: Path = DEFAULT_ALL_AVAILABLE_INEQUALITY_CSV,
    all_available_inequality_output_pdf: Path = DEFAULT_ALL_AVAILABLE_INEQUALITY_PDF,
    all_available_inequality_one_page_pdf: Path = DEFAULT_ALL_AVAILABLE_INEQUALITY_ONE_PAGE_PDF,
    all_available_inequality_output_svg: Path = DEFAULT_ALL_AVAILABLE_INEQUALITY_SVG,
) -> dict[str, int]:
    points = build_gini_rows(lorenz_manifest_csv, lorenz_points_csv, interpolated_points_csv)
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
    write_csv(inequality_output_csv, INEQUALITY_FIELDS, inequality_rows_for_csv(points))
    write_inequality_svg(inequality_output_svg, points, all_available=False)
    write_inequality_pdf(inequality_output_pdf, points, all_available=False)
    write_csv(
        all_available_inequality_output_csv,
        INEQUALITY_FIELDS,
        inequality_rows_for_csv(all_available_points),
    )
    write_inequality_svg(all_available_inequality_output_svg, all_available_points, all_available=True)
    write_inequality_pdf(all_available_inequality_output_pdf, all_available_points, all_available=True)
    write_inequality_pdf(
        all_available_inequality_one_page_pdf,
        all_available_points,
        all_available=True,
        include_endnotes=False,
        legend_notes=False,
        font_scale=1.25,
    )
    return {
        "gini_rows": len(points),
        "calendar_years": len({point.calendar_year for point in points}),
        "geographic_scopes": len({point.geographic_scope for point in points}),
        "all_available_gini_rows": len(all_available_points),
        "all_available_calendar_years": len({point.calendar_year for point in all_available_points}),
        "all_available_geographic_scopes": len({point.geographic_scope for point in all_available_points}),
        "all_available_income_concepts": len({point.income_concept for point in all_available_points}),
        "inequality_index_count": 5,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build grouped Gini and related inequality-index series from IRPF Lorenz curves."
    )
    parser.add_argument("--lorenz-manifest", type=Path, default=DEFAULT_LORENZ_MANIFEST)
    parser.add_argument("--lorenz-points", type=Path, default=DEFAULT_LORENZ_POINTS)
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
    parser.add_argument("--inequality-output-csv", type=Path, default=DEFAULT_INEQUALITY_CSV)
    parser.add_argument("--inequality-output-pdf", type=Path, default=DEFAULT_INEQUALITY_PDF)
    parser.add_argument("--inequality-output-svg", type=Path, default=DEFAULT_INEQUALITY_SVG)
    parser.add_argument(
        "--all-available-inequality-output-csv",
        type=Path,
        default=DEFAULT_ALL_AVAILABLE_INEQUALITY_CSV,
    )
    parser.add_argument(
        "--all-available-inequality-output-pdf",
        type=Path,
        default=DEFAULT_ALL_AVAILABLE_INEQUALITY_PDF,
    )
    parser.add_argument(
        "--all-available-inequality-output-svg",
        type=Path,
        default=DEFAULT_ALL_AVAILABLE_INEQUALITY_SVG,
    )
    parser.add_argument(
        "--all-available-inequality-one-page-pdf",
        type=Path,
        default=DEFAULT_ALL_AVAILABLE_INEQUALITY_ONE_PAGE_PDF,
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = build_gini_series(
        lorenz_manifest_csv=args.lorenz_manifest,
        lorenz_points_csv=args.lorenz_points,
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
        inequality_output_csv=args.inequality_output_csv,
        inequality_output_pdf=args.inequality_output_pdf,
        inequality_output_svg=args.inequality_output_svg,
        all_available_inequality_output_csv=args.all_available_inequality_output_csv,
        all_available_inequality_output_pdf=args.all_available_inequality_output_pdf,
        all_available_inequality_one_page_pdf=args.all_available_inequality_one_page_pdf,
        all_available_inequality_output_svg=args.all_available_inequality_output_svg,
    )
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
