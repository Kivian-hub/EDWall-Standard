# Проверки Soma

The unit checks require **Node.js** on PATH for the JavaScript tests. CI uses Node.js 24. Check with `node --version`. Follow [the setup instructions](../CONTRIBUTING.md) first. A successful unit run has zero skipped tests.

- `fixtures/` — только обезличенные синтетические примеры с известным ожидаемым результатом. Подготовлен [контрольный проект DEMO-02](fixtures/control/README.md) с редакциями R1 и R2 из [TAGGING](../docs/TAGGING.md) и [EXPORT](../docs/EXPORT.md).
- `unit/` — проверка правил через интерфейсы модулей. [Тесты схемы 1.0.0](unit/test_exchange.py), [локальной записи в SQLite](unit/test_projects.py) и [идентичности классов](unit/test_identity.py) выполняются командой `python -B -m unittest discover -s tests/unit -v` и входят в общую проверку.
- `integration/` — [локальная проверка PostgreSQL 17](integration/README.md). [Проба Synapse Desktop](integration/SYNAPSE.md) проходит реальный импорт источников через браузер. [Проверки Desktop](../docs/DESKTOP.md) запускают окно через Qt и копию сборки на Windows. [Проверка идентичности](integration/identity_07.py) повторно открывает проект DEMO-02 и независимо сверяет данные SQLite.
- [Проверка заголовков CFIHOS](unit/test_cfihos.py) работает на синтетических данных. [Отдельный тест реального комплекта](integration/cfihos_08.py) требует [локальных оригиналов](../docs/CFIHOS.md).
- [Тесты импорта](unit/test_library.py) проверяют синтетическую библиотеку. [Сверка всех исходных ячеек и связей](integration/library_09.py) использует openpyxl и [локальную базу](../docs/LIBRARY.md).
- `e2e/` — рабочий путь инженера через интерфейс на сохранённом проекте.

[Поиск по условным данным](unit/test_catalog.py) входит в общую проверку. [Обход карточек](integration/catalog_10.py), [навигация Qt](integration/desktop_10.py), [измерение задержек](integration/timing_10.py) и [запуск EXE](integration/exe_10.py) требуют локальной библиотеки. [Порядок запуска](../docs/DESKTOP.md).

[Черновик классов](unit/test_draft.py) проверяет откат, зависимости и историю. [Сценарий Qt](integration/desktop_11.py) и [запуск формата 3 в EXE](integration/exe_11.py) используют условные проекты в `.local/qa/11`.

Каталоги остальных проверок появятся вместе с реализацией. Исходные библиотеки, рабочие проекты и отчёты с реальными данными храним в `.local/`. Сейчас доступна [проверка репозитория](../tools/check.py).
