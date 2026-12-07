"""Tests for stage-4 reverse dependency lookup using recursive DFS."""

from pathlib import Path
import unittest

from dependency_visualizer.graph import (
    GraphError,
    find_reverse_dependencies_dfs,
    format_reverse_dependencies,
)
from dependency_visualizer.test_repository import build_test_graph


def _load_stage3_graph():
    """Load the shared stage-3 test graph fixture."""
    fixture = Path(__file__).parent / "fixtures" / "stage3_graph.json"
    return build_test_graph(fixture, "A")


class ReverseDependencyTests(unittest.TestCase):
    """Test suite for reverse dependency lookup with recursive DFS."""

    def test_multiple_direct_reverse_dependencies(self):
        """Return all packages directly depending on D."""
        graph = _load_stage3_graph()
        self.assertEqual(
            find_reverse_dependencies_dfs(graph, "D"), ["B", "C"]
        )

    def test_single_direct_reverse_dependency(self):
        """Return the single package directly depending on E."""
        graph = _load_stage3_graph()
        self.assertEqual(find_reverse_dependencies_dfs(graph, "E"), ["C"])

    def test_package_lookup_is_case_insensitive(self):
        """Resolve reverse dependencies regardless of target letter case."""
        graph = _load_stage3_graph()
        actual = find_reverse_dependencies_dfs(graph, "d")
        self.assertEqual(actual, ["B", "C"])

    def test_reverse_dependency_through_cycle(self):
        """Detect reverse dependencies formed by a cyclic edge."""
        graph = _load_stage3_graph()
        self.assertEqual(find_reverse_dependencies_dfs(graph, "A"), ["D"])

    def test_no_reverse_dependencies_in_acyclic_test_repository(self):
        """Return an empty list for the root of an acyclic graph."""
        fixture = (
            Path(__file__).parent
            / "fixtures"
            / "stage4_acyclic_graph.json"
        )
        acyclic = build_test_graph(fixture, "A")
        self.assertEqual(find_reverse_dependencies_dfs(acyclic, "A"), [])

    def test_target_not_in_graph(self):
        """Raise GraphError when the target package is absent."""
        graph = _load_stage3_graph()
        with self.assertRaisesRegex(GraphError, "отсутствует"):
            find_reverse_dependencies_dfs(graph, "Z")

    def test_format_empty_and_nonempty_results(self):
        """Format both empty and populated reverse dependency lists."""
        self.assertIn("Всего: 0", format_reverse_dependencies("Q", []))
        output = format_reverse_dependencies("D", ["B", "C"])
        self.assertIn("- B", output)
        self.assertIn("- C", output)
        self.assertIn("Всего: 2", output)


if __name__ == "__main__":
    unittest.main()
