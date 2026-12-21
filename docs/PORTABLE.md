# Tectum Standard Portable

Open the distributed HTML file directly from disk in Microsoft Edge or Google Chrome. Choose **Open or create a project folder** and grant read and write access. Choose an empty folder for a new workspace and then use **New model**. Portable keeps the Standard interface and the existing engineering model, revision workflow, and Synapse CSV/XLSX exports. Review and approval in this edition are local actions performed by the same operator.

Keep the whole project folder when transferring it. Each model is stored in its original ID-named .soma.sqlite file. The .tectum-portable.sqlite file holds local workspaces and checkouts so an unfinished change set survives closing the browser. A copy of a committed project file can be opened in Desktop. Close the folder before copying it or editing it with another application.

Portable holds an exclusive write lock in the browser profile. Use one browser profile at a time for each project folder. Each save checks the file versions on disk. If a previously started save was interrupted, reopening the folder completes it when the files still match the recorded before or after states. Keep the .tectum-portable.pending.json file when recovery reports a conflict. It contains the staged save.

## Offline build

Build from a Standard checkout with the pinned local Pyodide input and the pure-Python packages from requirements.txt installed in the project’s local package directory.

    python -B tools/build_portable.py --pyodide PATH_TO_PINNED_RUNTIME --third-party-notices THIRD-PARTY-NOTICES.txt --output "Tectum Standard Portable.html"

The output embeds the worker, Python runtime, engineering code, schemas, UI, and export libraries. Folder access requires the browser to support exclusive writable file handles. The artefact is designed for the local file URL and does not look up remote libraries at runtime.
