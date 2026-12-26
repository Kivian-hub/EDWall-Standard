<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img alt="EDWall-Standard · Engineering information standards for individuals and teams" src="docs/images/banner-light.svg" width="100%">
</picture>

<p><strong>Define what data each equipment class needs, test tag rules and publish a versioned project standard.</strong></p>

<p><a href="https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/01-EDWall-Standard-1.3.0-rc.16-Portable-and-Source.zip"><strong>Download Portable RC16 + source</strong></a> · <a href="#server">Server for teams</a> · <a href="SUPPORT.md">Help &amp; FAQ</a> · <a href="#russian">Русский</a></p>

<p>
  <a href="https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v1.3.0-rc.16"><img alt="Pre-release 1.3 RC16" src="https://img.shields.io/badge/pre--release-1.3%20RC16-805500"></a>
  <a href="https://github.com/Kivian-hub/EDWall-Standard/actions/workflows/check.yml"><img alt="Repository checks" src="https://github.com/Kivian-hub/EDWall-Standard/actions/workflows/check.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Apache 2.0 license" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
</p>

</div>

> **RC16 training candidate (27 December 2026).** Choose **Atlas** or **EIMS** on the opening screen. [RC16 changes](docs/acceptance/RC16.md) include a single export inventory and faster graph navigation. Both support **Light**, **Dark** and **System**. The first launch uses Atlas and follows your system colors. The [test guide](tests/README.md) distinguishes the standalone checks from local receiver integration and historical evidence. See the [EW-07 release notes](docs/EW-07-RELEASE-NOTES.md) for earlier results.

Engineers and information managers can trace a requirement back to its source, compare revisions and hand over the approved rules as CSV or XLSX. Use **Portable** on one computer or **Server** with individual accounts over HTTPS on a private network. Neither edition needs an internet connection.

## Quickstart

**Try the pump example.** See which requirement changed between two published revisions and why.

1. [Download the Portable ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/01-EDWall-Standard-1.3.0-rc.16-Portable-and-Source.zip) and extract it. Double-click **EDWall-Standard Portable.html** in Edge or Chrome. No installation or Python required.
2. Select **Open or create a project folder**, grant read and write access to an empty folder, and choose **Sample model** to open *North Sea Separator Unit*.
3. Select **Check pump tag**. Try `2100-P-001`, then replace `P` with `X`. The rule flags character 6.
4. Choose **Compare R1 and R2**, then **Prepare R2 export**. Download **XLSX** or **CSV in ZIP**. To preview the full publication in the local 3D app, choose **EDWall-3D**, check the inventory and use [Send to 3D](docs/PORTABLE.md#send-to-3d).

[Sample results](#sample-results) · [Screenshots](#screenshots) · [Guides](#documentation) · [Architecture](#architecture) · [Contribute](#development)

## Why EDWall-Standard?

Compared with ad-hoc spreadsheets and proprietary ISM suites, EDWall-Standard provides:

- **Inheritance with full lineage** — propagate class, attribute and requirement rules down hierarchies while surfacing local overrides and their exact origin.
- **Deterministic tag-mask compilation** — compose masks from reusable blocks, bind ordered masks per class and validate tags consistently across dialects.
- **Immutable revisions & audit trail** — check-out, save, check-in, review, approve and publish snapshots with field-level comparison between revisions.
- **Offline Apache-2.0 editions** — single-file **Portable** (browser + Pyodide) and team **Server** (local HTTP or private LAN HTTPS) with zero external network calls.

## EDWall ecosystem

[Repository map and cross-module responsibilities](https://github.com/Kivian-hub/EDWall-System#edwall-ecosystem) · Access requires membership while private.

## Sample results

The synthetic `DEMO-01` project has two published revisions. The CSV and XLSX exports of R2 for Synapse 1.0.0 each contain **22 tables, 21 classes and 66 requirements**.

| FEED requirement | R1 | R2 | Engineering decision |
| --- | --- | --- | --- |
| Centrifugal pump · Design temperature | Optional | Required | Select the seal |
| Three-phase separator · Fluid service | Undetermined | Required | Sour service confirmed |

Compare the **data** for the same revision, schema and export settings. ZIP and XLSX timestamps can change file hashes. See [how to compare exports](docs/EXPORT.md#compare-exports).

## Choose an edition

| | Portable | Server |
| --- | --- | --- |
| Best for | One operator or a local trial | A team with separate permissions |
| Start | Open the HTML in Edge or Chrome | Run the Windows x64 host, then connect by browser |
| Storage | A folder you choose | The host's data directory |
| Review | The same person edits, reviews and approves | Individual keys and project roles |
| Network | Works offline | Local HTTP by default, HTTPS on a private LAN with `--lan` |

Keep one browser profile per open Portable folder. Close it before moving the **whole folder**. The project file alone leaves out local workspaces and the Portable activity log. [Move from Desktop](docs/PORTABLE.md#move-from-desktop) if you have an earlier installation.

### Server

The [Server RC16 ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/EDWall-Standard-Server-1.3.0-rc.16-win64-no-rdl.zip) contains an **unsigned Windows x64 executable**. Read [the Windows warning](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/WINDOWS-UNSIGNED.md) and [check SHA-256](SECURITY.md#verify-a-download) before extracting it. The host requires Microsoft Visual C++ v14 x64.

Follow the [first launch](docs/STANDARD.md#english) and [team access instructions](docs/STANDARD.md#team-access). Each colleague signs in through a browser. An editor checks out a project before changing it. Keep the database on the host.

## Overview

- **Classes and relationships** · Link functional positions, equipment and documents. Trace requirements to their source and open **Network** on a class card to inspect the relationship graph with zoom, depth and list controls.
- **Requirements** · Use **Matrix** for stage-specific obligations. Define permitted values, units and ranges.
- **Tags** · Build masks from reusable blocks, bind them to classes and test examples.
- **Revisions** · Use **Check out**, **Save now** and **Check in** to work on a draft. Review, approve and compare published revisions.
- **Exchange** · Use **Import definitions** for a preview of Excel or CSV input and **Open file** to inspect an exchange package. Export a published revision as Synapse CSV/XLSX (`1.0.0`, isolated `2.0.0`) or **`EDWall-3D 1.1.0`**. Choose **Local archive with units** as a separate destination. The archive (`3.0.0`) includes unit definitions.
- **Collaboration & Proposal Inbox** · Server includes **COL-03** collaboration tools (**Totals**, UTF-8 text **Attachments**, and in-process **Background jobs**) gated to Server non-reference projects, plus the **Proposal Inbox (E22–E24)** for review receipts.
- **Interface** · Choose **Atlas** for document-style review or **EIMS** for grouped engineering panels. Both use the same project, permissions, checks and export commands. Switch between English and Russian (preserving view and export selections in both Server and Portable), use the skip link, and open **Search and commands** (`Ctrl+K`) to find classes and actions.

**Scope.** EDWall-Standard manages the rules for a project. Supplier registers and bulk inspection of delivered equipment records are outside its scope. The release includes mapping definitions for CFIHOS / RDL. A CFIHOS Extended database requires separate rights and is not included.

## Screenshots

These RC15 captures show the synthetic **North Sea Separator Unit** sample in Portable and a demonstration account on Server.

### One pump, four views

<table>
  <tr>
    <td width="50%"><b>Atlas · Light</b><br><img src="docs/images/editor-light.png" alt="Atlas Light with class hierarchy, pump properties and requirement card" width="100%"></td>
    <td width="50%"><b>Atlas · Dark</b><br><img src="docs/images/compare-atlas-dark.png" alt="Atlas Dark on the same published pump class" width="100%"></td>
  </tr>
  <tr>
    <td><b>EIMS · Light</b><br><img src="docs/images/compare-eims-light.png" alt="EIMS Light with labeled tools and grouped panes" width="100%"></td>
    <td><b>EIMS · Dark</b><br><img src="docs/images/editor-dark.png" alt="EIMS Dark showing the same stages, properties and source" width="100%"></td>
  </tr>
</table>

On compact screens, use **Explorer** for the hierarchy, **Model** for the selected class and **Properties** for the requirement. **More** opens secondary actions. **Folder actions** in Portable lets you import Desktop history or close the folder.

<details>
<summary>Compact editor in Russian, 390 CSS pixels</summary>
<p>
  <img src="docs/images/mobile-browse-eims.png" alt="EIMS Explorer and navigation tabs at phone width" width="310">
  <img src="docs/images/mobile-properties-atlas.png" alt="Atlas requirement card at phone width" width="310">
</p>
</details>

### Engineering checks

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/feature-matrix.png" alt="Requirements matrix across project stages" width="100%">
      <br><sub><b>Requirements matrix</b> — per-stage obligations across classes</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/feature-graph.png" alt="Relationship graph window with Depth selector, list view and zoom controls" width="100%">
      <br><sub><b>Relationship graph</b> — follow links, adjust depth and zoom with the wheel or + and −</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/feature-tagging.png" alt="Pump tag validation showing the mask and the incorrect sixth character" width="100%">
      <br><sub><b>Tagging rules</b> — reusable blocks and class assignments</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/feature-revisions.png" alt="Published R1 and R2 compared field by field" width="100%">
      <br><sub><b>Revisions and comparison</b> — field-level changes between R1 and R2</sub>
    </td>
  </tr>
</table>

<details>
<summary>Search and commands, import, and the Russian interface</summary>
<br>
<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/editor-palette.png" alt="Search and commands matching the pump class and assembly" width="100%">
      <br><sub><b>Search and commands</b> (<code>Ctrl+K</code>)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/editor-ru.png" alt="Russian interface" width="100%">
      <br><sub><b>Portable in Russian</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/feature-import.png" alt="Definition import dialog in Russian showing a synthetic CSV record and its proposed changes" width="100%">
      <br><sub><b>Import definitions</b> — preview changes before applying them</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/server-ru.png" alt="Server editor in Russian signed in with a synthetic Creator account" width="100%">
      <br><sub><b>Server in Russian</b> — project actions for a signed-in demo account</sub>
    </td>
  </tr>
</table>
</details>

<details>
<summary>Watch the 30-second guided walkthrough (GIF)</summary>

<p align="center">
  <img src="docs/images/demo-walkthrough.gif" alt="Portable RC15, four views of a pump, relationship graph, matrix, tag validation, revision comparison and R2 export" width="960">
  <br>
  <sub>Switch interface and theme, inspect the pump, check the tag, compare R1 and R2, and <a href="docs/images/feature-export.png">prepare the R2 export</a>.</sub>
</p>

</details>

## Documentation

| I want to… | Start here |
| --- | --- |
| Open a folder, move from Desktop or recover a save | [Portable guide](docs/PORTABLE.md) · [Help and FAQ](SUPPORT.md) |
| Set permissions, share a project or restore a backup | [Server guide](docs/STANDARD.md) · [Team access](docs/STANDARD.md#team-access) |
| Choose the right exchange format | [Export guide](docs/EXPORT.md) · [Schemas and examples](schemas/README.md) |
| Check how tag rules change between revisions | [Tagging scenarios in Russian](docs/TAGGING.md) |
| Check an archive against SHA-256 | [Optional download verification](SECURITY.md#verify-a-download) |
| Build, test or review changes | [Build from source](BUILD-FROM-SOURCE.md) · [Tests](tests/README.md) · [Contributing](CONTRIBUTING.md) |

[Ask a question](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml) · [Report a bug](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=bug_report.yml) · [Report a vulnerability privately](SECURITY.md)

## Architecture

```mermaid
flowchart LR
    P["Portable HTML<br/>Pyodide in the browser"] --> E["Shared Python core<br/>Rules and revisions"]
    S["Server for Windows<br/>Local HTTP or LAN HTTPS"] --> E
    E --> DB[("SQLite projects")]
    E --> CSV["CSV in ZIP"]
    E --> XLSX["XLSX workbook"]
```

The [source tree](src/README.md) also contains the desktop editor for existing installations. The `soma*.py` launchers and the `.soma.sqlite` extension retain their original names for compatibility. To upgrade, back up the entire project folder, including hidden files. Run `EDWall-Standard-Server.exe` for the new Server edition. RC16 distributes Portable and Server.

### CLI and HTTP RPC API

`soma_server.py` exposes **11 subcommands**: `init`, `check`, `issue`, `rotate`, `role`, `grant`, `import`, `export`, `backup`, `restore`, and `serve` (supports `--stdin` and `--lan IP/PREFIX PORT CERT KEY`; global `--language en|ru`).

When running, the browser and local clients communicate over a single JSON RPC endpoint **`POST /api`** (Bearer token authentication, `X-Soma-Language` header, same-origin check; file uploads use `POST /files`). Operations cover project lifecycle (`list`, `open`, `create`, `demo`, `version`, `edit`, `preview`), collaboration (`totals`, `attachments`, `attachment`, `attach`, `detach`, `jobs`, `jobStart`, Server only), proposals (E22–E24 inbox), validation (`diagnose`, `preflight`), cancellation (`cancel`), and exchange (`inventory`, `export`).

## Development

[Product charter](docs/CONCEPT.md) · [Status](docs/STATUS.md) · [Roadmap](docs/ROADMAP.md)

Use Git, Python 3.14 with SQLite 3.37+ and **Node.js 24** for the full browser checks. Follow [the setup guide](CONTRIBUTING.md#local-setup) to create a virtual environment and install the dependencies.

```sh
node --version
python -B tools/check.py
git diff --check
```

The offline unit suite runs in a clean checkout without EW archives or CFIHOS Extended. [GitHub Actions](.github/workflows/check.yml) checks Windows and Ubuntu. The original code is licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE), [community guidelines](CODE_OF_CONDUCT.md) and the [security policy](SECURITY.md).

---

<a id="russian"></a>

## Русский

> **Кандидат RC16 · 27 декабря 2026 года.** При первом запуске открывается **Atlas** с системной темой. Выберите **EIMS** для работы с панелями инструментов. В обоих интерфейсах можно включить светлую или тёмную тему. Выбор доступен до открытия папки и в редакторе. Автономные тесты выполняются без архива EW и библиотеки CFIHOS Extended. [Порядок проверок](tests/README.md) разделяет автономные сценарии, запуск с модулями обмена и сверку старых доказательств.

**EDWall-Standard** помогает инженерам определить требования к данным об оборудовании, проверить правила тегирования и выпустить стандарт проекта. Например, можно узнать, в какой редакции расчётная температура насоса стала обязательной и почему.

**[Скачать Portable RC16 и исходники](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/01-EDWall-Standard-1.3.0-rc.16-Portable-and-Source.zip)** · [Комплект RC16](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v1.3.0-rc.16) · [Справка и частые вопросы](SUPPORT.md#russian)

### Первый запуск

1. Распакуйте архив и двойным щелчком откройте **EDWall-Standard Portable.html** в Edge или Chrome. Установка и Python не требуются.
2. Выберите русский язык в настройках. Нажмите **«Открыть или создать папку проекта»**, разрешите запись в пустую папку и выберите **«Пример модели»**.
3. Нажмите **«Проверить тег насоса»**. В теге `2100-P-001` замените `P` на `X`. Проверка укажет ошибку в шестой позиции.
4. Нажмите **«Сравнить R1 и R2»**. В R2 на стадии FEED расчётная температура насоса стала обязательной для подбора уплотнения.
5. Нажмите **«Подготовить выгрузку R2»**, выберите XLSX или CSV в ZIP. В примере Synapse 1.0.0 получится 22 таблицы, 21 класс и 66 требований. При повторной выгрузке сравнивайте данные. Время создания файла может изменить его контрольную сумму. Для прямого обмена выберите **EDWall-3D**, проверьте состав и нажмите [Передать в 3D](docs/PORTABLE.md#передать-в-3d).

### Работа одному и в команде

**Portable** работает без сети. Один оператор редактирует, проверяет и утверждает изменения. Открывайте проект в одном профиле браузера. Перед переносом закройте проект и скопируйте папку целиком, включая скрытые файлы.

**Server** запускается на одном компьютере с Windows x64. По умолчанию подключиться можно только с него. Для работы коллег через браузер [настройте HTTPS в частной сети](docs/STANDARD.md#team-access-ru). У каждого пользователя свой ключ и права на проект. Обе редакции работают без интернета.

**Server RC16 поставляется без цифровой подписи.** До распаковки прочитайте [предупреждение](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/WINDOWS-UNSIGNED.md). База CFIHOS Extended в комплект не входит.

[Скриншоты RC15](#screenshots) · [Выгрузка стандарта](docs/EXPORT.md#russian) · [Правила тегирования](docs/TAGGING.md) · [Резервные копии и восстановление](SUPPORT.md#russian) · [Задать вопрос](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml) · [Сообщить об уязвимости конфиденциально](SECURITY.md#russian)
