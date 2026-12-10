# Raw PDF Sources

This folder stores raw PDF source files versioned in this repository through Git LFS.

## Versioned Files

Public source PDFs with identified public URLs are stored in `public/` and tracked with Git LFS.

Source PDFs and project PDFs without an identified public URL are stored in `archived/` and tracked with Git LFS. This includes files received by correspondence when their public origin has been confirmed by the project owner.

## Files Not Versioned Here

The following folders are intentionally ignored:

- `private/`: temporary files kept outside the versioned source collection.
- `cache/`: temporary downloads reconstructed from the public URLs listed in `../manifests/irpf_raw_pdf_manifest.csv`.
- `tmp/`: temporary working files.

Use `../manifests/irpf_raw_pdf_manifest.csv` for checksums, source URLs, and source classifications.
