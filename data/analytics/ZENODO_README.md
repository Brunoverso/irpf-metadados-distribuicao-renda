# Brazilian Personal Income Tax Dataset: Grouped Income Distributions, 1927-2024

Dataset version: `{version}`.

{release_reference}

## Data files

- `irpf_distribution_brackets.parquet`: 1,302 rows of consolidated
  source-table brackets or thresholds, retaining source units.
- `irpf_distribution_totals.parquet`: 93 records of published or source-preserved totals.
- `irpf_distribution_brackets_analysis_net_income.parquet` and
  `irpf_distribution_brackets_analysis_all_income_concepts.parquet`: additional
  analysis views (566 and 1,252 rows). Early geographic estimates are labeled.
- The four `*_schema.csv` files and `irpf_datasets_metadata.csv` describe the
  columns, record counts and year coverage. The data dictionary inventories
  common fields. Parquet columns preserve source strings; empty strings do
  not imply zero.
- `irpf_annual_metadata.csv` inventories all 98 calendar years in the period.
  Sources were located for 80 years; 78 enter the annual indicators.
  The data describe grouped tax statistics, not individual returns or a
  representative sample of the Brazilian population.
- The geographic metadata and the exchange-rate and CPI factor table document
  the assumptions. The two long-form monetary tables preserve original values
  alongside nominal USD and constant 2024 USD, where conversion was possible.
- Tables 08, 11 and 12 contain the manuscript's source and monetary metadata,
  Gini comparisons and annual metrics, respectively. The Excel file mirrors
  the latter CSV for convenience. The reference map and BibTeX identify sources.

## Audit and reproduce

The [repository for these data]({repository_tree}) contains the documentary archive and the
processing layers. Use the annual metadata and `irpf_raw_pdf_manifest.csv`
to identify original documents, known public URLs, pages and tables. The
repository-relative paths in these tables identify documents, not files in this
deposit.
Original scans were used as evidence, and historical tables were transcribed and
checked; the rebuild starts at the persisted extractions, not by running OCR.
No original PDFs are needed for that computational rebuild.

The *optional* `irpf_reproduction_inputs.zip` preserves the source-specific
transcriptions, frozen macroeconomic data, metadata, and code used to build
the canonical analytical products. All final data files can be downloaded
separately. From the extracted archive root using Python 3.12:

```bash
python -m pip install -r requirements.txt
python src/stage_01_build_refined_irpf.py
python src/stage_02_build_trusted_irpf.py
python src/stage_04_build_analytic_irpf.py
```

Use the stored exchange-rate and CPI inputs for this version. Compare Parquet
content with `src/validate_analytics_parquet.py` if rebuilding on a different
platform. Supplementary manuscript CSV files are built separately by the
analysis and publication stages in the full repository.

For calendar year 1928 (exercise 1929), the geographic weight comes from
Souza Reis (1930), Quadro 15, printed page 37 / PDF page 41. The source locator
was corrected without changing the factor. The distribution itself comes
from Quadro 12, printed page 33 / PDF page 38.

## Integrity and citation

Verify the files listed in `SHA256SUMS.txt`; the manifest excludes itself.
Reproduction inputs SHA-256: `{inputs_sha256}`.

See `CITATION.cff` for the [project's]({repository}) citation metadata. The
Zenodo DOI and dataset license will be recorded when the deposit is approved.
`LICENSE-SOFTWARE.txt` applies to the code, not the data.
