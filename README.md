# Tectum Standard

**1.3.0-rc.2** · [Start and recover Desktop, Server or Portable](docs/STANDARD.md) · [Portable offline build](docs/PORTABLE.md) · [Release checks](docs/acceptance/ST-13.md)

Open the standalone Portable HTML from disk in Edge. Choose a project folder and grant write access. For a new project, choose an empty folder and select **New model**. The native editions retain the executable names Soma.exe and SomaServer.exe for compatibility.

## Earlier Soma builds

**Windows installation.** Run the private [Soma Setup](docs/SETUP.md) executable to install Desktop, Server or both. Choose a local folder and launch Soma.exe there. Server runs as a Windows service with HTTPS on a selected LAN. [Setup acceptance](docs/acceptance/setup.md) covers the local Windows build.

Локальный редактор информационного стандарта промышленного проекта на основе CFIHOS. В центре работы инженера — карточка класса, требования к данным, конструктор тегов и передача полной модели в SQL и Synapse.

**Статус** · Утверждена [конституция 1.1](docs/CONCEPT.md). Проверены [среда разработки](docs/ENVIRONMENT.md) и [схема обмена 1.0.0](schemas/exchange/1.0.0/README.md) на условных данных. Доступна [локальная сборка Desktop для редактирования проектных классов и просмотра CFIHOS](docs/DESKTOP.md). Приложение пока не выпущено.

## С чего начать

Для совместной работы на тестовых данных используйте [запуск двойным щелчком](docs/START.md) или [консольное управление Soma Server](docs/SERVER.md).

1. Открыть [текущий статус и следующий шаг](docs/STATUS.md).
2. Найти этап и критерии приёмки в [плане разработки](docs/ROADMAP.md).
3. Для работы с моделью использовать [сценарии тегирования](docs/TAGGING.md) и [спецификацию полного экспорта](docs/EXPORT.md).
4. Перед изменениями изучить [структуру проекта](src/README.md) и [порядок работы с Git и GitHub](docs/RELEASES.md).

## Структура

| Путь | Назначение |
|---|---|
| [docs](docs/CONCEPT.md) | Утверждённые требования, план и [отчёты о приёмке](docs/acceptance/README.md) |
| [src](src/README.md) | Исходный код и правила разделения модулей |
| [schemas](schemas/README.md) | Версионируемые схемы межсистемного обмена |
| [tests](tests/README.md) | Проверки и контрольные наборы |
| [tools](tools/check.py) | Сценарии проверки репозитория |
| [.github](.github/workflows/check.yml) | Проверка изменений в GitHub Actions и форма описания изменений |
| `.local/` | Только локально. Временные файлы, исходные комплекты, тестовые базы, выгрузки, журналы и сборки |

## Проверка репозитория

Из корня проекта с Git, Python 3.10 или новее и SQLite от 3.37 в модуле sqlite3, без установки сторонних библиотек

```powershell
python -B tools/check.py
git diff --check
```

Проверка охватывает документы, зависимости этапов, контрольные выражения, целостность тестовых пакетов в памяти, восстановление проектов SQLite и защиту локальных файлов от случайного добавления. Для испытаний [PostgreSQL 17](tests/integration/README.md) и [Synapse Desktop](tests/integration/SYNAPSE.md) нужен отдельный запуск с локальными зависимостями.

[История изменений](CHANGELOG.md)
