# EDWall-Standard Portable

[Download Portable (ZIP)](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip) · [Первый запуск](#первый-запуск) · [Help](../SUPPORT.md)

Extract the archive and open **EDWall-Standard Portable.html** in Microsoft Edge or Google Chrome. No installer or Python is needed.

## Try the guided sample

Choose **Try a sample without a folder** to explore the [pump example](../README.md#quickstart) and compare its two published revisions. This mode needs no folder access. The toolbar identifies the temporary sample. Desktop history import is unavailable. Closing the sample or reloading the page discards all changes, including edits saved inside the temporary model. You can cancel the close prompt to keep working. After declining a folder permission request, you can still start a sample.

## Work with a saved project

Choose **Open or create a project folder** and grant read and write access. In an empty folder, choose **New model** to start your own project or **Sample model** for the pump example. Review and approval in this edition are performed by the same person. Firefox and Safari do not support the required folder access.

Choose **Totals** to see how many classes, attributes and requirements the model contains. To keep the result for later, choose **Background jobs → Run totals job**. Leave the project open until the calculation finishes.

In **Attachments**, type a note or open a UTF-8 `.txt` file of up to 40,000 bytes. Check the name and text, then choose **Add attachment**. Select its name to read it or save a text copy. Notes and calculation history stay in the project folder. They are excluded from CSV and Excel exports and disappear when you close a temporary sample.

## Первый запуск

Распакуйте архив и откройте **EDWall-Standard Portable.html** в Microsoft Edge или Google Chrome. В списке **Language** выберите **Русский**.

- **«Открыть пример без папки»** позволяет [пройти пример с насосом](../README.md#russian) без доступа к папке проекта. Выгрузки останутся у вас. Изменения в самом примере исчезнут после закрытия или обновления страницы.
- **«Открыть или создать папку проекта»** подходит для постоянной работы. Разрешите чтение и запись, затем в пустой папке выберите **«Новая модель»** или **«Пример модели»**. Перед переносом закройте проект и скопируйте папку целиком. [Как восстановить данные](../SUPPORT.md#russian)

В разделе **«Итоги»** можно узнать, сколько в модели классов, атрибутов и требований. Чтобы сохранить результат, выберите **«Фоновые задания» → «Рассчитать итоги в фоне»**. Дождитесь завершения расчёта, прежде чем закрывать проект.

В разделе **«Вложения»** введите заметку или откройте файл `.txt` в кодировке UTF-8 размером до 40 000 байт. Проверьте имя и текст, затем нажмите **«Добавить вложение»**. Нажмите на имя заметки, чтобы прочитать её или сохранить копию. Заметки и история расчётов хранятся в папке проекта. Они не попадают в выгрузки CSV и Excel. Если вы открыли пример без папки, при закрытии они исчезнут.

## Choose your workspace

Before opening a folder, select **Atlas** or **EIMS**, your language and **System**, **Light** or **Dark**. The initial selection is Atlas with system colors. A saved color choice is retained. Older Classic settings fall back to Atlas. Switch interface and theme in the editor toolbar without reloading the project. Save changes before changing language, which reloads the editor. If browser storage is unavailable, changes remain effective for this opening.

In a narrow window, use **Folder actions** to close the folder or import history. **Sample actions** closes a temporary sample. **Project actions** includes file and sample commands. **More** reveals revision and validation controls. Use the lower tabs for the model, explorer and properties. Properties is disabled for sections without an inspector. Saved projects require a browser that supports writable folders.

## Find a property and compare changes

In a narrow window, open **Model sections** beside the project title to reach the matrix, reference library, revisions and export. Use **Last column** or **First column** above a wide table. Select a property, then return to **Model** to continue at that property. The CFIHOS section explains what to do if a licensed library is unavailable.

In the matrix, select a project stage and expand **Preview applicability**. Choose an attribute and paste tab-separated object, class code, value and unit columns. Repeat an object for multiple values. Use **Preview**, then **Keep for comparison**. Edit the sample and preview again to see each previous result. An object is matched by its identifier and class code. Switching attribute, stage or view clears this temporary comparison.

Open **Revision comparison** to compare the two selected revisions. **Name history** lists intermediate renames in order, including a change back to an earlier name. The export inventory shows which checks can run and which need further review at the receiver. A local approval in Portable records an operator decision. A separate reviewer uses a different account in Server.

## Open from Hub

A launch link such as `EDWall-Standard%20Portable.html?lang=ru&theme=dark&ui=eims` sets preferences for this opening. Use `lang=en` or `lang=ru`, `ui=atlas` or `ui=eims`, and `theme=light`, `theme=dark` or `theme=auto`. Missing, repeated or unknown options leave that preference unchanged. Opening the file normally uses your saved choices. Select a different language, interface or theme in the application to keep it. The link cannot select a project folder or grant access.

### Check a published requirement

From an EDWall search result, open the linked Standard requirement. Select the original project folder for reading, then the original CSV used in Audit. If the browser blocked the new tab, save the Standard reference in EDWall. Choose **Open a reference from EDWall** on the Standard start page, then select the saved reference and the original review file exported by Audit. Continue with the project folder and CSV.

Check the publication, class, attribute and stage against the source row. The equipment and document come from Audit. Only the published rule comes from Standard. The current draft stays closed. **Back to EDWall** or **Escape** returns to a linked search. A saved reference opens independently. If the source or permissions change, close the message and reopen the reference with the original files.

This viewer accepts the standard Audit layout with a UTF-8 CSV up to 32 MiB, a saved reference up to 64 KiB, an Audit review up to 128 MiB and a project database up to 128 MiB. Use the original applications for other files. Choose trusted copies of the project and review separately. Checksums detect differences and do not identify a sender.

### Review a message for support

If a project folder, temporary sample or linked requirement fails to open, choose **Review details for support** below the message. Check the product version, reference number, time in UTC, action and reason. **Save text file** downloads exactly this text. You can also print the open preview. The note excludes file and account names, paths, project values and attachments. Standard sends nothing and creates no ticket. Keep the saved text if you need to refer to this attempt later. Closing a reference or starting another attempt clears the preview.

### Проверить опубликованное требование

В результатах поиска EDWall откройте требование Standard. Выберите исходную папку проекта для чтения и исходный CSV из Audit. Если браузер заблокировал вкладку, сохраните ссылку на Standard в EDWall. На начальной странице Standard нажмите **Открыть ссылку из EDWall**. Выберите сохранённую ссылку и исходный файл сверки, выгруженный из Audit. Затем выберите папку проекта и CSV.

Сверьте публикацию, класс, атрибут и стадию с исходной строкой. Данные оборудования и документа взяты из Audit. Опубликованное требование взято из Standard. Черновик остаётся закрытым. **Назад в EDWall** или **Escape** возвращает к поиску при прямом переходе. Сохранённая ссылка открывается отдельно. При смене прав или источника закройте сообщение и повторите переход с исходными файлами.

Для просмотра нужен стандартный шаблон Audit. Пределы составляют 32 МиБ для CSV в кодировке UTF-8, 64 КиБ для ссылки, 128 МиБ для сверки Audit и 128 МиБ для базы проекта. Другие файлы открывайте в исходных приложениях. Выбирайте доверенные копии проекта и сверки отдельно. Контрольная сумма выявляет различия в файлах. Личность отправителя она не подтверждает.

## Send to 3D

The direct transfer includes the active interface, language and resolved color scheme. Use compatible, verified copies of both Portable apps, opened directly from disk. In the suite, keep the supplied `Apps/Standard` and `Apps/3D` layout. For a standalone pair, put `EDWall-3D.html` beside `EDWall-Standard Portable.html`. Keep this location under your control. A browser cannot authenticate a local HTML file by its name.

1. In **Export**, choose a published revision (for example R2) and **EDWall-3D**. **Complete model · 1.1.0** is selected automatically.
2. Click **Check inventory**. Review the tables and sources. **Send to 3D** transfers the full publication, including its 23 tables and class masks. Search filters do not restrict this export.
3. Allow the new local tab to open. Keep Standard open on that selection until 3D checks the workbook. Standard displays the revision and SHA-256 on receipt.
4. Check the preview in 3D and decide whether to apply it. A receipt confirms the preview only. If confirmation is missing, inspect the receiving tab before retrying.

The button is available in Portable after the inventory check. Transfer uses the same XLSX producer as the workbook download. The browser sends the bytes over a dedicated channel to the opened tab. Project data stays out of the URL and no workbook download is required. The limit is 32 MiB per workbook. CSV and XLSX downloads remain available for other workflows.

## Передать в 3D

Используйте проверенные локальные копии. Сохраните расположение приложений в комплекте или положите `EDWall-3D.html` рядом с `EDWall-Standard Portable.html`. В разделе **Выгрузить** выберите публикацию и **EDWall-3D**. Схема **1.1.0** выбирается автоматически. Нажмите **Проверить состав**, затем **Передать в 3D**. Разрешите открытие новой вкладки.

Передаются все 23 таблицы публикации, включая маски классов. До получения квитанции оставьте вкладку Standard открытой и не меняйте выбор. Проверьте предварительный просмотр в 3D и отдельно решите, применять ли публикацию. Если подтверждения нет, проверьте окно 3D до повторной отправки. Для прямой передачи размер книги ограничен 32 МиБ.

## Guided sample

Use **Sample model** to create or reopen the example in your folder. Follow the guide above the class card to check the pump tag, compare published revisions, and prepare the R2 inventory. With **Basic format** and **Standard exchange · 1.0.0** selected, choose **XLSX** or **CSV in ZIP**. The sample downloads as `Standard-R2-1.0.0.xlsx` or `Standard-R2-1.0.0.zip`. Close the guide at any time to explore on your own.

## Preview requirements in the matrix

In Portable or Server, select **Matrix**, a project stage and **Preview applicability**. Choose an attribute. Paste up to 200 tab-separated lines from a spreadsheet, without a header. Include the object identifier, exact class code, value and unit symbol. To check applicability before receiving values, supply only the first two columns. Repeated rows for the same identifier and class count as multiple occurrences. Keep object identifiers unique across sites in one sample.

A sample can contain up to 32,768 characters including tabs and line breaks. If it is too long, the editor keeps the pasted text and leaves the result empty. Split the sample at an object boundary. Keep every occurrence of a given object together so the occurrence count stays accurate.

Для проверки применимости вставьте до 200 строк и 32 768 символов, включая знаки табуляции и переносы строк. Если превышен предел, редактор сохранит вставленный текст в поле и оставит результат пустым. Разделите выборку по объектам. Оставьте все строки одного объекта вместе, чтобы правильно проверить число значений.

For the synthetic model, select **FEED** and **FLOW** and paste these three rows.

```text
P-001	PUMP	120	м³/ч
P-002	PUMP
P-003	UNKNOWN
```

The first value passes the configured range and unit check. The second is missing. The third cannot be evaluated. The first two objects are in scope. An explicit exclusion, an unknown requirement, an absent optional value and an empty selection have separate results. Duplicate class codes are ambiguous. Each row names the class that owns its rule.

The preview uses the project stage, matrix inheritance, assigned source, allowed units and available occurrence constraints. References and externally resolved measures need separate checks. Server sends the sample to the current project service. Portable evaluates the sample in its local worker. The preview does not update the standard, store the sample in project history, approve a delivery or change any export profile.

## Specify supporting records

Edit one matrix cell for the selected class, attribute and stage. Set **Evidence type** to **Data sheet**, **Certificate** or **Register entry**. The default criticality is blocking for a required value and advisory for an optional value. You may make supporting records for an optional value blocking. Required values always need blocking evidence when a record is specified. To remove a record requirement, choose **Not specified** and give a reason for the change. Check the source class and preview the affected objects before saving.

For example, a flow of 120 м³/ч can pass the range check while you still need to review the pump certificate. Check the [rule transfer report](EXPORT.md) before choosing an export format.

### Как указать подтверждающие документы

Откройте ячейку матрицы для нужного класса, атрибута и стадии. В поле **«Тип свидетельства»** выберите технический паспорт, сертификат или запись в реестре. В режиме **«По обязательности»** отсутствие подтверждения блокирует обязательное значение. Для необязательного значения вы можете выбрать рекомендацию или блокировку. Чтобы снять требование к документу, очистите выбор и укажите основание. Перед сохранением проверьте, от какого класса унаследовано требование и к каким объектам оно относится.

Например, расход 120 м³/ч попадает в допустимый диапазон. Если для насоса нужен сертификат, проверьте его отдельно. Перед выгрузкой откройте [отчёт о переносе правил](EXPORT.md#russian).

## Commands and import

Use **Search and commands** or Ctrl+K to find model sections and the actions available for the current project. **Import definitions** in the header opens the Excel and CSV import preview. **Open file** lets you inspect an exchange package. Open **Network** from a class card to inspect the relationship graph in a separate window. Use the mouse wheel over the graph or the **+** and **−** buttons to change its scale. **Zoom to fit** returns to the overview after zooming. The **Schema** tab is the class relationship view within the editor.

## Attribute edits

Before leaving an attribute, choose **Check changes** and **Save changes**. Pending fields are marked with a dot in the attribute list. **Go to unsaved attribute** takes you back to them. **Save now** and **Check in** stay available as you scroll through the model. They wait until you confirm all pending edits. Unconfirmed fields only live in the current session. To discard them, choose **Refresh** and confirm.

## Project files

Keep the whole project folder when transferring it. Each model is stored in its original ID-named .soma.sqlite file. The .tectum-portable.sqlite file holds local workspaces and checkouts so an unfinished change set survives closing the browser. A copy of a committed project file can be opened in Desktop. Close the folder before copying it or editing it with another application.

## Move from Desktop

Check in any Desktop edits you want to move and close Desktop. Copy the ID-named `.soma.sqlite` files from Desktop's `.local/projects` into a separate Portable project folder. Open that folder in Portable, choose **Import Desktop history**, then select Desktop's `.local/standard-editor` folder containing `access.sqlite`. Portable reads the catalogue file locally and saves release numbers and operation history for matching projects alongside the existing decisions and model changes. Use **Revisions** to check the original authors, timestamps and notes. Repeat the import if needed after copying another project.

Keep Desktop's full workspace backup for private checkouts and archived drafts. The import reads the release and operation records and uses Portable's own local identities and permissions.

Portable holds an exclusive write lock in the browser profile. Use one browser profile at a time for each project folder. Each save checks the file versions on disk. If a previously started save was interrupted, reopening the folder completes it when the files still match the recorded before or after states. Keep the .tectum-portable.pending.json file when recovery reports a conflict. It contains the staged save.

## More help

- [Folder permissions, interrupted saves and recovery](../SUPPORT.md#portable)
- [Compare two exports](EXPORT.md#compare-exports)
- [Справка на русском](../SUPPORT.md#russian)

## Offline build

Follow the [Portable build instructions](../BUILD-FROM-SOURCE.md#portable-html) for the pinned runtime, notices, packages and offline commands. The resulting HTML embeds the worker, the Python runtime, the model, schemas, user interface and export libraries. It loads directly from disk.
