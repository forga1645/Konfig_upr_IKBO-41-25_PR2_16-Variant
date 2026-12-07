"""Command-line entry point for the dependency visualizer (stages 1-3)."""

import argparse
import sys

from dependency_visualizer.config import AppConfig, load_config
from dependency_visualizer.graph import (
    GraphResult,
    build_graph_dfs,
    format_graph,
)
from dependency_visualizer.nuget import (
    Dependency,
    NuGetError,
    fetch_dependencies,
    resolve_dependency_version,
)
from dependency_visualizer.test_repository import build_test_graph


def create_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="dependency-visualizer",
        description="Построение графа зависимостей NuGet-пакета (этап 3).",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.toml",
        help="путь к TOML-конфигурации (по умолчанию: config.toml)",
    )
    return parser


def _create_dependency_loader(config: AppConfig):
    """Create a cached NuGet dependency callback for DFS traversal."""
    dependency_cache: dict[
        tuple[str, str], list[tuple[Dependency, str]]
    ] = {}

    def get_dependencies(package: str, version: str):
        """Fetch direct dependencies and resolve their concrete versions."""
        key = (package.casefold(), version.casefold())
        if key in dependency_cache:
            return dependency_cache[key]
        direct = fetch_dependencies(package, version, config.repository)
        resolved = [
            (
                dependency,
                resolve_dependency_version(
                    dependency.package_id,
                    dependency.version_range,
                    config.repository,
                ),
            )
            for dependency in direct
        ]
        dependency_cache[key] = resolved
        return resolved

    return get_dependencies


def _build_graph(config: AppConfig) -> GraphResult:
    """Build the dependency graph in test or online NuGet mode."""
    if config.test_mode:
        return build_test_graph(config.repository, config.package_name)
    loader = _create_dependency_loader(config)
    return build_graph_dfs(
        config.package_name, config.package_version, loader
    )


def _print_report(config: AppConfig, result: GraphResult) -> None:
    """Print the traversal summary, tree, and resolved versions."""
    print("Анализ зависимостей NuGet-пакета")
    print(f"Корневой пакет: {config.package_name}")
    print(f"Версия: {config.package_version}")
    print(f"Режим тестового репозитория: {config.test_mode}")
    print(format_graph(result))
    print("\nВерсии пакетов:")
    for package, version in result.resolved_versions.items():
        print(f"{package}: {version}")
    print("\nЭтап 3 завершён: граф зависимостей построен алгоритмом DFS.")


def main() -> int:
    """Run the CLI workflow and return an exit status code."""
    args = create_parser().parse_args()
    try:
        config = load_config(args.config)
        result = _build_graph(config)
    except (OSError, ValueError, NuGetError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2

    _print_report(config, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
