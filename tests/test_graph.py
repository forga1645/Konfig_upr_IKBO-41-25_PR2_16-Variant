"""Tests for recursive DFS, cycles and the stage-3 test repository."""

from pathlib import Path
import tempfile
import unittest

from dependency_visualizer.graph import build_graph_dfs, format_graph
from dependency_visualizer.nuget import Dependency
from dependency_visualizer.test_repository import (
    TestRepositoryError,
    build_test_graph,
    load_test_graph,
)


class GraphTests(unittest.TestCase):
    """Test suite for recursive DFS traversal and offline test graphs."""

    def test_recursive_dfs_and_cycle_detection(self):
        """Traverse a cyclic graph and report the cycle edge."""
        graph = {
            "A": [Dependency("B", "1.0"), Dependency("C", "1.0")],
            "B": [Dependency("D", "1.0")],
            "C": [Dependency("D", "1.0")],
            "D": [Dependency("A", "1.0")],
        }

        def get_dependencies(name, _version):
            """Return fixed test dependencies for one node."""
            return [(item, "1.0") for item in graph[name]]

        result = build_graph_dfs("A", "1.0", get_dependencies)
        self.assertEqual(result.edges["A"], ["B", "C"])
        self.assertEqual(result.edges["D"], ["A"])
        self.assertIn(("D", "A"), result.cycles)
        self.assertIn("цикл", format_graph(result))

    def test_shared_dependency_is_expanded_once(self):
        """Expand a diamond dependency node only once during traversal."""
        calls = []
        graph = {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}

        def get_dependencies(name, _version):
            """Record each node expansion call."""
            calls.append(name)
            return [(Dependency(child, "*"), "1.0") for child in graph[name]]

        result = build_graph_dfs("A", "1.0", get_dependencies)
        self.assertEqual(calls.count("D"), 1)
        self.assertEqual(result.edges["C"], ["D"])

    def test_load_uppercase_test_repository(self):
        """Load the stage-3 uppercase test fixture and detect its cycle."""
        fixture = Path(__file__).parent / "fixtures" / "stage3_graph.json"
        result = build_test_graph(fixture, "A")
        self.assertEqual(result.edges["A"], ["B", "C"])
        self.assertEqual(result.edges["E"], [])
        self.assertIn(("D", "A"), result.cycles)

    def test_reject_lowercase_test_node(self):
        """Reject lowercase package names in the offline test repository."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "graph.json"
            path.write_text('{"A": ["b"]}', encoding="utf-8")
            with self.assertRaises(TestRepositoryError):
                load_test_graph(path)

    def test_missing_root(self):
        """Raise TestRepositoryError if the root node is absent."""
        fixture = Path(__file__).parent / "fixtures" / "stage3_graph.json"
        with self.assertRaises(TestRepositoryError):
            build_test_graph(fixture, "Z")


if __name__ == "__main__":
    unittest.main()
