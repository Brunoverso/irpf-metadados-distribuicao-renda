from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_METADATA = ROOT / "data" / "metadata" / "irpf_distribution_source_metadata_yearly.csv"
DEFAULT_FACTORS = ROOT / "data" / "metadata" / "usd_2024_conversion_factors.csv"
DEFAULT_BRACKETS = ROOT / "data" / "trusted" / "irpf_distribution_brackets_all_sources.csv"
DEFAULT_OUTPUT_DIR = ROOT / "assets" / "tables_paper"
DEFAULT_OUTPUT_CSV = DEFAULT_OUTPUT_DIR / "table_08_annual_source_monetary_metadata.csv"
DEFAULT_OUTPUT_TEX_EN = DEFAULT_OUTPUT_DIR / "table_08_annual_source_monetary_metadata_en.tex"
DEFAULT_OUTPUT_TEX_PT = DEFAULT_OUTPUT_DIR / "table_08_annual_source_monetary_metadata_pt.tex"

OUTPUT_FIELDS = [
    "calendar_year",
    "data_status",
    "geographic_scope",
    "income_concept",
    "number_of_brackets",
    "currency",
    "exchange_rate_domestic_currency_per_usd",
    "exchange_rate_series_id",
    "us_cpi_annual_average",
    "usd_inflation_factor_to_2024",
    "source_short",
    "source_pages",
    "source_citation_key",
]


def clean(value: str | None) -> str:
    if value is None:
        return ""
    return " ".join(str(value).replace("\n", " ").split()).strip()


def read_csv(path: Path, delimiter: str = ";") -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def strip_accents(value: str) -> str:
    return "".join(
        char
        for char in unicodedata.normalize("NFKD", clean(value))
        if not unicodedata.combining(char)
    )


def short_scope(value: str) -> str:
    value = clean(value)
    if "estimated Brazil" in value:
        return "BR est."
    return {
        "Brasil": "BR",
        "Distrito Federal": "DF",
        "Guanabara": "GB",
    }.get(value, value or "--")


def short_concept(value: str) -> str:
    normalized = strip_accents(value).lower()
    if normalized in {"renda liquida", "net income"}:
        return "Net income"
    if normalized in {"rendimento bruto total", "renda bruta total"}:
        return "Gross income"
    if normalized == "rendimento tributavel bruto":
        return "Taxable income"
    if normalized.startswith("rendimentos totais"):
        return "Total income"
    return clean(value) or "--"


def short_source(value: str) -> str:
    source = strip_accents(value)
    if not source:
        return "No data"
    if "Souza Reis" in source:
        return "Souza Reis 1930"
    if "Anuario Estatistico do Brasil 1941-1945" in source:
        return "AEB 1941-1945"
    match = re.search(r"Anuario Estatistico do Brasil (\d{4})", source)
    if match:
        return f"AEB {match.group(1)}"
    match = re.search(r"Boletim Estatistico, n\. (\d+)", source)
    if match:
        return f"Boletim {match.group(1)}"
    match = re.search(r"Anuario Economico-Fiscal (\d{4})", source)
    if match:
        return f"AEF {match.group(1)}"
    match = re.search(r"Imposto de Renda Pessoa Fisica (\d{4})", source)
    if match:
        return f"IRPF {match.group(1)}"
    if "Tributacao da Renda no Brasil Pos-Real" in source:
        return "Pos-Real 2001"
    match = re.search(r"Grandes Numeros (?:DIRPF|IRPF).*?ano-calendario (\d{4})", source)
    if match:
        return f"GNIRPF {match.group(1)}"
    if "Analise Economica da DIRPF 1999" in source:
        return "DIRPF 1999"
    if "Torres" in source:
        return "Torres 2003"
    if "O imposto de renda das pessoas fisicas no Brasil" in source:
        return "SRF 2004"
    if "Castro" in source:
        return "Castro 2014"
    if "Imposto sobre a renda e proventos de qualquer natureza, 1968" in source:
        return "CIEF 1968"
    if "Relatorio do ano de 1961" in source:
        return "Relatorio DIR 1961"
    if "Relatorio das atividades do exercicio ano de 1964" in source:
        return "Relatorio DIR 1964"
    if "Relatorio das atividades do ano de 1965" in source:
        return "Relatorio DIR 1965"
    return source[:30] + ("..." if len(source) > 30 else "")


def source_citation_key(source_short: str) -> str:
    source_short = clean(source_short)
    if not source_short or source_short == "No data":
        return ""
    slug = re.sub(r"[^a-z0-9]+", "_", strip_accents(source_short).lower()).strip("_")
    return f"irpfsource_{slug}"


def source_pages(row: dict[str, str]) -> str:
    pdf_page = clean(row.get("pdf_page"))
    printed_page = clean(row.get("printed_page"))
    if pdf_page and printed_page:
        return f"{pdf_page}/{printed_page}"
    return pdf_page or printed_page or "--"


def decimal_text(value: str, digits: int) -> str:
    value = clean(value)
    if not value:
        return "--"
    try:
        return f"{float(value):.{digits}f}"
    except ValueError:
        return value


def extracted_years(brackets_path: Path) -> set[str]:
    rows = read_csv(brackets_path)
    return {clean(row.get("calendar_year")) for row in rows if clean(row.get("calendar_year"))}


def build_rows(
    metadata_path: Path = DEFAULT_METADATA,
    factors_path: Path = DEFAULT_FACTORS,
    brackets_path: Path = DEFAULT_BRACKETS,
) -> list[dict[str, str]]:
    metadata = read_csv(metadata_path)
    factors = {clean(row.get("year")): row for row in read_csv(factors_path)}
    extracted = extracted_years(brackets_path)
    output: list[dict[str, str]] = []

    for row in metadata:
        year = clean(row.get("calendar_year"))
        has_source = clean(row.get("project_has_data")) == "1"
        if year in extracted:
            status = "extracted"
        elif has_source:
            status = "source_located"
        else:
            status = "no_data"

        factor = factors.get(year, {})
        conversion_ok = clean(factor.get("conversion_status")) == "ok"
        if not has_source:
            output.append(
                {
                    "calendar_year": year,
                    "data_status": status,
                    "geographic_scope": "--",
                    "income_concept": "--",
                    "number_of_brackets": "--",
                    "currency": "--",
                    "exchange_rate_domestic_currency_per_usd": "--",
                    "exchange_rate_series_id": "--",
                    "us_cpi_annual_average": "--",
                    "usd_inflation_factor_to_2024": "--",
                    "source_short": "No data",
                    "source_pages": "--",
                    "source_citation_key": "",
                }
            )
            continue

        source_short = short_source(clean(row.get("primary_source")))

        output.append(
            {
                "calendar_year": year,
                "data_status": status,
                "geographic_scope": short_scope(clean(row.get("geographic_scope"))),
                "income_concept": short_concept(clean(row.get("ordering_concept"))),
                "number_of_brackets": clean(row.get("number_of_brackets")) or "--",
                "currency": clean(row.get("currency")) or "--",
                "exchange_rate_domestic_currency_per_usd": (
                    decimal_text(clean(factor.get("exchange_rate_domestic_currency_per_usd")), 4)
                    if conversion_ok
                    else "--"
                ),
                "exchange_rate_series_id": (
                    clean(factor.get("exchange_rate_series_id")) or "--"
                    if conversion_ok
                    else "--"
                ),
                "us_cpi_annual_average": decimal_text(clean(factor.get("cpi_annual_avg")), 3),
                "usd_inflation_factor_to_2024": decimal_text(
                    clean(factor.get("usd_inflation_factor_to_target_year")), 4
                ),
                "source_short": source_short,
                "source_pages": source_pages(row),
                "source_citation_key": source_citation_key(source_short),
            }
        )

    return output


def latex_escape(value: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in value)


def status_label(status: str, language: str) -> str:
    labels = {
        "en": {
            "extracted": "Extracted",
            "source_located": "Source only",
            "no_data": "No data",
        },
        "pt": {
            "extracted": "Extraida",
            "source_located": "So fonte",
            "no_data": "Sem dados",
        },
    }
    return labels[language][status]


def concept_label(concept: str, language: str) -> str:
    if language == "en":
        return concept
    return {
        "Net income": "Renda liquida",
        "Gross income": "Renda bruta",
        "Taxable income": "Renda tributavel",
        "Total income": "Renda total",
    }.get(concept, concept)


def tex_lines(rows: list[dict[str, str]], language: str) -> list[str]:
    if language == "en":
        caption = (
            "Annual source, extraction, and monetary-conversion metadata. "
            "Status: Extracted = grouped distribution transcribed into machine-readable data; "
            "Source only = publication located but grouped distribution not yet incorporated; "
            "No data = unresolved year. "
            "Scope: DF = Federal District (then Rio de Janeiro); GB = Guanabara; "
            "BR = Brazil; BR est. = Brazil estimate obtained by documented geographic extrapolation. "
            "$N$ is the number of published income brackets; Curr. is the source-table currency "
            "(reis = Brazilian r\\'eis; Cr\\$ = cruzeiro; NCr\\$ = cruzeiro novo; "
            "CZ\\$ = cruzado; NCz\\$ = cruzado novo; R\\$ = real); "
            "FX rate is the number of domestic-currency units per U.S. dollar; "
            "FX series is the Banco Central do Brasil series used for that rate; "
            "U.S. CPI is the annual average of the U.S. Consumer Price Index; and the 2024 factor is "
            "$CPI_{2024}/CPI_y$. A double dash denotes unavailable or non-applicable information. "
            "Data source cites the publication from which the annual grouped table was transcribed; "
            "repeated citations indicate that one publication contains tables for multiple calendar years."
        )
        headers = [
            "Year",
            "Status",
            "Scope",
            "Income concept",
            "$N$",
            "Curr.",
            "FX rate",
            "FX series",
            "U.S. CPI",
            "2024 factor",
            "Data source",
        ]
        continued = "Annual source and monetary metadata continued"
        label = "tab:annual-source-monetary"
    else:
        caption = (
            r"Metadados anuais das fontes, da extra\c{c}\~ao e da convers\~ao monet\'aria. "
            r"Situa\c{c}\~ao: Extra\'ida = distribui\c{c}\~ao agrupada transcrita para dados leg\'iveis por "
            r"m\'aquina; S\'o fonte = publica\c{c}\~ao localizada, mas distribui\c{c}\~ao agrupada ainda n\~ao "
            r"incorporada; Sem dados = ano ainda n\~ao resolvido. "
            r"Abrang\^encia: DF = Distrito Federal (ent\~ao Rio de Janeiro); GB = Guanabara; "
            r"BR = Brasil; BR est. = estimativa do Brasil obtida por extrapola\c{c}\~ao geogr\'afica documentada. "
            r"$N$ \'e o n\'umero de faixas de renda publicadas; Moeda \'e a moeda da tabela-fonte "
            r"(reis = r\'eis brasileiros; Cr\$ = cruzeiro; NCr\$ = cruzeiro novo; "
            r"CZ\$ = cruzado; NCz\$ = cruzado novo; R\$ = real); "
            r"C\^ambio \'e o n\'umero de unidades da moeda nacional por d\'olar dos Estados Unidos; "
            r"S\'erie \'e a s\'erie do Banco Central do Brasil usada para essa taxa; "
            r"CPI EUA \'e a m\'edia anual do \'indice de pre\c{c}os ao consumidor dos Estados Unidos; "
            r"e Fator 2024 \'e $CPI_{2024}/CPI_y$. Dois travess\~oes indicam informa\c{c}\~ao indispon\'ivel "
            r"ou n\~ao aplic\'avel. Fonte dos dados cita a publica\c{c}\~ao da qual a tabela anual agrupada "
            r"foi transcrita; refer\^encias repetidas indicam que uma publica\c{c}\~ao cont\'em tabelas para "
            r"mais de um ano-calend\'ario."
        )
        headers = [
            "Ano",
            r"Situa\c{c}\~ao",
            "Abrang.",
            "Conceito de renda",
            "$N$",
            "Moeda",
            r"C\^ambio",
            r"S\'erie",
            "CPI EUA",
            "Fator 2024",
            r"Fonte dos dados",
        ]
        continued = r"Metadados anuais de fontes e convers\~ao monet\'aria (continua\c{c}\~ao)"
        label = "tab:annual-source-monetary"

    footer = (
        r"\multicolumn{11}{r}{Continued on next page}\\"
        if language == "en"
        else r"\multicolumn{11}{r}{Continua na pr\'oxima p\'agina}\\"
    )

    lines = [
        r"\begingroup",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{1.4pt}",
        r"\renewcommand{\arraystretch}{1.08}",
        (
            r"\begin{longtable}{@{}r "
            r">{\raggedright\arraybackslash}p{1.15cm} c "
            r">{\raggedright\arraybackslash}p{1.65cm} r c r c r r "
            r"c@{}}"
        ),
        rf"\caption{{{caption}}}\label{{{label}}}\\",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
        r"\endfirsthead",
        rf"\multicolumn{{11}}{{c}}{{\tablename\ \thetable: {continued}}}\\",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
        r"\endhead",
        r"\midrule",
        footer,
        r"\endfoot",
        r"\bottomrule",
        r"\endlastfoot",
    ]

    for row in rows:
        source = "No data" if row["data_status"] == "no_data" else ""
        values = [
            row["calendar_year"],
            status_label(row["data_status"], language),
            row["geographic_scope"],
            concept_label(row["income_concept"], language),
            row["number_of_brackets"],
            row["currency"],
            row["exchange_rate_domestic_currency_per_usd"],
            row["exchange_rate_series_id"],
            row["us_cpi_annual_average"],
            row["usd_inflation_factor_to_2024"],
            source,
        ]
        escaped_values = [latex_escape(value) for value in values]
        if row["source_citation_key"]:
            escaped_values[10] = rf"\cite{{{row['source_citation_key']}}}"
        if language == "pt":
            escaped_values[1] = {
                "extracted": r"Extra\'ida",
                "source_located": r"S\'o fonte",
                "no_data": "Sem dados",
            }[row["data_status"]]
            escaped_values[3] = {
                "Net income": r"Renda l\'iquida",
                "Gross income": "Renda bruta",
                "Taxable income": r"Renda tribut\'avel",
                "Total income": "Renda total",
                "--": "--",
            }.get(row["income_concept"], escaped_values[3])
            if row["source_short"] == "No data":
                escaped_values[10] = "Sem dados"
        lines.append(" & ".join(escaped_values) + r" \\")

    lines.extend(
        [
            r"\end{longtable}",
            r"\endgroup",
        ]
    )
    return lines


def write_outputs(rows: list[dict[str, str]]) -> None:
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with DEFAULT_OUTPUT_CSV.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    DEFAULT_OUTPUT_TEX_EN.write_text("\n".join(tex_lines(rows, "en")) + "\n", encoding="utf-8")
    DEFAULT_OUTPUT_TEX_PT.write_text("\n".join(tex_lines(rows, "pt")) + "\n", encoding="utf-8")


def build_annual_source_monetary_table() -> dict[str, int]:
    rows = build_rows()
    write_outputs(rows)
    counts = {status: sum(row["data_status"] == status for row in rows) for status in {
        "extracted",
        "source_located",
        "no_data",
    }}
    return {"rows": len(rows), **counts}


def main() -> None:
    for key, value in build_annual_source_monetary_table().items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
