"""Command-line entry point for the dependency visualizer (stage 1)."""

import argparse
import sys

from dependency_visualizer.config import AppConfig, load_config


def create_parser() -> argparse.ArgumentParser:
    """Create CLI parser with configuration file path option."""
    parser = argparse.ArgumentParser(
        prog="dependency-visualizer",
        description="Минимальный прототип с конфигурацией (этап 1).",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.toml",
        help="путь к TOML-конфигурации (по умолчанию: config.toml)",
    )
    return parser


def print_config(config: AppConfig) -> None:
    """Print all user-configured parameters in key = value format."""
    print("Параметры конфигурации:")
    print(f"package_name = {config.package_name}")
    print(f"repository = {config.repository}")
    print(f"test_mode = {config.test_mode}")
    print(f"package_version = {config.package_version}")
    print(f"output_file = {config.output_file}")
    print(f"ascii_tree = {config.ascii_tree}")


def main() -> int:
    """Load configuration, display parameters, and handle errors."""
    args = create_parser().parse_args()
    try:
        config = load_config(args.config)
    except (OSError, ValueError) as error:
        print(f"Ошибка конфигурации: {error}", file=sys.stderr)
        return 2

    print_config(config)
    print("\nЭтап 1 завершён: конфигурация успешно загружена.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
