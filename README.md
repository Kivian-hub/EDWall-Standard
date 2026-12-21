<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img alt="Tectum Standard" src="docs/images/banner-light.svg" width="100%">
</picture>

<p>Offline editor for engineering information standards (CFIHOS / RDL), class libraries, tagging rules, and CSV/XLSX exchange.</p>

<p>
  <a href="https://github.com/Kivian-hub/tectum-standard/actions/workflows/check.yml"><img alt="CI" src="https://github.com/Kivian-hub/tectum-standard/actions/workflows/check.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776ab.svg">
</p>

<p>
  <a href="#overview">Overview</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#comparison">Comparison</a> ·
  <a href="#russian">Русский</a>
</p>

</div>

<p align="center">
  <img src="docs/images/demo-walkthrough.gif" alt="Tectum Standard walkthrough: class card, Ctrl+K palette, matrix, schema graph, tagging, revisions, dark mode, Russian UI" width="960">
  <br>
  <sub>Class card, <code>Ctrl+K</code> palette, requirements matrix, schema graph, tagging rules, revision diff, dark mode, and Russian UI.</sub>
</p>

## Overview

Tectum Standard stores an industrial project's class hierarchy, attributes, inheritance layers, physical units, document requirements, tagging masks, and revision history in one SQLite file. It runs offline with no external services or telemetry.

- **Single-file Portable HTML.** Runs directly from disk in Microsoft Edge or Google Chrome using Pyodide, SQLite, and the File System Access API with exclusive folder locking.
- **Class libraries and inheritance.** Functional positions, equipment, and documents with `base`, `corporate`, `customer`, and `project` override layers.
- **Attributes, units, and value lists.** Decimal ranges with physical quantities, closed dictionaries, and per-stage requirements (`FEED`, `Detailed Design`, `Handover`).
- **Tagging and validation.** Block-based tag masks, class bindings, regex checking, and model-wide validation.
- **Controlled revisions.** Draft check-out/check-in, review and approval steps, immutable `R1 / R2` snapshots, side-by-side comparison, and Desktop history import.
- **Deterministic exchange.** Full CSV (ZIP) and XLSX export for SQL and Synapse profiles, plus local import of authorized reference data libraries. No proprietary CFIHOS Extended data is bundled.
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

### Try the built-in sample model

1. Open `Tectum Standard Portable.html` directly from disk in Edge or Chrome (or start the local Server / Desktop build).
2. Pick a writable folder and click **Sample model** in the header (or press `Ctrl+K` and choose *Create sample model*).
3. Inspect **North Sea Separator Unit (`DEMO-01`)**: 21 classes across functional positions, equipment, and documents; 11 typed attributes with units and closed lists; tagging masks; 3 project stages; published `R1` and `R2` revisions; and SQL/Synapse profiles.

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

Requires Git, Python 3.10+ (tested on 3.14), SQLite 3.37+, and packages from `requirements.txt`:

```powershell
python -B tools/check.py
git diff --check
```

`tools/check.py` checks markdown links and tables, Git ignore rules, stage dependencies, regex fixtures, and the full unit test suite. The same suite runs in [GitHub Actions](.github/workflows/check.yml).

## Architecture

```mermaid
flowchart LR
    P["Portable HTML<br/>(Pyodide WASM + FS Access)"] --> E["Shared Python Core<br/>(model / exchange / revisions)"]
    S["Local Server<br/>(HTTP + RBAC)"] --> E
    D["Desktop<br/>(PySide6 / Qt)"] --> E
    E --> DB[("Project .soma.sqlite<br/>immutable snapshots")]
    E --> CSV["CSV bundle (ZIP)"]
    E --> XLSX["XLSX workbook"]
```

All three editions read and write the same `.soma.sqlite` format and share the same export engine, validation logic, and translation catalog.

## Comparison

| Capability | Spreadsheets | Enterprise RDL suites | Tectum Standard |
| --- | --- | --- | --- |
| Install and hosting | Office / cloud | Server, licenses, admin team | Single HTML file or local Windows Server |
| Offline operation | Local files | Usually server-bound | Offline by design, no cloud dependency |
| Class inheritance layers | Manual formulas | Built in | Built in (`base / corporate / customer / project`) |
| Immutable revisions and diff | File copies | Built in | Built in (`R1 / R2`, field-level diff) |
| Tagging rules and validation | Fragile macros | Built in | Built in (block designer and regex checks) |
| License | Commercial | Commercial | Apache-2.0 (bring your own RDL) |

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

**Tectum Standard** — офлайн-редактор стандартов инженерной информации с открытым кодом (`Apache-2.0`) для ведения библиотек классов (CFIHOS / RDL), связей, физических величин и единиц, правил тегирования, редакций (`R1 / R2`) и детерминированного экспорта в CSV / XLSX.

- **Portable HTML в одном файле** (Pyodide + SQLite + File System Access API): открывается с диска в Edge или Chrome без установки, облака и бэкенда.
- **Демо-модель в один клик**: кнопка **«Пример модели»** (или `Ctrl+K`) создаёт проект `North Sea Separator Unit (DEMO-01)` с двумя опубликованными редакциями, иерархией классов, атрибутами, масками тегов и профилями экспорта.
- **Двуязычный интерфейс EN / RU**: светлая, тёмная и системная темы, командная палитра `Ctrl+K`, компактные однострочные панели.
- **Проверка репозитория**: `python -B tools/check.py` и `git diff --check`.
- **Документация**: [Portable](docs/PORTABLE.md) · [Server и восстановление](docs/STANDARD.md) · [Статус](docs/STATUS.md) · [Участие](CONTRIBUTING.md) · [Лицензия](LICENSE).
