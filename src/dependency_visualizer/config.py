"""Loading and validation of the TOML configuration."""

from dataclasses import dataclass
from pathlib import Path
import re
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


def _read_toml(config_path: str | Path) -> dict:
    """Read and parse a TOML file into a dictionary."""
    path = Path(config_path)
    if not path.is_file():
        raise FileNotFoundError(f"Файл конфигурации не найден: {path}")
    try:
        with path.open("rb") as config_file:
            return tomllib.load(config_file)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"Ошибка синтаксиса TOML: {error}") from error


def _require_string(data: dict, key: str) -> str:
    """Return a trimmed non-empty string value for the given key."""
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Параметр '{key}' должен быть непустой строкой.")
    return value.strip()


def _require_bool(data: dict, key: str) -> bool:
    """Return a strict boolean value for the given key."""
    value = data[key]
    if not isinstance(value, bool):
        raise ValueError(f"Параметр '{key}' должен быть true или false.")
    return value


def _validate_repository(repository: str, test_mode: bool) -> None:
    """Validate repository file path or HTTP(S) URL depending on mode."""
    if test_mode:
        repo_path = Path(repository).expanduser()
        if not repo_path.exists():
            raise ValueError(
                "В тестовом режиме 'repository' должен быть "
                "путём к существующему тестовому репозиторию."
            )
        if not repo_path.is_file():
            raise ValueError("Файл тестового репозитория должен быть файлом.")
        return
    parsed = urlparse(repository)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(
            "В обычном режиме 'repository' должен быть URL с http или https."
        )


def _validate_package_fields(
    package_name: str,
    package_version: str,
    output_file: str,
) -> None:
    """Validate package name, version format, and output SVG filename."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", package_name):
        raise ValueError(
            "Параметр 'package_name' содержит недопустимые символы."
        )
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]*", package_version):
        raise ValueError("Параметр 'package_version' имеет неверный формат.")
    output_path = Path(output_file)
    if output_path.name != output_file or output_path.suffix.lower() != ".svg":
        raise ValueError(
            "Параметр 'output_file' должен быть именем файла "
            "с расширением .svg без пути к папке."
        )


def load_config(config_path: str | Path) -> AppConfig:
    """Read config.toml and validate every parameter."""
    data = _read_toml(config_path)
    missing = sorted(REQUIRED_KEYS - data.keys())
    if missing:
        raise ValueError("Отсутствуют параметры: " + ", ".join(missing))

    package_name = _require_string(data, "package_name")
    repository = _require_string(data, "repository")
    test_mode = _require_bool(data, "test_mode")
    package_version = _require_string(data, "package_version")
    output_file = _require_string(data, "output_file")
    ascii_tree = _require_bool(data, "ascii_tree")

    _validate_repository(repository, test_mode)
    _validate_package_fields(package_name, package_version, output_file)

    return AppConfig(
        package_name=package_name,
        repository=repository,
        test_mode=test_mode,
        package_version=package_version,
        output_file=output_file,
        ascii_tree=ascii_tree,
    )
