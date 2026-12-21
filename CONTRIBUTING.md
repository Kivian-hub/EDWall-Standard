# Contributing

Thanks for taking an interest in Tectum Standard.

## Local setup

Requirements: Git, Python 3.10+ (tested on 3.14), SQLite 3.37+ in `sqlite3`, and the dependencies in `requirements.txt`.

```powershell
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests/unit
git diff --check
```

## Ground rules

- Keep runtime code offline-first. Do not add external CDN scripts, fonts, or network calls.
- Keep `src/server/index.html` free of inline `style="..."` attributes so the Content Security Policy stays strict.
- Add Russian translations to `src/ru_ui.py` for every new `[[t:...]]` string in `src/server/`. Avoid `'`, `"`, `\`, `<`, `>`, and newlines inside translated literals.
- Do not commit proprietary CFIHOS Extended data, real project databases, local credentials, or build artifacts.
- Keep changes focused and include unit tests under `tests/unit/` for new behavior.

## Pull requests

1. Branch from `main`.
2. Run `python -B -m unittest discover -s tests/unit` and `git diff --check`.
3. Fill in the PR template with what changed, how it was tested, and any impact on existing revisions or exchange schemas.
