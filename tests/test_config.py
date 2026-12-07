"""Tests for TOML configuration validation."""

from pathlib import Path
import tempfile
import unittest

from dependency_visualizer.config import load_config


VALID_CONFIG = """package_name = "Newtonsoft.Json"
repository = "https://nuget.org"
test_mode = false
package_version = "13.0.3"
output_file = "dependencies.svg"
ascii_tree = true
"""


class ConfigTests(unittest.TestCase):
    """Test suite for TOML config parsing and validation rules."""

    def write_config(self, content: str) -> Path:
        """Write TOML content to a temporary file and return its path."""
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        path = Path(temp_dir.name) / "config.toml"
        path.write_text(content, encoding="utf-8")
        return path

    def test_valid_config(self):
        """Verify that a valid configuration is loaded accurately."""
        config = load_config(self.write_config(VALID_CONFIG))
        self.assertEqual(config.package_name, "Newtonsoft.Json")
        self.assertEqual(config.package_version, "13.0.3")
        self.assertTrue(config.ascii_tree)

    def test_invalid_package_name(self):
        """Reject package names containing invalid characters."""
        content = VALID_CONFIG.replace(
            'package_name = "Newtonsoft.Json"',
            'package_name = "bad name"',
        )
        with self.assertRaisesRegex(ValueError, "package_name"):
            load_config(self.write_config(content))

    def test_invalid_repository_url(self):
        """Reject malformed repository URLs in non-test mode."""
        content = VALID_CONFIG.replace(
            "https://nuget.org",
            "not-a-url",
        )
        with self.assertRaisesRegex(ValueError, "repository"):
            load_config(self.write_config(content))

    def test_invalid_test_mode_type(self):
        """Reject non-boolean values for test_mode."""
        content = VALID_CONFIG.replace(
            "test_mode = false",
            'test_mode = "no"',
        )
        with self.assertRaisesRegex(ValueError, "test_mode"):
            load_config(self.write_config(content))

    def test_test_repository_must_exist(self):
        """Require the local repository file to exist in test mode."""
        content = VALID_CONFIG.replace(
            "https://nuget.org",
            "missing-repository.json",
        ).replace("test_mode = false", "test_mode = true")
        with self.assertRaisesRegex(ValueError, "тестовом режиме"):
            load_config(self.write_config(content))

    def test_invalid_version(self):
        """Reject invalid package version strings."""
        content = VALID_CONFIG.replace(
            'package_version = "13.0.3"',
            'package_version = "??"',
        )
        with self.assertRaisesRegex(ValueError, "package_version"):
            load_config(self.write_config(content))

    def test_invalid_output_file(self):
        """Reject output paths containing directories or non-SVG extensions."""
        content = VALID_CONFIG.replace(
            'output_file = "dependencies.svg"',
            'output_file = "folder/dependencies.png"',
        )
        with self.assertRaisesRegex(ValueError, "output_file"):
            load_config(self.write_config(content))

    def test_invalid_ascii_tree_type(self):
        """Reject non-boolean values for ascii_tree."""
        content = VALID_CONFIG.replace(
            "ascii_tree = true",
            'ascii_tree = "yes"',
        )
        with self.assertRaisesRegex(ValueError, "ascii_tree"):
            load_config(self.write_config(content))

    def test_missing_config(self):
        """Raise FileNotFoundError when the config path does not exist."""
        with self.assertRaises(FileNotFoundError):
            load_config("file-that-does-not-exist.toml")


if __name__ == "__main__":
    unittest.main()
