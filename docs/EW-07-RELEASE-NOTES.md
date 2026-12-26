# EW-07 Standard — локальный кандидат к публикации на GitHub (НЕ опубликован)

> **Актуальный статус (26.12.2026, EW-08):** исторические заметки ниже относятся к EW-07. Текущий репозиторий подключён к приватному `origin` (`Kivian-hub/EDWall-Standard`, ветка `main`) как закрытый pre-release / training-structural candidate. В рамках EW-08 применены исправления UI/доступности/локализации/документации; тема по умолчанию — **Atlas Light**.

Дата: 25.12.2026. Run `157271f026fb46e3`. Статус: локальный production-candidate/hardening снимок, **не публикация, не product acceptance**. Accepted evidence EW-06 не изменялось.

## Что вошло по сравнению с публично выпущенным RC10 snapshot
- В source worktree было 28 dirty путей: 11 tracked modified и 17 untracked entries (25 файлов). Они приняты в локальный кандидат: E22 proposal/passport/R3 wire, CFIHOS 2.0 property mappings, E04 model requirement и ST-D2 depth tests.
- Server training-функции COL-03: Totals, текстовые Attachments, background Jobs totals; cancel API; соответствующие UI-кнопки/диалоги и RU-переводы; изменения access/http/service/download/package.
- `publish` snapshot (main `be2d9d2`, clean, old) — read-only comparison: 163 общих tracked файла равны, 44 различаются, 220 файлов только в source, 1 (`VERSION.txt`) только в publish. Канонический кандидат — source branch main; публичный старый snapshot не перезаписан и никуда не отправлен.

## Проверки (локально, без сети)
- `python -B tools/check.py` — 236 tests OK (см. EW-07 evidence logs; повтор на clean clone).
- `python -B tools/check_browser_scripts.py`; tracked whitespace check; package candidate build was independently verified in EW-06.
- CI `.github/workflows/check.yml`: read-only `permissions: contents: read`, no deploy/publish job, actions pinned; trigger targets main/tags plus pull_request/workflow_dispatch. Local CI-equivalent executed from clean local clone; GitHub-hosted runners not run (external).
- Secrets scan: локальный scan staged/tracked/history выполнен; результаты и ограничения — `.local/ew07` evidence.

## Известные ограничения и честные границы
- **Training-structural & production-candidate only.** Не заявляются product acceptance, публикация, hosted CI или внешняя независимая проверка.
- Portfolio: Portable входит как прежний baseline 65b38d09 без Server-only COL-03 UI; Server — ad73552-совместимый source snapshot. Это различимо в отчётах.
- Вложения — только UTF-8 текст (имя ≤120, ≤40000 B), добавляет/удаляет только editor. Фоновые задания только kind `totals`, in-process, non-resumable; после restart stale→error; список ≤100.
- CFIHOS Extended/RDL не входит в no-rdl пакет.
- Phone исключён владельцем; 390 — emulation; clean Windows покрыт Edge-only; опциональный `appearance=atlas` в EW-06 ATLAS не проверялся.
- Новый security-threat model/фузз/SBOM/offline vulnerability assessment являются EW-07 residual; отсутствие offline vuln DB означает not assessed, а не clean.
- Прежняя EW-06 запись содержала устаревшую фразу о pending E02/E04 recipient acceptance; по завершении EW-06 эти acceptance получены. Настоящая release note исправляет claim, не изменяя EW-06 artifacts.

## Команды / воспроизведение
Смотри `docs/EW-07-GITHUB-READINESS.md` (если есть) и `.local/ew07` evidence. Git: branch `main`, base commit `65b38d0`, local candidate tag `ew07-standard-candidate-20261225` (локально, не push).
