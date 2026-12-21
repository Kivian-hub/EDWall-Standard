<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img alt="Tectum Standard" src="docs/images/banner-light.svg" width="100%">
</picture>

<p><a href="https://github.com/Kivian-hub/tectum-standard/releases/download/v1.3.0-rc.5/Tectum-Standard-1.3.0-rc.5-Portable-and-Source.zip"><strong>Download Portable RC5 and source · Скачать Portable RC5 и исходники</strong></a></p>

<p>Offline editor for engineering information standards (CFIHOS / RDL), class libraries, tagging rules, and CSV/XLSX exchange.</p>

<p>
  <a href="https://github.com/Kivian-hub/tectum-standard/actions/workflows/check.yml"><img alt="CI" src="https://github.com/Kivian-hub/tectum-standard/actions/workflows/check.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
  <img alt="Python 3.14" src="https://img.shields.io/badge/python-3.14-3776ab.svg">
</p>

<p>
  <a href="#overview">Overview</a> В·
  <a href="#screenshots">Screenshots</a> В·
  <a href="#quickstart">Quickstart</a> В·
  <a href="#architecture">Architecture</a> В·
  <a href="#sample-results">Sample results</a> В·
  <a href="#russian">Р СѓСЃСЃРєРёР№</a>
</p>

</div>

<p align="center">
  <img src="docs/images/demo-walkthrough.gif" alt="Tectum Standard walkthrough: class card, Ctrl+K palette, matrix, schema graph, tagging, revisions, dark mode, Russian UI" width="960">
  <br>
  <sub>Class card, <code>Ctrl+K</code> palette, requirements matrix, schema graph, tagging rules, revision diff, dark mode, and Russian UI.</sub>
</p>

## Overview

Tectum Standard stores an industrial project's class hierarchy, attributes, inheritance layers, physical units, document requirements, tagging masks, and revision history in local SQLite files. Keep the whole project folder together to preserve workspaces and history. It runs offline with no external services or telemetry.

- **Single-file Portable HTML.** Runs directly from disk in Microsoft Edge or Google Chrome using Pyodide, SQLite, and the File System Access API with exclusive folder locking.
- **Class libraries and inheritance.** Functional positions, equipment, and documents with `base`, `corporate`, `customer`, and `project` override layers.
- **Attributes, units, and value lists.** Decimal ranges with physical quantities, closed dictionaries, and per-stage requirements (`FEED`, `Detailed Design`, `Handover`).
- **Tagging and validation.** Block-based tag masks, class bindings, regex checking, and model-wide validation.
- **Controlled revisions.** Draft check-out/check-in, review and approval steps, immutable `R1 / R2` snapshots, side-by-side comparison, and Desktop history import.
- **Deterministic exchange.** Portable exports published revisions to Synapse as CSV (ZIP) and XLSX. SQL mappings belong to the model. The Portable export menu offers Synapse. Use the native tools for local import of a licensed CFIHOS library. No proprietary CFIHOS Extended data is bundled.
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
      <br><sub><b>Requirements matrix</b> вЂ” per-stage obligations across classes</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/feature-graph.png" alt="Class schema and relationship network" width="100%">
      <br><sub><b>Schema view</b> вЂ” parent, equipment, and required documents</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/feature-tagging.png" alt="Tagging masks and class bindings" width="100%">
      <br><sub><b>Tagging rules</b> вЂ” reusable blocks and class assignments</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/feature-revisions.png" alt="Published revisions and side-by-side comparison" width="100%">
      <br><sub><b>Revisions and diff</b> вЂ” immutable snapshots and field-level comparison</sub>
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
      <br><sub><b>Russian UI</b> (1280Г—720 single-row layout)</sub>
    </td>
  </tr>
</table>
</details>

## Quickstart

### Try the guided sample

1. [Download Portable RC5 and the application source](https://github.com/Kivian-hub/tectum-standard/releases/download/v1.3.0-rc.5/Tectum-Standard-1.3.0-rc.5-Portable-and-Source.zip). Extract the ZIP and double-click **Tectum Standard Portable.html** in Edge or Chrome.
2. Choose an empty writable folder and click **Sample model**. Use the same button to reopen the example.
3. In **North Sea Separator Unit**, inspect the pump requirements. Select **Check pump tag** and change P to X in 2100-P-001 to see the validation result.
4. Choose **Compare R1 and R2**. At FEED the design temperature became mandatory for seal selection.
5. Select **Prepare R2 export** and download **XLSX** or **CSV in ZIP**. The Synapse 1.0.0 package contains 22 tables, including 21 classes and 66 requirements.

The separate [Server RC3 download](https://github.com/Kivian-hub/tectum-standard/releases/tag/v1.3.0-rc.5) is an unsigned Windows x64 build from an earlier revision. The guided demo, theme selector and command palette described here are features of Portable RC5. Desktop binaries are local builds only.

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
    S["Local Server<br/>(HTTP + RBAC)"] --> E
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

## Р СѓСЃСЃРєРёР№

**Tectum Standard** вЂ” РѕС„Р»Р°Р№РЅ-СЂРµРґР°РєС‚РѕСЂ СЃС‚Р°РЅРґР°СЂС‚РѕРІ РёРЅР¶РµРЅРµСЂРЅРѕР№ РёРЅС„РѕСЂРјР°С†РёРё СЃ РѕС‚РєСЂС‹С‚С‹Рј РєРѕРґРѕРј (`Apache-2.0`) РґР»СЏ РІРµРґРµРЅРёСЏ Р±РёР±Р»РёРѕС‚РµРє РєР»Р°СЃСЃРѕРІ (CFIHOS / RDL), СЃРІСЏР·РµР№, С„РёР·РёС‡РµСЃРєРёС… РІРµР»РёС‡РёРЅ Рё РµРґРёРЅРёС†, РїСЂР°РІРёР» С‚РµРіРёСЂРѕРІР°РЅРёСЏ, СЂРµРґР°РєС†РёР№ (`R1 / R2`) Рё РґРµС‚РµСЂРјРёРЅРёСЂРѕРІР°РЅРЅРѕРіРѕ СЌРєСЃРїРѕСЂС‚Р° РІ CSV / XLSX.

- **Portable HTML РІ РѕРґРЅРѕРј С„Р°Р№Р»Рµ** (Pyodide + SQLite + File System Access API): РѕС‚РєСЂС‹РІР°РµС‚СЃСЏ СЃ РґРёСЃРєР° РІ Edge РёР»Рё Chrome Р±РµР· СѓСЃС‚Р°РЅРѕРІРєРё, РѕР±Р»Р°РєР° Рё Р±СЌРєРµРЅРґР°.
- **Р”РµРјРѕ-РјРѕРґРµР»СЊ РІ РѕРґРёРЅ РєР»РёРє**: РєРЅРѕРїРєР° **В«РџСЂРёРјРµСЂ РјРѕРґРµР»РёВ»** (РёР»Рё `Ctrl+K`) СЃРѕР·РґР°С‘С‚ РїСЂРѕРµРєС‚ `North Sea Separator Unit (DEMO-01)` СЃ РґРІСѓРјСЏ РѕРїСѓР±Р»РёРєРѕРІР°РЅРЅС‹РјРё СЂРµРґР°РєС†РёСЏРјРё, РёРµСЂР°СЂС…РёРµР№ РєР»Р°СЃСЃРѕРІ, Р°С‚СЂРёР±СѓС‚Р°РјРё, РјР°СЃРєР°РјРё С‚РµРіРѕРІ Рё РїСЂРѕС„РёР»СЏРјРё СЌРєСЃРїРѕСЂС‚Р°.
- **Р”РІСѓСЏР·С‹С‡РЅС‹Р№ РёРЅС‚РµСЂС„РµР№СЃ EN / RU**: СЃРІРµС‚Р»Р°СЏ, С‚С‘РјРЅР°СЏ Рё СЃРёСЃС‚РµРјРЅР°СЏ С‚РµРјС‹, РєРѕРјР°РЅРґРЅР°СЏ РїР°Р»РёС‚СЂР° `Ctrl+K`, РєРѕРјРїР°РєС‚РЅС‹Рµ РѕРґРЅРѕСЃС‚СЂРѕС‡РЅС‹Рµ РїР°РЅРµР»Рё.
- **РџСЂРѕРІРµСЂРєР° СЂРµРїРѕР·РёС‚РѕСЂРёСЏ**: `python -B tools/check.py` Рё `git diff --check`.
- **Р”РѕРєСѓРјРµРЅС‚Р°С†РёСЏ**: [Portable](docs/PORTABLE.md) В· [Server Рё РІРѕСЃСЃС‚Р°РЅРѕРІР»РµРЅРёРµ](docs/STANDARD.md) В· [РЎС‚Р°С‚СѓСЃ](docs/STATUS.md) В· [РЈС‡Р°СЃС‚РёРµ](CONTRIBUTING.md) В· [Р›РёС†РµРЅР·РёСЏ](LICENSE).
