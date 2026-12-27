# EDWall Standard

**Alpha build for testing.** This repository contains the source code and development releases. This version is not intended for production use. Use only approved synthetic data.

[Test distributions for workstations](https://github.com/Kivian-hub/EDWall-Standard-Test/releases/latest) · [IT review](SECURITY.md)

[Portable and source](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/01-EDWall-Standard-1.3.0-rc.16-Portable-and-Source.zip) · [All downloads](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) · <a href="#russian">Русский</a>

Standard records which properties a project requires for each equipment class. You can check a proposed tag against the naming rules, compare two published revisions and export the requirements for another application.

In the sample project, a pump's design temperature becomes mandatory in the second revision. The engineer needs it to select the seal.

## Quickstart

1. [Download the Portable ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/01-EDWall-Standard-1.3.0-rc.16-Portable-and-Source.zip) and extract it. Double-click **EDWall-Standard Portable.html** in Edge or Chrome. No installation or Python required.
2. Select **Open or create a project folder**, grant read and write access to an empty folder, and choose **Sample model** to open *North Sea Separator Unit*.
3. Select **Check pump tag**. Try `2100-P-001`, then replace `P` with `X`. The rule flags character 6.
4. Choose **Compare R1 and R2**, then **Prepare R2 export**. Download **XLSX** or **CSV in ZIP**. To preview the full publication in the local 3D app, choose **EDWall-3D**, check the inventory and use [Send to 3D](docs/PORTABLE.md#send-to-3d).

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

The [Server ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/EDWall-Standard-Server-1.3.0-rc.16-win64-no-rdl.zip) contains an **unsigned Windows x64 executable**. Read [the Windows warning](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/WINDOWS-UNSIGNED.md) and [check SHA-256](SECURITY.md#verify-a-download) before extracting it. The host requires Microsoft Visual C++ v14 x64.

Follow the [first launch](docs/STANDARD.md#english) and [team access instructions](docs/STANDARD.md#team-access). Each colleague signs in through a browser. An editor checks out a project before changing it. Keep the database on the host.

The download excludes CFIHOS Extended. For 3D, the export screen selects version 1.1.0. For Synapse use 1.0.0 unless you have a separate test receiver for 2.0.0. The archive with units uses format 3.0.0.

## Screenshots

The images show the North Sea Separator Unit example in an earlier build. Choose Atlas or EIMS independently of the light or dark theme.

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
<summary>More examples, including the compact editor and Server</summary>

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
  <img src="docs/images/demo-walkthrough.gif" alt="Portable, four views of a pump, relationship graph, matrix, tag validation, revision comparison and R2 export" width="960">
  <br>
  <sub>Switch interface and theme, inspect the pump, check the tag, compare R1 and R2, and <a href="docs/images/feature-export.png">prepare the R2 export</a>.</sub>
</p>

</details>

</details>

## Documentation

| I want to… | Start here |
| --- | --- |
| Open a folder, move from Desktop or recover a save | [Portable guide](docs/PORTABLE.md) · [Help and FAQ](SUPPORT.md) |
| Set permissions, share a project or restore a backup | [Server guide](docs/STANDARD.md) · [Team access](docs/STANDARD.md#team-access) |
| Choose the right exchange format | [Export guide](docs/EXPORT.md) |
| Check how tag rules change between revisions | [Tagging scenarios in Russian](docs/TAGGING.md) |
| Check an archive against SHA-256 | [Optional download verification](SECURITY.md#verify-a-download) |

<a id="development"></a>

[Changes](CHANGELOG.md) · [License](LICENSE) · [Notices](NOTICE) · [Security](SECURITY.md)

<a id="russian"></a>

## Русский

**Альфа-версия для тестирования.** Здесь опубликованы исходный код и сборки для разработчиков. Эта версия не предназначена для промышленной эксплуатации. Используйте только согласованные учебные данные.

[Дистрибутивы Test для рабочего места](https://github.com/Kivian-hub/EDWall-Standard-Test/releases/latest) · [Проверка ИТ](SECURITY.md)

В Standard задают обязательные свойства оборудования и правила обозначений. В учебном проекте сравните две редакции требований к насосу. Во второй редакции для подбора уплотнения понадобилась расчётная температура.

**[Скачать Portable и исходники](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/01-EDWall-Standard-1.3.0-rc.16-Portable-and-Source.zip)** · [Комплект](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) · [Справка и частые вопросы](SUPPORT.md#russian)

### Первый запуск

1. Распакуйте архив и двойным щелчком откройте **EDWall-Standard Portable.html** в Edge или Chrome. Установка и Python не требуются.
2. Выберите русский язык в настройках. Нажмите **«Открыть или создать папку проекта»**, разрешите запись в пустую папку и выберите **«Пример модели»**.
3. Нажмите **«Проверить тег насоса»**. В теге `2100-P-001` замените `P` на `X`. Проверка укажет ошибку в шестой позиции.
4. Нажмите **«Сравнить R1 и R2»**. В R2 на стадии FEED расчётная температура насоса стала обязательной для подбора уплотнения.
5. Нажмите **«Подготовить выгрузку R2»**, выберите XLSX или CSV в ZIP. В примере Synapse 1.0.0 получится 22 таблицы, 21 класс и 66 требований. При повторной выгрузке сравнивайте данные. Время создания файла может изменить его контрольную сумму. Для прямого обмена выберите **EDWall-3D**, проверьте состав и нажмите [Передать в 3D](docs/PORTABLE.md#передать-в-3d).

### Работа одному и в команде

**Portable** работает без сети. Один оператор редактирует, проверяет и утверждает изменения. Открывайте проект в одном профиле браузера. Перед переносом закройте проект и скопируйте папку целиком, включая скрытые файлы.

**Server** запускается на одном компьютере с Windows x64. По умолчанию подключиться можно только с него. Для работы коллег через браузер [настройте HTTPS в частной сети](docs/STANDARD.md#team-access-ru). У каждого пользователя свой ключ и права на проект. Обе редакции работают без интернета.

**Server поставляется без цифровой подписи.** До распаковки прочитайте [предупреждение](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/WINDOWS-UNSIGNED.md). База CFIHOS Extended в комплект не входит.

[Скриншоты](#screenshots) · [Выгрузка стандарта](docs/EXPORT.md#russian) · [Правила тегирования](docs/TAGGING.md) · [Резервные копии и восстановление](SUPPORT.md#russian) · [Задать вопрос](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml) · [Сообщить об уязвимости конфиденциально](SECURITY.md#russian)
