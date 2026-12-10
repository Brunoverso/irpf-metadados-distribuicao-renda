from __future__ import annotations

import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ANALYTICS_DIR = ROOT / "data" / "analytics"
MANIFEST = ANALYTICS_DIR / "SHA256SUMS.txt"
RELEASE_FILES = (
    "irpf_distribution_brackets.parquet",
    "irpf_distribution_brackets_schema.csv",
    "irpf_distribution_totals.parquet",
    "irpf_distribution_totals_schema.csv",
    "irpf_distribution_brackets_analysis_net_income.parquet",
    "irpf_distribution_brackets_analysis_net_income_schema.csv",
    "irpf_distribution_brackets_analysis_all_income_concepts.parquet",
    "irpf_distribution_brackets_analysis_all_income_concepts_schema.csv",
    "irpf_annual_metadata.csv",
    "irpf_datasets_metadata.csv",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_release_manifest(
    directory: Path = ANALYTICS_DIR, manifest: Path = MANIFEST, *, files: tuple[str, ...] = RELEASE_FILES
) -> None:
    lines = []
    for name in files:
        path = directory / name
        if not path.exists():
            raise FileNotFoundError(path)
        lines.append(f"{sha256(path)}  {name}")
    manifest.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")


def validate_release_manifest(
    directory: Path = ANALYTICS_DIR, manifest: Path = MANIFEST, *, files: tuple[str, ...] = RELEASE_FILES
) -> None:
    entries = {}
    for line in manifest.read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", maxsplit=1)
        if name in entries:
            raise ValueError(f"duplicate release manifest entry: {name}")
        entries[name] = digest
    if set(entries) != set(files):
        raise ValueError("release manifest file set does not match the canonical release set")
    for name, expected in entries.items():
        if sha256(directory / name) != expected:
            raise ValueError(f"checksum mismatch: {name}")


def main() -> None:
    build_release_manifest()
    validate_release_manifest()
    print(MANIFEST)


if __name__ == "__main__":
    main()
