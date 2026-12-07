"""TOML configuration loader and validator for stage 1."""

from dataclasses import dataclass
from pathlib import Path
import tomllib
from urllib.parse import urlparse

REQUIRED_KEYS = {
    "package_name",
    "repository",
    "test_mode",
    "package_version",
    "output_file",
    "ascii_tree",
}


@dataclass(frozen=True)
class AppConfig:
    """Validated configuration parameters."""

    package_name: str
    repository: str
    test_mode: bool
    package_version: str
    output_file: str
    ascii_tree: bool


def _require_non_empty_str(data: dict, key: str) -> str:
    """Validate that a configuration field is a non-empty string."""
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"Параметр '{key}' должен быть непустой строкой."
        )
    return value.strip()


def _require_bool(data: dict, key: str) -> bool:
    """Validate that a configuration field is a boolean."""
    value = data.get(key)
    if not isinstance(value, bool):
        raise ValueError(
            f"Параметр '{key}' должен иметь логический тип (true/false)."
        )
    return value


def _validate_keys(data: dict) -> None:
    """Check for missing or unknown keys in the TOML dictionary."""
    missing = sorted(REQUIRED_KEYS - data.keys())
    if missing:
        joined = ", ".join(missing)
        raise ValueError(
            f"Отсутствуют обязательные параметры: {joined}."
        )
    unknown = sorted(data.keys() - REQUIRED_KEYS)
    if unknown:
        joined = ", ".join(unknown)
        raise ValueError(f"Неизвестные параметры конфигурации: {joined}.")


def _validate_repository(repository: str, test_mode: bool) -> None:
    """Validate repository path in test mode or HTTP(S) URL otherwise."""
    if test_mode:
        repo_path = Path(repository)
        if not repo_path.exists() or not repo_path.is_file():
            raise ValueError(
                f"Файл тестового репозитория не найден: '{repository}'."
            )
        return
    parsed = urlparse(repository)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(
            "Параметр 'repository' должен быть корректным HTTP/HTTPS URL."
        )


def _validate_output_file(output_file: str) -> None:
    """Validate output image file name and extension."""
    path = Path(output_file)
    if path.suffix.lower() not in {".svg", ".png", ".pdf", ".dot"}:
        raise ValueError(
            "Параметр 'output_file' должен оканчиваться на "
            ".svg, .png, .pdf или .dot."
        )


def load_config(config_path: str | Path) -> AppConfig:
    """Load and validate configuration parameters from a TOML file."""
    path = Path(config_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            f"Конфигурационный файл не найден: '{path}'."
        )
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = tomllib.loads(raw_text)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"Ошибка синтаксиса TOML: {error}") from error

    _validate_keys(data)
    config = AppConfig(
        package_name=_require_non_empty_str(data, "package_name"),
        repository=_require_non_empty_str(data, "repository"),
        test_mode=_require_bool(data, "test_mode"),
        package_version=_require_non_empty_str(data, "package_version"),
        output_file=_require_non_empty_str(data, "output_file"),
        ascii_tree=_require_bool(data, "ascii_tree"),
    )
    _validate_repository(config.repository, config.test_mode)
    _validate_output_file(config.output_file)
    return config
