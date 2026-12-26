# EDWall-Standard Portable

Open the distributed HTML file directly from disk in Microsoft Edge or Google Chrome (Chromium browsers with File System Access writable handles. Firefox and Safari are not supported). Choose **Open or create a project folder** and grant read and write access. Choose an empty folder for a new workspace and then use **New model** — or click **Sample model** (also available via `Ctrl+K`) to load a rich synthetic project (`DEMO-01`) with published `R1` and `R2` revisions immediately. Portable keeps the Standard interface (with **Light / Dark / System** themes under **Settings** and a `Ctrl+K` command palette) and the existing engineering model, revision workflow, and Synapse CSV/XLSX exports. Review and approval in this edition are local actions performed by the same operator.

## Open from Hub

A launch link such as `EDWall-Standard%20Portable.html?lang=ru&theme=dark` sets the language and theme for this opening. Supported values are `en` or `ru` and `light` or `dark`. Missing, repeated or unknown options leave that preference unchanged. Opening the file normally uses your saved choices. Select a different language or theme in the application to keep it. The link cannot select a project folder or grant access.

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
