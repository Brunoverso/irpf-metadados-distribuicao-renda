from __future__ import annotations

import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation, getcontext
from pathlib import Path


getcontext().prec = 40

ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SCALING_METADATA = (
    ROOT / "data" / "metadata" / "irpf_historical_geographic_scaling_1927_1943.csv"
)
DEFAULT_SOUZA_REIS_BRACKETS = (
    ROOT
    / "data"
    / "refined"
    / "extractions"
    / "irpf_souza_reis_1930_df_1927_1928_faixas.csv"
)
DEFAULT_AEB_DF_BRACKETS = (
    ROOT
    / "data"
    / "refined"
    / "extractions"
    / "irpf_aeb1941_1945_df_1933_1943_faixas.csv"
)
DEFAULT_AEB_FOUR_STATES_BRACKETS = (
    ROOT
    / "data"
    / "refined"
    / "extractions"
    / "irpf_aeb1946_1943_four_states_brackets.csv"
)
DEFAULT_AEB_FOUR_STATES_TOTALS = (
    ROOT
    / "data"
    / "refined"
    / "extractions"
    / "irpf_aeb1946_1943_four_states_totals.csv"
)
DEFAULT_BRACKETS_OUTPUT = (
    ROOT
    / "data"
    / "trusted"
    / "irpf_distribution_brackets_geographically_adjusted_1927_1943.csv"
)
DEFAULT_TOTALS_OUTPUT = (
    ROOT
    / "data"
    / "trusted"
    / "irpf_distribution_totals_geographically_adjusted_1927_1943.csv"
)

EXPECTED_YEARS = {1927, 1928, *range(1933, 1944)}

BRACKET_FIELDS = [
    "calendar_year",
    "tax_return_year",
    "source_geographic_scope",
    "estimated_geographic_scope",
    "bracket_code",
    "bracket_order",
    "published_bracket_label",
    "lower_bound",
    "upper_bound",
    "open_top_bracket",
    "published_taxpayers",
    "published_net_income_total",
    "geographic_scaling_factor",
    "estimated_brazil_taxpayers",
    "estimated_brazil_net_income_total",
    "currency",
    "aggregate_unit",
    "bracket_limit_unit",
    "income_concept",
    "estimation_method",
    "estimation_status",
    "factor_source",
    "distribution_source",
    "distribution_source_url",
    "distribution_source_file",
    "distribution_pdf_page",
    "distribution_printed_page",
    "notes",
]

TOTAL_FIELDS = [
    "calendar_year",
    "tax_return_year",
    "source_geographic_scope",
    "estimated_geographic_scope",
    "bracket_count",
    "published_bracket_sum_taxpayers",
    "published_bracket_sum_net_income",
    "geographic_scaling_factor",
    "estimated_brazil_taxpayers",
    "estimated_brazil_net_income_total",
    "currency",
    "aggregate_unit",
    "income_concept",
    "estimation_method",
    "estimation_status",
    "factor_source",
    "distribution_source",
    "notes",
]


def clean(value: str | None) -> str:
    if value is None:
        return ""
    return str(value).replace("\n", " ").strip()


def decimal_value(value: str | None) -> Decimal:
    text = clean(value)
    if not text:
        return Decimal(0)
    try:
        return Decimal(text.replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"invalid decimal value: {value!r}") from exc


def decimal_text(value: Decimal, places: str = "0.000001") -> str:
    return format(value.quantize(Decimal(places)), "f")


def source_decimal_text(value: Decimal) -> str:
    return format(value, "f")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


def write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fields,
            delimiter=";",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def load_scaling_metadata(path: Path) -> dict[int, dict[str, str]]:
    rows = read_csv(path)
    for row in rows:
        if None in row or None in row.values():
            raise ValueError(f"misaligned scaling metadata fields for {row.get('calendar_year')}")
    by_year = {int(row["calendar_year"]): row for row in rows}
    if set(by_year) != EXPECTED_YEARS:
        missing = sorted(EXPECTED_YEARS - set(by_year))
        extra = sorted(set(by_year) - EXPECTED_YEARS)
        raise ValueError(f"unexpected scaling years; missing={missing}, extra={extra}")
    for year, row in by_year.items():
        if decimal_value(row["pedro_replication_factor"]) <= 1:
            raise ValueError(f"invalid scaling factor for {year}")
        if not row["weight_source_file"].startswith("data/raw/pdfs/"):
            raise ValueError(f"invalid source PDF reference for {year}")
    return by_year


def normalize_souza_reis_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    normalized = []
    for row in rows:
        year = int(row["ano_calendario"])
        if year not in {1927, 1928}:
            continue
        normalized.append(
            {
                "calendar_year": str(year),
                "tax_return_year": clean(row["ano_exercicio"]),
                "source_geographic_scope": "Federal District",
                "bracket_code": clean(row["codigo_faixa"]),
                "bracket_order": clean(row["ordem_faixa"]),
                "published_bracket_label": clean(row["faixa_renda_liquida"]),
                "lower_bound": clean(row["limite_inferior"]),
                "upper_bound": clean(row["limite_superior"]),
                "open_top_bracket": clean(row["faixa_topo_aberta"]),
                "published_taxpayers": clean(row["pessoas_fisicas_notificadas"]),
                "published_net_income_total": clean(row["renda_liquida_mil"]),
                "currency": clean(row["moeda"]),
                "aggregate_unit": clean(row["unidade_monetaria_agregados"]),
                "bracket_limit_unit": clean(row["unidade_limites_faixa"]),
                "income_concept": "global net income",
                "distribution_source": clean(row["fonte"]),
                "distribution_source_url": clean(row["url_pdf_download"])
                or clean(row["url_fonte"]),
                "distribution_source_file": "data/raw/pdfs/public/impostrenda1924souz.pdf",
                "distribution_pdf_page": clean(row["pagina_pdf"]),
                "distribution_printed_page": clean(row["pagina_impressa"]),
            }
        )
    return normalized


def normalize_aeb_df_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    normalized = []
    for row in rows:
        year = int(row["ano_calendario"])
        if year not in set(range(1933, 1943)):
            continue
        normalized.append(
            {
                "calendar_year": str(year),
                "tax_return_year": clean(row["ano_exercicio"]),
                "source_geographic_scope": "Federal District",
                "bracket_code": clean(row["codigo_faixa"]),
                "bracket_order": clean(row["ordem_faixa"]),
                "published_bracket_label": clean(row["faixa_renda_liquida_cr_mil"]),
                "lower_bound": clean(row["limite_inferior_cr_mil"]),
                "upper_bound": clean(row["limite_superior_cr_mil"]),
                "open_top_bracket": clean(row["faixa_topo_aberta"]),
                "published_taxpayers": clean(row["pessoas_fisicas_notificadas"]),
                "published_net_income_total": clean(row["renda_liquida_total_cr_mil"]),
                "currency": clean(row["moeda"]),
                "aggregate_unit": clean(row["unidade_monetaria_agregados"]),
                "bracket_limit_unit": clean(row["unidade_limites_faixa"]),
                "income_concept": "net income",
                "distribution_source": clean(row["fonte"]),
                "distribution_source_url": clean(row["url_fonte"]),
                "distribution_source_file": "data/raw/pdfs/public/aeb_1941_1945.pdf",
                "distribution_pdf_page": clean(row["pagina_pdf"]),
                "distribution_printed_page": clean(row["pagina_impressa"]),
            }
        )
    return normalized


def aggregate_four_state_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    expected_units = {"Sao Paulo", "Federal District", "Rio Grande do Sul", "Minas Gerais"}
    observed_units = {clean(row["geographic_unit"]) for row in rows}
    if observed_units != expected_units:
        raise ValueError(f"unexpected 1943 geographic units: {sorted(observed_units)}")

    grouped: dict[int, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[int(row["bracket_order"])].append(row)

    if set(grouped) != set(range(1, 14)):
        raise ValueError("the 1943 four-state table must contain all 13 brackets")

    normalized = []
    for order in sorted(grouped):
        bracket_rows = grouped[order]
        if len(bracket_rows) != 4:
            raise ValueError(f"1943 bracket {order} does not contain four state rows")
        first = bracket_rows[0]
        taxpayers = sum(decimal_value(row["taxpayers"]) for row in bracket_rows)
        income = sum(decimal_value(row["net_income_total_cr_thousand"]) for row in bracket_rows)
        normalized.append(
            {
                "calendar_year": "1943",
                "tax_return_year": "1944",
                "source_geographic_scope": (
                    "Sao Paulo; Federal District; Rio Grande do Sul; Minas Gerais"
                ),
                "bracket_code": clean(first["bracket_code"]),
                "bracket_order": str(order),
                "published_bracket_label": clean(first["published_bracket_label"]),
                "lower_bound": clean(first["lower_bound_cr_thousand"]),
                "upper_bound": clean(first["upper_bound_cr_thousand"]),
                "open_top_bracket": clean(first["open_top_bracket"]),
                "published_taxpayers": source_decimal_text(taxpayers),
                "published_net_income_total": source_decimal_text(income),
                "currency": clean(first["currency"]),
                "aggregate_unit": clean(first["aggregate_unit"]),
                "bracket_limit_unit": clean(first["bracket_limit_unit"]),
                "income_concept": clean(first["income_concept"]),
                "distribution_source": clean(first["source"]),
                "distribution_source_url": clean(first["source_url"]),
                "distribution_source_file": clean(first["source_document"]),
                "distribution_pdf_page": clean(first["pdf_page"]),
                "distribution_printed_page": clean(first["printed_page"]),
            }
        )

    if sum(decimal_value(row["published_taxpayers"]) for row in normalized) != Decimal(104211):
        raise ValueError("the 1943 four-state taxpayer total does not match the source")
    if sum(
        decimal_value(row["published_net_income_total"]) for row in normalized
    ) != Decimal(6879156):
        raise ValueError("the 1943 four-state net-income total does not match the source")
    return normalized


def validate_four_state_totals(
    bracket_rows: list[dict[str, str]], total_rows: list[dict[str, str]]
) -> None:
    totals_by_unit = {clean(row["geographic_unit"]): row for row in total_rows}
    expected_units = {"Sao Paulo", "Federal District", "Rio Grande do Sul", "Minas Gerais"}
    if set(totals_by_unit) != expected_units:
        raise ValueError("the 1943 total table must contain the same four geographic units")

    for unit in sorted(expected_units):
        unit_brackets = [row for row in bracket_rows if clean(row["geographic_unit"]) == unit]
        bracket_taxpayers = sum(decimal_value(row["taxpayers"]) for row in unit_brackets)
        bracket_income = sum(
            decimal_value(row["net_income_total_cr_thousand"]) for row in unit_brackets
        )
        published_total = totals_by_unit[unit]
        if bracket_taxpayers != decimal_value(published_total["taxpayers"]):
            raise ValueError(f"1943 taxpayer brackets do not close for {unit}")
        if bracket_income != decimal_value(published_total["net_income_total_cr_thousand"]):
            raise ValueError(f"1943 net-income brackets do not close for {unit}")


def build_historical_geographic_adjustments(
    scaling_metadata: Path = DEFAULT_SCALING_METADATA,
    souza_reis_brackets: Path = DEFAULT_SOUZA_REIS_BRACKETS,
    aeb_df_brackets: Path = DEFAULT_AEB_DF_BRACKETS,
    aeb_four_states_brackets: Path = DEFAULT_AEB_FOUR_STATES_BRACKETS,
    aeb_four_states_totals: Path = DEFAULT_AEB_FOUR_STATES_TOTALS,
    brackets_output: Path = DEFAULT_BRACKETS_OUTPUT,
    totals_output: Path = DEFAULT_TOTALS_OUTPUT,
) -> dict[str, int]:
    scaling = load_scaling_metadata(scaling_metadata)
    four_state_bracket_rows = read_csv(aeb_four_states_brackets)
    four_state_total_rows = read_csv(aeb_four_states_totals)
    validate_four_state_totals(four_state_bracket_rows, four_state_total_rows)
    source_rows = [
        *normalize_souza_reis_rows(read_csv(souza_reis_brackets)),
        *normalize_aeb_df_rows(read_csv(aeb_df_brackets)),
        *aggregate_four_state_rows(four_state_bracket_rows),
    ]
    observed_years = {int(row["calendar_year"]) for row in source_rows}
    if observed_years != EXPECTED_YEARS:
        raise ValueError(f"source rows do not cover expected years: {sorted(observed_years)}")

    output_rows: list[dict[str, str]] = []
    for row in sorted(
        source_rows,
        key=lambda item: (int(item["calendar_year"]), int(item["bracket_order"])),
    ):
        year = int(row["calendar_year"])
        factor_row = scaling[year]
        factor = decimal_value(factor_row["pedro_replication_factor"])
        taxpayers = decimal_value(row["published_taxpayers"])
        income = decimal_value(row["published_net_income_total"])
        method = (
            "sum four published state distributions, then divide by their combined "
            "share of national IR collection"
            if year == 1943
            else "divide the published Federal District distribution by its share of national IR collection"
        )
        note = (
            "The four state distributions are summed before applying Pedro's reported "
            "factor of 1.216. The factor metadata records the discrepancy with the "
            "82.9667 percent share recomputed from the source."
            if year == 1943
            else "The same annual factor is applied uniformly to every published bracket."
        )
        output_rows.append(
            {
                **row,
                "estimated_geographic_scope": "Brazil (geographically extrapolated)",
                "geographic_scaling_factor": decimal_text(factor, "0.000000001"),
                "estimated_brazil_taxpayers": decimal_text(taxpayers * factor),
                "estimated_brazil_net_income_total": decimal_text(income * factor),
                "estimation_method": method,
                "estimation_status": "derived estimate; not a directly published national distribution",
                "factor_source": clean(factor_row["weight_source"]),
                "notes": note,
            }
        )

    totals_rows: list[dict[str, str]] = []
    for year in sorted(EXPECTED_YEARS):
        year_rows = [row for row in output_rows if int(row["calendar_year"]) == year]
        source_taxpayers = sum(decimal_value(row["published_taxpayers"]) for row in year_rows)
        source_income = sum(
            decimal_value(row["published_net_income_total"]) for row in year_rows
        )
        estimated_taxpayers = sum(
            decimal_value(row["estimated_brazil_taxpayers"]) for row in year_rows
        )
        estimated_income = sum(
            decimal_value(row["estimated_brazil_net_income_total"]) for row in year_rows
        )
        first = year_rows[0]
        totals_rows.append(
            {
                "calendar_year": str(year),
                "tax_return_year": first["tax_return_year"],
                "source_geographic_scope": first["source_geographic_scope"],
                "estimated_geographic_scope": first["estimated_geographic_scope"],
                "bracket_count": str(len(year_rows)),
                "published_bracket_sum_taxpayers": source_decimal_text(source_taxpayers),
                "published_bracket_sum_net_income": source_decimal_text(source_income),
                "geographic_scaling_factor": first["geographic_scaling_factor"],
                "estimated_brazil_taxpayers": decimal_text(estimated_taxpayers),
                "estimated_brazil_net_income_total": decimal_text(estimated_income),
                "currency": first["currency"],
                "aggregate_unit": first["aggregate_unit"],
                "income_concept": first["income_concept"],
                "estimation_method": first["estimation_method"],
                "estimation_status": first["estimation_status"],
                "factor_source": first["factor_source"],
                "distribution_source": first["distribution_source"],
                "notes": (
                    "Totals are sums of the published bracket values and their bracket-level "
                    "geographic extrapolations; source transcriptions remain unchanged."
                ),
            }
        )

    write_csv(brackets_output, BRACKET_FIELDS, output_rows)
    write_csv(totals_output, TOTAL_FIELDS, totals_rows)
    return {
        "scaling_years": len(scaling),
        "bracket_rows": len(output_rows),
        "total_rows": len(totals_rows),
        "four_state_source_rows": len(four_state_bracket_rows),
        "four_state_total_rows": len(four_state_total_rows),
    }


def main() -> None:
    stats = build_historical_geographic_adjustments()
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
