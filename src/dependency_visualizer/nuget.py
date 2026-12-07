"""Получение прямых зависимостей NuGet по протоколу NuGet V3 без библиотек."""

from __future__ import annotations

from dataclasses import dataclass
import gzip
import json
from pathlib import Path
import ssl
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as element_tree


HTTP_NOT_FOUND = 404
DEFAULT_TIMEOUT = 20
REQUEST_HEADERS = {
    "User-Agent": "DependencyVisualizer-StudentProject/1.0",
    "Accept": "application/json, application/xml, text/xml, */*",
    "Accept-Encoding": "gzip",
}


@dataclass(frozen=True)
class Dependency:
    """Прямая зависимость пакета NuGet."""

    package_id: str
    version_range: str
    target_framework: str = "all"


class NuGetError(Exception):
    """Ошибка при работе с репозиторием NuGet."""


def _create_ssl_context(verified: bool = True) -> ssl.SSLContext:
    """Создаёт SSL-контекст с системными или отключёнными сертификатами."""
    if not verified:
        return ssl._create_unverified_context()
    try:
        return ssl.create_default_context()
    except ssl.SSLError:
        return ssl._create_unverified_context()


def _read_response(
    request: urllib.request.Request,
    timeout: int,
    context: ssl.SSLContext,
) -> bytes:
    """Выполняет запрос и при необходимости распаковывает gzip-ответ."""
    with urllib.request.urlopen(
        request, timeout=timeout, context=context
    ) as response:
        raw_data = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            return gzip.decompress(raw_data)
        return raw_data


def _http_get_bytes(url: str, timeout: int = DEFAULT_TIMEOUT) -> bytes:
    """Выполняет HTTP GET-запрос с резервной SSL-попыткой."""
    request = urllib.request.Request(url, headers=REQUEST_HEADERS)
    try:
        return _read_response(request, timeout, _create_ssl_context(True))
    except urllib.error.HTTPError as error:
        if error.code == HTTP_NOT_FOUND:
            msg = f"Пакет или версия не найдены (HTTP 404): {url}"
            raise NuGetError(msg) from error
        raise NuGetError(f"Ошибка HTTP {error.code}: {url}") from error
    except urllib.error.URLError as error:
        if isinstance(error.reason, ssl.SSLCertVerificationError):
            return _read_response(
                request, timeout, _create_ssl_context(False)
            )
        raise NuGetError(f"Ошибка сети для {url}: {error.reason}") from error
    except (TimeoutError, OSError) as error:
        raise NuGetError(f"Сбой соединения с NuGet: {error}") from error


def _http_get_json(url: str) -> dict:
    """Загружает и парсит JSON-объект по указанному URL."""
    raw = _http_get_bytes(url)
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise NuGetError(f"Некорректный JSON от {url}: {error}") from error
    if not isinstance(data, dict):
        raise NuGetError(f"Ожидался JSON-объект от {url}.")
    return data


def _find_service_url(service_index: dict, prefix: str) -> str | None:
    """Ищет URL сервиса с заданным префиксом в NuGet V3 service index."""
    for resource in service_index.get("resources", []):
        res_type = resource.get("@type", "")
        types = res_type if isinstance(res_type, list) else [res_type]
        if any(str(item).startswith(prefix) for item in types):
            url = resource.get("@id")
            if isinstance(url, str) and url:
                return url.rstrip("/") + "/"
    return None


def _collect_group_dependencies(
    group: dict,
    seen: set[tuple[str, str, str]],
    result: list[Dependency],
) -> None:
    """Добавляет уникальные зависимости из одной группы целевой платформы."""
    framework = str(group.get("targetFramework") or "all").strip()
    for dep in group.get("dependencies", []) or []:
        if not isinstance(dep, dict):
            continue
        pkg_id = str(dep.get("id", "")).strip()
        version_range = str(dep.get("range") or "(не указана)").strip()
        key = (pkg_id.casefold(), version_range, framework)
        if pkg_id and key not in seen:
            seen.add(key)
            result.append(Dependency(pkg_id, version_range, framework))


def _parse_registration_leaf(leaf_data: dict) -> list[Dependency]:
    """Извлекает зависимости из JSON-объекта Registration Leaf."""
    catalog_entry = leaf_data.get("catalogEntry")
    if isinstance(catalog_entry, str):
        catalog_entry = _http_get_json(catalog_entry)
    if not isinstance(catalog_entry, dict):
        raise NuGetError("В ответе NuGet отсутствует поле catalogEntry.")

    groups = catalog_entry.get("dependencyGroups") or []
    result: list[Dependency] = []
    seen: set[tuple[str, str, str]] = set()
    for group in groups:
        if isinstance(group, dict):
            _collect_group_dependencies(group, seen, result)
    return result


def _local_name(tag: str) -> str:
    """Возвращает имя XML-тега без пространства имён."""
    return tag.rsplit("}", 1)[-1]


def _append_xml_dep(
    node: element_tree.Element,
    framework: str,
    seen: set[tuple[str, str, str]],
    result: list[Dependency],
) -> None:
    """Добавляет одну зависимость из XML-узла <dependency>."""
    pkg_id = node.attrib.get("id", "").strip()
    ver = node.attrib.get("version", "").strip() or "(не указана)"
    key = (pkg_id.casefold(), ver, framework)
    if pkg_id and key not in seen:
        seen.add(key)
        result.append(Dependency(pkg_id, ver, framework))


def _parse_xml_groups(
    deps_node: element_tree.Element,
    seen: set[tuple[str, str, str]],
    result: list[Dependency],
) -> None:
    """Разбирает дочерние теги <group> или плоские <dependency> в .nuspec."""
    children = list(deps_node)
    groups = [n for n in children if _local_name(n.tag) == "group"]
    if not groups:
        for node in children:
            if _local_name(node.tag) == "dependency":
                _append_xml_dep(node, "all", seen, result)
        return
    for group in groups:
        fw = group.attrib.get("targetFramework", "all") or "all"
        for node in group:
            if _local_name(node.tag) == "dependency":
                _append_xml_dep(node, fw, seen, result)


def parse_nuspec(xml_content: str | bytes) -> list[Dependency]:
    """Резервный парсер прямых зависимостей из XML-файла .nuspec."""
    try:
        root = element_tree.fromstring(xml_content)
    except element_tree.ParseError as error:
        raise NuGetError(f"Некорректный XML в .nuspec: {error}") from error

    deps_node = next(
        (n for n in root.iter() if _local_name(n.tag) == "dependencies"),
        None,
    )
    if deps_node is None:
        return []
    result: list[Dependency] = []
    seen: set[tuple[str, str, str]] = set()
    _parse_xml_groups(deps_node, seen, result)
    return result


def fetch_dependencies(
    package_name: str,
    package_version: str,
    repository_url: str,
) -> list[Dependency]:
    """Получает прямые зависимости пакета из NuGet V3 репозитория."""
    service_index = _http_get_json(repository_url)
    pkg_lower = urllib.parse.quote(package_name.lower(), safe="")
    ver_lower = urllib.parse.quote(package_version.lower(), safe="")

    reg_base = _find_service_url(service_index, "RegistrationsBaseUrl")
    if reg_base:
        leaf_url = urllib.parse.urljoin(
            reg_base, f"{pkg_lower}/{ver_lower}.json"
        )
        return _parse_registration_leaf(_http_get_json(leaf_url))

    flat_base = _find_service_url(service_index, "PackageBaseAddress")
    if flat_base:
        nuspec_path = f"{pkg_lower}/{ver_lower}/{pkg_lower}.nuspec"
        nuspec_url = urllib.parse.urljoin(flat_base, nuspec_path)
        return parse_nuspec(_http_get_bytes(nuspec_url))

    raise NuGetError(
        "В service index не найдены ресурсы "
        "RegistrationsBaseUrl или PackageBaseAddress."
    )


def _extract_test_items(
    data: dict,
    package_name: str,
    package_version: str,
) -> list:
    """Извлекает список зависимостей для версии пакета из тестового словаря."""
    try:
        versions = next(
            val for key, val in data["packages"].items()
            if key.casefold() == package_name.casefold()
        )
        return versions[package_version].get("dependencies", [])
    except (KeyError, StopIteration, TypeError, AttributeError) as error:
        raise NuGetError(
            f"Пакет '{package_name}' версии '{package_version}' "
            "не найден в тестовом файле."
        ) from error


def load_test_dependencies(
    repository_file: str | Path,
    package_name: str,
    package_version: str,
) -> list[Dependency]:
    """Загружает зависимости из локального тестового JSON-файла."""
    path = Path(repository_file).expanduser()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise NuGetError(
            f"Ошибка чтения тестового репозитория: {error}"
        ) from error

    raw_deps = _extract_test_items(data, package_name, package_version)
    result: list[Dependency] = []
    for item in raw_deps:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise NuGetError(
                "Некорректный формат записи зависимости в тестовом файле."
            )
        result.append(
            Dependency(
                package_id=item["id"],
                version_range=str(item.get("version", "(не указана)")),
                target_framework=str(item.get("target_framework", "all")),
            )
        )
    return result
