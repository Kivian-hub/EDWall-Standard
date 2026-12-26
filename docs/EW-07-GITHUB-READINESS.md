# EW-07 GitHub readiness — Standard

> **Актуальный статус (26.12.2026, EW-08):** исторический снимок ниже относится к EW-07 (когда у source ещё не было `origin`). Сейчас репозиторий настроен на приватный `origin` (`Kivian-hub/EDWall-Standard`, ветка `main`) как закрытый pre-release / training-structural candidate; push и публичный выпуск не выполнялись.

Статус: локальный кандидат к публикации; **не опубликован, не push, не product acceptance**.

## Канонический вход и Git
- Source: `codex/release-1.3` base `65b38d0`, worktree dirty28 (11 tracked modified + 17 untracked entries / 25 files). They are committed to local `main` candidate; tag `ew07-standard-candidate-20261225`. Source has no remote.
- Old `publish` snapshot: branch `main` `be2d9d2` (22.12.2026), clean, has GitHub origin but was read only; it is not the canonical candidate. Comparison: 163 shared tracked files equal, 44 differ, 220 only source, 1 only publish (`VERSION.txt`). Full snapshot comparison in `.local/ew07` evidence.
- No fetch/push/publish/remote write; no external network used.
- Dirty28 accepted only after local review; `.local`, artifacts and synthetic fixtures outside tracked evidence are excluded as before.

## Repository files
- `README.md` — top-level unpublished-candidate caveat; language links preserved.
- `LICENSE` Apache-2.0 + `NOTICE` + third-party notices retained.
- `.gitignore`, `.gitattributes`, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, SUPPORT present.
- `.github/workflows/check.yml` — read-only CI: top-level `permissions: contents: read`, checkout `persist-credentials:false`, pinned actions, no deploy/release job. Triggers: push main/tags, pull_request, workflow_dispatch. Hosted Actions were not run.
- `CHANGELOG.md` + `docs/EW-07-RELEASE-NOTES.md` — candidate changes and exact limits; README's old public RC10 links refer to the published release only.

## Local CI-equivalent (no network)
Run from a clean local clone of the candidate commit with the project's offline Python cache; GitHub-hosted runners are not claimed:
```sh
python -B tools/check.py
python -B tools/check_browser_scripts.py
git -c core.whitespace=cr-at-eol show --check --oneline HEAD
```
Detailed command logs/exit codes and secret-scan results are in the EW-07 evidence.
