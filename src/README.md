# Source Code Layout

All application editions (`Portable HTML`, `Server`, and `Desktop`) share the same Python domain core and SQLite storage format.

| Directory / File | Responsibility |
| --- | --- |
| `model/` | Domain model: classes, inheritance layers, physical units, tagging masks, relationships, graph projection, validation, and profiles |
| `adapters/` | SQLite project store, revision snapshots, backup/transfer, class catalog, and RDL import adapters |
| `exchange/` | Exchange schema contract (`1.0.0` / `2.0.0` / `3.0.0`), CSV/XLSX readers and writers, package viewer, and Synapse mapping |
| `server/` | Local HTTP server with optional HTTPS for team access on a private LAN, access control, service layer, and the bilingual web UI (`index.html`, `style.css`, JS modules) |
| `portable/` | Browser worker engine (Pyodide), File System Access folder wrapper, and Desktop history import |
| `ui/` | Native PySide6 Desktop workspace and standard editor |
| `demo.py` | Synthetic sample projects including the built-in `DEMO-01` unit |
| `i18n.py` | Thread/context-local language selection (`en` / `ru`) |
| `ru_ui.py` | Russian UI translation catalog |

Model evaluation, validation rules, and exchange assembly do not depend on the UI framework, browser, or database backend. All editions read and write the same `.soma.sqlite` project files.
