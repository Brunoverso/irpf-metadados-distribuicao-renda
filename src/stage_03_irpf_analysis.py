from __future__ import annotations

from build_irpf_ccdfs import build_ccdfs
from build_irpf_gini_series import build_gini_series
from build_irpf_histograms import build_histograms
from build_irpf_lorenz import build_lorenz_curves
from build_irpf_validation_figures import build_validation_figures


def main() -> None:
    stages = (
        ("histograms", build_histograms),
        ("ccdfs", build_ccdfs),
        ("lorenz", build_lorenz_curves),
        ("inequality", build_gini_series),
        ("validation", build_validation_figures),
    )
    for stage_name, build in stages:
        for key, value in build().items():
            print(f"{stage_name}_{key}: {value}")


if __name__ == "__main__":
    main()
