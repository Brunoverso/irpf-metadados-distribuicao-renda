from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pandas as pd

from build_release_manifest import (
    ANALYTICS_DIR,
    MANIFEST,
    RELEASE_FILES,
    ROOT,
    build_release_manifest,
    sha256,
    validate_release_manifest,
)


REPOSITORY = "https://github.com/Brunoverso/irpf-metadados-distribuicao-renda"
RAW_MANIFEST = Path("data/raw/manifests/irpf_raw_pdf_manifest.csv")
METADATA = Path("data/metadata")
TRUSTED = Path("data/trusted")
PAPER = Path("assets/tables_paper")
README = ANALYTICS_DIR / "ZENODO_README.md"
SUPPLEMENT = "irpf_reproduction_inputs.zip"
PRIVATE_PATH = re.compile(
    r"local-(?:desktop|user):|file:/|[a-z]:\\|(?<![\w/])[a-z]:/(?!/)"
    r"|(?<!\w)/(?:home|Users|mnt/[a-z])/|(?<![\w/])outputs[/\\]",
    re.IGNORECASE,
)
DATA_FILES = (
    RAW_MANIFEST,
    METADATA / "usd_2024_conversion_factors.csv",
    METADATA / "irpf_historical_geographic_scaling_1927_1943.csv",
    TRUSTED / "irpf_distribution_data_dictionary.csv",
    TRUSTED / "irpf_distribution_bracket_values_usd_2024.csv",
    TRUSTED / "irpf_distribution_total_values_usd_2024.csv",
    PAPER / "table_08_annual_source_monetary_metadata.csv",
    PAPER / "table_11_irpf_pnad_gini_comparison.csv",
    PAPER / "table_12_irpf_annual_metrics.csv",
    PAPER / "table_12_irpf_annual_metrics.xlsx",
    PAPER / "irpf_source_reference_map.csv",
    PAPER / "irpf_source_references.bib",
)


def assert_portable(path: Path) -> None:
    if path.suffix == ".parquet":
        frame = pd.read_parquet(path)
        if "local_file" in frame.columns or any(name.startswith("arquivo_") for name in frame):
            raise ValueError(f"private path column in {path.name}")
        for column in frame:
            if any(PRIVATE_PATH.search(str(cell)) for cell in frame[column].unique()):
                raise ValueError(f"machine-specific reference in {path.name}:{column}")
    elif path.suffix in {".csv", ".md", ".txt", ".cff", ".bib"}:
        if PRIVATE_PATH.search(path.read_text(encoding="utf-8-sig")):
            raise ValueError(f"machine-specific reference in {path.name}")
    elif path.suffix == ".xlsx":
        with ZipFile(path) as workbook:
            for member in workbook.namelist():
                if member.startswith("xl/externalLinks/"):
                    raise ValueError(f"external workbook link in {path.name}")
                if member.endswith((".xml", ".rels")) and PRIVATE_PATH.search(
                    workbook.read(member).decode("utf-8")
                ):
                    raise ValueError(f"machine-specific reference in {path.name}:{member}")


def reproduction_inputs() -> tuple[Path, ...]:
    files = [
        ROOT / name for name in (
            "LICENSE", "VERSION", "CITATION.cff", "requirements.txt",
            "REPRODUCIBILITY.md", RAW_MANIFEST,
        )
    ]
    for folder, pattern in (
        ("src", "*.py"),
        ("data/refined/extractions", "irpf_*.csv"),
        ("data/auxiliary", "*.csv"),
        ("data/metadata", "*.csv"),
    ):
        files.extend((ROOT / folder).glob(pattern))
    return tuple(sorted(files))


def build_input_archive(path: Path) -> None:
    with ZipFile(path, "x") as archive:
        for source in reproduction_inputs():
            name = source.relative_to(ROOT).as_posix()
            assert_portable(source)
            # Fix timestamps so a fresh checkout yields the same input archive.
            entry = ZipInfo(name)
            archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(path) as archive:
        if bad := archive.testzip():
            raise ValueError(f"invalid reproduction input archive member: {bad}")


def release_commit(tag: str) -> str:
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    tagged = subprocess.check_output(
        ["git", "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}"], cwd=ROOT, text=True
    ).strip()
    if tagged != head:
        raise ValueError(f"{tag} does not identify the checked-out commit")
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    if status.strip():
        raise ValueError("prepare the tagged deposit from a clean Git checkout")
    return head


def stage_deposit(output: Path, *, tagged_release: bool = False) -> int:
    validate_release_manifest()
    if output.exists():
        raise FileExistsError(f"choose a new deposit directory: {output}")
    if not README.is_file():
        raise FileNotFoundError(README)
    base_version = (ROOT / "VERSION").read_text(encoding="ascii").strip()
    tag = f"v{base_version}"
    commit = release_commit(tag) if tagged_release else None

    sources = {name: ANALYTICS_DIR / name for name in RELEASE_FILES}
    sources.update({path.name: ROOT / path for path in DATA_FILES})
    sources["LICENSE-SOFTWARE.txt"] = ROOT / "LICENSE"
    for path in sources.values():
        assert_portable(path)
    assert_portable(README)

    output.mkdir(parents=True)
    for name, source in sources.items():
        copyfile(source, output / name)

    build_input_archive(output / SUPPLEMENT)
    digest = sha256(output / SUPPLEMENT)
    version = base_version if commit else f"{base_version}+inputs.{digest[:12]}"
    release_reference = (
        f"GitHub release: [{tag}]({REPOSITORY}/releases/tag/{tag}).\n"
        f"Source revision: [`{commit}`]({REPOSITORY}/tree/{commit})."
        if commit else "Local deposit candidate. No matching GitHub tag is asserted."
    )
    (output / "VERSION").write_text(version + "\n", encoding="ascii", newline="\n")
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8").splitlines()
    citation = [
        f'version: "{version}"' if line.startswith("version:") else line
        for line in citation
        if not line.startswith(("date-released:", "license:", "doi:"))
    ]
    (output / "CITATION.cff").write_text("\n".join(citation) + "\n", encoding="utf-8", newline="\n")
    readme = README.read_text(encoding="utf-8").format(
        version=version, repository=REPOSITORY, inputs_sha256=digest,
        release_reference=release_reference, repository_tree=f"{REPOSITORY}/tree/{commit or 'main'}",
    )
    (output / "README.md").write_text(readme, encoding="utf-8", newline="\n")

    names = tuple(sorted(path.name for path in output.iterdir()))
    manifest = output / MANIFEST.name
    build_release_manifest(output, manifest, files=names)
    validate_release_manifest(output, manifest, files=names)
    return len(names) + 1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stage separate local files for a Zenodo dataset deposit; does not upload."
    )
    parser.add_argument("output", type=Path, help="New local directory for the deposit files")
    parser.add_argument(
        "--tagged-release", action="store_true",
        help="Require a clean checkout at the Git tag corresponding to VERSION",
    )
    args = parser.parse_args()
    print(f"deposit_files: {stage_deposit(args.output, tagged_release=args.tagged_release)}")


if __name__ == "__main__":
    main()
