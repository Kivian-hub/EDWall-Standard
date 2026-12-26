# EDWall-Standard

## EDWall-Standard 1.3.0-rc.16 · release candidate

- Export to EDWall-3D with the 1.1.0 schema selected automatically. Choose the local archive with units separately from Synapse. Atlas and EIMS share the inventory table and plain text.
- Arrow keys move through search results without rebuilding the list. The job history refreshes less often while idle.
- Resolve the class hierarchy once per graph projection and read the assigned role once per project listing. The next request reads permissions again.
- E22 and E22–E24 keep their separate validators, events and snapshots while sharing receipt and duplicate handling.

## EDWall-Standard 1.3.0-rc.15 · release candidate

- Atlas and EIMS now share the editor, with independent system, light and dark colors in Portable, Server and the Qt source client.
- Select language, interface and theme before choosing a folder. Hub launch options are temporary. The active interface is carried into the 3D preview.
- Compact views use lower tabs, larger controls, grouped folder and project commands and a direct jump to the active pane.
- Refreshed the English and Russian guide, screenshots and walkthrough. The exchange formats and permission checks are unchanged.

## EDWall-Standard 1.3.0-rc.14 · release candidate

- Portable can send a published EDWall-3D 1.1.0 workbook directly to a verified local 3D tab. The tab checks the received publication before returning a preview receipt. Applying the preview remains a user decision.
- Export continues to offer CSV and XLSX downloads. This release keeps the Server workflows and exchange schemas unchanged.

## EDWall-Standard 1.3.0-rc.13 · release candidate

- Portable and Server show the opening status while reading the first model. Export and model actions become available once the model and its revisions have loaded. Refresh stays available after a read error.
- Includes the temporary Hub preferences introduced in the local RC12 build below.

## EDWall-Standard 1.3.0-rc.12 · local candidate

- Portable accepts temporary Hub language and theme options. A normal launch reuses the stored preferences. No project or exchange schema changes.
- The Windows Server package remains unsigned and excludes CFIHOS Extended. Keep the previous package and project backup together for rollback.

## EDWall-Standard 1.3.0-rc.11 · release candidate

- On narrow Atlas screens, opening a review now reveals the decision panel and focuses the rationale field.
- Portable and Windows Server now include Atlas Light and updated English and Russian editor labels. Classic and Dark remain available.
- The training and export checks build reproducible R1–R3 publications. Exchange versions remain EDWall-3D 1.1.0 and Synapse 1.0.0 or 2.0.0. External receiver acceptance remains separate.
- Server is unsigned. The package excludes the CFIHOS Extended library and a Desktop installer. Test on a copy first. For rollback, reopen the previous application with its pre-upgrade backup.

## EW-08 audit remediation (private pre-release candidate) · 26.12.2026

- Regenerate synthetic R1–R3 exchange cases and run independent mapping checks without distributing CFIHOS Extended. Fail the unit check on skips. Keep receiver integration and archival replay explicit.
- Split Russian interface translations by source area and reject duplicate keys. Preserve all existing translation values and package every section with Portable.
- Default appearance and theme switched to **Atlas Light** (`Classic` and `Dark` remain selectable) in both Server and Portable.
- Portable language switching preserves view and export selections; Server-only COL-03 tools (`#totals`, `#attachments`, `#jobs`) are hidden in Portable and on CFIHOS Extended reference projects, and write actions are gated to writable editor sessions.
- Accessibility, contrast, responsive, and localization fixes: shared `.skip-link`, ARIA labels and keyboard controls on SVG graph nodes, single visible `<h1>`, clean command palette empty state, touch-discoverable column filtering, `@media print` and reduced-motion/coarse-pointer support, background poll pausing on hidden tabs, CSS variable contrast tokens, and Russian translations for remaining hardcoded strings.
- Documentation, packaging, and CI alignment: updated wrapper/root/index READMEs, added 7-repo ecosystem table, `pyproject.toml`, `tools/check_links.py` in CI, and RC10 issue template placeholders. `.github/dependabot.yml` retains `open-pull-requests-limit: 0`.

## EW-07 local GitHub candidate (unpublished) · 25.12.2026

- Consolidate EW-02–EW-06 source work into a clean local candidate: E22 proposal/wire closures, CFIHOS 2.0 property mappings, E04 model requirement and ST-D2 depth checks.
- Server training additions: Totals, text Attachments and background Jobs (`totals`); cancellation API and UI/RU labels. See docs/EW-07-RELEASE-NOTES.md for boundaries.
- Repository preparation: status/claim corrections, secret scan, local clean-clone CI-equivalent, local commit/tag. Nothing was pushed or published.

## EDWall-Standard 1.3.0-rc.10 · release candidate

- Assign multiple ordered masks to a class and follow the selected mask from Desktop references.
- Export the full published standard to EDWall-3D as schema 1.1.0 in CSV and XLSX, including the original publication snapshot.
- Keep typed quantities and units during Desktop edits and preserve them when restoring supported exchange packages.
- Preserve the web editor input on version conflicts, restore export settings when changing language and keep the Portable theme.
- Apply Server catalogue permissions consistently, preserve validation history for readers and bound upload reads.

## EDWall-Standard 1.3.0-rc.9 · release candidate

- Zoom the relationship graph in its own window with the mouse wheel or the plus and minus buttons. Fit returns the graph to its overview.

## EDWall-Standard 1.3.0-rc.8 · release candidate

- Keep Save now, Check in and the next review step in reach while scrolling a narrow editor.
- Keep keyboard focus when changing sections and improve button contrast in dark mode.
- Open definition import from the header and find project actions through Search and commands (Ctrl+K).
- Keep Desktop card actions visible and repair links in the distribution guides.

## EDWall-Standard 1.3.0-rc.7 · release candidate

- Introduce the document wall logo, new screenshots and bilingual onboarding.
- Use EDWall-Standard-Server.exe for Windows. Keep project files and previous release archives intact.

## Portable 1.3.0-rc.4 · release candidate

- Import Desktop release numbers and the project operation history into a Portable folder. Existing publications and project files keep their original identities and content.

## 1.3.0-rc.3 · release candidate

- License the original application code under Apache-2.0 and include application and dependency notices.
- Use the Microsoft-provided Visual C++ runtime as a Windows prerequisite. Include the offline license and source notice in the single-file Portable edition.
- Keep CFIHOS reference workbooks, class translations and source import maps outside the Portable distribution.

## 1.3.0-rc.2 · release candidate

- Launch Portable from one local HTML file. Model search now uses an embedded worker in both languages. Folder close checks for pending edits.
- Preserve other models when a file is moved. Check the original checkout digest before applying changes after a restart. Refuse active SQLite journal files.
- Preserve international project names in Server output redirected to files and pipes using UTF-8.
- Distribute the three editions without bundled CFIHOS Extended data. See the [bilingual guide](docs/STANDARD.md) and [acceptance scope](docs/acceptance/ST-13.md).

## Tectum Standard 1.3.0-rc.1 · local candidate

Stable unit links, exact value previews and optional local archives. Desktop and Server can bundle the pinned CFIHOS library. Existing Synapse formats remain 1.0 and 2.0. See [trial and rollback](docs/STANDARD.md). External receiver acceptance pending.

## Ещё не выпущено

### [Private Windows setup](docs/acceptance/setup.md)

- Use drive-independent application paths and a separate HTTPS listener for LAN deployments.
- Choose a folder for Desktop, Server or both. Setup can install an automatic Windows service, configure an inbound LAN rule and provision a local certificate and administrator key.
- Upgrade the previous PC installation, and keep the HTTPS service running after the control panel closes.
- Preserve project data, accounts and settings on removal. Restore missing files or add components with the same installer.
- See [installation instructions](docs/SETUP.md) for the default directory, command-line options and access limits.

### Desktop 1.0.0-rc.2 · local candidate

- [Local checks and limitations](docs/acceptance/41.md) include previous-version recovery. Independent Windows and offline cold start remain open.
- Exercise the project card and reference tree together at startup. Record Windows job memory alongside private samples.
- Re-export both Synapse schemas as CSV and Excel in R1, R2 and R1 order. Recompute the large cancellation fixture checksum. Retain the original publications.
- Desktop remains unsigned. Exchange 2.0.0 requires the extended lab. Before rollback restore the entire closed workspace with the matching program. No change to project schema, Server or SomaStart in this candidate.

### [Local preview.20](docs/acceptance/preview-20.md)

Inspect individual queue records and their previous and proposed values before importing. Readers can navigate between sources without writing a project.

### [Review of I01–I44](docs/acceptance/I01-I44-audit.md)

Restore the two side panels with F8. Follow linked Viewer records and return to the selected row. Clear stale inspectors, close revoked sessions and propagate property changes to related records. Connect dictionary fields to all 17 aspects. Distinguish a missing rule from an unavailable alternative in isolated Synapse checks. Add a named lab slot and a 23-screen workspace recovery test.

### [Local preview.19](docs/acceptance/preview-19.md)

Verified the root launcher, Server and Qt packages from dc92fed606. The local review includes 23 screen pairs, both published editions of the synthetic standard and three independent site outcomes. Tested legacy and extended CSV and Excel on isolated Synapse copies. The installed portal stays outside this workflow.

Export filtered matrices to Excel and CSV. Check inherited maturity requirements. Assign properties to multiple classes, preserve local overrides during library updates and see change labels and field findings in the editor. Clear temporary Viewer content on close.

Verified all three [site decisions](docs/acceptance/I41-I42.md) in the extended Synapse laboratory after restart.

### [Local SomaStart, Server and Desktop 1.0.0-preview.18](docs/acceptance/preview-18.md)

The builds below passed on Windows x64 with isolated Synapse 2.2.0-beta.1 fixtures. Keep the previous build and whole workspace backup for rollback. Use schema 2.0.0 only on the extended laboratory copy.

#### Desktop and diagnostics

- Added the full editor and read-only sessions to the Qt Project menu. Each standalone workspace has a private catalogue and working copies. Use Server for managed review.
- Added keyboard column filtering, validation rule filters and versioned application validators. A required owner-only field no longer reports a missing value on descendants.

#### Source reconciliation

- Resolve competing cells and deletions in the Excel and CSV queue before applying it. Retain class identity across imported renames and resolve repeated naming elements.

#### Configuration forms

- Design field sizes and order with a live preview. Activate configurations from the revision view, page through repeating groups and migrate an instance with a preview and undo.

#### Catalogue and private editing

- Added location permissions, branch selection, folder renaming and keyboard movement of shortcuts.
- Added older history pages and durable undo and redo. Interrupted check-in can finish without replacing the project twice.

### [Local SomaStart and Server 1.0.0-preview.17](docs/acceptance/preview-17.md)

- Added a separate favourites report, drag and keyboard ordering of template elements and validation history with private working-copy results.
- Extended the Synapse 2 compiler to handle bounded string constraints, signed integer source values, padding and source size. The isolated 2.2.0-beta.1 lab remains required for 2.0.0.
- Retain [preview.16](docs/acceptance/preview-16.md) and the original project copies for rollback. Keep laboratory packages separate from installed-portal files.

### [Local SomaStart and Server 1.0.0-preview.16](docs/acceptance/preview-16.md)

- Added [Synapse 2](docs/acceptance/synapse-2.md) in Excel and CSV for an isolated receiver built from the 2.2.0-beta.1 fixture. The original 22-table choice remains the default. The new 27-table choice requires the lab.
- Added class-specific templates, resolved properties, configuration and taxonomy details to the lab receiver. Unsupported expressions are retained with limitations. No sequence numbers are issued.
- Fixed validation of taxonomy defaults after file import. To roll back, use the [preview.15 launcher and server](docs/acceptance/preview-15.md) with pre-change copies. Keep extended packages separate.

- [Project search](docs/acceptance/I01-I09.md) includes aspect and configuration value filters, register records and links from attributes to naming occurrences.

### Local SomaStart and Server 1.0.0-preview.15

[Verification and rollback](docs/acceptance/preview-15.md) · 8768a3ee4e.

- [Synapse preflight and conversion](docs/acceptance/I34-I37.md) identify unsupported records in drafts and publications. Save a complete Synapse package in either format from the file viewer.

- [Validation policy](docs/acceptance/I32.md) supports severity, built-in naming and form checks, restore defaults, generation-specific stamps and review checks.

- [Configuration forms](docs/acceptance/I29-I31.md) support scoped class tabs, typed fields, subgroups and repeating rows.

### Local SomaStart and Server 1.0.0-preview.14

[Verification and rollback](docs/acceptance/preview-14.md) · d77d3ef77f.

- [I27–I28](docs/acceptance/I27-I28.md) add ordered naming templates with purpose, occurrence overrides, scoped sequence parameters and class previews.

- Focus new profiles and standard exports on Synapse, with ECMAScript and a 2048 character limit. Preserve older publications. AVEVA compatibility removed from the [plan](docs/ISM-PLAN.md), SQL deferred.

### Local SomaStart and Server 1.0.0-preview.13

[Verification and rollback](docs/acceptance/preview-13.md) · ae0ff76b5b.

- [I24–I26](docs/acceptance/I24-I26.md) add alternate taxonomies with inherited defaults, a permissible grid, protected matrix ranges, CSV reports and a network explorer. Existing 1.0.0 receivers still require a model without extended definitions.

### Local SomaStart and Server 1.0.0-preview.12

[Verification and rollback](docs/acceptance/preview-12.md) · ddf24757a3.

- [I20–I23](docs/acceptance/I20-I23.md) add reference data, list-backed constraints, case-sensitive mapping lookup, translations and maturity previews. The import queue resolves related Excel and CSV rows. Fixed opening a project without export profiles.

### Local SomaStart and Server 1.0.0-preview.11

[Verification and rollback](docs/acceptance/preview-11.md) · 0fe7972d04.

- [I17–I19](docs/acceptance/I17-I19.md) add General classes, hierarchy impact, typed permissible attributes, association navigation and class card integration for the Excel and CSV queue.
- General classes activate SQLite schema 9 on write. Keep backups for earlier readers. Extended data cannot be represented in exchange schema 1.0.0.

### Local SomaStart and Server 1.0.0-preview.10

[Verification and rollback](docs/acceptance/preview-10.md) · 14570d8ad8. Extended definitions require a future exchange schema.

- [I14–I16](docs/acceptance/I14-I16.md) add ordered publications, source labels, package comparisons and three-way conflict decisions for private changes or a new copy.
- [I13 source](docs/acceptance/I13.md) adds standard details, release tags, retirement, a combined catalogue log and read-only archive comparisons.

[Preview.9 verification and rollback](docs/acceptance/preview-9.md) · cf5e2c28de.

### SomaStart, Server 1.0.0-preview.9 and Desktop source

- English by default, with Russian available in Settings. Native Desktop applies the choice on restart. Browser changes reload the page and preserve sign-in using a short-lived ticket. Save pending edits before switching.
- Exchange contract 1.0.0 and stored project data are unchanged. No new Desktop release.

### Web editor and Server 1.0.0-preview.8 · e7b3a58

- [Local build verification](docs/acceptance/preview-8.md) covers both executables and all four routes for the 1.0.0 exchange contract. The root launcher remains on preview.7 pending localization.

- [Очередь импорта](docs/acceptance/I33.md) показывает ячейки Excel и CSV перед записью в новый проект, копию или набор правок. Определения ISM хранятся отдельным разделом.

- Добавлены [каталог, роли, права групп и личные наборы правок](docs/acceptance/I10-I12.md), повторное добавление объектов, отмена команды внутри набора и фильтр дерева. Исправлена инверсия поиска при ограничении типа.

### Веб-редактор и Server 1.0.0-preview.7 · 2779fdd

- [Первый блок ISM](docs/acceptance/I01-I09.md) добавил вкладки, поиск, переходы от атрибута к его применениям, замечания по модели и личные списки.
- Из Excel и CSV формата Soma 1.0.0 можно открыть временное представление или создать независимый проект из действующих требований.
- Проект поддерживает дополнительные определения в схеме v8. Выгрузка 1.0.0 предупреждает о непредставимых разделах и блокируется до записи.

### Веб-редактор и Server 1.0.0-preview.6 · 198052a

- Пустая карточка показывает количество атрибутов каждого связанного класса. Доступен переход в обе стороны с возвратом к исходному поиску. Исключён показ свойства, оставшегося от предыдущего класса. [Протокол](docs/acceptance/LINKED.md).

### Веб-редактор и Server 1.0.0-preview.5 · 4639b08

- [CFIHOS по умолчанию](docs/START.md). В локальных сборках доступны неизменяемый эталон и выбор нового или существующего проекта. Весь стандарт можно наследовать. Часть стандарта можно перенести независимо или наследовать с возможностью переопределения.
- Сохранены происхождение копий, связь свойств с классами и защита исходных данных. [Протокол и ограничения](docs/acceptance/REFERENCE.md).

### Веб-редактор и Server 1.0.0-preview.4 · e345a4a

- [Сравнение с ISM и план](docs/ISM.md). Реализованы схема ближайших связей класса, сравнение полей редакций и матрица по классам с фильтрами ветви и дисциплины.
- Сверка 35 ссылок CFIHOS с явным выбором и основанием. Полная модель проверена в CSV и XLSX внутри Soma. Условная станция прошла четыре маршрута на PostgreSQL 17.12 и Synapse 2.2.0-beta.1. [Протокол и ограничения](docs/acceptance/ISM.md).

### Веб-редактор и Server 1.0.0-preview.3 · 37803b5

- [Создание и ведение моделей](docs/START.md) в браузере. Иерархии классов и свойств CFIHOS, матрица, массовая правка с сохранением исключений, документы, связи, конструктор масок и сопоставления профилей.
- Дополнена передача происхождения требований по схеме 1.0.0. Проверены PostgreSQL 17.12 и локальный Synapse Desktop 2.1.0 на условной станции. [Результаты, ограничения и откат](docs/acceptance/WEB.md).

### SomaStart 1.0.0-preview.2 · e3350f9

Добавлен [единый EXE](docs/START.md) для Windows с окном управления, запуском Chrome или Edge и отдельным учебным проектом. Обычные установки открываются по личному ключу. Локальная консольная поставка 1.0.0-preview.1 сохранена. Схема обмена не менялась.

### Soma Server 1.0.0-preview.1 · 1d63f2b

- Добавлены [сервер и роли](docs/acceptance/43.md), [проверка конфликтов и аудит](docs/acceptance/44.md), [перенос проектов](docs/acceptance/45.md) и [резервирование установки](docs/acceptance/46.md).
- Исправлено сообщение о несовместимом первом блоке маски для ECMAScript. При испытании условной маски с точкой в начале указаны Synapse, PUMP, имя правила и блок 1.
- Сохранены формат проекта 7 и схема обмена 1.0.0. Проверены PostgreSQL 17.12 и локальные копии Synapse Desktop 2.1.0 с импортом Synapse 1. Проверенный кандидат Desktop 1ff4773 не пересобирался.
- Ограничения и [порядок возврата к сохранённой поставке и копии](docs/SERVER.md). Доступ только с этого ПК, редактор браузера меняет существующие атрибуты. Предварительная поставка остаётся локальной, приёмка зависит от этапа 42.

### Desktop

- [40 · Нагрузка и автономность Desktop](docs/acceptance/40.md)
- [41 · Локальный кандидат Desktop](docs/acceptance/41.md)
- [42 · Подготовка предварительного выпуска](docs/acceptance/42.md)

- [39 · Резервная копия и миграция](docs/acceptance/39.md)

- [35 · CSV → Synapse](docs/acceptance/35.md)
- [36 · XLSX → Synapse](docs/acceptance/36.md)
- [37 · Отказы и восстановление](docs/acceptance/37.md)
- [38 · Четыре маршрута обмена](docs/acceptance/38.md)

- XLSX → SQL в независимой базе. [Этап 34](docs/acceptance/34.md).

- CSV → SQL из опубликованной редакции. [Этап 33](docs/acceptance/33.md).

- Равенство форматов и воспроизведение R1. [Этап 32](docs/acceptance/32.md).

- Выгрузка XLSX. [Этап 31](docs/acceptance/31.md).

- Запись полного комплекта CSV. [Этап 30](docs/acceptance/30.md).

- Комплект из публикации по схеме 1.0.0. [Этап 29](docs/acceptance/29.md).

- Сравнение редакций основы. [Этап 28](docs/acceptance/28.md).

- Согласование и публикация R1. [Этап 27](docs/acceptance/27.md).

- Профили SQL и Synapse. [Этап 26](docs/acceptance/26.md).

- Илья утвердил конституцию 1.1 от 15 декабря 2026 года.
- Описаны сценарии приёмки тегирования и полного обмена данными в CSV и XLSX.
- Подготовлены план разработки, локальная структура Git и проверка репозитория для GitHub.
- На [этапе 01](docs/acceptance/01.md) выбраны стек Desktop и получатели стандарта. Проверено чтение условных CSV и XLSX. Полная передача стандарта ещё не испытана.
- На [этапе 02](docs/acceptance/02.md) подготовлены условный проект R1/R2, эталонные ответы и автоматическая проверка примера.
- На [этапе 03](docs/acceptance/03.md) определена схема обмена 1.0.0 для 22 таблиц. Добавлена проверка типов, ключей, ссылок, ролей и описи в памяти.
- На [этапе 04](docs/acceptance/04.md) проверены пробная загрузка в PostgreSQL 17.12, чтение требований и откат при ошибке переключения редакции.
- На [этапе 05](docs/acceptance/05.md) проверена пробная загрузка источников через Synapse Desktop. Воспроизведены потери данных и описан отдельный импорт стандарта.

Версий приложения пока нет. История публикаций инженерного стандарта ведётся отдельно от истории программы.
- Подготовлены [требования к импорту стандарта в Synapse](docs/SYNAPSE_IMPORT.md) и семь сценариев приёмки на условных данных.
- На [этапе 06](docs/acceptance/06.md) собран локальный Desktop. Проверены отдельные файлы проектов SQLite, открытие после перезапуска и откат прерванного сохранения.
- На [этапе 07](docs/acceptance/07.md) разделены идентификаторы классов и исходные коды. Реализованы явная связь позиции с классом оборудования, сохранение происхождения, проектные переименования и откат при дублировании.
- На [этапе 08](docs/acceptance/08.md) проверен комплект CFIHOS 2.0 Extended, описаны 40 таблиц и 416 полей, добавлена локальная проверка заголовков и контрольных сумм до импорта.
- На [этапе 09](docs/acceptance/09.md) загружена полная исходная библиотека CFIHOS Extended 2.0.0 в SQLite. Сверены все ячейки, ключи и ссылки. Добавлены защита от правок и диагностика неподтверждённых связей.
- На [этапе 10](docs/acceptance/10.md) в Desktop добавлены дерево классов CFIHOS, поиск по коду и названиям RU/EN, просмотр источников, свойств, связей и записей стандартов. Возврат из связанной карточки сохраняет фильтры и позицию.
- На [этапе 11](docs/acceptance/11.md) добавлен редактор проектных классов, иерархии и допустимых связей. Первая запись из редактора включает формат 3. Более ранние сборки его не читают.

- [Этап 12](docs/acceptance/12.md) · Атрибуты, диапазоны, единицы и справочники.

- [Этап 13](docs/acceptance/13.md) · Наследование атрибутов.

- [Этап 14](docs/acceptance/14.md) · Стадии и ответственность.

- [Этап 15](docs/acceptance/15.md) · Матрица требований.

- [Этап 16](docs/acceptance/16.md) · Массовая правка с предпросмотром.

- [Этап 17](docs/acceptance/17.md) · Паспорт насоса на стадии поставки.

- [Этап 18](docs/acceptance/18.md) · Инженерный сценарий от класса CFIHOS до требований проекта.
- [Этап 19](docs/acceptance/19.md) · Общие блоки и порядок маски.
- [Этап 20](docs/acceptance/20.md) · Расчёт выражений по классу.
- [Этап 21](docs/acceptance/21.md) · Визуальный конструктор масок.
- [Этап 22](docs/acceptance/22.md) · Назначение масок и наследование.
- [Этап 23](docs/acceptance/23.md) · Живое испытание тега.
- [Этап 24](docs/acceptance/24.md) · Обратные ссылки и сравнение масок.
- [Этап 25](docs/acceptance/25.md) · Последствия изменения масок в черновике.
