# Проверки EDWall-Standard

Install the [Python dependencies and Node.js 24](../CONTRIBUTING.md). Both supported commands fail on a skipped unit test or empty discovery.

## Reproducible checks

- For the [RC15 interface review](../docs/acceptance/RC15.md), run `node tests/integration/portable_preferences.cjs`, `node tests/integration/portable_3d_transfer.cjs`, `node tools/check_atlas_ui.cjs` and `python -B -m tests.integration.desktop_languages`. The web matrix requires Edge and Playwright Core already available. The Qt check uses Windows and a disposable workspace.

- `python -B tools/check.py` runs the standalone suite. It publishes a synthetic station through R1, R2 and R3 in a temporary store, reads CSV and XLSX, compares fixed logical hashes and verifies inherited masks, overrides and passport changes. Exact workbook bytes are compared within one run because XLSX metadata includes creation time.
- Standard's own E22–E24 inbox processes training returns. In this standalone lane only, the tests inject a narrow fixture inspector for route, project, inventory, parent and digest checks. This exercises the inbox without installing Contracts. Three recheck responses are simulated. They cannot certify any recipient.
- `python -B tools/check.py --with-integration` reruns the suite against real local Contracts and adds the Handover draft preview, including rejection of an old pin. Put the two source trees in sibling `Contracts/src` and `Handover/src` directories alongside the Standard project, or set `EDWALL_CONTRACTS_SRC` and `EDWALL_HANDOVER_SRC` to the corresponding source directories. Missing modules fail this command. This lane runs offline on synthetic publications.
- The mapping checks use the existing project mapping and synthetic E12/E16 values. No CFIHOS Extended library is included. For an authorized local library plus the Audit reference files, run `python -B -m unittest -v tests.historical.ew03_cfihos_power_mapping` separately. This verifies the original library digest and assignments.
- For archival work only, `python -B -m unittest discover -s tests/historical -p "*.py" -v` requires the original EW02, EW03, EW04 and ST-D2 workspaces and receivers. Missing or mismatching evidence fails that replay. Its exact historical hashes are preserved separately from current regression checks. A synthetic run makes no claim about recovery of those files.

## Test areas

- `fixtures/` — только обезличенные синтетические примеры с известным ожидаемым результатом. Подготовлен [контрольный проект DEMO-02](fixtures/control/README.md) с редакциями R1 и R2 из [TAGGING](../docs/TAGGING.md) и [EXPORT](../docs/EXPORT.md).
- `unit/` — проверка правил через интерфейсы модулей. [Тесты схемы 1.0.0](unit/test_exchange.py), [локальной записи в SQLite](unit/test_projects.py) и [идентичности классов](unit/test_identity.py) выполняются командой `python -B -m unittest discover -s tests/unit -v` и входят в общую проверку.
- `integration/` — [локальная проверка PostgreSQL 17](integration/README.md). [Проба Synapse Desktop](integration/SYNAPSE.md) проходит реальный импорт источников через браузер. [Проверки Desktop](../docs/DESKTOP.md) запускают окно через Qt и копию сборки на Windows. [Проверка идентичности](integration/identity_07.py) повторно открывает проект DEMO-02 и независимо сверяет данные SQLite. Включает браузерные сценарии Playwright (`editor_shell.cjs`, `*.mjs`).
- [Проверка заголовков CFIHOS](unit/test_cfihos.py) работает на синтетических данных. [Отдельный тест реального комплекта](integration/cfihos_08.py) требует [локальных оригиналов](../docs/CFIHOS.md).
- [Тесты импорта](unit/test_library.py) проверяют синтетическую библиотеку. [Сверка всех исходных ячеек и связей](integration/library_09.py) использует openpyxl и [локальную базу](../docs/LIBRARY.md).

[Поиск по условным данным](unit/test_catalog.py) входит в общую проверку. [Обход карточек](integration/catalog_10.py), [навигация Qt](integration/desktop_10.py), [измерение задержек](integration/timing_10.py) и [запуск EXE](integration/exe_10.py) требуют локальной библиотеки. [Порядок запуска](../docs/DESKTOP.md).

[Черновик классов](unit/test_draft.py) проверяет откат, зависимости и историю. [Сценарий Qt](integration/desktop_11.py) и [запуск формата 3 в EXE](integration/exe_11.py) используют условные проекты в `.local/qa/11`.

Исходные библиотеки, рабочие проекты и отчёты с реальными данными храним в `.local/`. Общая проверка запускается через [tools/check.py](../tools/check.py).
