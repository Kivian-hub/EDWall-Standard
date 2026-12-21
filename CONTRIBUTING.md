# Contributing

Thanks for taking an interest in Tectum Standard.

## Local setup

Requirements: Git, Python 3.14 (tested on 3.14), SQLite 3.37+ in `sqlite3`, and the dependencies in `requirements.txt`.

```powershell
python -m pip install -r requirements.txt
python -B tools/check.py
git diff --check
```

`tools/check.py` verifies tracked links, markdown table formatting, `.gitignore` rules, roadmap dependencies, tagging regex fixtures, and the full unit test suite.

## Ground rules

- Keep Portable usable offline and Server usable on a private network without internet access. Keep scripts and fonts local. Do not add calls to external services.
- Keep `src/server/index.html` free of inline `style="..."` attributes so the Content Security Policy stays strict.
- Add Russian translations to `src/ru_ui.py` for every new `[[t:...]]` string in `src/server/`. Avoid `'`, `"`, `\`, `<`, `>`, and newlines inside translated literals.
- Do not commit proprietary CFIHOS Extended data, real project databases, local credentials, or build artifacts.
- Keep changes focused and include unit tests under `tests/unit/` for new behavior.

## Pull requests

1. Branch from `main`.
2. Run `python -B tools/check.py` and `git diff --check`.
3. Fill in the PR template with what changed, how it was tested, and any impact on existing revisions or exchange schemas.
