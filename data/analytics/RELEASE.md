# Archival release

## Version 0.1.2

- Replace machine-specific source paths with repository-relative PDF references.
- Correct the 1928 geographic-weight source locator to Souza Reis (1930),
  Quadro 15 (printed page 37; PDF page 41). The factor is unchanged.
- Provide a reproducible local export of individual data and metadata files,
  a supplementary inputs archive and a full checksum manifest.

The analytical values and year coverage are unchanged. This GitHub release
identifies the files prepared for a future Zenodo deposit; no DOI is assigned here.

## Version 0.1.1 correction

Version 0.1.1 corrects the common purchasing-power year used by the monetary conversion workflow from 2025 to 2024. Original source transcriptions are unchanged. The corrected release regenerates conversion factors, derived monetary tables, compatible subsets, CCDF coordinates, figures, manifests, publication assets, and checksums in 2024 U.S. dollars.

## Planned Zenodo deposit

Deposit the core products as individually downloadable files:

- the two canonical Parquet datasets;
- the two additional analytical Parquets, if included in the matching release;
- variable-level schemas for every deposited Parquet;
- annual and dataset-level metadata;
- `README.md` and `SHA256SUMS.txt`;
- the repository version and citation metadata.

Link the record to the exact GitHub release so readers can browse the source
documents and provenance, transcriptions, trusted tables, and transformation
code without requesting a ZIP. Follow the [reproduction guide](../../REPRODUCIBILITY.md)
to verify the build from the versioned transcriptions and stored auxiliary
inputs. Generate a checksum manifest that covers every deposited file other
than the manifest itself. Update `VERSION`, `CITATION.cff`, and the manuscript
to identify the same release and DOI.

Use `python src/stage_06_prepare_zenodo.py --tagged-release <new-output-directory>`
from a clean checkout of the matching tag. The
primary data and metadata are separate downloads. A supplementary inputs
archive contains the transcriptions, auxiliary inputs, and code needed to
rebuild the analytical Parquets without the original PDFs.

The software repository is MIT licensed. Dataset citation and version information must be stated in the Zenodo record.
