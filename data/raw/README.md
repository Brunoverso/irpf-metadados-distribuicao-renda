# Raw source layer

This directory preserves original documentary evidence and its provenance.

- `manifests/irpf_raw_pdf_manifest.csv` records file paths, public links, checksums, sizes, source classifications, and redistribution notes.
- `pdfs/public/` contains publications with a documented public origin.
- `pdfs/local/` contains locally collected research material whose public origin or redistribution status must remain documented.
- `pdfs/cache/`, `pdfs/private/`, and `pdfs/tmp/` are ignored working locations.

PDFs are tracked with Git LFS. The manifest can be rebuilt with:

```bash
python src/build_raw_pdf_manifest.py
```

Public sources listed in the manifest can be inspected or fetched with:

```bash
python src/fetch_public_pdfs.py --dry-run
python src/fetch_public_pdfs.py
```

The repository does not claim ownership of the original publications. Each file remains attributable to its issuing institution or author.
