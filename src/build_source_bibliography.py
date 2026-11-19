from __future__ import annotations

import csv
import re
from pathlib import Path

from build_annual_source_monetary_table import clean, read_csv, short_source, source_citation_key


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_METADATA = ROOT / "data" / "metadata" / "irpf_distribution_source_metadata_yearly.csv"
DEFAULT_OUTPUT_BIB = ROOT / "assets" / "tables_paper" / "irpf_source_references.bib"
DEFAULT_OUTPUT_MAP = ROOT / "assets" / "tables_paper" / "irpf_source_reference_map.csv"


def last_year(value: str) -> str:
    years = re.findall(r"\b(?:19|20)\d{2}\b", value)
    if not years:
        raise ValueError(f"No publication year found in source: {value}")
    return years[-1]


def latex_url(value: str) -> str:
    return value.replace("%", r"\%")


def source_record(source_short: str, full_citation: str, url: str) -> dict[str, str]:
    key = source_citation_key(source_short)

    if source_short.startswith("AEB "):
        volume = source_short.removeprefix("AEB ")
        publication_year = "1946" if volume == "1941-1945" else volume
        return {
            "entry_type": "misc",
            "citation_key": key,
            "author": r"{Instituto Brasileiro de Geografia e Estat{\'i}stica}",
            "title": rf"Anu{{\'a}}rio Estat{{\'i}}stico do Brasil {volume.replace('-', '--')}",
            "year": publication_year,
            "howpublished": "IBGE statistical yearbook",
            "url": url,
        }

    if source_short.startswith("AEF "):
        volume = source_short.removeprefix("AEF ")
        return {
            "entry_type": "misc",
            "citation_key": key,
            "author": r"{Brasil. Minist{\'e}rio da Fazenda}",
            "title": rf"Anu{{\'a}}rio Econ{{\^o}}mico-Fiscal {volume}",
            "year": last_year(full_citation),
            "howpublished": r"Minist{\'e}rio da Fazenda",
            "url": url,
        }

    if source_short.startswith("IRPF "):
        volume = source_short.removeprefix("IRPF ")
        return {
            "entry_type": "misc",
            "citation_key": key,
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Secretaria da Receita Federal}",
            "title": rf"Imposto de Renda Pessoa F{{\'i}}sica {volume}",
            "year": volume,
            "howpublished": r"Minist{\'e}rio da Fazenda",
            "url": url,
        }

    if source_short.startswith("GNIRPF "):
        calendar_year = int(source_short.removeprefix("GNIRPF "))
        series_name = "DIRPF" if calendar_year <= 2013 else "IRPF"
        return {
            "entry_type": "misc",
            "citation_key": key,
            "author": "{Receita Federal do Brasil}",
            "title": (
                rf"Grandes N{{\'u}}meros {series_name}: "
                rf"ano-calend{{\'a}}rio {calendar_year}, exerc{{\'i}}cio {calendar_year + 1}"
            ),
            "year": last_year(full_citation),
            "howpublished": "Annual statistical tables",
            "url": url,
        }

    fixed: dict[str, dict[str, str]] = {
        "Souza Reis 1930": {
            "entry_type": "book",
            "author": "Souza Reis, F. T. de",
            "title": r"O imposto de renda em seis annos de adapta{\c{c}}{\~a}o no Brasil, 1924--1929",
            "year": "1930",
            "publisher": "{s.n.}",
            "address": "Rio de Janeiro",
        },
        "Boletim 28": {
            "entry_type": "misc",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Departamento do Imposto de Renda}",
            "title": r"Boletim Estat{\'i}stico, n. 28",
            "year": "1968",
            "howpublished": r"Minist{\'e}rio da Fazenda",
        },
        "Boletim 32": {
            "entry_type": "misc",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Departamento do Imposto de Renda}",
            "title": r"Boletim Estat{\'i}stico, n. 32",
            "year": "1968",
            "month": "August",
            "howpublished": r"Minist{\'e}rio da Fazenda",
        },
        "CIEF 1968": {
            "entry_type": "misc",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Centro de Informa{\c{c}}{\~o}es Econ{\^o}mico-Fiscais}",
            "title": r"Imposto sobre a renda e proventos de qualquer natureza, 1968",
            "year": "1968",
            "howpublished": "Imprensa Nacional",
        },
        "Relatorio DIR 1961": {
            "entry_type": "misc",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Divis{\~a}o de Imposto de Renda}",
            "title": r"Relat{\'o}rio do ano de 1961",
            "year": "1967",
            "howpublished": r"Minist{\'e}rio da Fazenda",
        },
        "Relatorio DIR 1964": {
            "entry_type": "misc",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Divis{\~a}o de Imposto de Renda}",
            "title": r"Relat{\'o}rio das atividades do exerc{\'i}cio ano de 1964",
            "year": "1964",
            "howpublished": "Imprensa Nacional",
        },
        "Relatorio DIR 1965": {
            "entry_type": "misc",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Departamento do Imposto de Renda}",
            "title": r"Relat{\'o}rio das atividades do ano de 1965",
            "year": "1969",
            "howpublished": "Departamento de Imprensa Nacional",
        },
        "Pos-Real 2001": {
            "entry_type": "book",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Secretaria da Receita Federal}",
            "title": r"Tributa{\c{c}}{\~a}o da renda no Brasil P{\'o}s-Real",
            "year": "2001",
            "publisher": r"Secretaria da Receita Federal",
            "address": r"Bras{\'i}lia",
        },
        "DIRPF 1999": {
            "entry_type": "techreport",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Secretaria da Receita Federal}",
            "title": r"An{\'a}lise Econ{\^o}mica da DIRPF 1999",
            "year": "2000",
            "institution": r"Secretaria da Receita Federal",
            "number": "Texto para Discussao 09",
        },
        "Torres 2003": {
            "entry_type": "mastersthesis",
            "author": "Torres, A. M.",
            "title": (
                r"Modelos de tributa{\c{c}}{\~a}o {\'o}tima da renda: "
                r"o c{\'a}lculo de al{\'i}quotas marginais assint{\'o}ticas para o Brasil no ano de 2000"
            ),
            "year": "2003",
            "school": r"Universidade de Bras{\'i}lia",
            "address": r"Bras{\'i}lia",
        },
        "SRF 2004": {
            "entry_type": "techreport",
            "author": r"{Brasil. Minist{\'e}rio da Fazenda. Secretaria da Receita Federal}",
            "title": r"O imposto de renda das pessoas f{\'i}sicas no Brasil",
            "year": "2004",
            "institution": r"Secretaria da Receita Federal",
            "number": r"Estudos Tribut{\'a}rios 14",
        },
        "Castro 2014": {
            "entry_type": "mastersthesis",
            "author": r"Castro, F{\'a}bio {\'A}vila de",
            "title": (
                r"Imposto de renda da pessoa f{\'i}sica: compara{\c{c}}{\~o}es internacionais, "
                r"medidas de progressividade e redistribui{\c{c}}{\~a}o"
            ),
            "year": "2014",
            "school": r"Universidade de Bras{\'i}lia",
            "address": r"Bras{\'i}lia",
        },
    }
    if source_short not in fixed:
        raise ValueError(f"Bibliographic metadata not defined for source: {source_short}")

    record = {"citation_key": key, **fixed[source_short]}
    if url:
        record["url"] = url
    return record


def collect_source_records(metadata_path: Path = DEFAULT_METADATA) -> list[dict[str, str]]:
    records_by_short: dict[str, dict[str, str]] = {}
    for row in read_csv(metadata_path):
        if clean(row.get("project_has_data")) != "1":
            continue
        full_citation = clean(row.get("primary_source"))
        source_short = short_source(full_citation)
        url = clean(row.get("primary_source_url")) or clean(row.get("pdf_download_url"))
        records_by_short.setdefault(
            source_short,
            source_record(source_short, full_citation, url),
        )
    return [records_by_short[key] for key in sorted(records_by_short)]


def render_bib_entry(record: dict[str, str]) -> str:
    entry_type = record["entry_type"]
    citation_key = record["citation_key"]
    field_order = [
        "author",
        "title",
        "year",
        "month",
        "publisher",
        "institution",
        "school",
        "number",
        "address",
        "howpublished",
        "url",
    ]
    fields = []
    for field in field_order:
        value = clean(record.get(field))
        if not value:
            continue
        if field == "url":
            value = latex_url(value)
        fields.append(f"  {field:<12} = {{{value}}}")
    return f"@{entry_type}{{{citation_key},\n" + ",\n".join(fields) + "\n}"


def write_source_bibliography(
    records: list[dict[str, str]],
    output_bib: Path = DEFAULT_OUTPUT_BIB,
    output_map: Path = DEFAULT_OUTPUT_MAP,
) -> None:
    output_bib.parent.mkdir(parents=True, exist_ok=True)
    output_bib.write_text(
        "\n\n".join(render_bib_entry(record) for record in records) + "\n",
        encoding="utf-8",
    )
    with output_map.open("w", encoding="utf-8", newline="") as stream:
        fieldnames = ["citation_key", "source_short", "full_citation", "url"]
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        metadata_rows = read_csv(DEFAULT_METADATA)
        by_key: dict[str, dict[str, str]] = {}
        for row in metadata_rows:
            if clean(row.get("project_has_data")) != "1":
                continue
            full_citation = clean(row.get("primary_source"))
            short = short_source(full_citation)
            key = source_citation_key(short)
            by_key.setdefault(
                key,
                {
                    "citation_key": key,
                    "source_short": short,
                    "full_citation": full_citation,
                    "url": clean(row.get("primary_source_url"))
                    or clean(row.get("pdf_download_url")),
                },
            )
        writer.writerows(by_key[key] for key in sorted(by_key))


def build_source_bibliography() -> dict[str, int]:
    records = collect_source_records()
    write_source_bibliography(records)
    return {"references": len(records)}


def main() -> None:
    for key, value in build_source_bibliography().items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
