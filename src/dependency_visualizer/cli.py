"""Точка входа CLI для Этапа 2 (сбор прямых зависимостей NuGet)."""

import argparse
import sys

from dependency_visualizer.config import AppConfig, load_config
from dependency_visualizer.nuget import (
    Dependency,
    NuGetError,
    fetch_dependencies,
    load_test_dependencies,
)


def _configure_utf8_io() -> None:
    """Настраивает UTF-8 для стандартных потоков вывода в Windows."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def create_parser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов командной строки."""
    parser = argparse.ArgumentParser(
        prog="dependency-visualizer",
        description=(
            "Инструмент анализа зависимостей пакетов NuGet (Этап 2)."
        ),
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.toml",
        help="путь к конфигурационному файлу TOML (по умолчанию: config.toml)",
    )
    return parser


def _get_dependencies(config: AppConfig) -> list[Dependency]:
    """Загружает зависимости из тестового файла или удалённого NuGet."""
    if config.test_mode:
        return load_test_dependencies(
            config.repository,
            config.package_name,
            config.package_version,
        )
    return fetch_dependencies(
        config.package_name,
        config.package_version,
        config.repository,
    )


def _print_dependencies(
    config: AppConfig,
    dependencies: list[Dependency],
) -> None:
    """Выводит найденные прямые зависимости пакета в консоль."""
    header = (
        f"Прямые зависимости пакета {config.package_name} "
        f"(версия {config.package_version}):"
    )
    print(header)
    if not dependencies:
        print("Прямые зависимости отсутствуют.")
        return
    for index, dep in enumerate(dependencies, start=1):
        print(
            f"{index}. {dep.package_id} "
            f"(версия: {dep.version_range}, "
            f"целевой framework: {dep.target_framework})"
        )


def main() -> int:
    """Выполняет сценарий Этапа 2 и возвращает код завершения."""
    _configure_utf8_io()
    args = create_parser().parse_args()
    try:
        config = load_config(args.config)
        dependencies = _get_dependencies(config)
    except (OSError, ValueError, NuGetError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    _print_dependencies(config, dependencies)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
