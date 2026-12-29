# Export a published standard

[Русский](#russian) · [Sample results](../README.md#sample-results) · [Schema files](../schemas/README.md)

Open **Export**, select **Publication** and **Destination**, then click **Check inventory**. EDWall-3D selects 1.1.0 automatically. For Synapse or the local archive, select 1.0.0 or the isolated test profile 2.0.0. Both interfaces show a table and expandable plain text. Choose **CSV in ZIP** or **XLSX** for Synapse. For **Local archive with units**, use **CSV + ZIP** or **XLSX + ZIP**. Use one XLSX workbook or the entire CSV set. Keep identifiers such as `001` as text when importing CSV into a spreadsheet. Draft changes are outside the published snapshot.

| Destination | Profile | Deliverable |
| --- | --- | --- |
| EDWall-3D | [1.1.0](../schemas/exchange/1.1.0/README.md) | 23 tables and the complete selected publication, including every class mask |
| Standard Synapse receiver | [1.0.0](../schemas/exchange/1.0.0/README.md) | 22 tables, the default profile |
| Separate test receiver | [2.0.0](../schemas/exchange/2.0.0/README.md) | 27 tables, select **Isolated copy** |
| Local inspection with units | [3.0.0](../schemas/exchange/3.0.0.md) | Archive with standard, unit definitions and manifest |

The local archive is a separate format. The editor exports files. It does not deploy to SQL or verify acceptance by a particular external system. Validate an import with your recipient before using it in a live project.

For the complete EDWall-3D package, select **EDWall-3D** in **Destination**, check the inventory and download **CSV in ZIP** or **XLSX**. Opening these files in Standard checks the tables and publication checksum. The EDWall-3D importer needs support for 1.1.0. For a compatible Portable pair, choose [Send to 3D](PORTABLE.md#send-to-3d) after checking the inventory.

## Rule transfer report

Read the report before downloading a file. It lists expressions and conditions included in the selected export, records that need separate review, and checks that cannot run or have undecided applicability. Confirm which checks the recipient actually performed.

A complete copy of a publication can still contain checks that the recipient cannot run. The report counts only masks meant to validate designations. A template that only assigns numbers does not count as a missing check. For example, if a pump requires a certificate for its flow rate, the numeric check alone cannot establish full compliance. Open the received file again and match the revision, class, attribute, stage and required record. Check every unavailable mask by its name and class. The isolated Synapse 2.0.0 profile cannot be imported into EDWall-3D.

If the publication requires a data sheet, certificate or register entry, use EDWall-3D 1.1.0. The published standard retains the type of record and its criticality. The file contains the requirement. Supply and review the supporting document separately. Reopen the file and select **Published standard** to check the requested records. Synapse 1.0.0, 2.0.0 and the local archive based on these profiles cannot carry this requirement, so the editor blocks the export and lists the affected cells.

A CSV field can contain up to 131,072 characters in the standard reader. An XLSX cell can contain up to 32,767 UTF-16 units. Some symbols occupy two units. A dictionary entry identifier includes the list identifier and the code. If a field exceeds the limit, the editor identifies the table, row and column and stops the export. Keep the original code intact. If a workbook field is too long, check whether the recipient accepts CSV.

## Prepare an IDS draft for IFC4

Use the local Python tool in a source checkout after exporting a published revision for EDWall-3D. The pilot reads a complete CSV folder, the original CSV archive or an XLSX workbook. It creates a separate draft. It cannot approve a model or establish full compliance. Keep the full Standard export for all other requirements.

1. Run `python -B tools/ids_export.py Equipment.xlsx Selection`. Read `Selection/Requirements.json`. Choose one published stage and a requirement by its full identifier. Make a working copy of `Selection/Mapping.json` named `Pump.json`. Keep the package identifier. Set `stageId` to the chosen stage and add an entry to `properties` for each chosen requirement.
2. For a pump design code, use the exact requirement identifier as the key. The example value for that key is `{"entity":"IFCPUMP","propertySet":"TrainingSupply","baseName":"DesignCode","dataType":"IFCIDENTIFIER"}`. Check the correspondence with the model owner. An equipment mapping applies to every occurrence of that IFC entity. A position with the same code does not qualify.
3. Run `python -B tools/ids_export.py Equipment.xlsx Preview --mapping Pump.json`. Read `Preview/Review.txt` and `Preview/Inspection.json` before creating a file. They list included and omitted rules. A selected rule requiring separate evidence, an unsupported value or a missing source blocks creation. Correct the selection and choose a fresh output folder.
4. Run `python -B tools/ids_export.py Equipment.xlsx Draft --mapping Pump.json --reviewed SHA256`, replacing `SHA256` with the review fingerprint. Check `Draft/Inspection-draft.ids` together with both review files. A changed export or selection needs another review. Existing folders are never overwritten.

Only required equipment identifiers from closed lists are mapped. The IFC4 entities supported by this pilot are IFCPUMP, IFCVALVE and IFCELECTRICMOTOR. Keep codes such as `001` as text. Confirm that each property has one value, and separately check source, discipline, evidence, documents, tags, installation relationships, quantities and omitted stages. A check with no applicable equipment gives no evidence about the selected class. The draft still needs validation with the agreed IDS schema, model and independent checker.

## Compare exports

1. Match the project, published revision, schema version and export settings. Compare the same table set.
2. Match rows by their schema keys. Compare values and references, keeping leading zeros, units and requirement states intact.
3. For the built-in `DEMO-01` sample, compare R2 in both formats using Synapse 1.0.0. Expect 21 classes and 66 requirements. The pump's design temperature at FEED is required.

Repeated exports preserve table content for the same inputs. Archive timestamps and workbook metadata can change the SHA-256 of ZIP and XLSX files. For exact file verification, retain the original export and its digest. To compare two exports, use the data checks above.

<a id="russian"></a>

## Русский

Нажмите **«Выгрузить»**, выберите публикацию и получателя, затем нажмите **«Проверить состав»**. Оба интерфейса показывают таблицу и раскрываемый текст для копирования. Выберите CSV в ZIP или XLSX для Synapse. Для обычного обмена Synapse 1.0.0 передайте книгу XLSX или весь комплект CSV из 22 таблиц. Схема 2.0.0 с 27 таблицами предназначена для отдельной тестовой копии. Для локальной проверки выберите получателя **«Локальный архив с единицами»**. В архив 3.0.0 войдут выбранный стандарт, единицы и манифест. Прямое развёртывание в SQL в этот сценарий не входит.

Для полного пакета выберите получателя **EDWall-3D**. Схема **1.1.0** выбирается автоматически. В составе есть все маски каждого класса и снимок выбранной публикации. Проверьте состав и выгрузите XLSX либо CSV в ZIP. Получателю нужна поддержка схемы 1.1.0. В совместимых версиях Portable можно [передать публикацию прямо в 3D](PORTABLE.md#передать-в-3d). [Контракт обмена 1.1.0](../schemas/exchange/1.1.0/README.md)

При обычной загрузке поле CSV вмещает до 131 072 символов. Ячейка XLSX вмещает до 32 767 единиц UTF-16. Некоторые символы занимают две единицы. Идентификатор записи справочника включает идентификатор самого справочника и код записи. Если поле слишком длинное, редактор укажет таблицу, строку и столбец и остановит выгрузку. Сохраните исходный код целиком. Если он не помещается в ячейку XLSX, уточните у получателя, поддерживает ли он CSV.

Перед сохранением откройте **«Отчёт о переносе правил»**. В нём перечислены передаваемые условия и выражения, документы для отдельной проверки и проверки, которые недоступны или требуют уточнения применимости. Сверьте у получателя, какие правила он применил.

Даже в полном снимке публикации часть проверок может быть недоступна получателю. В число проверок обозначений входят только маски для проверки. Если шаблон служит лишь для присвоения номера, его отсутствие среди проверок не считается потерей. Например, для подтверждения расхода насоса нужен сертификат. Одного числового значения недостаточно. Откройте полученный файл и сверьте редакцию, класс, атрибут, стадию и вид документа. Сверьте каждую недоступную маску по имени и классу. Формат Synapse 2.0.0 предназначен для отдельной тестовой копии и не поддерживается в EDWall-3D.

Если для значения требуется технический паспорт, сертификат или запись в реестре, выберите EDWall-3D 1.1.0. В публикации сохраняются тип свидетельства и критичность. Сам документ передайте и проверьте отдельно. Чтобы сверить требования, откройте выгруженный файл и выберите **«Опубликованный стандарт»**. Synapse 1.0.0, 2.0.0 и локальный архив на их основе не переносят эти требования. Редактор остановит такую выгрузку и укажет затронутые ячейки.

Для сравнения повторных выгрузок сверьте проект, редакцию, схему и настройки. Сопоставьте таблицы и строки по ключам, затем значения, ссылки и единицы. Сохраняйте коды вроде `001` как текст. В примере R2 для схемы 1.0.0 ожидается 21 класс и 66 требований. На стадии FEED расчётная температура насоса обязательна.

Метки времени в ZIP и свойства книги XLSX могут изменить SHA-256 при совпадении данных. Для проверки точной копии сохраните исходный файл и его контрольную сумму.

---

<details>
<summary>Исторические требования и сценарии приёмки, включая отложенный маршрут SQL</summary>

Этот раздел описывает проектные требования и контрольные примеры. Доступные форматы перечислены в таблице выше.

**Current scope · 16 December 2026.** [Ilya’s direction](ISM-PLAN.md) limits current standard export and receiver checks to Synapse in CSV and Excel. SQL is deferred. AVEVA compatibility and Workhub are excluded. Earlier requirements and results below retain their historical context.

**Extended exchange · 16 December 2026.** Ilya authorised development on a separate Synapse copy inside Soma. Keep the installed portal untouched. [Schema 2.0.0](../schemas/exchange/2.0.0/README.md) adds five tables for the lab. Version 1.0.0 remains the default. [Source acceptance](acceptance/synapse-2.md) covers both formats, restored server downloads and receiver restarts.

Приложение к [конституции 1.1](CONCEPT.md) · 15 декабря 2026 года

Здесь заданы требования к обмену и сценарии будущей приёмки. Таблицы и правила передачи значений определяет [схема 1.0.0](../schemas/exchange/1.0.0/README.md). Для первой реализации на [этапе 01](ENVIRONMENT.md) выбраны PostgreSQL 17 с клиентским загрузчиком и Synapse Desktop 2.1.0 для пробной передачи. [Готовность маршрутов](STATUS.md) проверяется отдельно.

### Черновик IDS для IFC4

Выгрузите опубликованную редакцию для EDWall-3D. В локальной копии исходного кода запустите программу Python. Она принимает все таблицы CSV в одной папке, исходный архив CSV или книгу XLSX. Сохраните полную выгрузку Standard для всех требований, которые не войдут в черновик. Черновик не подтверждает полное соответствие модели.

1. Выполните `python -B tools/ids_export.py Equipment.xlsx Selection --language ru`. В файле `Selection/Requirements.json` выберите стадию и полный идентификатор требования. Скопируйте `Selection/Mapping.json` в `Pump.json`. Сохраните идентификатор выгрузки. Укажите выбранную стадию в поле `stageId`.
2. В раздел `properties` добавьте соответствие для каждого выбранного требования. Ключом служит полный идентификатор требования. Пример значения для кода исполнения насоса — `{"entity":"IFCPUMP","propertySet":"TrainingSupply","baseName":"DesignCode","dataType":"IFCIDENTIFIER"}`. Согласуйте соответствие с владельцем модели. Проверка применяется ко всем экземплярам указанного типа IFC. Позиция с тем же кодом не заменяет оборудование.
3. Выполните `python -B tools/ids_export.py Equipment.xlsx Preview --mapping Pump.json --language ru`. Просмотрите включённые и пропущенные требования в `Preview/Review.txt` и `Preview/Inspection.json`. Если для выбранного требования нужен подтверждающий документ, тип значения не поддерживается или не задан источник, создание черновика блокируется. Исправьте выбор и укажите новую папку.
4. Выполните `python -B tools/ids_export.py Equipment.xlsx Draft --mapping Pump.json --reviewed SHA256 --language ru`. Замените `SHA256` контрольной суммой состава проверки из отчёта. Сохраните `Draft/Inspection-draft.ids` вместе с обоими отчётами. После изменения выгрузки или выбора нужен повторный просмотр. Существующие папки не перезаписываются.

Поддерживаются обязательные текстовые коды оборудования из закрытых списков для IFCPUMP, IFCVALVE и IFCELECTRICMOTOR в IFC4. Сохраняйте ведущие нули в кодах вроде `001`. Отдельно проверяйте единственность значения, источник, дисциплину, подтверждение, документы, обозначения, связи, физические величины и остальные стадии. Если в модели нет подходящих объектов, соответствие класса подтвердить нельзя. Перед применением нужна проверка по согласованной схеме IDS на независимом инструменте и модели.

## 1. Что выбирает инженер

Инженер выбирает проект, опубликованную редакцию, назначение (SQL или Synapse) и формат (CSV или XLSX). Перед сохранением он видит состав комплекта, число записей по таблицам, редакции зависимостей и ограничения получателя.

Полная выгрузка охватывает всю модель этой редакции, включая классы без правил тегирования, необязательные свойства, переопределения и используемые справочники. Все ссылки внутри модели разрешаются по данным комплекта. Пакет не требует доступа к исходной базе EDWall-Standard. Другие редакции выгружаются отдельно. Фактические реестры оборудования, учётные данные подключений и черновики в пакет не входят.

## 2. Одна схема для двух форматов

Каждая строка таблицы ниже перечисляет логические таблицы одной группы. Каждому имени соответствует отдельный файл `.csv` или одноимённый лист `.xlsx`. Состав таблиц определяется версией схемы обмена.

| Таблицы | Передаваемые сведения |
|---|---|
| `Manifest`, `Schema` | Проект, редакция стандарта, версия схемы, профиль назначения, опись таблиц и число записей данных. Для полей — тип, допустимость пустого значения, ключи и ссылки |
| `Sources`, `Layers`, `Overrides` | Версии исходных библиотек и зависимостей, уровни наследования, исходные и переопределённые значения, автор и основание отклонения |
| `Classes`, `Hierarchy`, `Relations` | Устойчивые идентификаторы, исходные коды, роли классов, состояние записи, родительские и допустимые межклассовые связи |
| `Attributes`, `Units`, `Lists`, `ListValues` | Определения, типы, форматы, диапазоны, единицы, перечни и допустимые коды |
| `Translations` | Названия и определения по языкам со ссылкой на исходную запись |
| `Stages`, `Disciplines`, `Requirements` | Действующие для класса и стадии требования по атрибутам, применимость, обязательность, ответственность, источник данных и ограничения для класса |
| `DocumentRequirements` | Требуемые классы документов, их привязка к классам объектов, стадиям и дисциплинам, условия предоставления |
| `Rules`, `Blocks`, `RuleBlocks` | Правила, общие блоки, источник каждого блока, порядок и повторные вхождения блока в маску |
| `ClassRules` | Класс с указанием роли, правило, источник назначения, итоговое регулярное выражение, диалект, режим сопоставления и регистр |
| `Mappings` | Сопоставления классов, полей, единиц и справочных значений с внешними системами и версиями их профилей |

Получатель читает действующие требования из `Requirements` и `ClassRules`. Таблицы наследования позволяют объяснить их происхождение. Для связи записей используются устойчивые идентификаторы. Совпадающие названия, совпадающие коды у разных ролей и положение строки в файле не определяют идентичность.

### Сохранность данных

- **CSV.** В одной папке лежат все файлы комплекта в UTF-8 с заголовками. В предлагаемой схеме разделитель — запятая. Поля с запятыми, кавычками или переносами строк заключаются в двойные кавычки, внутренние кавычки удваиваются.
- **XLSX.** Одна книга с заголовками на каждом листе. Коды, идентификаторы и регулярные выражения записываются как текст. Содержимое полей передаётся значениями без исполняемых формул.
- **Оба формата.** Загрузчик читает типы по схеме. Сохраняются ведущие нули, обратные слеши, регистр и различие между пустым значением, нулём и признаком «не определено». Состояния применимости передаются явными кодами. Пустая обязательная таблица присутствует с заголовком и нулём записей в описи. Если формат не вмещает данные, экспорт останавливается с указанием причины без обрезки значений.

## 3. Что должен делать получатель

**SQL.** Первым способом обмена предлагается файловая загрузка в связанные таблицы выбранной СУБД. Загрузчик проверяет опись, типы, ключи, ссылки и совместимость схемы до переключения активной редакции. Повторная загрузка одной редакции не создаёт дублей. Запрос по проекту, редакции, роли, классу и стадии возвращает требования и правила, включая сведения об их происхождении. Если выражения выполняет внешнее приложение, это явно отражается в результатах испытания.

**Synapse.** Пользователь выбирает комплект и проект, видит редакцию и подтверждает применение модели. В карточке объекта с известным классом должны быть различимы фактическое значение с его источником и требование стандарта для выбранной стадии. Для тега показывается результат сопоставления с выражением своего класса. Если класс неизвестен или неоднозначен, Synapse сообщает об этом. Импорт стандарта не меняет исходные значения, теги или связи с 3D. Загрузка и работа с моделью должны быть доступны локально.

Для обоих направлений при неполном комплекте, смешении редакций или несовместимой схеме прежняя активная редакция сохраняется. Отчёт указывает проблемные таблицы, записи и причины. Неподдерживаемое требование нельзя считать выполненным.

## 4. Как проверить результат

Взять условные классы и две редакции из [сценария тегирования](TAGGING.md). Добавить проектное требование «Номинальный расход» в м³/ч для насоса, необязательное на стадии FEED и обязательное на стадии РД. Добавить документ «Паспорт насоса» для стадии поставки и справочный код `001`. Это тестовые условия, выбранные для примера.

| Маршрут | Подтверждение приёмки |
|---|---|
| CSV → SQL | Загрузить комплект в пустую тестовую базу. Запросить насос на двух стадиях и увидеть разную обязательность расхода, единицу и источник правила |
| XLSX → SQL | Загрузить книгу в отдельную тестовую базу. Сравнить с CSV все таблицы по ключам и значениям, включая связи, паспорт насоса, код `001` и выражения |
| CSV → Synapse | На тестовом объекте переключить FEED и РД. Обязательность расхода меняется, фактические данные и связь с 3D сохраняются |
| XLSX → Synapse | Повторить проверку с книгой, сопоставить результат с CSV. Для насоса тег `1140-UP-001` соответствует R1, а `1140-EM-001` не соответствует этому классу |

Для каждого маршрута повторить загрузку R1, перейти на R2 и убедиться, что применилось требование пяти цифр. Затем проверить повторную выгрузку R1 и отказ при отсутствии таблицы `ClassRules`. Зафиксировать отдельно результаты чтения файлов, загрузки, применения требований и сохранности предыдущей редакции. Поддержка каждого маршрута подтверждается испытанием в соответствующей системе.

</details>
