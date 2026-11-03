from __future__ import annotations

from build_data_package import build_data_package


def main() -> None:
    stats = build_data_package()
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
