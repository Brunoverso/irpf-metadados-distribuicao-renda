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
DEFAULT_INPUT = (
    ROOT / "data" / "trusted" / "irpf_distribution_brackets_analysis_all_income_concepts.csv"
)
DEFAULT_OUTPUT_DIR = ROOT / "assets" / "figures_analysis_trusted" / "histograms"
DEFAULT_MANIFEST = ROOT / "assets" / "tables_analysis_trusted" / "histograms" / "irpf_histogram_manifest.csv"
DEFAULT_PDF = DEFAULT_OUTPUT_DIR / "irpf_distribution_histograms_grid.pdf"

SVG_WIDTH = 1800
SVG_HEIGHT = 1300
PLOT_LEFT = 150
PLOT_RIGHT = 260
PLOT_TOP = 180
PLOT_BOTTOM = 590
HISTOGRAM_LABEL_LIMIT = 22
PDF_GRID_COLUMNS = 3
PDF_GRID_ROWS = 2

FREQUENCY_FIELDS = [
    ("estimated_brazil_taxpayers", "Estimated taxpayers"),
    ("taxpayers", "Taxpayers"),
    ("pessoas_fisicas_notificadas", "Notified individuals"),
    ("contribuintes_total", "Taxpayers"),
    ("declarantes", "Filers"),
    ("declarantes_total", "Filers"),
    ("numero_declarantes", "Filers"),
    ("numero_declaracoes", "Returns"),
    ("quantidade_declarantes", "Filers"),
]

BRACKET_LABEL_FIELDS = [
    "published_bracket_label",
    "faixa_rendimento_total_sm_mensal_normalizada",
    "faixa_rendimento_total_sm_mensal_publicada",
    "faixa_renda_mensal_publicada",
    "faixa_rendimento_tributavel_anual_rs",
    "faixa_renda_tributavel_anual_rs_mil",
    "faixa_renda_bruta_anual_publicada",
    "faixa_rendimento_bruto_total_ncz",
    "faixa_rendimento_bruto_total_cz",
    "faixa_rendimento_bruto_total_cr",
    "faixa_rendimento_bruto_cr",
    "faixa_renda_liquida_ncr_mil",
    "faixa_renda_liquida_ncr",
    "faixa_renda_liquida_cr_mil",
    "faixa_renda_liquida_cr",
    "faixa_renda_liquida",
]

LIMIT_PAIRS = [
    ("lower_bound", "upper_bound"),
    ("limite_inferior_sm_mensal", "limite_superior_sm_mensal"),
    ("limite_inferior_mensal_rs", "limite_superior_mensal_rs"),
    ("limite_inferior_anual_rs", "limite_superior_anual_rs"),
    ("limite_inferior_anual_rs_publicado", "limite_superior_anual_rs_publicado"),
    ("limite_inferior_rs", "limite_superior_rs"),
    ("limite_inferior_ncz", "limite_superior_ncz"),
    ("limite_inferior_cz", "limite_superior_cz"),
    ("limite_inferior_ncr_mil", "limite_superior_ncr_mil"),
    ("limite_inferior_ncr", "limite_superior_ncr"),
    ("limite_inferior_cr_mil", "limite_superior_cr_mil"),
    ("limite_inferior_cr", "limite_superior_cr"),
    ("limite_inferior", "limite_superior"),
]

MANIFEST_FIELDS = [
    "histogram_id",
    "status",
    "calendar_year",
    "tax_return_year",
    "source_table_id",
    "table_kind",
    "geographic_scope",
    "source_block",
    "row_count",
    "frequency_field",
    "frequency_label",
    "bracket_label_field",
    "x_axis_label",
    "y_axis_label",
    "endnote_number",
    "figure_svg",
    "figure_pdf",
    "source_citation",
    "pdf_page",
    "printed_page",
    "table_label",
    "note",
]


@dataclass
class HistogramPoint:
    label: str
    full_label: str
    value: float
    order: float


@dataclass
class HistogramSpec:
    histogram_id: str
    calendar_year: str
    tax_return_year: str
    source_table_id: str
    table_kind: str
    geographic_scope: str
    source_block: str
    frequency_field: str
    frequency_label: str
    bracket_label_field: str
    x_axis_label: str
    y_axis_label: str
    title: str
    subtitle: str
    note: str
    fonte: str
    pagina_pdf: str
    pagina_impressa: str
    quadro: str
    points: list[HistogramPoint]
    svg_path: Path


def clean(value: str | None) -> str:
    if value is None:
        return ""
    return str(value).replace("\n", " ").strip()


def ascii_text(value: str) -> str:
    value = clean(value).replace("�", "")
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", value).strip()


def _decimal_milreis_label(match: re.Match[str]) -> str:
    contos = int(match.group(1).replace(".", ""))
    milreis = int(match.group(2))
    reis = int(match.group(3))
    value = contos * 1000 + milreis + reis / 1000
    if math.isclose(value, round(value), abs_tol=1e-9):
        return f"{int(round(value)):,}"
    return f"{value:,.3f}".rstrip("0").rstrip(".")


def english_bracket_label(value: str) -> str:
    label = ascii_text(value)
    if not label:
        return ""

    label = re.sub(
        r"\b(\d+(?:\.\d{3})*):(\d{3})\$(\d{3})\b",
        _decimal_milreis_label,
        label,
    )

    label = re.sub(r"\bSalarios? Minimos?\b\.?", "", label, flags=re.IGNORECASE)
    label = re.sub(r"\bSalarios? Min\.?\b", "", label, flags=re.IGNORECASE)
    label = re.sub(r"\s+", " ", label).strip(" .-")

    exact = {
        "negativa": "Negative",
        "renda negativa": "Negative",
        "sem rendimento": "No income",
        "sem rendimentos": "No income",
        "nao informado": "Not reported",
        "nao especificado": "Not specified",
    }
    if label.lower() in exact:
        return exact[label.lower()]

    label = re.sub(
        r"^De\s+mais\s+de\s+(.+?)\s+a\s+(.+)$",
        r"Over \1 up to \2",
        label,
        flags=re.IGNORECASE,
    )
    label = re.sub(r"^Ate\s+", "Up to ", label, flags=re.IGNORECASE)
    label = re.sub(
        r"^(Mais de|Acima(?: de)?)\s+",
        "Over ",
        label,
        flags=re.IGNORECASE,
    )
    label = re.sub(
        r"^De\s+(.+?)\s+(?:a|ate|up to)\s+(.+)$",
        r"\1 to \2",
        label,
        flags=re.IGNORECASE,
    )
    label = re.sub(r"\s+ate\s+", " up to ", label, flags=re.IGNORECASE)
    label = re.sub(r"\s+e\s+mais$", " and over", label, flags=re.IGNORECASE)
    if re.match(r"^[0-9$A-Z]", label):
        label = re.sub(r"^(.+?)\s+a\s+(.+)$", r"\1 to \2", label, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", label).strip()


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
    return value[:max_length].strip("-") or "histogram"


def group_key(row: dict[str, str]) -> tuple[str, str, str, str]:
    return (
        clean(row.get("calendar_year")),
        clean(row.get("source_table_id")),
        clean(row.get("source_block")),
        clean(row.get("geographic_scope")),
    )


def sort_key(row: dict[str, str]) -> tuple[float, float]:
    order = number_or_none(row.get("ordem_faixa"))
    if order is None:
        order = number_or_none(row.get("bracket_order"))
    if order is None:
        order = number_or_none(row.get("ordem_corte"))
    if order is None:
        order = number_or_none(row.get("source_row_number")) or 0
    row_number = number_or_none(row.get("source_row_number")) or 0
    return (order, row_number)


def choose_frequency_field(rows: list[dict[str, str]]) -> tuple[str, str] | None:
    for field, label in FREQUENCY_FIELDS:
        values = [number_or_none(row.get(field)) for row in rows]
        usable = [value for value in values if value is not None]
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
    for lower_field, upper_field in LIMIT_PAIRS:
        lower = clean(row.get(lower_field))
        upper = clean(row.get(upper_field))
        top_open = clean(row.get("faixa_topo_aberta") or row.get("open_top_bracket")) == "1"
        if lower and upper:
            return f"{lower}-{upper}"
        if lower and top_open:
            return f">{lower}"
        if lower:
            return lower
        if upper:
            return f"<= {upper}"
    return clean(row.get("codigo_faixa")) or clean(row.get("source_row_number"))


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


def truncate_label(value: str, limit: int = 28) -> str:
    value = ascii_text(value)
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "..."


def english_income_type(value: str) -> str:
    value = ascii_text(value).replace("_", " ")
    normalized = value.lower()
    if not normalized:
        return ""
    if "renda" in normalized and "liquida" in normalized:
        return "Net income"
    if "net income" in normalized:
        return "Net income"
    if "rendimento bruto total" in normalized or "renda bruta" in normalized or "rendimento bruto" in normalized:
        return "Gross income"
    if "rendimento tributavel" in normalized:
        return "Taxable income"
    if "rendimentos totais" in normalized or "rendimento total" in normalized:
        return "Total income"
    return value[:1].upper() + value[1:]


def english_scope(value: str) -> str:
    value = ascii_text(value)
    if value.lower() == "brasil":
        return "Brazil"
    return value


def english_unit(value: str) -> str:
    value = ascii_text(value).replace("_", " ")
    normalized = value.lower()
    if not normalized:
        return ""
    if "salario" in normalized or normalized == "sm":
        return "monthly minimum wages"
    if normalized == "unidade publicada pela fonte":
        return "source-published unit"
    if "moeda" in normalized and "fonte" in normalized:
        return "source currency"
    exact = {
        "r$ 1,00 anuais": "annual R$ 1",
        "r$ 1,00; fonte rotula faixas em r$ 1.000 anuais": (
            "annual R$ 1; source brackets in R$ 1,000"
        ),
        "r$ 1,00 mensais na fonte; limites anuais derivados x12": (
            "monthly R$ 1; annual limits derived x12"
        ),
    }
    if normalized in exact:
        return exact[normalized]
    return value


def english_table_label(value: str) -> str:
    value = ascii_text(value)
    if not value:
        return ""

    exact = {
        "Tabela sem numero": "Unnumbered table",
        "Tabelas sem numero das paginas 71 e 77": "Unnumbered tables on pages 71 and 77",
        "Tabela beta - Contribuintes no Distrito Federal e sua renda liquida por classes de renda - 1934/44": (
            "Table beta - Taxpayers in the Federal District and their net income by income classes - 1934/44"
        ),
        "Tabela 03 - Renda tributavel bruta, por faixas de renda": (
            "Table 03 - Gross taxable income by income brackets"
        ),
        "Tabela 46 - Distribuicao da Renda Bruta para o ano de 2006": (
            "Table 46 - Gross income distribution for 2006"
        ),
        "Tabela 8 - Resumo das declaracoes por tipo de formulario, UF e faixa de rendimentos totais em salarios minimos": (
            "Table 8 - Summary of returns by form type, state, and total income bracket in minimum wages"
        ),
        "Tabela 8 - Resumo das Declaracoes por Tipo de Formulario, UF e Faixa de Rendimentos Totais em salarios-minimos": (
            "Table 8 - Summary of returns by form type, state, and total income bracket in minimum wages"
        ),
        "Tabela 9 - Resumo das Declaracoes Por Faixa de Rendimentos Totais": (
            "Table 9 - Summary of returns by total income bracket"
        ),
        "Tabela 9 - Resumo das Declaracoes Por Faixa de Rendimentos Totais em salarios minimos": (
            "Table 9 - Summary of returns by total income bracket in minimum wages"
        ),
        "Tabela 9 - Resumo das Declaracoes Por Faixa de Rendimentos Totais em salarios-minimos": (
            "Table 9 - Summary of returns by total income bracket in minimum wages"
        ),
    }
    if value in exact:
        return exact[value]

    value = re.sub(r"^Quadro n\.?\s*", "Table ", value, flags=re.IGNORECASE)
    value = re.sub(r"^Quadro\s+", "Table ", value, flags=re.IGNORECASE)
    value = re.sub(r"^Tabela\s+", "Table ", value, flags=re.IGNORECASE)
    value = re.sub(r"^Anexo\s+", "Appendix ", value, flags=re.IGNORECASE)
    return value


def english_observation_note(value: str) -> str:
    raw = ascii_text(value)
    if not raw:
        return ""
    normalized = raw.lower()
    notes: list[str] = []
    if "fonte mapeada por pedro" in normalized:
        notes.append("Source mapping follows Pedro Herculano's reference table.")
    if "fonte nao listada" in normalized:
        notes.append("Post-2013 extension based on official Federal Revenue publications.")
    if "serie paralela" in normalized or "nao deve ser misturada" in normalized:
        notes.append("Parallel/candidate series; do not mix directly with the main comparable net-income series.")
    if "rendimento bruto" in normalized or "renda bruta" in normalized:
        notes.append("The published table is organized by gross income rather than the historical net-income concept.")
    if "renda tributavel" in normalized:
        notes.append("The published table is organized by taxable income rather than the historical net-income concept.")
    if "rtot" in normalized:
        notes.append("Total income was derived from the components published by the source when needed.")
    if "classe negativa" in normalized or "renda liquida negativa" in normalized:
        notes.append("Negative net-income classes were treated explicitly for comparability; original source components remain documented in the trusted data.")
    if "ocr" in normalized or "scan" in normalized or "recorte" in normalized or "borrad" in normalized or "conferid" in normalized:
        notes.append("Values were checked against scan/OCR evidence; ambiguous readings and residual discrepancies remain documented in the trusted data.")
    if "soma" in normalized or "difere" in normalized or "diferenca" in normalized or "fechamento" in normalized:
        notes.append("Published subtotals and totals do not always match exactly; discrepancies were preserved for audit.")
    if "coluna 1997" in normalized:
        notes.append("The source column labeled 1997 corresponds to calendar year 1996.")
    if "coluna 1998" in normalized:
        notes.append("The source column labeled 1998 corresponds to calendar year 1997.")
    if "wayback" in normalized:
        notes.append("The source was recovered through the Wayback Machine because the original URL was unavailable.")
    if "linha brasil" in normalized or "agregacao" in normalized:
        notes.append("The Brazil-level row was reconstructed by aggregating detailed source rows.")
    if "intervalo derivado" in normalized or "diferenca entre linhas acumuladas" in normalized:
        notes.append("Interval brackets were derived from consecutive cumulative source rows.")
    if not notes:
        notes.append("Additional extraction note exists in the trusted data; see the row-level metadata for the full audit trail.")
    return " ".join(dict.fromkeys(notes))


def infer_unit(rows: list[dict[str, str]], label_field: str) -> str:
    if "sm" in label_field:
        return "monthly minimum wages"
    for field in (
        "unidade_limites_faixa",
        "bracket_limit_unit",
        "unidade_monetaria_fonte",
        "unidade_monetaria_agregados",
        "aggregate_unit",
        "moeda",
        "currency",
    ):
        value = english_unit(first_present(rows, field))
        if value:
            return value
    return "source-published unit"


def wrap_svg_text(text: str, max_chars: int) -> list[str]:
    return textwrap.wrap(ascii_text(text), width=max_chars, break_long_words=False) or [""]


def nice_ticks(max_value: float, count: int = 5) -> list[float]:
    if max_value <= 0:
        return [0]
    raw_step = max_value / count
    magnitude = 10 ** math.floor(math.log10(raw_step))
    residual = raw_step / magnitude
    if residual <= 1:
        step = magnitude
    elif residual <= 2:
        step = 2 * magnitude
    elif residual <= 5:
        step = 5 * magnitude
    else:
        step = 10 * magnitude
    top = math.ceil(max_value / step) * step
    ticks = []
    current = 0.0
    while current <= top + step / 2:
        ticks.append(current)
        current += step
    return ticks


def visible_label_stride(point_count: int) -> int:
    if point_count <= 24:
        return 1
    if point_count <= 36:
        return 2
    return 3


def make_histogram_spec(rows: list[dict[str, str]], output_dir: Path) -> tuple[HistogramSpec | None, str, str]:
    table_kind = clean(rows[0].get("table_kind"))
    if table_kind != "bracket_distribution":
        return None, "skipped_not_bracket_distribution", "Only bracket-distribution tables are rendered as histograms."

    frequency = choose_frequency_field(rows)
    if frequency is None:
        return None, "skipped_no_direct_frequency", "No single direct frequency column was identified for this table."

    frequency_field, frequency_label = frequency
    label_field = choose_bracket_label_field(rows)
    sorted_rows = sorted(rows, key=sort_key)
    points: list[HistogramPoint] = []
    for row in sorted_rows:
        value = number_or_none(row.get(frequency_field))
        if value is None:
            continue
        source_label = clean(row.get(label_field)) if label_field else fallback_bracket_label(row)
        full_label = english_bracket_label(source_label)
        points.append(
            HistogramPoint(
                label=truncate_label(full_label, HISTOGRAM_LABEL_LIMIT),
                full_label=full_label,
                value=value,
                order=sort_key(row)[0],
            )
        )

    if len(points) < 3:
        return None, "skipped_too_few_bins", "Fewer than three usable bins were identified."

    year = clean(rows[0].get("calendar_year"))
    source_table_id = clean(rows[0].get("source_table_id"))
    scope = english_scope(first_present(rows, "geographic_scope") or first_present(rows, "unidade_geografica"))
    tax_return_year = clean(first_present(rows, "tax_return_year") or first_present(rows, "ano_exercicio"))
    source_block = clean(first_present(rows, "source_block") or first_present(rows, "fonte_bloco"))
    income_type = english_income_type(first_present(rows, "tipo_rendimento") or first_present(rows, "tipo_rendimento_faixa"))
    unit = infer_unit(rows, label_field)
    historical_milreis_notation = any(
        re.search(r"\b\d+(?:\.\d{3})*:\d{3}\$\d{3}\b", clean(row.get(label_field)))
        for row in rows
        if label_field
    )
    if historical_milreis_notation:
        x_axis_label = "Income brackets (mil-reis); 1 conto = 1,000 mil-reis"
    else:
        x_axis_label = f"Published income brackets ({unit})"
    histogram_id = f"irpf_histogram_{year}_{slugify(source_table_id, 86)}"
    svg_path = output_dir / f"{histogram_id}.svg"

    title_parts = [f"IRPF {year}"]
    if scope:
        title_parts.append(scope)
    if income_type:
        title_parts.append(income_type)
    title = " - ".join(title_parts)
    source = ascii_text(first_present(rows, "fonte"))
    subtitle = source
    if len(subtitle) > 170:
        subtitle = subtitle[:167].rstrip() + "..."

    base_note = f"X-axis: income brackets as published by the source ({unit}). Y-axis: {frequency_label.lower()}."
    if historical_milreis_notation:
        base_note += (
            " Historical source notation is displayed in decimal mil-reis; "
            "1:000$000 equals 1,000 mil-reis (one conto de reis)."
        )
    if "geographically extrapolated" in scope.lower():
        base_note += " National estimate obtained by geographic extrapolation; values are not directly published Brazil totals."
    elif scope and scope.lower() != "brazil":
        base_note += f" Regional/local series: {scope}."
    observation = english_observation_note(first_present(rows, "observacao") or first_present(rows, "observacao_linha"))
    if observation:
        base_note += " Source note: " + observation
    if len(base_note) > 360:
        base_note = base_note[:357].rstrip() + "..."

    return (
        HistogramSpec(
            histogram_id=histogram_id,
            calendar_year=year,
            tax_return_year=tax_return_year,
            source_table_id=source_table_id,
            table_kind=table_kind,
            geographic_scope=scope,
            source_block=source_block,
            frequency_field=frequency_field,
            frequency_label=frequency_label,
            bracket_label_field=label_field,
            x_axis_label=x_axis_label,
            y_axis_label=frequency_label,
            title=title,
            subtitle=subtitle,
            note=base_note,
            fonte=source,
            pagina_pdf=clean(first_present(rows, "pagina_pdf") or first_present(rows, "pagina_pdf_tabela")),
            pagina_impressa=clean(first_present(rows, "pagina_impressa") or first_present(rows, "pagina_impressa_tabela")),
            quadro=english_table_label(first_present(rows, "quadro") or first_present(rows, "tabela")),
            points=points,
            svg_path=svg_path,
        ),
        "generated",
        "",
    )


def svg_text(x: float, y: float, text: str, **attrs: str) -> str:
    clean_attrs = {}
    for key, value in attrs.items():
        attr_name = key[:-1] if key.endswith("_") else key
        clean_attrs[attr_name.replace("_", "-")] = value
    attr_text = " ".join(f'{key}="{escape(str(value))}"' for key, value in clean_attrs.items())
    return f'<text x="{x:.1f}" y="{y:.1f}" {attr_text}>{escape(ascii_text(text))}</text>'


def write_svg(spec: HistogramSpec, endnote_number: int) -> None:
    plot_width = SVG_WIDTH - PLOT_LEFT - PLOT_RIGHT
    plot_height = SVG_HEIGHT - PLOT_TOP - PLOT_BOTTOM
    max_value = max(point.value for point in spec.points)
    ticks = nice_ticks(max_value)
    y_top = ticks[-1] if ticks else max_value
    bar_gap = 5 if len(spec.points) <= 20 else 3
    band = plot_width / len(spec.points)
    bar_width = max(3, band - bar_gap)
    label_stride = visible_label_stride(len(spec.points))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;fill:#202124}",
        ".title{font-size:48px;font-weight:700}",
        ".subtitle{font-size:30px;fill:#4a4f55}",
        ".axis{font-size:34px;fill:#30343a}",
        ".tick{font-size:30px;fill:#4a4f55}",
        ".note{font-size:27px;fill:#4a4f55}",
        ".bar{fill:#f2c94c}",
        ".bar:hover{fill:#c85a28}",
        ".grid{stroke:#d8dde3;stroke-width:1}",
        ".frame{stroke:#7f8790;stroke-width:1;fill:none}",
        "</style>",
        f'<rect x="0" y="0" width="{SVG_WIDTH}" height="{SVG_HEIGHT}" fill="#ffffff"/>',
        svg_text(50, 66, spec.title, class_="title"),
    ]

    for i, line in enumerate(wrap_svg_text(spec.subtitle, 106)[:2]):
        parts.append(svg_text(50, 110 + i * 38, line, class_="subtitle"))

    for tick in ticks:
        y = PLOT_TOP + plot_height - (tick / y_top) * plot_height if y_top else PLOT_TOP + plot_height
        parts.append(f'<line x1="{PLOT_LEFT}" y1="{y:.1f}" x2="{SVG_WIDTH - PLOT_RIGHT}" y2="{y:.1f}" class="grid"/>')
        parts.append(svg_text(PLOT_LEFT - 18, y + 10, format_count(tick), class_="tick", text_anchor="end"))

    parts.append(f'<rect x="{PLOT_LEFT}" y="{PLOT_TOP}" width="{plot_width}" height="{plot_height}" class="frame"/>')

    for index, point in enumerate(spec.points):
        x = PLOT_LEFT + index * band + bar_gap / 2
        height = (point.value / y_top) * plot_height if y_top else 0
        y = PLOT_TOP + plot_height - height
        parts.append(
            f'<rect class="bar" x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{height:.1f}">'
            f"<title>{escape(point.full_label)}: {format_full_count(point.value)}</title></rect>"
        )
        if index % label_stride == 0 or index == len(spec.points) - 1:
            label_x = x + bar_width / 2
            label_y = PLOT_TOP + plot_height + 42
            parts.append(
                f'<text class="tick" transform="translate({label_x:.1f},{label_y:.1f}) rotate(58)" '
                f'text-anchor="start">{escape(point.label)}</text>'
            )

    parts.append(svg_text(PLOT_LEFT + plot_width / 2, SVG_HEIGHT - 245, spec.x_axis_label, class_="axis", text_anchor="middle"))
    parts.append(
        f'<text class="axis" transform="translate(48,{PLOT_TOP + plot_height / 2:.1f}) rotate(-90)" '
        f'text-anchor="middle">{escape(ascii_text(spec.y_axis_label))}</text>'
    )
    endnote_label = f"Endnote [{endnote_number}] is listed in the PDF endnotes and manifest."
    parts.append(svg_text(50, SVG_HEIGHT - 138, endnote_label, class_="note"))
    parts.append("</svg>")

    spec.svg_path.parent.mkdir(parents=True, exist_ok=True)
    spec.svg_path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def draw_wrapped_pdf_text(pdf: canvas.Canvas, x: float, y: float, text: str, max_chars: int, leading: float) -> float:
    for line in textwrap.wrap(ascii_text(text), width=max_chars, break_long_words=False):
        pdf.drawString(x, y, line)
        y -= leading
    return y


def draw_pdf_page(pdf: canvas.Canvas, spec: HistogramSpec, page_width: float, page_height: float) -> None:
    left = 108
    right = 168
    top = 150
    bottom = 340
    plot_width = page_width - left - right
    plot_height = page_height - top - bottom
    max_value = max(point.value for point in spec.points)
    ticks = nice_ticks(max_value)
    y_top = ticks[-1] if ticks else max_value
    band = plot_width / len(spec.points)
    bar_gap = 3 if len(spec.points) > 22 else 5
    bar_width = max(2, band - bar_gap)
    label_stride = visible_label_stride(len(spec.points))

    pdf.setFillColorRGB(0.12, 0.13, 0.15)
    pdf.setFont("Helvetica-Bold", 27)
    pdf.drawString(34, page_height - 50, ascii_text(spec.title)[:150])
    pdf.setFont("Helvetica", 16)
    y = page_height - 83
    y = draw_wrapped_pdf_text(pdf, 34, y, spec.subtitle, 112, 19)

    frame_bottom = bottom
    frame_top = bottom + plot_height
    pdf.setStrokeColorRGB(0.84, 0.86, 0.89)
    pdf.setLineWidth(0.5)
    pdf.setFont("Helvetica", 16)
    for tick in ticks:
        tick_y = frame_bottom + (tick / y_top) * plot_height if y_top else frame_bottom
        pdf.line(left, tick_y, page_width - right, tick_y)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawRightString(left - 13, tick_y - 6, format_count(tick))

    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)
    pdf.setFillColorRGB(0.95, 0.74, 0.22)
    for index, point in enumerate(spec.points):
        x = left + index * band + bar_gap / 2
        height = (point.value / y_top) * plot_height if y_top else 0
        pdf.rect(x, frame_bottom, bar_width, height, stroke=0, fill=1)

    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica", 14.5)
    for index, point in enumerate(spec.points):
        if index % label_stride != 0 and index != len(spec.points) - 1:
            continue
        x = left + index * band + bar_width / 2 + bar_gap / 2
        pdf.saveState()
        pdf.translate(x, frame_bottom - 20)
        pdf.rotate(-55)
        pdf.drawString(0, 0, truncate_label(point.full_label, HISTOGRAM_LABEL_LIMIT))
        pdf.restoreState()

    pdf.setFont("Helvetica", 18)
    pdf.drawCentredString(left + plot_width / 2, 122, ascii_text(spec.x_axis_label))
    pdf.saveState()
    pdf.translate(34, frame_bottom + plot_height / 2)
    pdf.rotate(90)
    pdf.drawCentredString(0, 0, ascii_text(spec.y_axis_label))
    pdf.restoreState()

    pdf.setFillColorRGB(0.29, 0.31, 0.34)
    pdf.setFont("Helvetica", 14)
    draw_wrapped_pdf_text(pdf, 34, 78, spec.note, 112, 16)


def draw_histogram_panel(
    pdf: canvas.Canvas,
    spec: HistogramSpec,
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
    pdf.setFont("Helvetica-Bold", 8.8)
    pdf.drawString(x, title_y, title[:86])
    pdf.setFont("Helvetica", 5.6)
    draw_wrapped_pdf_text(pdf, x, title_y - 9, source, 92, 6.4)

    left = x + 38
    right = x + width - 9
    frame_bottom = y + 55
    frame_top = y + height - 44
    plot_width = right - left
    plot_height = frame_top - frame_bottom

    max_value = max(point.value for point in spec.points)
    ticks = nice_ticks(max_value, count=4)
    y_top = ticks[-1] if ticks else max_value
    band = plot_width / len(spec.points)
    bar_gap = 1.4 if len(spec.points) > 22 else 2.2
    bar_width = max(1.0, band - bar_gap)
    label_stride = max(visible_label_stride(len(spec.points)), math.ceil(len(spec.points) / 12))

    pdf.setStrokeColorRGB(0.85, 0.87, 0.90)
    pdf.setLineWidth(0.35)
    pdf.setFont("Helvetica", 5.5)
    for tick in ticks:
        tick_y = frame_bottom + (tick / y_top) * plot_height if y_top else frame_bottom
        pdf.line(left, tick_y, right, tick_y)
        pdf.setFillColorRGB(0.29, 0.31, 0.34)
        pdf.drawRightString(left - 4, tick_y - 2, format_count(tick))

    pdf.setStrokeColorRGB(0.48, 0.52, 0.56)
    pdf.rect(left, frame_bottom, plot_width, plot_height, stroke=1, fill=0)
    pdf.setFillColorRGB(0.95, 0.74, 0.22)
    for index, point in enumerate(spec.points):
        bar_x = left + index * band + bar_gap / 2
        bar_height = (point.value / y_top) * plot_height if y_top else 0
        pdf.rect(bar_x, frame_bottom, bar_width, bar_height, stroke=0, fill=1)

    pdf.setFillColorRGB(0.18, 0.19, 0.21)
    pdf.setFont("Helvetica", 6.0)
    for index, point in enumerate(spec.points):
        if index % label_stride != 0 and index != len(spec.points) - 1:
            continue
        label_x = left + index * band + bar_width / 2 + bar_gap / 2
        pdf.saveState()
        pdf.translate(label_x, frame_bottom - 5)
        pdf.rotate(-52)
        pdf.drawString(0, 0, truncate_label(point.full_label, 16))
        pdf.restoreState()

    pdf.setFont("Helvetica", 7.4)
    pdf.drawCentredString(left + plot_width / 2, y + 9, ascii_text(spec.x_axis_label)[:74])
    pdf.saveState()
    pdf.translate(x + 8, frame_bottom + plot_height / 2)
    pdf.rotate(90)
    pdf.drawCentredString(0, 0, ascii_text(spec.y_axis_label))
    pdf.restoreState()


def draw_endnote_pages(
    pdf: canvas.Canvas,
    specs: list[HistogramSpec],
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
        pdf.setFont("Helvetica", 8)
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
        x = x_positions[column]
        pdf.setFont("Helvetica", 7.4)
        for line in lines:
            pdf.drawString(x, y, line)
            y -= 9
        y -= 7


def write_pdf(pdf_path: Path, specs: list[HistogramSpec]) -> None:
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
        pdf.drawString(margin_x, page_height - 25, "IRPF direct-frequency histograms")
        page_specs = specs[page_start : page_start + panels_per_page]
        for offset, spec in enumerate(page_specs):
            row = offset // PDF_GRID_COLUMNS
            col = offset % PDF_GRID_COLUMNS
            x = margin_x + col * (panel_width + gap_x)
            y = page_height - margin_top - (row + 1) * panel_height - row * gap_y
            draw_histogram_panel(pdf, spec, page_start + offset + 1, x, y, panel_width, panel_height)
        pdf.showPage()

    draw_endnote_pages(pdf, specs, page_width, page_height, "Histogram endnotes")
    pdf.save()


def build_histograms(
    input_csv: Path = DEFAULT_INPUT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    manifest_csv: Path = DEFAULT_MANIFEST,
    output_pdf: Path = DEFAULT_PDF,
) -> dict[str, int]:
    rows = read_csv(input_csv)
    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(group_key(row), []).append(row)

    output_dir.mkdir(parents=True, exist_ok=True)
    for old_svg in output_dir.glob("irpf_histogram_*.svg"):
        old_svg.unlink()

    manifest_rows: list[dict[str, str]] = []
    generated_specs: list[HistogramSpec] = []

    for key, group_rows in sorted(grouped.items(), key=lambda item: (int(item[0][0]) if item[0][0].isdigit() else 9999, item[0][1])):
        spec, status, skip_note = make_histogram_spec(group_rows, output_dir)
        first = group_rows[0]
        if spec is not None:
            endnote_number = len(generated_specs) + 1
            write_svg(spec, endnote_number)
            generated_specs.append(spec)
            manifest_rows.append(
                {
                    "histogram_id": spec.histogram_id,
                    "status": status,
                    "calendar_year": spec.calendar_year,
                    "tax_return_year": spec.tax_return_year,
                    "source_table_id": spec.source_table_id,
                    "table_kind": spec.table_kind,
                    "geographic_scope": spec.geographic_scope,
                    "source_block": spec.source_block,
                    "row_count": str(len(spec.points)),
                    "frequency_field": spec.frequency_field,
                    "frequency_label": spec.frequency_label,
                    "bracket_label_field": spec.bracket_label_field,
                    "x_axis_label": spec.x_axis_label,
                    "y_axis_label": spec.y_axis_label,
                    "endnote_number": str(endnote_number),
                    "figure_svg": spec.svg_path.relative_to(ROOT).as_posix(),
                    "figure_pdf": output_pdf.relative_to(ROOT).as_posix(),
                    "source_citation": spec.fonte,
                    "pdf_page": spec.pagina_pdf,
                    "printed_page": spec.pagina_impressa,
                    "table_label": spec.quadro,
                    "note": spec.note,
                }
            )
        else:
            source = ascii_text(first_present(group_rows, "fonte"))
            manifest_rows.append(
                {
                    "histogram_id": "",
                    "status": status,
                    "calendar_year": clean(first.get("calendar_year")),
                    "tax_return_year": clean(first.get("tax_return_year")),
                    "source_table_id": clean(first.get("source_table_id")),
                    "table_kind": clean(first.get("table_kind")),
                    "geographic_scope": ascii_text(clean(first.get("geographic_scope"))),
                    "source_block": clean(first.get("source_block")),
                    "row_count": str(len(group_rows)),
                    "frequency_field": "",
                    "frequency_label": "",
                    "bracket_label_field": "",
                    "x_axis_label": "",
                    "y_axis_label": "",
                    "endnote_number": "",
                    "figure_svg": "",
                    "figure_pdf": "",
                    "source_citation": source,
                    "pdf_page": clean(first_present(group_rows, "pagina_pdf")),
                    "printed_page": clean(first_present(group_rows, "pagina_impressa")),
                    "table_label": english_table_label(first_present(group_rows, "quadro") or first_present(group_rows, "tabela")),
                    "note": skip_note,
                }
            )

    write_csv(manifest_csv, MANIFEST_FIELDS, manifest_rows)
    write_pdf(output_pdf, generated_specs)
    return {
        "source_groups": len(grouped),
        "histograms_generated": len(generated_specs),
        "manifest_rows": len(manifest_rows),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build IRPF distribution histograms from trusted bracket data.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = build_histograms(
        input_csv=args.input,
        output_dir=args.output_dir,
        manifest_csv=args.manifest,
        output_pdf=args.pdf,
    )
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
