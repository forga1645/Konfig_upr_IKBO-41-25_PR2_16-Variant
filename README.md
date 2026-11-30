# Dependency Visualizer (Этап 2)

CLI-инструмент для визуализации и анализа графа зависимостей пакетов **NuGet** (Практическая работа №2, Вариант №16, этапы 1–2).

На **Этапе 2** реализован сбор данных о прямых зависимостях заданной версии NuGet-пакета без использования сторонних библиотек или менеджеров пакетов.

---

## Что реализовано

* **Этап 1 (Конфигурация):** чтение и строгая валидация 6 параметров из `config.toml` через стандартный модуль `tomllib`.
* **Этап 2 (Сбор данных NuGet V3):**
  * запрос индексного документа `service index` по URL из параметра `repository`;
  * поиск конечной точки ресурса `PackageBaseAddress` (в формате `https://nuget.org`);
  * загрузка файла метаданных `.nuspec` для точной версии пакета из `package_version`;
  * разбор XML-разметки `.nuspec` с учётом пространств имён и групп целевых платформ (`targetFramework`) с помощью встроенного `xml.etree.ElementTree`;
  * вывод на экран всех прямых зависимостей, их диапазонов версий и целевых фреймворков;
  * поддержка offline-режима (`test_mode = true`) для работы с локальным JSON-описанием репозитория.

> **Ограничение задания соблюдено:** не вызываются внешние CLI-утилиты (`dotnet`, `nuget`) и не используются сторонние библиотеки. Все HTTP-запросы выполняются через `urllib.request`, а разбор JSON и XML — средствами стандартной библиотеки Python 3.11+.

---

## Требования

* Windows 10/11
* Python 3.11 или новее (с добавлением в `PATH`)
* Доступ к сети (при работе в режиме `test_mode = false`)

Установка внешних зависимостей через `pip` не требуется.

---

## Структура проекта

```text
├── .gitignore
├── README.md
├── config.toml
├── run.bat
├── src/
│   └── dependency_visualizer/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── config.py
│       └── nuget.py
└── tests/
    ├── fixtures/
    │   └── nuget_test_repository.json
    ├── test_config.py
    └── test_nuget.py
```

* `config.py` — загрузка и валидация TOML-конфигурации.
* `nuget.py` — клиент NuGet V3 API, извлечение `PackageBaseAddress`, парсинг `.nuspec` и чтение тестового JSON.
* `cli.py` — точка входа CLI: связывает конфигурацию, загрузку зависимостей и форматированный вывод.
* `__main__.py` — запуск пакета через `python -m dependency_visualizer`.
* `tests/` — модульные тесты конфигурации, парсера `.nuspec` и сетевого клиента с подменой HTTP-ответов.

---

## Настройка и запуск

### Конфигурация (`config.toml`)
Для получения прямых зависимостей из официального репозитория NuGet используйте `service index` V3 (`https://api.nuget.org/v3/index.json`):

```toml
package_name = "Newtonsoft.Json"
repository = "https://api.nuget.org/v3/index.json"
test_mode = false
package_version = "13.0.3"
output_file = "dependencies.svg"
ascii_tree = true
```

### Запуск через `run.bat` (Windows)
Двойной клик по `run.bat` или запуск из командной строки с конфигурацией по умолчанию (`config.toml`):
```bat
run.bat
```

Запуск с другим файлом конфигурации:
```bat
run.bat --config custom_config.toml
```

### Запуск через Python
```bat
set PYTHONPATH=src
python -m dependency_visualizer --config config.toml
```

---

## Пример вывода (онлайн-режим)

При запуске с `Newtonsoft.Json` версии `13.0.3` программа выводит все 10 прямых зависимостей из `.nuspec` для целевых фреймворков `.NETStandard1.0` и `.NETStandard1.3`:

```text
Прямые зависимости NuGet-пакета
Пакет: Newtonsoft.Json
Версия: 13.0.3
Репозиторий: https://api.nuget.org/v3/index.json
Количество прямых зависимостей: 10
1. Microsoft.CSharp (версия: 4.3.0; целевой framework: .NETStandard1.0)
2. NETStandard.Library (версия: 1.6.1; целевой framework: .NETStandard1.0)
3. System.ComponentModel.TypeConverter (версия: 4.3.0; целевой framework: .NETStandard1.0)
4. System.Runtime.Serialization.Primitives (версия: 4.3.0; целевой framework: .NETStandard1.0)
5. Microsoft.CSharp (версия: 4.3.0; целевой framework: .NETStandard1.3)
6. NETStandard.Library (версия: 1.6.1; целевой framework: .NETStandard1.3)
7. System.ComponentModel.TypeConverter (версия: 4.3.0; целевой framework: .NETStandard1.3)
8. System.Runtime.Serialization.Formatters (версия: 4.3.0; целевой framework: .NETStandard1.3)
9. System.Runtime.Serialization.Primitives (версия: 4.3.0; целевой framework: .NETStandard1.3)
10. System.Xml.XmlDocument (версия: 4.3.0; целевой framework: .NETStandard1.3)

Этап 2 завершён: прямые зависимости получены.
```

---

## Демонстрация в offline-режиме (`test_mode = true`)

Для проверки без подключения к интернету укажите в `config.toml` путь к тестовой фикстуре:

```toml
package_name = "Example.Library"
repository = "tests/fixtures/nuget_test_repository.json"
test_mode = true
package_version = "1.2.0"
output_file = "dependencies.svg"
ascii_tree = true
```

Вывод:
```text
Прямые зависимости NuGet-пакета
Пакет: Example.Library
Версия: 1.2.0
Репозиторий: tests/fixtures/nuget_test_repository.json
Количество прямых зависимостей: 3
1. System.Text.Json (версия: [8.0.0, 9.0.0); целевой framework: net8.0)
2. Microsoft.Extensions.Logging.Abstractions (версия: 8.0.0; целевой framework: net8.0)
3. System.Text.Json (версия: [7.0.0, 8.0.0); целевой framework: net6.0)

Этап 2 завершён: прямые зависимости получены.
```

---

## Запуск модульных тестов

```bat
set PYTHONPATH=src
python -m unittest discover -s tests -v
```

---

## Обработка ошибок

Приложение корректно перехватывает исключения и выводит диагностическое сообщение (код возврата `2`), если:
* файл конфигурации отсутствует или содержит синтаксическую ошибку TOML;
* URL репозитория недоступен или вернул HTTP-ошибку;
* в `service index` отсутствует ресурс `PackageBaseAddress`;
* указанный пакет или версия не найдены в репозитории (HTTP 404);
* ответ `service index` не является корректным JSON, а `.nuspec` — корректным XML;
* в тестовом JSON-репозитории отсутствует требуемый пакет или версия.

---

## Сохранение в Git

```bash
git add .
git commit -m "feat(nuget): fetch direct package dependencies via NuGet V3 API for stage 2"
git push origin main
```
