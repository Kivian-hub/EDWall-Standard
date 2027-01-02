# EDWall Standard

### Согласуйте требования к оборудованию

Для центробежного насоса сравните, в какой редакции расчётная температура стала обязательной. На входе нужны класс, стадия и перечень свойств. Опубликованные правила используют в Audit.

**[Скачать для Windows](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Server.zip) · [Запустить без установки](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Portable.zip) · [Все пять приложений](https://github.com/Kivian-hub/EDWall-Hub/releases/download/v2027.01.02.2/EDWall-Portable.zip) · [Другие версии](docs/DOWNLOADS.md) · [Первый запуск](docs/FIRST-STEPS.md#ru)**

[![В R2 расчётная температура насоса стала обязательной на стадии базового проектирования (FEED). Изменились два поля одной записи, включая обоснование выбора уплотнения.](docs/images/windows-practice-ru.png)](docs/FIRST-STEPS.md#ru)

В R2 расчётная температура насоса стала обязательной на стадии базового проектирования (FEED). Изменились два поля одной записи, включая обоснование выбора уплотнения.

Для знакомства выберите отдельный Portable. Для работы с коллегами получите адрес сервера и личные права. Учебные данные храните отдельно.

### Define equipment requirements

Compare two revisions to see when design temperature became mandatory for a centrifugal pump. Start with the class, stage and property list. Audit uses the published rules.

**[Download for Windows](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Server.zip) · [Run without installing](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Portable.zip) · [All five applications](https://github.com/Kivian-hub/EDWall-Hub/releases/download/v2027.01.02.2/EDWall-Portable.zip) · [Other versions](docs/DOWNLOADS.md) · [First steps](docs/FIRST-STEPS.md#en)**

[![At front-end engineering design (FEED), revision R2 requires pump design temperature for seal selection. The comparison shows two changed fields in one record.](docs/images/windows-practice-en.png)](docs/FIRST-STEPS.md#en)

At front-end engineering design (FEED), revision R2 requires pump design temperature for seal selection. The comparison shows two changed fields in one record.

Choose Portable for practice. Ask the administrator for the server address and individual permissions for team work. Keep practice data separate.

**Инженеру** — [пример](docs/FIRST-STEPS.md#ru) и [файлы всех версий](docs/DOWNLOADS.md). **Администратору** — [настройка доступа](docs/SERVER.md). **Разработчику** — [сборка и проверки](CONTRIBUTING.md). Для запуска не нужны исходники, тесты или файлы автоматизации.

**Engineers** can use the [worked example](docs/FIRST-STEPS.md#en). **Administrators** manage [server access](docs/SERVER.md). **Developers** use [build and test instructions](CONTRIBUTING.md). Source files, tests and automation are optional for engineers.

[Linux v2027.01.02.1](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v2027.01.02.1)

<a href="#russian">Русский</a> · [All downloads](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) · [Checksums](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/SHA256SUMS.txt) · [Help](SUPPORT.md)

EDWall Standard helps project owners define the engineering data they need from designers and suppliers. You can create **numbering rules for functional positions and physical equipment**, specify which properties each class needs and decide when they become mandatory. Everyone works from the same published requirements, even across different engineering systems.

**[Download Portable (ZIP)](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip)** · [Server for Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Server.zip)

**This is an early alpha version of the product, tested on synthetic data.** Start with the built-in example or a copy of your project.

## What goes into a project standard

- **Equipment classes and properties.** Set common rules once for a parent class. Check which properties a subclass inherits and where a project requires an exception. The model keeps the relationship to the reference library, including CFIHOS definitions.
- **Numbering and tagging.** A functional class describes the role a position serves in the plant. A physical class describes the equipment installed there. You can give each class its own tag format. When a unit is replaced, the position can keep its tag while the replacement has its own identifier.
- **Requirements by stage and discipline.** Use the matrix to see who supplies each characteristic and when. Define units, allowed values and ranges so suppliers can check their entries before delivery.
- **Revisions.** Compare the draft with an earlier revision before issuing new instructions. A change to a shared property can affect several equipment classes. Review the affected requirements together and keep supporting notes with the model.
- **A common basis for checking submissions.** Export a published revision as an Excel workbook or a ZIP of CSV tables. Choose **Basic format** (1.0.0) for the 22 exchange tables or **EDWall-3D** (1.1.0) to include a snapshot of the model. Load the export in [Audit](https://github.com/Kivian-hub/EDWall-Audit) alongside the data you received to find missing or inconsistent values.

## Quickstart

1. Extract the Portable ZIP. Open **EDWall-Standard Portable.html** in Microsoft Edge or Google Chrome. It works offline without an installer or Python.
2. Choose **Try a sample without a folder** to explore the model. For your own work, choose **Open or create a project folder** and allow the browser to save files there.
3. Open a class and review its properties in the requirements matrix. Use **Totals** to check the scope of the model, **Attachments** to keep text notes and **Background jobs** to follow work in progress. Keep the tab open until the job finishes.

## Create a numbering rule

1. Select **Check out** and open **Tagging**. Use **+ Block** to define a part of the tag using a class attribute or a regular expression.
2. Select **+ Mask** and put the blocks in order. You can combine a unit code, an equipment type code, separators and a sequence number.
3. Save the mask and choose **Link to class**. You can reuse a mask across classes. Subclasses inherit their parent’s masks until you assign their own.

In **Classes → Mask**, [test a tag](docs/images/feature-tagging.png) to see which block and character need attention. Standard checks the format. The project team assigns the next available number.

[How masks work and which rules are exported](docs/TAGGING.md#link-masks-to-a-class)

<a id="sample-results"></a>

## Reviewing a revision

In the sample, the pump’s design temperature was optional at the FEED stage in R1. In R2 it became mandatory. The comparison shows why the rule changed and which equipment it affects.

![Design temperature for the centrifugal pump at FEED changes from Optional in R1 to Required in R2](docs/images/feature-revisions.png)

## Keep your work

Closing or reloading a temporary sample discards edits, including those saved inside the sample. Downloaded files stay on disk.

To save a project on disk, start with **Open or create a project folder**. Choose an empty folder, allow reading and writing, then select **New model** or **Sample model**. Use one browser profile at a time. Close the project before copying the whole folder, including hidden files. [Portable guide](docs/PORTABLE.md)

For separate editors and reviewers, use [Server on Windows x64](docs/STANDARD.md#english). The executable is unsigned. Keep the included _internal folder beside it. [Verify the archive](SECURITY.md#verify-a-download) before extracting it. The host accepts local connections by default. [Set up HTTPS](docs/STANDARD.md#team-access) for colleagues on a private network.

## Screenshots

[Watch the sample walkthrough (GIF)](docs/images/demo-walkthrough.gif) to see how to check a pump tag, compare R1 and R2 and prepare the export. The screenshots show Portable in a previous release with the light theme.

- [Find the pump](docs/images/editor-palette.png), [inspect its properties](docs/images/editor-en.png) and [explore its relationships](docs/images/feature-graph.png).
- [Check the tag](docs/images/feature-tagging.png), [compare requirements at FEED](docs/images/feature-matrix.png) and [export R2](docs/images/feature-export.png).
- In a narrow window, use the lower tabs to switch between the [class hierarchy](docs/images/mobile-browse-atlas.png) and the [design temperature card](docs/images/mobile-properties-atlas.png).

## Documentation

- [Choose an export format](docs/EXPORT.md) or [send the publication to EDWall 3D](docs/PORTABLE.md#send-to-3d). The CFIHOS Extended library is licensed separately and is not required for the example.
- [Get all EDWall Portable apps](https://github.com/Kivian-hub/EDWall-Hub/releases/latest/download/EDWall-Portable.zip), [restore a backup](SUPPORT.md#test-backup) or [ask a question](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml).

<a id="development"></a>

[Build from source](BUILD-FROM-SOURCE.md) · [Contribute](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [License](LICENSE) · [Notices](NOTICE) · [Security](SECURITY.md)

<a id="russian"></a>

## Русский

EDWall Standard помогает заказчику задать требования к инженерным данным и передать их проектировщикам и поставщикам. В программе можно создать **правила нумерации (тегирования) для функциональных и физических классов**, определить состав характеристик для каждого класса и указать, на какой стадии они обязательны. Все участники работают по одной редакции требований, даже если пользуются разными программами.

**[Скачать Portable (ZIP)](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip)** · [Server для Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Server.zip) · [Все файлы выпуска](https://github.com/Kivian-hub/EDWall-Standard/releases/latest)

**Ранняя альфа-версия продукта, протестированная на синтетических данных.** Начните со встроенного примера или копии проекта.

### Что можно задать в стандарте

- **Классы оборудования и их характеристики.** Общие свойства достаточно описать один раз для родительского класса. Для каждого подкласса видно, какие свойства он унаследовал и какие требования уточнили в проекте. Сохраняется связь с исходными определениями справочника, в том числе CFIHOS.
- **Нумерация позиций и оборудования.** Функциональный класс описывает назначение позиции в технологической схеме, физический — установленное на ней оборудование. Для каждого класса можно задать свой формат обозначения. При замене оборудования тег позиции может остаться прежним, а у нового агрегата будет собственный номер.
- **Требования по стадиям и дисциплинам.** В матрице видно, кто и когда должен предоставить характеристику. Для проверки значений можно задать единицы измерения, диапазоны и перечни допустимых значений.
- **Изменения требований.** Сравните редакции перед выпуском. Если изменилось общее свойство, проверьте, какие классы затронуты. Обоснование решения можно сохранить вместе с моделью.
- **Правила для проверки поставки.** Выгрузите опубликованную редакцию в книгу Excel или в ZIP с таблицами CSV. Выберите **«Базовый формат»** (1.0.0) для обмена 22 таблицами или **EDWall-3D** (1.1.0), чтобы добавить снимок модели. Чтобы найти пропуски и отклонения в полученных данных, откройте эту выгрузку и реестр поставщика в [Audit](https://github.com/Kivian-hub/EDWall-Audit#русский).

### Первый запуск

1. Распакуйте архив Portable. Откройте **EDWall-Standard Portable.html** в Microsoft Edge или Google Chrome. Программа работает без интернета, установка и Python не нужны.
2. В списке **Language** выберите **Русский**. Для знакомства с программой нажмите **«Открыть пример без папки»**. Для своей модели выберите **«Открыть или создать папку проекта»** и разрешите запись.
3. Откройте класс оборудования, посмотрите его свойства и матрицу требований. В разделе **«Итоги»** можно оценить объём модели, во **«Вложениях»** сохранить текстовые пояснения. За ходом обработки можно следить в разделе **«Фоновые задания»**. Дождитесь завершения работы перед закрытием вкладки.

### Как создать правило нумерации

1. Нажмите **«Взять в работу»** и откройте **«Тегирование»**. Кнопка **«+ Блок»** позволяет описать часть тега. Выберите атрибут класса или задайте допустимые символы с помощью регулярного выражения.
2. Нажмите **«+ Маска»** и расположите блоки в нужном порядке. Так можно объединить код установки, код типа оборудования, разделители и порядковый номер.
3. Сохраните маску и нажмите **«Привязать к классу»**. Одну маску можно использовать для нескольких классов. Подклассы наследуют маски родителя, пока вы не назначите им собственные.

В разделе **«Классы → Маска»** введите тег. Если он нарушает правило, программа укажет блок и позицию ошибки. Standard проверяет формат обозначения. Следующий свободный номер выбирает проектная команда.

[Как собрать маску и применить её к нескольким классам](docs/TAGGING.md#1-собрать-одну-маску-для-двух-классов)

![Свойства центробежного насоса и карточка расчётной температуры в редакции R2](docs/images/editor-ru.png)

[Посмотрите пример в действии (GIF)](docs/images/demo-walkthrough-ru.gif). Проверьте тег насоса, сравните редакции и подготовьте выгрузку. В редакции R1 на стадии FEED расчётную температуру можно было не указывать. В R2 она стала обязательной.

### Как сохранить проект

При закрытии или обновлении страницы временный пример сбрасывается. Это касается и изменений, сохранённых внутри примера. Скачанные файлы останутся на диске.

Чтобы продолжить работу позже, на стартовом экране выберите **«Открыть или создать папку проекта»**. Укажите пустую папку, разрешите чтение и запись. Нажмите **«Новая модель»** для своего проекта или **«Пример модели»** для учебного. Работайте с папкой в одном профиле браузера. Перед переносом закройте проект и скопируйте папку целиком, включая скрытые файлы.

### Для команды

[Server](docs/STANDARD.md#russian) позволяет разделить работу редактора и согласующего. Для него нужна Windows x64. Оставьте папку _internal рядом с программой. Программа без цифровой подписи. До распаковки [проверьте архив](SECURITY.md#russian). По умолчанию подключиться можно только с компьютера, где запущен сервер. Для коллег [настройте HTTPS в локальной сети](docs/STANDARD.md#team-access-ru).

Для справочника CFIHOS Extended нужны отдельные права доступа. Для первого запуска и работы с примером он не нужен.

[Снимки экрана на английском](#screenshots) · [Выгрузка](docs/EXPORT.md#russian) · [Передача в 3D](docs/PORTABLE.md#передать-в-3d) · [Справка](SUPPORT.md#russian) · [Все приложения Portable](https://github.com/Kivian-hub/EDWall-Hub/releases/latest/download/EDWall-Portable.zip)

## Sharing published rules

A server can publish the selected project's issued revision to a local Hub. Set `EDWALL_HUB_CONFIG` only in the server process, using the private Standard connection file created by the Hub administrator. Draft edits remain local. Without Hub, including Portable, export the published EDWall profile in Excel or as the complete ZIP of CSV tables. Load a complete publication in Audit or 3D. Preserve the project, revision, units and codes.

## Передача правил

Сервер может передавать опубликованную редакцию выбранного проекта в локальный Hub. Задайте `EDWALL_HUB_CONFIG` только для процесса сервера. Укажите закрытый файл подключения Standard, созданный администратором Hub. Черновые изменения останутся в Standard. Без Hub, включая Portable, выгрузите профиль EDWall в Excel или в виде полного ZIP с таблицами CSV. Загрузите публикацию целиком в Audit или 3D. Сохраните проект, редакцию, единицы и коды.

## Project selection and revisions

Choose a project to view its published rules in the tag passports. Review proposed patterns from Audit under Tagging. Inspect the block, add it to a mask and assign the mask to the intended class. Publish a new revision to make the change available to the project.

## Выбор проекта и ревизии

Выберите проект для просмотра его опубликованных правил в паспортах тегов. Проверьте предложения из Audit в разделе тегирования. Добавьте проверенный блок в маску, назначьте её классу и опубликуйте новую редакцию.
