# Dependency Visualizer (Этап 1)

CLI-инструмент для визуализации и анализа графа зависимостей пакетов **NuGet** (Практическая работа №2, Вариант №16).

На **Этапе 1** реализован минимальный прототип приложения с чтением и строгой валидацией параметров конфигурации из TOML-файла.

---

## Структура проекта

```text
├── .gitignore
├── README.md
├── config.toml
├── run.bat
└── src/
    └── dependency_visualizer/
        ├── __init__.py
        ├── __main__.py
        ├── cli.py
        └── config.py
```

---

## Параметры конфигурации (`config.toml`)

Приложение настраивается с помощью файла в формате TOML. Все 6 параметров являются обязательными:

| Параметр | Тип | Описание |
| :--- | :--- | :--- |
| `package_name` | `string` | Имя анализируемого пакета (непустая строка) |
| `repository` | `string` | URL-адрес репозитория NuGet или путь к файлу тестового репозитория |
| `test_mode` | `bool` | Режим работы с тестовым репозиторием (`true` / `false`) |
| `package_version` | `string` | Версия анализируемого пакета (непустая строка) |
| `output_file` | `string` | Имя сгенерированного файла с изображением графа (`.svg`, `.png`, `.pdf`, `.dot`) |
| `ascii_tree` | `bool` | Режим вывода зависимостей в формате ASCII-дерева (`true` / `false`) |

Пример файла `config.toml`:

```toml
package_name = "Newtonsoft.Json"
repository = "https://nuget.org"
test_mode = false
package_version = "13.0.3"
output_file = "dependencies.svg"
ascii_tree = true
```

---

## Запуск приложения

### На Windows (через `run.bat`)
Двойной клик по `run.bat` или запуск из командной строки с конфигурацией по умолчанию (`config.toml`):
```bat
run.bat
```

Запуск с пользовательским конфигурационным файлом:
```bat
run.bat --config custom_config.toml
```

### Напрямую через Python (Python 3.11+)
```bash
set PYTHONPATH=src
python -m dependency_visualizer --config config.toml
```

---

## Пример вывода

```text
Параметры конфигурации:
package_name = Newtonsoft.Json
repository = https://nuget.org
test_mode = False
package_version = 13.0.3
output_file = dependencies.svg
ascii_tree = True

Этап 1 завершён: конфигурация успешно загружена.
```

---

## Обработка ошибок

При нарушении формата или значений конфигурации приложение выводит понятное сообщение в `stderr` и завершается с кодом `2`:
* отсутствие файла конфигурации;
* синтаксическая ошибка в TOML-файле;
* отсутствие обязательных или наличие неизвестных ключей;
* неверный тип данных параметра (например, строка вместо логического значения);
* пустое имя пакета или версия;
* некорректный HTTP/HTTPS URL репозитория при `test_mode = false` или отсутствие файла репозитория при `test_mode = true`;
* неподдерживаемое расширение файла в `output_file`.