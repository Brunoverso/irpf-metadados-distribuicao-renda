from __future__ import annotations

import argparse
import csv
from pathlib import Path

from build_adjusted_usd_tables import convert_table_to_long


ROOT = Path(__file__).resolve().parents[1]
TRUSTED_DIR = ROOT / "data" / "trusted"
METADATA_DIR = ROOT / "data" / "metadata"

DEFAULT_COMPATIBLE_BRACKETS = (
    TRUSTED_DIR / "irpf_distribution_brackets_renda_liquida_compatible.csv"
)
DEFAULT_ALL_BRACKETS = TRUSTED_DIR / "irpf_distribution_brackets_all_sources.csv"
DEFAULT_GEOGRAPHICALLY_ADJUSTED_BRACKETS = (
    TRUSTED_DIR / "irpf_distribution_brackets_geographically_adjusted_1927_1943.csv"
)
DEFAULT_CONVERSION_FACTORS = METADATA_DIR / "usd_2024_conversion_factors.csv"
DEFAULT_NET_INCOME_ANALYSIS = TRUSTED_DIR / "irpf_distribution_brackets_analysis_net_income.csv"
DEFAULT_ALL_CONCEPTS_ANALYSIS = (
    TRUSTED_DIR / "irpf_distribution_brackets_analysis_all_income_concepts.csv"
)
DEFAULT_NET_INCOME_VALUES = (
    TRUSTED_DIR / "irpf_distribution_bracket_values_usd_2024_analysis_net_income.csv"
)

ANALYSIS_SOURCE_TABLE_ID = "irpf_geographically_adjusted_1927_1943"
ANALYSIS_SOURCE_BLOCK = "historical_geographic_adjustment"


def clean(value: str | None) -> str:
    if value is None:
        return ""
    return str(value).replace("\n", " ").strip()


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            delimiter=";",
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def union_fields(*field_groups: list[str]) -> list[str]:
    fields: list[str] = []
    seen: set[str] = set()
    for group in field_groups:
        for field in group:
            if field not in seen:
                fields.append(field)
                seen.add(field)
    return fields


def adjusted_years(rows: list[dict[str, str]]) -> set[str]:
    return {clean(row.get("calendar_year")) for row in rows if clean(row.get("calendar_year"))}


def analysis_note(row: dict[str, str]) -> str:
    parts = [
        clean(row.get("estimation_status")),
        clean(row.get("estimation_method")),
        clean(row.get("notes")),
    ]
    return " ".join(part.rstrip(".") + "." for part in parts if part)


def map_adjusted_row(
    row: dict[str, str],
    source_file: str = DEFAULT_GEOGRAPHICALLY_ADJUSTED_BRACKETS.name,
) -> dict[str, str]:
    mapped = dict(row)
    mapped.update(
        {
            "source_table_id": ANALYSIS_SOURCE_TABLE_ID,
            "source_file": source_file,
            "table_kind": "bracket_distribution",
            "source_row_number": clean(row.get("bracket_order")),
            "calendar_year": clean(row.get("calendar_year")),
            "tax_return_year": clean(row.get("tax_return_year")),
            "geographic_scope": clean(row.get("estimated_geographic_scope")),
            "source_block": ANALYSIS_SOURCE_BLOCK,
            "codigo_faixa": clean(row.get("bracket_code")),
            "ordem_faixa": clean(row.get("bracket_order")),
            "faixa_topo_aberta": clean(row.get("open_top_bracket")),
            "moeda": clean(row.get("currency")),
            "unidade_monetaria_agregados": clean(row.get("aggregate_unit")),
            "unidade_limites_faixa": clean(row.get("bracket_limit_unit")),
            "tipo_rendimento": "estimated national net income",
            "fonte": clean(row.get("distribution_source")),
            "url_fonte": clean(row.get("distribution_source_url")),
            "source_document": clean(row.get("distribution_source_file")),
            "pagina_pdf": clean(row.get("distribution_pdf_page")),
            "pagina_impressa": clean(row.get("distribution_printed_page")),
            "quadro": "Geographically adjusted distribution",
            "observacao": analysis_note(row),
            "income_concept_subset": "renda_liquida",
            "compatibility_scope": "estimated_national",
            "compatibility_note": (
                "geographically extrapolated national estimate based on a published "
                "regional net-income distribution"
            ),
        }
    )
    return mapped


def combine_analysis_rows(
    base_rows: list[dict[str, str]],
    adjusted_rows: list[dict[str, str]],
    adjusted_source_file: str = DEFAULT_GEOGRAPHICALLY_ADJUSTED_BRACKETS.name,
) -> tuple[list[dict[str, str]], int]:
    years = adjusted_years(adjusted_rows)
    retained = [row for row in base_rows if clean(row.get("calendar_year")) not in years]
    replacements = [map_adjusted_row(row, adjusted_source_file) for row in adjusted_rows]
    combined = retained + replacements
    combined.sort(
        key=lambda row: (
            int(clean(row.get("calendar_year")))
            if clean(row.get("calendar_year")).isdigit()
            else 9999,
            clean(row.get("source_table_id")),
            float(clean(row.get("bracket_order")) or clean(row.get("ordem_faixa")) or 0),
        )
    )
    return combined, len(base_rows) - len(retained)


def load_conversion_factors(path: Path) -> dict[int, dict[str, str]]:
    _fields, rows = read_csv(path)
    factors: dict[int, dict[str, str]] = {}
    for row in rows:
        year = clean(row.get("year"))
        if year.isdigit():
            factors[int(year)] = row
    return factors


def build_analysis_inputs(
    compatible_brackets: Path = DEFAULT_COMPATIBLE_BRACKETS,
    all_brackets: Path = DEFAULT_ALL_BRACKETS,
    adjusted_brackets: Path = DEFAULT_GEOGRAPHICALLY_ADJUSTED_BRACKETS,
    conversion_factors: Path = DEFAULT_CONVERSION_FACTORS,
    net_income_output: Path = DEFAULT_NET_INCOME_ANALYSIS,
    all_concepts_output: Path = DEFAULT_ALL_CONCEPTS_ANALYSIS,
    net_income_values_output: Path = DEFAULT_NET_INCOME_VALUES,
) -> dict[str, int]:
    compatible_fields, compatible_rows = read_csv(compatible_brackets)
    all_fields, all_rows = read_csv(all_brackets)
    adjusted_fields, adjusted_rows = read_csv(adjusted_brackets)
    mapped_fields = (
        list(map_adjusted_row(adjusted_rows[0], adjusted_brackets.name))
        if adjusted_rows
        else []
    )

    net_income_rows, compatible_rows_replaced = combine_analysis_rows(
        compatible_rows, adjusted_rows, adjusted_brackets.name
    )
    all_concept_rows, all_rows_replaced = combine_analysis_rows(
        all_rows, adjusted_rows, adjusted_brackets.name
    )
    write_csv(
        net_income_output,
        union_fields(compatible_fields, adjusted_fields, mapped_fields),
        net_income_rows,
    )
    write_csv(
        all_concepts_output,
        union_fields(all_fields, adjusted_fields, mapped_fields),
        all_concept_rows,
    )

    factors = load_conversion_factors(conversion_factors)
    conversion_stats = convert_table_to_long(
        net_income_output,
        net_income_values_output,
        "bracket_analysis_net_income",
        factors,
    )

    return {
        "adjusted_years": len(adjusted_years(adjusted_rows)),
        "adjusted_bracket_rows": len(adjusted_rows),
        "compatible_rows_replaced": compatible_rows_replaced,
        "all_concept_rows_replaced": all_rows_replaced,
        "net_income_analysis_rows": len(net_income_rows),
        "all_concept_analysis_rows": len(all_concept_rows),
        "net_income_value_rows": conversion_stats["rows_written"],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build analytical IRPF bracket inputs that replace early regional observations "
            "with documented geographically extrapolated Brazil estimates."
        )
    )
    parser.add_argument("--compatible-brackets", type=Path, default=DEFAULT_COMPATIBLE_BRACKETS)
    parser.add_argument("--all-brackets", type=Path, default=DEFAULT_ALL_BRACKETS)
    parser.add_argument(
        "--adjusted-brackets", type=Path, default=DEFAULT_GEOGRAPHICALLY_ADJUSTED_BRACKETS
    )
    parser.add_argument("--conversion-factors", type=Path, default=DEFAULT_CONVERSION_FACTORS)
    parser.add_argument("--net-income-output", type=Path, default=DEFAULT_NET_INCOME_ANALYSIS)
    parser.add_argument("--all-concepts-output", type=Path, default=DEFAULT_ALL_CONCEPTS_ANALYSIS)
    parser.add_argument(
        "--net-income-values-output", type=Path, default=DEFAULT_NET_INCOME_VALUES
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    stats = build_analysis_inputs(
        compatible_brackets=args.compatible_brackets,
        all_brackets=args.all_brackets,
        adjusted_brackets=args.adjusted_brackets,
        conversion_factors=args.conversion_factors,
        net_income_output=args.net_income_output,
        all_concepts_output=args.all_concepts_output,
        net_income_values_output=args.net_income_values_output,
    )
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
