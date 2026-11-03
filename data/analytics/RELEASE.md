# Archival release

## Version 0.1.1 correction

Version 0.1.1 corrects the common purchasing-power year used by the monetary conversion workflow from 2025 to 2024. Original source transcriptions are unchanged. The corrected release regenerates conversion factors, derived monetary tables, compatible subsets, CCDF coordinates, figures, manifests, publication assets, and checksums in 2024 U.S. dollars.

## Planned Zenodo package

The versioned research-data release should contain:

- the two canonical Parquet datasets;
- both variable-level schema files;
- annual and dataset-level metadata;
- `README.md` and `SHA256SUMS.txt`;
- the repository version and citation metadata.

Before deposition, run Stages 00-05, regenerate the checksum manifest, verify the package in a clean environment, and update `VERSION`, `CITATION.cff`, and the release DOI consistently.

The software repository is MIT licensed. Dataset licensing and source-document redistribution terms must be stated separately in the Zenodo record.
