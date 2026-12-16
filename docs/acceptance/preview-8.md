# Local preview.8 verification

16 December 2026 · Git `e7b3a58b3e` · Windows 11 x64, Python 3.14.7, PyInstaller 6.22.3, Chromium 159.0.8154.6. Partial acceptance for [I04–I08](I01-I09.md), [I10–I12](I10-I12.md) and [I33](I33.md). Release gates 40–42 remain open. All station data was synthetic. Local CFIHOS Extended 2.0.0 provided the reference library.

| Evidence under .local/tmp | Outcome |
|---|---|
| ISM-2z3n7njb, Студия-w02vml06 | 77 unit tests passed before building. Browser checks covered manual editing, matrix, masks, linked properties, reference immutability, inheritance, independent copies and reopening. |
| launch-r7pdywu6 | SomaStart launched twice with a separate test database. Chrome rendered the reference and the synthetic project. Authentication and shutdown passed. |
| ISM-lxaa73d4 | Server archive passed search, timeout, favourites, narrow layout, read-only access and the mixed Excel and CSV queue. The imported PUMP assignment survived refresh. |
| Roles-w1i56wvd | The packaged CLI assigned four roles. In Chromium, Author created P100 and P101, then undid P101. Reader saw only accepted data. Creator changed shortcuts. Administrator added a group member and archived the other user's work before unlocking. |
| CFIHOS-EXE-115hzyjx | Preview and save covered 2,009 reference classes plus 8 project classes and 1,388 reference attributes plus 317 project attributes. Restart and origin IDs verified. |
| Сервер-zuawp8ca | Desktop transfer, server restore, concurrent edits, return, approval, publication of R3 and 12 HTTP exports passed. First run Сервер-nnj6tmud read a hidden, stale input during refresh. The browser test now waits for the project to be visible before asserting the same expected value. The server archive was unchanged. |

## Exchange 1.0.0

Each route used the original R1 and R2 publications of the synthetic station, plus repeated R1. Files were independently checked against 22 expected tables. The new ISM tables were excluded from these legacy route tests. AVEVA import, the expanded exchange contract and production deployment remain unverified.

| Route | Read | Load | Apply |
|---|---|---|---|
| CSV to PostgreSQL 17.12 | Tables matched | Isolated DB, both revisions | FEED optional, detailed design required, flow in m³/h, documents and four to five digit rule change |
| XLSX to PostgreSQL 17.12 | Sheets matched | Second DB, equal to CSV | Same stage, document, unit and rule results |
| CSV to Synapse | Tables matched | Separate project, two history records | R1 and R2 cards tested, geometry unchanged |
| XLSX to Synapse | Sheets matched | Separate project, two history records | R1 and R2 cards tested, geometry unchanged |

Missing ClassRules, unknown schema, duplicate keys and broken references were rejected. For reproduction use the [previous commands](I01-I09.md) with the paths below and also run `python -B -m tests.integration.management $zip` with the same local environment.

## Artifacts

- `artifacts/start/e7b3a58b3e/SomaStart.exe` SHA-256 `11a24c9d33df0719361308ed4e5f92cd728c51b801c947d70350338b6571b798`.
- `artifacts/server/e7b3a58b3e/SomaServer-1.0.0-preview.8-win64.zip` SHA-256 `be7f94d9239dd28c843e4105834075fd3652841f697ec99496c29d7c1951faed`.
- Root SomaStart.exe still matches the preview.7 backup. Both previews start in Russian. The next build must default to English with Russian available from Settings.
