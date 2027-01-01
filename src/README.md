# Исходный код EDWall-Standard

Разделение модулей для этапов [плана](../docs/ROADMAP.md). Для Desktop выбраны Python 3.14, PySide6 и SQLite. [Основания выбора и границы проверки](../docs/ENVIRONMENT.md).

| Путь | За что отвечает модуль |
|---|---|
| `model/` | [Идентичность класса, происхождение, связь с оборудованием и поиск в дереве](model/classes.py), стандарт, тегирование, выражения, влияние изменений и чтение RDL |
| `exchange/` | [Контракты и схемы обмена](exchange/contract.py), экспорт CSV/XLSX (`1.0.0`, `1.1.0`, `2.0.0`, `3.0.0`), пакеты единиц измерения и [адаптер EDWall-3D](exchange/edwall.py) |
| `adapters/` | [Проекты SQLite](adapters/projects.py), [хранение классов](adapters/classes.py), [пробная загрузка в PostgreSQL](adapters/postgres.py), [проверка Extended RDL](adapters/cfihos.py), [импорт библиотеки](adapters/library.py), [чтение карточек](adapters/catalog.py), резервное копирование и ревизии |
| `server/` | Веб-оболочка (`index.html`, JS/CSS включая **Spatial Studio** со светлой, тёмной и системной темами), локальный HTTP и LAN HTTPS, права доступа, COL-03 (Totals, Attachments, Jobs), Proposal Inbox (E22–E24) и выгрузки |
| `portable/` | Автономный однофайловый **Portable** на базе Pyodide (`engine.py`, `portable.js`, `folder.js`, `runtime.js`, `worker.js`) |
| `ui/` | [Настольный редактор PySide6](ui/workspace.py), [редактор проектных классов](ui/draft.py), [окно библиотеки](ui/browser.py), тегирование и стандарт |
| `demo.py`, `i18n.py`, `ru_ui.py`, `translations/`, `version.py` | Синтетический демонстрационный проект, переключатель языков EN/RU, русский словарь интерфейса и метаданные версии |

Расчёт требований и масок не зависит от интерфейса пользователя, конкретной СУБД и формата файла. Экспортёры получают зафиксированную опубликованную редакцию. Конкретный получатель задаёт сопоставления и диалект. Локальная база редактора и целевая SQL-база для передачи стандарта имеют разные задачи.
