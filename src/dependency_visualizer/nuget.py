"""Retrieve direct NuGet dependencies using the NuGet V3 HTTP protocol.

No package manager or third-party package is used: urllib performs HTTP,
ElementTree parses the .nuspec XML, and json handles the optional test fixture.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as element_tree


DEFAULT_TIMEOUT = 20
HTTP_NOT_FOUND = 404
USER_AGENT = "dependency-visualizer/0.2"


@dataclass(frozen=True)
class Dependency:
    """Direct dependency metadata extracted from a NuGet package."""

    package_id: str
    version_range: str
    target_framework: str = "all"


class NuGetError(Exception):
    """A readable error while querying a NuGet repository."""


def _local_name(tag: str) -> str:
    """Return an XML tag without its optional namespace."""
    return tag.rsplit("}", 1)[-1]


def _append_dependency(
    node: element_tree.Element,
    framework: str,
    seen: set[tuple[str, str, str]],
    result: list[Dependency],
) -> None:
    """Append a dependency once, retaining its framework and version range."""
    package_id = node.attrib.get("id", "").strip()
    version_range = node.attrib.get("version", "").strip() or "(не указана)"
    if not package_id:
        return
    key = (package_id.casefold(), version_range, framework)
    if key not in seen:
        seen.add(key)
        result.append(Dependency(package_id, version_range, framework))


def _parse_dependency_groups(
    node: element_tree.Element,
    result: list[Dependency],
    seen: set[tuple[str, str, str]],
) -> None:
    """Extract dependencies from target-framework groups or flat metadata."""
    children = list(node)
    groups = [item for item in children if _local_name(item.tag) == "group"]
    if not groups:
        for dependency in children:
            if _local_name(dependency.tag) == "dependency":
                _append_dependency(dependency, "all", seen, result)
        return
    for group in groups:
        framework = group.attrib.get("targetFramework", "all") or "all"
        for dependency in group:
            if _local_name(dependency.tag) == "dependency":
                _append_dependency(dependency, framework, seen, result)


def parse_nuspec(xml_content: str | bytes) -> list[Dependency]:
    """Extract direct dependencies from a NuGet .nuspec document."""
    try:
        root = element_tree.fromstring(xml_content)
    except element_tree.ParseError as error:
        raise NuGetError(f"Некорректный XML .nuspec: {error}") from error

    dependencies_node = next(
        (n for n in root.iter() if _local_name(n.tag) == "dependencies"),
        None,
    )
    if dependencies_node is None:
        return []

    result: list[Dependency] = []
    seen: set[tuple[str, str, str]] = set()
    _parse_dependency_groups(dependencies_node, result, seen)
    return result


def _http_get(url: str, timeout: int = DEFAULT_TIMEOUT) -> bytes:
    """Fetch a URL and convert transport failures into NuGetError."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, application/xml, */*",
    }
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code == HTTP_NOT_FOUND:
            msg = f"Пакет или версия не найдены (HTTP 404): {url}"
            raise NuGetError(msg) from error
        msg = f"Ошибка HTTP {error.code} при обращении к NuGet: {url}"
        raise NuGetError(msg) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        msg = f"Не удалось обратиться к репозиторию NuGet: {error}"
        raise NuGetError(msg) from error


def _find_package_base_address(
    service_index: dict,
    repository_url: str,
) -> str:
    """Find the NuGet flat-container endpoint in a V3 service index."""
    for resource in service_index.get("resources", []):
        res_type = resource.get("@type", "")
        types = res_type if isinstance(res_type, list) else [res_type]
        is_base = any(
            str(value).startswith("PackageBaseAddress/") for value in types
        )
        base = resource.get("@id")
        if is_base and isinstance(base, str) and base:
            return base.rstrip("/") + "/"
    if "flatcontainer" in repository_url.lower():
        return repository_url.rstrip("/") + "/"
    raise NuGetError(
        "В service index репозитория не найден ресурс PackageBaseAddress. "
        "Укажите URL NuGet V3 service index."
    )


def _decode_service_index(index_bytes: bytes) -> dict:
    """Decode and validate a NuGet V3 service index response."""
    try:
        service_index = json.loads(index_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        msg = f"Репозиторий вернул некорректный JSON service index: {error}"
        raise NuGetError(msg) from error
    if not isinstance(service_index, dict):
        raise NuGetError(
            "Некорректный формат NuGet service index: ожидался JSON-объект."
        )
    return service_index


def fetch_dependencies(
    package_name: str,
    package_version: str,
    repository_url: str,
) -> list[Dependency]:
    """Fetch one exact package version from a NuGet V3 service index."""
    service_index = _decode_service_index(_http_get(repository_url))
    base_address = _find_package_base_address(service_index, repository_url)
    package_id = urllib.parse.quote(package_name.lower(), safe="")
    version = urllib.parse.quote(package_version.lower(), safe="")
    nuspec_path = f"{package_id}/{version}/{package_id}.nuspec"
    nuspec_url = urllib.parse.urljoin(base_address, nuspec_path)
    return parse_nuspec(_http_get(nuspec_url))


def _extract_test_items(
    data: dict,
    package_name: str,
    package_version: str,
) -> list:
    """Extract raw dependency entries for one package version."""
    try:
        package_versions = next(
            value for key, value in data["packages"].items()
            if key.casefold() == package_name.casefold()
        )
        return package_versions[package_version].get("dependencies", [])
    except (KeyError, StopIteration, TypeError, AttributeError) as error:
        raise NuGetError(
            f"В тестовом репозитории не найден пакет '{package_name}' "
            f"версии '{package_version}'."
        ) from error


def load_test_dependencies(
    repository_file: str | Path,
    package_name: str,
    package_version: str,
) -> list[Dependency]:
    """Load dependencies from a small JSON fixture (offline test mode)."""
    path = Path(repository_file).expanduser()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        msg = f"Не удалось прочитать тестовый репозиторий: {error}"
        raise NuGetError(msg) from error
    except json.JSONDecodeError as error:
        msg = f"Некорректный JSON тестового репозитория: {error}"
        raise NuGetError(msg) from error

    raw_dependencies = _extract_test_items(data, package_name, package_version)
    dependencies: list[Dependency] = []
    for item in raw_dependencies:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise NuGetError(
                "Каждая тестовая зависимость должна содержать "
                "строковое поле 'id'."
            )
        dependencies.append(
            Dependency(
                package_id=item["id"],
                version_range=str(item.get("version", "(не указана)")),
                target_framework=str(item.get("target_framework", "all")),
            )
        )
    return dependencies


def _version_key(version: str):
    """Build a comparable key for NuGet/SemVer version strings."""
    clean = version.split("+", 1)[0]
    main, separator, prerelease = clean.partition("-")
    numbers = tuple(int(part) for part in main.split("."))
    pre_parts = []
    if separator:
        for part in prerelease.split("."):
            item = (0, int(part)) if part.isdigit() else (1, part.casefold())
            pre_parts.append(item)
    return numbers, (1, ()) if not separator else (0, tuple(pre_parts))


def _matches_lower_bound(candidate, lower: str, inclusive: bool) -> bool:
    """Check a lower bound of a NuGet version interval."""
    if not lower:
        return True
    lower_key = _version_key(lower)
    return candidate > lower_key or (inclusive and candidate == lower_key)


def _matches_upper_bound(candidate, upper: str, inclusive: bool) -> bool:
    """Check an upper bound of a NuGet version interval."""
    if not upper:
        return True
    upper_key = _version_key(upper)
    return candidate < upper_key or (inclusive and candidate == upper_key)


def _matches_interval(candidate, value: str) -> bool:
    """Check exact and bounded NuGet interval expressions."""
    body = value[1:-1]
    if "," not in body:
        return candidate == _version_key(body.strip()) if body.strip() else True
    lower, upper = (part.strip() for part in body.split(",", 1))
    lower_ok = _matches_lower_bound(candidate, lower, value[0] == "[")
    upper_ok = _matches_upper_bound(candidate, upper, value[-1] == "]")
    return lower_ok and upper_ok


def _satisfies_version(version: str, version_range: str) -> bool:
    """Check common NuGet exact, minimum and interval version expressions."""
    value = version_range.strip()
    if not value or value in {"(не указана)", "*"}:
        return True
    try:
        candidate = _version_key(version)
        if value[0:1] in "[(" and value[-1:] in ")]":
            return _matches_interval(candidate, value)
        return candidate >= _version_key(value)
    except (ValueError, TypeError):
        return version.casefold() == value.casefold()

def resolve_dependency_version(
    package_name: str,
    version_range: str,
    repository_url: str,
) -> str:
    """Resolve a dependency range to the highest matching version in NuGet."""
    service_index = _decode_service_index(_http_get(repository_url))
    base_address = _find_package_base_address(service_index, repository_url)
    package_id = urllib.parse.quote(package_name.lower(), safe="")
    versions_url = urllib.parse.urljoin(
        base_address, f"{package_id}/index.json"
    )
    try:
        payload = json.loads(_http_get(versions_url).decode("utf-8-sig"))
        versions = payload.get("versions", [])
    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError) as error:
        msg = f"Не удалось прочитать список версий {package_name}: {error}"
        raise NuGetError(msg) from error
    matching = [
        item for item in versions
        if isinstance(item, str) and _satisfies_version(item, version_range)
    ]
    if not matching:
        raise NuGetError(
            f"Для зависимости '{package_name}' не найдена версия, "
            f"подходящая под '{version_range}'."
        )
    try:
        return max(matching, key=_version_key)
    except (ValueError, TypeError):
        return matching[-1]
