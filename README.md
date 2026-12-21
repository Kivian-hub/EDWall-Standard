<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img alt="Tectum Standard" src="docs/images/banner-light.svg" width="100%">
</picture>

<p><a href="https://github.com/Kivian-hub/tectum-standard/releases/download/v1.3.0-rc.6/01-Tectum-Standard-1.3.0-rc.6-Portable-and-Source.zip"><strong>Download Portable RC6 and source · Скачать Portable RC6 и исходники</strong></a></p>

<p>Manage engineering information standards, class libraries (CFIHOS / RDL) and tagging rules. Exchange published revisions as CSV or XLSX.</p>

<p><strong>Portable</strong> runs offline from a single HTML file. <strong>Server</strong> lets a team share projects over HTTPS on a private network. <a href="docs/STANDARD.md#team-access">Set up team access</a></p>

<p>
  <a href="https://github.com/Kivian-hub/tectum-standard/actions/workflows/check.yml"><img alt="CI" src="https://github.com/Kivian-hub/tectum-standard/actions/workflows/check.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
  <img alt="Python 3.14" src="https://img.shields.io/badge/python-3.14-3776ab.svg">
</p>

<p>
  <a href="#overview">Overview</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#sample-results">Sample results</a> ·
  <a href="#russian">Русский</a>
</p>

</div>

<p align="center">
  <img src="docs/images/demo-walkthrough.gif" alt="Tectum Standard walkthrough: class card, Ctrl+K palette, matrix, schema graph, tagging, revisions, dark mode, Russian UI" width="960">
  <br>
  <sub>Class card, <code>Ctrl+K</code> palette, requirements matrix, schema graph, tagging rules, revision diff, dark mode, and Russian UI.</sub>
</p>

## Overview

Tectum Standard stores an industrial project's class hierarchy, attributes, inheritance layers, physical units, document requirements, tagging masks, and revision history in local SQLite files. Keep the whole project folder together to preserve workspaces and history. Neither edition requires a cloud account or an internet connection. Team members need network access to the Server host.

- **Portable for individual work.** Double-click the HTML file in Edge or Chrome and select a writable folder. One operator edits, reviews and approves revisions. Use one browser profile per open project folder. The browser holds a write lock within that profile.
- **Server for teams.** Run Server on one Windows x64 computer. By default only that computer can connect. With `--lan` and a TLS certificate, colleagues on the configured private IPv4 subnet can connect from their browsers over HTTPS. Give each person an individual key and grant project access as a reader, editor or reviewer.
- **Class libraries and inheritance.** Functional positions, equipment, and documents with `base`, `corporate`, `customer`, and `project` override layers.
- **Attributes, units, and value lists.** Decimal ranges with physical quantities, closed dictionaries, and per-stage requirements (`FEED`, `Detailed Design`, `Handover`).
- **Tagging and validation.** Block-based tag masks, class bindings, regex checking, and model-wide validation.
- **Controlled revisions.** Draft check-out/check-in, review and approval steps, immutable `R1 / R2` snapshots, side-by-side comparison, and Desktop history import.
- **Deterministic exchange.** Portable exports published revisions to Synapse as CSV (ZIP) and XLSX. SQL mappings belong to the model. The Portable export menu offers Synapse. Server can use a separately provisioned, authorized CFIHOS library. No proprietary CFIHOS Extended data is bundled.
- **Bilingual UI (EN / RU).** Light, dark, and system themes, plus `Ctrl+K` navigation across classes, attributes, sections, and actions.

## Screenshots

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/editor-dark.png">
  <img alt="Tectum Standard main editor" src="docs/images/editor-light.png" width="100%">
</picture>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/feature-matrix.png" alt="Requirements matrix across project stages" width="100%">
      <br><sub><b>Requirements matrix</b> — per-stage obligations across classes</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/feature-graph.png" alt="Class schema and relationship network" width="100%">
      <br><sub><b>Schema view</b> — parent, equipment, and required documents</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/feature-tagging.png" alt="Tagging masks and class bindings" width="100%">
      <br><sub><b>Tagging rules</b> — reusable blocks and class assignments</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/feature-revisions.png" alt="Published revisions and side-by-side comparison" width="100%">
      <br><sub><b>Revisions and diff</b> — immutable snapshots and field-level comparison</sub>
    </td>
  </tr>
</table>

<details>
<summary>More screenshots: Command palette and Russian UI</summary>
<br>
<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/editor-palette.png" alt="Command palette in dark mode" width="100%">
      <br><sub><b>Command palette</b> (<code>Ctrl+K</code>)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/editor-ru.png" alt="Russian interface" width="100%">
      <br><sub><b>Russian UI</b> (1280×720 single-row layout)</sub>
    </td>
  </tr>
</table>
</details>

## Quickstart

### Try the guided sample

1. [Download Portable RC6 and the application source](https://github.com/Kivian-hub/tectum-standard/releases/download/v1.3.0-rc.6/01-Tectum-Standard-1.3.0-rc.6-Portable-and-Source.zip). Extract the ZIP and double-click **Tectum Standard Portable.html** in Edge or Chrome.
2. Choose an empty writable folder and click **Sample model**. Use the same button to reopen the example.
3. In **North Sea Separator Unit**, inspect the pump requirements. Select **Check pump tag** and change P to X in 2100-P-001 to see the validation result.
4. Choose **Compare R1 and R2**. At FEED the design temperature became mandatory for seal selection.
5. Select **Prepare R2 export** and download **XLSX** or **CSV in ZIP**. The Synapse 1.0.0 package contains 22 tables, including 21 classes and 66 requirements.

### Share a project with a team

See [Server setup and HTTPS access](docs/STANDARD.md#team-access). Keep project data on the Server host. Colleagues use the browser interface and check out a project to edit it. They do not need to open the SQLite files on a shared drive.

The separate [Server RC6 download](https://github.com/Kivian-hub/tectum-standard/releases/tag/v1.3.0-rc.6) is an unsigned Windows x64 build. Check SHA256SUMS.txt and read WINDOWS-UNSIGNED.md before extraction. Desktop binaries remain local.

Before leaving an attribute, choose **Check changes** and **Save changes**. Pending fields are marked with a dot in the attribute list. **Go to unsaved attribute** takes you back to them. **Save now** and **Check in** wait until you confirm all pending edits. Unconfirmed fields only live in the current session. To discard them, choose **Refresh** and confirm.

To generate the same `.soma.sqlite` sample folder from the command line:

```powershell
python -B tools/create_demo.py --output ./demo-standard
```

### Browser support (Portable HTML)

| Browser | Status | Notes |
| --- | --- | --- |
| Microsoft Edge | Supported | Full folder read/write and exclusive locking |
| Google Chrome | Supported | Full folder read/write and exclusive locking |
| Firefox / Safari | Unsupported | No writable File System Access handles |

### Development checks

Requires Git, Python 3.14 (tested on 3.14), SQLite 3.37+, and packages from `requirements.txt`:

```powershell
python -B tools/check.py
git diff --check
```

`tools/check.py` checks markdown links and tables, Git ignore rules, stage dependencies, regex fixtures, and the full unit test suite. The same suite runs in [GitHub Actions](.github/workflows/check.yml).

## Architecture

```mermaid
flowchart LR
    P["Portable HTML<br/>(Pyodide WASM + FS Access)"] --> E["Shared Python Core<br/>(model / exchange / revisions)"]
    S["Server with project roles<br/>Local HTTP or private LAN HTTPS"] --> E
    D["Desktop<br/>(PySide6 / Qt)"] --> E
    E --> DB[("Project .soma.sqlite<br/>immutable snapshots")]
    E --> CSV["CSV bundle (ZIP)"]
    E --> XLSX["XLSX workbook"]
```

All three editions read and write the same `.soma.sqlite` format and share the same export engine, validation logic, and translation catalog.

## Sample results

| FEED requirement | R1 | R2 | Reason for the change |
| --- | --- | --- | --- |
| Centrifugal Pump · Design temperature | Optional | Required | Required for seal selection |
| Three-Phase Separator · Fluid service | Undetermined | Required | Confirmed sour service |

## Documentation

| File | Contents |
| --- | --- |
| [docs/PORTABLE.md](docs/PORTABLE.md) | Portable HTML setup, themes, `Ctrl+K`, and Desktop history import |
| [docs/STANDARD.md](docs/STANDARD.md) | Windows Server/Desktop distribution, backups, and recovery |
| [docs/CONCEPT.md](docs/CONCEPT.md) | Architecture and design constitution |
| [docs/STATUS.md](docs/STATUS.md) | Current implementation status |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Stage roadmap and acceptance criteria |
| [docs/RELEASES.md](docs/RELEASES.md) | Versioning and release process |
| [src/README.md](src/README.md) | Source tree layout and module boundaries |
| [schemas/README.md](schemas/README.md) | Exchange schema versions |
| [tests/README.md](tests/README.md) | Test layout |
| [CHANGELOG.md](CHANGELOG.md) | Release history |

## Contributing and Security

Contributions are welcome under [Apache-2.0](LICENSE). See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [NOTICE](NOTICE).

---

<a id="russian"></a>

## Русский

**Portable** работает без сети на одном компьютере. **Server** позволяет команде работать с общими проектами через браузер по HTTPS в частной локальной сети. Доступ в интернет не требуется ни одной из этих редакций.

[Скачать Portable RC6 и исходники](https://github.com/Kivian-hub/tectum-standard/releases/download/v1.3.0-rc.6/01-Tectum-Standard-1.3.0-rc.6-Portable-and-Source.zip)

Распакуйте архив и двойным щелчком откройте **Tectum Standard Portable.html** в Edge или Chrome. Выберите пустую папку с правом записи и нажмите **«Пример модели»**. Проверьте тег насоса, сравните требования FEED в R1 и R2, затем выгрузите стандарт Synapse в XLSX или CSV.

В Portable один пользователь редактирует, проверяет и утверждает изменения. Открывайте папку проекта только в одном профиле браузера.

Для командной работы распакуйте [Server RC6](https://github.com/Kivian-hub/tectum-standard/releases/tag/v1.3.0-rc.6) на одном компьютере с Windows x64. По умолчанию доступ разрешён только с этого компьютера. Для подключения коллег из выбранной подсети IPv4 настройте [доступ по HTTPS](docs/STANDARD.md#team-access-ru). У каждого пользователя свой ключ и права на проект.

Server RC6 поставляется без цифровой подписи. До распаковки прочтите WINDOWS-UNSIGNED.md и сверьте архив с SHA256SUMS.txt.

Для каждого атрибута нажмите **«Проверить изменения»** и **«Сохранить изменения»**. Точкой в списке отмечены атрибуты с неподтверждёнными полями. К ним можно вернуться по кнопке **«Перейти к несохранённому атрибуту»**. «Сохранить сейчас» и «Принять правки» доступны после подтверждения всех полей. До подтверждения ввод хранится только в текущем сеансе. Чтобы сбросить все неподтверждённые правки, нажмите «Обновить» и подтвердите действие.

**Tectum Standard** — редактор стандартов инженерной информации с открытым кодом (`Apache-2.0`) для ведения библиотек классов (CFIHOS / RDL), связей, физических величин и единиц, правил тегирования, редакций (`R1 / R2`) и детерминированного экспорта в CSV / XLSX.

- **Portable HTML в одном файле** (Pyodide + SQLite + File System Access API): открывается с диска в Edge или Chrome без установки, облака и бэкенда.
- **Демо-модель в один клик**: кнопка **«Пример модели»** (или `Ctrl+K`) создаёт проект `North Sea Separator Unit (DEMO-01)` с двумя опубликованными редакциями, иерархией классов, атрибутами, масками тегов и профилями экспорта.
- **Двуязычный интерфейс EN / RU**: светлая, тёмная и системная темы, командная палитра `Ctrl+K`, компактные однострочные панели.
- **Проверка репозитория**: `python -B tools/check.py` и `git diff --check`.
- **Документация**: [Portable](docs/PORTABLE.md) · [Server и восстановление](docs/STANDARD.md) · [Статус](docs/STATUS.md) · [Участие](CONTRIBUTING.md) · [Лицензия](LICENSE).
