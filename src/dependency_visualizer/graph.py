"""Recursive DFS construction of a dependency graph with cycle detection."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dependency_visualizer.nuget import Dependency


@dataclass(frozen=True)
class GraphResult:
    """Result of a recursive DFS dependency graph traversal."""

    root: str
    edges: dict[str, list[str]]
    cycles: list[tuple[str, str]]
    resolved_versions: dict[str, str]


def _record_cycle(
    package: str,
    child: str,
    edges: dict[str, list[str]],
    cycles: list[tuple[str, str]],
) -> None:
    """Record a detected cycle edge once and ensure the target node exists."""
    cycle = (package, child)
    if cycle not in cycles:
        cycles.append(cycle)
    edges.setdefault(child, [])


def build_graph_dfs(
    root_name: str,
    root_version: str,
    get_dependencies: Callable[[str, str], list[tuple[Dependency, str]]],
) -> GraphResult:
    """Build all reachable dependencies using recursive depth-first search."""
    edges: dict[str, list[str]] = {}
    cycles: list[tuple[str, str]] = []
    resolved_versions: dict[str, str] = {root_name: root_version}
    expanded: set[tuple[str, str]] = set()
    active: list[str] = []

    def visit(package: str, version: str) -> None:
        """Recursively visit one package and its transitive dependencies."""
        key = (package.casefold(), version.casefold())
        if key in expanded:
            return
        active.append(package)
        edges.setdefault(package, [])
        try:
            for dependency, concrete in get_dependencies(package, version):
                child = dependency.package_id
                if child not in edges[package]:
                    edges[package].append(child)
                resolved_versions.setdefault(child, concrete)
                if any(item.casefold() == child.casefold() for item in active):
                    _record_cycle(package, child, edges, cycles)
                    continue
                visit(child, concrete)
        finally:
            active.pop()
            expanded.add(key)

    visit(root_name, root_version)
    return GraphResult(root_name, edges, cycles, resolved_versions)


def _draw_tree(
    result: GraphResult,
    package: str,
    prefix: str,
    printed: set[str],
    lines: list[str],
) -> None:
    """Recursively append tree branches for visited and cyclic nodes."""
    children = result.edges.get(package, [])
    for index, child in enumerate(children):
        last = index == len(children) - 1
        branch = "└── " if last else "├── "
        if child in printed:
            is_cycle = (package, child) in result.cycles
            marker = " [цикл]" if is_cycle else " [уже посещён]"
            lines.append(prefix + branch + child + marker)
            continue
        lines.append(prefix + branch + child)
        printed.add(child)
        next_prefix = prefix + ("    " if last else "│   ")
        _draw_tree(result, child, next_prefix, printed, lines)


def format_graph(result: GraphResult) -> str:
    """Render adjacency list and a readable DFS tree."""
    lines = ["Граф зависимостей (список смежности):"]
    for package, dependencies in result.edges.items():
        suffix = (
            ", ".join(dependencies) if dependencies else "(нет зависимостей)"
        )
        lines.append(f"{package} -> {suffix}")

    lines.extend(["", "Обход DFS (дерево зависимостей):", result.root])
    _draw_tree(result, result.root, "", {result.root}, lines)

    if result.cycles:
        lines.extend(["", "Обнаружены циклические зависимости:"])
        lines.extend(
            f"{source} -> {target}" for source, target in result.cycles
        )
    else:
        lines.extend(["", "Циклические зависимости не обнаружены."])
    return "\n".join(lines)
