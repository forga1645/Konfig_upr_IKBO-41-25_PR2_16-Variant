"""Tests for Graphviz DOT, SVG rendering, and ASCII-tree formatting."""

from pathlib import Path
import shutil
import tempfile
import unittest

from dependency_visualizer.graph import GraphResult
from dependency_visualizer.visualization import (
    format_ascii_tree,
    generate_dot,
    render_svg,
)


def _sample_graph() -> GraphResult:
    """Create a sample cyclic dependency graph for visualization tests."""
    return GraphResult(
        root="A",
        edges={"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": ["A"]},
        cycles=[("D", "A")],
        resolved_versions={"A": "1.0", "B": "2.0", "C": "3.0", "D": "4.0"},
    )


class VisualizationTests(unittest.TestCase):
    """Test suite for DOT generation, ASCII trees, and SVG rendering."""

    def test_dot_contains_nodes_edges_and_cycle_style(self):
        """Verify DOT output contains nodes, edges, and cycle styling."""
        dot = generate_dot(_sample_graph())
        self.assertIn("digraph dependencies {", dot)
        self.assertIn('"A" -> "B";', dot)
        self.assertIn('"D" -> "A" [color="firebrick", penwidth="2"];', dot)
        self.assertIn("A\\\\n1.0", dot)

    def test_ascii_tree_marks_shared_nodes_and_cycles(self):
        """Verify ASCII tree marks shared dependencies and cycle edges."""
        tree = format_ascii_tree(_sample_graph())
        self.assertIn("A", tree)
        self.assertIn("D [already shown]", tree)
        self.assertIn("A [cycle]", tree)

    @unittest.skipUnless(
        shutil.which("dot"),
        "Graphviz dot is not installed",
    )
    def test_render_svg_creates_nonempty_file(self):
        """Verify SVG rendering creates a non-empty SVG file."""
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "graph.svg"
            render_svg(generate_dot(_sample_graph()), target)
            self.assertTrue(target.is_file())
            self.assertIn("<svg", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
