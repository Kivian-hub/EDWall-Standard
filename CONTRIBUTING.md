# Contributing to EDWall-Standard

For usage questions, start with [Help and FAQ](SUPPORT.md). For a vulnerability, use [private reporting](SECURITY.md).

## Local setup

Use Git, 64-bit Python 3.14 with SQLite 3.37 or later and **Node.js on PATH**. CI runs unit tests, including JavaScript checks in Node.js 24, on Windows and Ubuntu. The separate Windows browser check uses Playwright to run the packaged Server in Edge. People using the released HTML need only a supported browser.

From a clean checkout, create an isolated Python environment and activate it. In PowerShell on Windows run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

In a Linux shell run

```sh
python3.14 -m venv .venv
. .venv/bin/activate
```

Confirm both runtimes, install the pinned [dependencies](requirements.txt) and run the checks from the repository root.

```sh
python --version
python -c "import sqlite3; print(sqlite3.sqlite_version)"
node --version
python -m pip install -r requirements.txt
python -B tools/check_links.py
python -B -m unittest discover -s tests/unit
git diff --check
```

**Expect zero failures and zero skips.** A missing `node` means the JavaScript checks for attribute edits, inheritance and tag patterns cannot run. Install Node.js 24, reopen the shell and check `node --version` before rerunning. A Python-only subset is insufficient for a pull request.

The Windows packaging check builds Server, then tests the editor through loopback using synthetic data in a fresh directory. It exercises EN/RU, keyboard focus, dark contrast, import and check-in at 1366 px and 390 px. See the Windows packaging job for the exact commands and dependencies.

For a quick manual check, generate a synthetic project in a fresh folder.

```sh
python -B tools/create_demo.py --output .local/demo-standard
```

Open the folder in Portable and compare the pump in R1 and R2 using the [sample results](README.md#sample-results). Use a new empty folder for another test.

## Ground rules

- Keep Portable usable offline and Server usable on a private network without internet access. Keep scripts and fonts local. Do not add calls to external services.
- Keep `src/server/index.html` free of inline `style="..."` attributes so the Content Security Policy stays strict.
- Add Russian translations to `src/ru_ui.py` for every new `[[t:...]]` string in `src/server/`. Avoid `'`, `"`, `\`, `<`, `>`, and newlines inside translated literals.
- Do not commit proprietary CFIHOS Extended data, real project databases, local credentials, or build artifacts.
- Keep changes focused and include unit tests under `tests/unit/` for new behavior.

## Pull requests

1. Branch from `main`. Keep each pull request focused on a single change.
2. Run the checks above. Include the test count, affected editions and steps to reproduce the result with synthetic data.
3. Document any impact on existing revisions, exchange schemas and rollback. Include both UI languages for visible changes.
