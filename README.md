# EDWall Standard

<a href="#russian">Русский</a> · [All downloads](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) · [Checksums](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/SHA256SUMS.txt) · [Help](SUPPORT.md)

A supplier asks which pump properties to include in a data sheet. In EDWall Standard you can define requirements for each class of equipment, compare revisions and send the supplier an Excel workbook or a set of CSV files.

**[Download Portable (ZIP)](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip)** · [Server for Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Server.zip)

**This is an early alpha version of the product, tested on synthetic data.** Start with the built-in example or a copy of your project.

## Quickstart

1. Extract the Portable ZIP. Open **EDWall-Standard Portable.html** in Microsoft Edge or Google Chrome. It works offline without an installer or Python.
2. Choose **Try a sample without a folder**. The *North Sea Separator Unit* project opens on the centrifugal pump. You can try the whole tour without giving the browser access to your files.
3. Select **Check pump tag**. Change `2100-P-001` to `2100-X-001`. The rule flags the sixth character because this pump needs a `P`.
4. Choose **Compare R1 and R2**, then **Prepare R2 export**. Choose **XLSX** for one workbook or **CSV in ZIP** for separate tables.

## Sample results

At the preliminary design stage (FEED), the pump’s design temperature was optional in R1. In R2 it became mandatory because the engineer needs it to select a seal. The sample export for Synapse 1.0.0 contains **22 tables, 21 classes and 66 requirements**.

![Comparison of two published revisions of the sample standard](docs/images/feature-revisions.png)

## Keep your work

Closing or reloading a temporary sample discards edits, including those saved inside the sample. Downloaded files stay on disk.

To save a project on disk, start with **Open or create a project folder**. Choose an empty folder, allow reading and writing, then select **New model** or **Sample model**. Use one browser profile at a time. Close the project before copying the whole folder, including hidden files. [Portable guide](docs/PORTABLE.md)

For separate editors and reviewers, use [Server on Windows x64](docs/STANDARD.md#english). The executable is unsigned and requires Microsoft Visual C++ Redistributable v14 x64. [Verify the archive](SECURITY.md#verify-a-download) before extracting it. The host accepts local connections by default. [Set up HTTPS](docs/STANDARD.md#team-access) for colleagues on a private network.

## Screenshots

[Watch the walkthrough (GIF)](docs/images/demo-walkthrough.gif) · [Pump properties](docs/images/editor-light.png) · [Relationships](docs/images/feature-graph.png) · [Requirements matrix](docs/images/feature-matrix.png) · [Export](docs/images/feature-export.png)

<details>
<summary>Atlas and EIMS layouts, light and dark themes, narrow screens</summary>

You can change the layout and colour scheme separately. In a narrow window use the lower tabs to switch between the model, class hierarchy and properties.

| Layout | Light | Dark |
| --- | --- | --- |
| Atlas | [Pump properties](docs/images/editor-light.png) | [Pump properties](docs/images/compare-atlas-dark.png) |
| EIMS | [Pump properties](docs/images/compare-eims-light.png) | [Pump properties](docs/images/editor-dark.png) |

[Class hierarchy at phone width](docs/images/mobile-browse-eims.png) · [Property card at phone width](docs/images/mobile-properties-atlas.png) · [Tag check](docs/images/feature-tagging.png) · [Search](docs/images/editor-palette.png)

</details>

## Documentation

- [Choose an export format](docs/EXPORT.md) or [send the publication to EDWall 3D](docs/PORTABLE.md#send-to-3d). The CFIHOS Extended library is licensed separately and is not required for the example.
- [Get all EDWall Portable apps](https://github.com/Kivian-hub/EDWall-Hub/releases/latest/download/EDWall-Portable.zip), [restore a backup](SUPPORT.md#test-backup) or [ask a question](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml).

<a id="development"></a>

[Build from source](BUILD-FROM-SOURCE.md) · [Contribute](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [License](LICENSE) · [Notices](NOTICE) · [Security](SECURITY.md)

<a id="russian"></a>

## Русский

Поставщик спрашивает, какие характеристики насоса указать в паспорте. В EDWall Standard можно задать требования для каждого класса оборудования, сравнить две редакции и отправить поставщику таблицы в Excel или CSV.

**[Скачать Portable (ZIP)](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip)** · [Server для Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Server.zip) · [Все файлы выпуска](https://github.com/Kivian-hub/EDWall-Standard/releases/latest)

**Ранняя альфа-версия продукта, протестированная на синтетических данных.** Начните со встроенного примера или копии проекта.

### Первый запуск

1. Распакуйте архив Portable. Откройте **EDWall-Standard Portable.html** в Microsoft Edge или Google Chrome. Программа работает без интернета, установка и Python не нужны.
2. В списке **Language** выберите **Русский** и нажмите **«Открыть пример без папки»**. Появится карточка центробежного насоса в проекте *North Sea Separator Unit*. Разрешение на доступ к папке не понадобится.
3. Нажмите **«Проверить тег насоса»**. Замените `2100-P-001` на `2100-X-001`. Программа покажет ошибку в шестой позиции. По правилам проекта здесь должна стоять буква `P`.
4. Нажмите **«Сравнить R1 и R2»**. На стадии предварительного проектирования (FEED) расчётную температуру насоса раньше можно было не указывать. Во второй редакции она стала обязательной для подбора уплотнения.
5. Выберите **«Подготовить выгрузку R2»**, затем **XLSX** или **CSV в ZIP**. В примере для Synapse 1.0.0 получится 22 таблицы, 21 класс и 66 требований.

![Карточка центробежного насоса в русском интерфейсе](docs/images/editor-ru.png)

### Как сохранить проект

При закрытии или обновлении страницы временный пример сбрасывается. Это касается и изменений, сохранённых внутри примера. Скачанные файлы останутся на диске.

Чтобы продолжить работу позже, на стартовом экране выберите **«Открыть или создать папку проекта»**. Укажите пустую папку, разрешите чтение и запись. Нажмите **«Новая модель»** для своего проекта или **«Пример модели»** для учебного. Работайте с папкой в одном профиле браузера. Перед переносом закройте проект и скопируйте папку целиком, включая скрытые файлы.

### Для команды

[Server](docs/STANDARD.md#russian) позволяет разделить работу редактора и согласующего. Для него нужны Windows x64 и Microsoft Visual C++ Redistributable v14 x64. Программа без цифровой подписи. До распаковки [проверьте архив](SECURITY.md#russian). По умолчанию подключиться можно только с компьютера, где запущен сервер. Для коллег [настройте HTTPS в локальной сети](docs/STANDARD.md#team-access-ru).

Для справочника CFIHOS Extended нужны отдельные права доступа. Для первого запуска и работы с примером он не нужен.

[Скриншоты и GIF](#screenshots) · [Выгрузка](docs/EXPORT.md#russian) · [Передача в 3D](docs/PORTABLE.md#передать-в-3d) · [Справка](SUPPORT.md#russian) · [Все приложения Portable](https://github.com/Kivian-hub/EDWall-Hub/releases/latest/download/EDWall-Portable.zip)
