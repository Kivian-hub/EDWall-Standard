<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img alt="EDWall-Standard · Engineering information standards for individuals and teams" src="docs/images/banner-light.svg" width="100%">
</picture>

<p><strong>Define what data each equipment class needs, test tag rules and publish a versioned project standard.</strong></p>

<p><a href="https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.8/01-EDWall-Standard-1.3.0-rc.8-Portable-and-Source.zip"><strong>Download Portable RC8 + source</strong></a> · <a href="#server">Server for teams</a> · <a href="SUPPORT.md">Help &amp; FAQ</a> · <a href="#russian">Русский</a></p>

<p>
  <a href="https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v1.3.0-rc.8"><img alt="Pre-release 1.3 RC8" src="https://img.shields.io/badge/pre--release-1.3%20RC8-805500"></a>
  <a href="https://github.com/Kivian-hub/EDWall-Standard/actions/workflows/check.yml"><img alt="Repository checks" src="https://github.com/Kivian-hub/EDWall-Standard/actions/workflows/check.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Apache 2.0 license" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
</p>

</div>

Engineers and information managers can trace a requirement back to its source, compare revisions and hand over the approved rules as CSV or XLSX. Use **Portable** on one computer or **Server** with individual accounts over HTTPS on a private network. Neither edition needs an internet connection.

## Quickstart

**Try the pump example.** See which requirement changed between two published revisions and why.

1. [Download the Portable ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.8/01-EDWall-Standard-1.3.0-rc.8-Portable-and-Source.zip) and extract it. Double-click **EDWall-Standard Portable.html** in Edge or Chrome. No installation or Python required.
2. Allow read and write access to an empty folder. Choose **Sample model** to open *North Sea Separator Unit*.
3. Select **Check pump tag**. Try `2100-P-001`, then replace `P` with `X`. The rule flags character 6.
4. Choose **Compare R1 and R2**, then **Prepare R2 export**. Download **XLSX** or **CSV in ZIP**.

[Sample results](#sample-results) · [Screenshots](#screenshots) · [Guides](#documentation) · [Architecture](#architecture) · [Contribute](#development)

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

The [separate Server RC8 download](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v1.3.0-rc.8) contains an **unsigned Windows x64 executable**. Read [the Windows warning](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.8/WINDOWS-UNSIGNED.md) and [check SHA-256](SECURITY.md#verify-a-download) before extracting it. The host requires Microsoft Visual C++ v14 x64.

Follow the [first launch](docs/STANDARD.md#english) and [team access instructions](docs/STANDARD.md#team-access). Each colleague signs in through a browser. An editor checks out a project before changing it. Keep the database on the host.

## Overview

- **Class library** · Link functional positions, equipment and documents. Trace inherited rules through base, corporate, customer and project layers.
- **Requirements** · Set stage-specific obligations, permitted values, units and ranges. Explore dependencies in the relationship graph.
- **Tags** · Build masks from reusable blocks, bind them to classes and test examples.
- **Revisions** · Check out a draft, save changes, check it in, review, approve and compare published revisions.
- **Exchange** · Export Synapse CSV or XLSX. Use the separate local archive for unit definitions. The editor does not deploy a SQL database.
- **Interface** · Switch between English and Russian, choose a theme and use `Ctrl+K` to find classes and actions.

**Scope.** EDWall-Standard manages the rules for a project. Supplier registers and bulk inspection of delivered equipment records are outside its scope. The release includes mapping definitions for CFIHOS / RDL. A CFIHOS Extended database requires separate rights and is not included.

## Screenshots

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/editor-dark.png">
  <img alt="EDWall-Standard main editor" src="docs/images/editor-light.png" width="100%">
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
<summary>Command palette and Russian interface</summary>
<br>
<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/editor-palette.png" alt="Command palette in dark mode" width="100%">
      <br><sub><b>Command palette</b> (<code>Ctrl+K</code>)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/editor-ru.png" alt="Russian interface" width="100%">
      <br><sub><b>Russian UI</b></sub>
    </td>
  </tr>
</table>
</details>

<details>
<summary>Watch the guided walkthrough (GIF)</summary>

<p align="center">
  <img src="docs/images/demo-walkthrough.gif" alt="EDWall-Standard walkthrough showing class card, Ctrl+K palette, matrix, schema graph, tagging, revisions, dark mode, Russian UI" width="960">
  <br>
  <sub>Class card, <code>Ctrl+K</code> palette, requirements matrix, schema graph, tagging rules, revision diff, dark mode, and Russian UI.</sub>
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

The [source tree](src/README.md) also contains the desktop editor for existing installations. The `soma*.py` launchers and the `.soma.sqlite` extension retain their original names for compatibility. To upgrade, back up the entire project folder, including hidden files. Run `EDWall-Standard-Server.exe` for the new Server edition. RC8 distributes Portable and Server.

## Development

Use Git, Python 3.14 with SQLite 3.37+ and **Node.js 24** for the repository checks. Follow [the setup guide](CONTRIBUTING.md#local-setup) to create a virtual environment and install the dependencies.

```sh
node --version
python -B tools/check_links.py
python -B -m unittest discover -s tests/unit
git diff --check
```

Expect zero skipped tests. The packaged Server also runs in a separate Edge check on Windows. [GitHub Actions](.github/workflows/check.yml) checks Windows and Ubuntu. The original code is licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE), [community guidelines](CODE_OF_CONDUCT.md) and the [security policy](SECURITY.md).

---

<a id="russian"></a>

## Русский

**EDWall-Standard** помогает инженерам определить требования к данным об оборудовании, проверить правила тегирования и выпустить стандарт проекта. Например, можно узнать, в какой редакции расчётная температура насоса стала обязательной и почему.

**[Скачать Portable RC8 и исходники](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.8/01-EDWall-Standard-1.3.0-rc.8-Portable-and-Source.zip)** · [Комплект RC8](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v1.3.0-rc.8) · [Справка и частые вопросы](SUPPORT.md#russian)

### Первый запуск

1. Распакуйте архив и двойным щелчком откройте **EDWall-Standard Portable.html** в Edge или Chrome. Установка и Python не требуются.
2. Выберите русский язык в настройках. Разрешите запись в пустую папку и нажмите **«Пример модели»**.
3. Нажмите **«Проверить тег насоса»**. В теге `2100-P-001` замените `P` на `X`. Проверка укажет ошибку в шестой позиции.
4. Нажмите **«Сравнить R1 и R2»**. В R2 на стадии FEED расчётная температура насоса стала обязательной для подбора уплотнения.
5. Нажмите **«Подготовить выгрузку R2»**, выберите XLSX или CSV в ZIP. В примере Synapse 1.0.0 получится 22 таблицы, 21 класс и 66 требований. При повторной выгрузке сравнивайте данные. Время создания файла может изменить его контрольную сумму.

### Работа одному и в команде

**Portable** работает без сети. Один оператор редактирует, проверяет и утверждает изменения. Открывайте проект в одном профиле браузера. Перед переносом закройте проект и скопируйте папку целиком, включая скрытые файлы.

**Server** запускается на одном компьютере с Windows x64. По умолчанию подключиться можно только с него. Для работы коллег через браузер [настройте HTTPS в частной сети](docs/STANDARD.md#team-access-ru). У каждого пользователя свой ключ и права на проект. Обе редакции работают без интернета.

**Server RC8 поставляется без цифровой подписи.** До распаковки прочитайте [предупреждение](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.8/WINDOWS-UNSIGNED.md). База CFIHOS Extended в комплект не входит.

[Выгрузка стандарта](docs/EXPORT.md#russian) · [Правила тегирования](docs/TAGGING.md) · [Резервные копии и восстановление](SUPPORT.md#russian) · [Задать вопрос](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml) · [Сообщить об уязвимости конфиденциально](SECURITY.md#russian)
