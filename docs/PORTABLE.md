# EDWall-Standard Portable

Open the distributed HTML file directly from disk in Microsoft Edge or Google Chrome (Chromium browsers with File System Access writable handles. Firefox and Safari are not supported). Choose **Open or create a project folder** and grant read and write access. Choose an empty folder for a new workspace and then use **New model** — or click **Sample model** (also available via `Ctrl+K`) to load a rich synthetic project (`DEMO-01`) with published `R1` and `R2` revisions immediately. Portable keeps the Standard interface (with **Light / Dark / System** themes under **Settings** and a `Ctrl+K` command palette) and the existing engineering model, revision workflow, and Synapse CSV/XLSX exports. Review and approval in this edition are local actions performed by the same operator.

## Choose your workspace

Before opening a folder, select **Atlas** or **EIMS**, your language and **System**, **Light** or **Dark**. The initial selection is Atlas with system colors. A saved color choice is retained. Older Classic settings fall back to Atlas. Switch interface and theme in the editor toolbar without reloading the project. Save changes before changing language, which reloads the editor. If browser storage is unavailable, changes remain effective for this opening.

In a narrow window, use **Folder actions** to close the folder or import history. **Project actions** includes file and sample commands. **More** reveals revision and validation controls. Use the lower tabs for the model, explorer and properties. Properties is disabled for sections without an inspector. The compact layout does not remove the writable-folder browser requirement.

## Open from Hub

A launch link such as `EDWall-Standard%20Portable.html?lang=ru&theme=dark&ui=eims` sets preferences for this opening. Use `lang=en` or `lang=ru`, `ui=atlas` or `ui=eims`, and `theme=light`, `theme=dark` or `theme=auto`. Missing, repeated or unknown options leave that preference unchanged. Opening the file normally uses your saved choices. Select a different language, interface or theme in the application to keep it. The link cannot select a project folder or grant access.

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

Use **Sample model** to create or reopen the example in your folder. Follow the guide above the class card to check the pump tag, compare published revisions, and prepare the R2 inventory. Choose XLSX or CSV in ZIP to save the Synapse export. Close the guide at any time to explore on your own.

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
