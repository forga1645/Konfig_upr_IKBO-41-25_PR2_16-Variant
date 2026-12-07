"""Command-line entry point for the dependency visualizer (stage 4)."""

import argparse
import sys

from dependency_visualizer.config import AppConfig, load_config
from dependency_visualizer.graph import (
    build_graph_dfs,
    find_reverse_dependencies_dfs,
    format_graph,
    format_reverse_dependencies,
)
from dependency_visualizer.nuget import (
    Dependency,
    NuGetError,
    fetch_dependencies,
    resolve_dependency_version,
)
from dependency_visualizer.test_repository import build_test_graph


def create_parser() -> argparse.ArgumentParser:
    """Create the CLI parser and register command-line options."""
    parser = argparse.ArgumentParser(
        prog="dependency-visualizer",
        description="Анализ графа зависимостей NuGet-пакета (этап 4).",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.toml",
        help="путь к TOML-конфигурации (по умолчанию: config.toml)",
    )
    parser.add_argument(
        "--reverse-dependencies",
        nargs="?",
        const="",
        metavar="PACKAGE",
        help="вывести обратные зависимости для PACKAGE",
    )
    return parser


def _create_dependency_loader(config: AppConfig):
    """Create a cached NuGet dependency callback for graph traversal."""
    cache: dict[tuple[str, str], list[tuple[Dependency, str]]] = {}

    def get_dependencies(package: str, version: str):
        """Fetch direct dependencies and resolve their concrete versions."""
        key = (package.casefold(), version.casefold())
        if key not in cache:
            direct = fetch_dependencies(package, version, config.repository)
            cache[key] = [
                (
                    dep,
                    resolve_dependency_version(
                        dep.package_id, dep.version_range, config.repository
                    ),
                )
                for dep in direct
            ]
        return cache[key]

    return get_dependencies


def _build_result(config: AppConfig):
    """Build a graph from either a local fixture or the NuGet feed."""
    if config.test_mode:
        return build_test_graph(config.repository, config.package_name)
    loader = _create_dependency_loader(config)
    return build_graph_dfs(
        config.package_name, config.package_version, loader
    )


def _print_summary(config: AppConfig, result) -> None:
    """Print graph metadata, adjacency list, DFS tree, and versions."""
    print("Анализ зависимостей NuGet-пакета")
    print(f"Корневой пакет: {config.package_name}")
    print(f"Версия: {config.package_version}")
    print(f"Режим тестового репозитория: {config.test_mode}\n")
    print(format_graph(result))
    print("\nРазрешённые версии пакетов:")
    for package, version in result.resolved_versions.items():
        print(f"{package}: {version}")


def _print_reverse(result, target: str) -> int:
    """Print direct reverse dependencies for a selected package."""
    try:
        reverse = find_reverse_dependencies_dfs(result, target)
    except ValueError as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    print()
    print(format_reverse_dependencies(target, reverse))
    return 0


def main() -> int:
    """Run the configured analysis and return a process exit code."""
    args = create_parser().parse_args()
    try:
        config = load_config(args.config)
        result = _build_result(config)
    except (OSError, ValueError, NuGetError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2

    _print_summary(config, result)
    target = (
        args.reverse_dependencies
        if args.reverse_dependencies
        else config.package_name
    )
    return _print_reverse(result, target)


if __name__ == "__main__":
    raise SystemExit(main())
