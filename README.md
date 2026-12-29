# EDWall Standard

<a href="#russian">Русский</a> · [All downloads](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) · [Checksums](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/SHA256SUMS.txt) · [Help](SUPPORT.md)

EDWall Standard defines the engineering data that a project owner expects from designers and suppliers. It records how equipment is classified, which properties each class needs, when those values become mandatory and how to express them. Everyone can work from the same published requirements, even when they use different engineering systems.

**[Download Portable (ZIP)](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip)** · [Server for Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Server.zip)

**This is an early alpha version of the product, tested on synthetic data.** Start with the built-in example or a copy of your project.

## What goes into a project standard

- **Equipment classes and properties.** Set common rules once for a parent class. Check which properties a subclass inherits and where a project requires an exception. The model keeps the relationship to the reference library, including CFIHOS definitions.
- **Requirements by stage and discipline.** Use the matrix to see who supplies each characteristic and when. Define units, allowed values, ranges and equipment tag patterns so suppliers can check what a valid entry looks like.
- **Revisions.** Compare the draft with an earlier revision before issuing new instructions. A change to a shared property can affect several equipment classes. Review the affected requirements together and keep supporting notes with the model.
- **A common basis for checking submissions.** Export a published revision as an Excel workbook or a ZIP of CSV tables. Choose **Basic format** (1.0.0) for the 22 exchange tables or **EDWall-3D** (1.1.0) to include a snapshot of the model. Load the export in [Audit](https://github.com/Kivian-hub/EDWall-Audit) alongside the data you received to find missing or inconsistent values.

## Quickstart

1. Extract the Portable ZIP. Open **EDWall-Standard Portable.html** in Microsoft Edge or Google Chrome. It works offline without an installer or Python.
2. Choose **Try a sample without a folder** to explore the model. For your own work, choose **Open or create a project folder** and allow the browser to save files there.
3. Open a class and review its properties in the requirements matrix. Use **Totals** to check the scope of the model, **Attachments** to keep text notes and **Background jobs** to follow work in progress. Keep the tab open until the job finishes.

<a id="sample-results"></a>

## Reviewing a revision

The comparison shows which rules changed between two publications. Check the stage and the class before sending the revised requirements to suppliers.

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

EDWall Standard помогает заказчику сформулировать требования к инженерным данным и передать их проектировщикам и поставщикам. В стандарте проекта зафиксировано, как классифицировать оборудование, какие сведения о нём нужны, на каком этапе и в каком виде их передавать. У всех участников есть одна редакция требований, даже если они работают в разных программах.

**[Скачать Portable (ZIP)](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip)** · [Server для Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Server.zip) · [Все файлы выпуска](https://github.com/Kivian-hub/EDWall-Standard/releases/latest)

**Ранняя альфа-версия продукта, протестированная на синтетических данных.** Начните со встроенного примера или копии проекта.

### Что можно задать в стандарте

- **Классы оборудования и их характеристики.** Общие свойства достаточно описать один раз для родительского класса. Для каждого подкласса видно, какие свойства он унаследовал и какие требования уточнили в проекте. Сохраняется связь с исходными определениями справочника, в том числе CFIHOS.
- **Требования по стадиям и дисциплинам.** В матрице видно, кто и когда должен предоставить характеристику. Можно задать единицы измерения, диапазоны, перечни допустимых значений и правила обозначения оборудования.
- **Изменения требований.** Сравните редакции перед выпуском. Если изменилось общее свойство, проверьте, какие классы затронуты. Обоснование решения можно сохранить вместе с моделью.
- **Правила для проверки поставки.** Выгрузите опубликованную редакцию в книгу Excel или в ZIP с таблицами CSV. Выберите **«Базовый формат»** (1.0.0) для обмена 22 таблицами или **EDWall-3D** (1.1.0), чтобы добавить снимок модели. Чтобы найти пропуски и отклонения в полученных данных, откройте эту выгрузку и реестр поставщика в [Audit](https://github.com/Kivian-hub/EDWall-Audit#русский).

### Первый запуск

1. Распакуйте архив Portable. Откройте **EDWall-Standard Portable.html** в Microsoft Edge или Google Chrome. Программа работает без интернета, установка и Python не нужны.
2. В списке **Language** выберите **Русский**. Для знакомства с программой нажмите **«Открыть пример без папки»**. Для своей модели выберите **«Открыть или создать папку проекта»** и разрешите запись.
3. Откройте класс оборудования, посмотрите его свойства и матрицу требований. В разделе **«Итоги»** можно оценить объём модели, во **«Вложениях»** сохранить текстовые пояснения. За ходом обработки можно следить в разделе **«Фоновые задания»**. Дождитесь завершения работы перед закрытием вкладки.

![Карточка центробежного насоса в русском интерфейсе](docs/images/editor-ru.png)

### Как сохранить проект

При закрытии или обновлении страницы временный пример сбрасывается. Это касается и изменений, сохранённых внутри примера. Скачанные файлы останутся на диске.

Чтобы продолжить работу позже, на стартовом экране выберите **«Открыть или создать папку проекта»**. Укажите пустую папку, разрешите чтение и запись. Нажмите **«Новая модель»** для своего проекта или **«Пример модели»** для учебного. Работайте с папкой в одном профиле браузера. Перед переносом закройте проект и скопируйте папку целиком, включая скрытые файлы.

### Для команды

[Server](docs/STANDARD.md#russian) позволяет разделить работу редактора и согласующего. Для него нужны Windows x64 и Microsoft Visual C++ Redistributable v14 x64. Программа без цифровой подписи. До распаковки [проверьте архив](SECURITY.md#russian). По умолчанию подключиться можно только с компьютера, где запущен сервер. Для коллег [настройте HTTPS в локальной сети](docs/STANDARD.md#team-access-ru).

Для справочника CFIHOS Extended нужны отдельные права доступа. Для первого запуска и работы с примером он не нужен.

[Скриншоты и GIF](#screenshots) · [Выгрузка](docs/EXPORT.md#russian) · [Передача в 3D](docs/PORTABLE.md#передать-в-3d) · [Справка](SUPPORT.md#russian) · [Все приложения Portable](https://github.com/Kivian-hub/EDWall-Hub/releases/latest/download/EDWall-Portable.zip)
