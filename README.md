# Historical Brazilian Personal Income Tax Distribution Research

## Overview

This repository contains the reproducible data-construction and analysis workflow for historical income distributions reported in Brazilian Personal Income Tax publications (*Imposto de Renda da Pessoa Fisica*, IRPF). The project reconstructs and extends the documentary basis reported in Table 4 of Pedro Herculano G. F. de Souza's doctoral dissertation, while preserving the original income brackets, published totals, source locations, income concepts, geographic coverage, currencies, and methodological limitations.

The current source inventory covers calendar years 1927-2024. Data have been located for 80 calendar years, including national series, regional historical series, and later publications based on gross, taxable, or total income. The workflow keeps these concepts explicit rather than treating them as measurement-equivalent observations.

The research is developed in the context of econophysics and income-distribution studies at the Federal University of Rio de Janeiro. The project is conducted by **Bruno Freitas Lima** under the academic supervision of **Marcelo Byrro Ribeiro**.

## Research team

| Researcher | Affiliation | Contact | ORCID |
| --- | --- | --- | --- |
| Bruno Freitas Lima | Graduate Program in Applied Physics, Federal University of Rio de Janeiro, Rio de Janeiro, Brazil | Institutional email pending | [0009-0003-4053-0807](https://orcid.org/0009-0003-4053-0807) |
| Marcelo Byrro Ribeiro | Physics Institute, Federal University of Rio de Janeiro, Rio de Janeiro, Brazil | [mbr@if.ufrj.br](mailto:mbr@if.ufrj.br) | [0000-0002-6919-2624](https://orcid.org/0000-0002-6919-2624) |

## Scientific scope

The primary empirical objects are grouped IRPF distributions transcribed from official statistical yearbooks, fiscal yearbooks, statistical bulletins, tax-administration reports, and modern *Grandes Numeros do IRPF* publications. Original tables are heterogeneous: calendar and tax-return years differ, currencies change, monetary units vary, geographic coverage is not always national, and the ordering variable may be net, gross, taxable, or total income.

The repository therefore preserves both the published values and their provenance. Monetary conversions to nominal U.S. dollars and 2025 U.S. dollars are stored as derived tables; the original transcriptions remain unchanged. Strict net-income-compatible subsets are published separately from all-available-income-concept analyses.

## Scientific pipeline

| Stage | Main role | Output |
| ---: | --- | --- |
| 00 | source metadata, PDF inventory, and reference table | `data/metadata/`, raw manifest, metadata assets |
| 01 | source-specific transcriptions to refined consolidated tables | `data/refined/` |
| 02 | currency conversion and income-concept compatibility filters | `data/trusted/`, validation tables |
| 03 | histograms, complementary cumulative distributions, Lorenz curves, and inequality indices | analytical tables and figures |
| 04 | cross-source Parquet consolidation and archival metadata | `data/analytics/` |
| 05 | publication-facing figures and tables | publication assets |

The two principal consolidated products are `data/analytics/irpf_distribution_brackets.parquet` and `data/analytics/irpf_distribution_totals.parquet`. Stage 04 also publishes variable-level schemas, annual metadata, dataset-level metadata, and SHA-256 checksums.

## Repository documentation

Detailed documentation is kept close to the corresponding material:

- [`src/README.md`](src/README.md): scientific stages, execution contracts, tests, and automation;
- [`data/README.md`](data/README.md): raw, metadata, refined, trusted, and analytics layers;
- [`data/analytics/README.md`](data/analytics/README.md): consolidated Parquets and integrity manifest;
- [`data/analytics/RELEASE.md`](data/analytics/RELEASE.md): planned Zenodo upload set;
- [`data/metadata/README.md`](data/metadata/README.md): yearly source metadata and conversion factors;
- [`assets/README.md`](assets/README.md): analytical, validation, and publication assets.

## Reproducible execution

The repository targets Python 3.12 and pins runtime and test dependencies in `requirements.txt`.

```bash
pip install -r requirements.txt
```

Run the complete persisted-data workflow:

```bash
python src/stage_00_build_metadata.py
python src/stage_01_build_refined_irpf.py
python src/stage_02_build_trusted_irpf.py
python src/stage_03_irpf_analysis.py
python src/stage_04_build_analytic_irpf.py
python src/stage_05_publication.py
python src/build_release_manifest.py
```

Raw PDFs with confirmed public origin are versioned through Git LFS. Files without confirmed redistribution status must remain outside the public release or under ignored private paths.

## Citation and archival release

This repository is under active development. Citation metadata are provided in [`CITATION.cff`](CITATION.cff). A versioned research dataset will be deposited in Zenodo so that the analytical package can receive a DOI; release-specific files and checksums are documented under `data/analytics/`.

The repository software is released under the MIT License. Original publications and source PDFs remain attributable to and governed by their respective institutions and rights holders.

## Researcher

**Bruno Freitas Lima**

Graduate Program in Applied Physics

Federal University of Rio de Janeiro, Brazil

- **Email:** institutional address pending
- **ORCID:** [0009-0003-4053-0807](https://orcid.org/0009-0003-4053-0807)
- **Lattes:** pending
- **GitHub:** [Brunoverso](https://github.com/Brunoverso)
