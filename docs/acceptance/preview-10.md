# Local preview.10

16 December 2026 · Windows 11 x64, Python 3.14.7, PyInstaller 6.22.3 and Chromium 159.0.8154.6. Synthetic fixtures and a local reference library. No external distribution or production deployment. Scope and unresolved requirements are in [I13](I13.md) and [I14–I16](I14-I16.md).

## Reproduction

From a clean 14570d8ad8 with the local CFIHOS library, run the build scripts under the Desktop interpreter with `-B` and `--local-cfihos`. Keep temporary files inside Soma. Run `tests.integration.launch` against the EXE, then `tests.integration.composition`, `languages`, `management`, `ism`, `reference` and `server` against the ZIP as Python modules in tests.integration.

- 86 tests passed. The first build from 5785ee201e is superseded due to CSV header quoting. In the corrected package, Chromium downloaded the CSV. DictReader found every project and source ID and the FLOW result. An English author committed the synthetic composition. After a real server restart a Russian reader verified its flag and five classes, had no Apply command and compared equivalent CSV and Excel packages. Bytes of all source files matched. Evidence under `.local/tmp/composition-9ayu8ua2`.
- Two independent launcher processes passed Chrome DOM, invalid credential rejection and shutdown checks in launch-sjk1dklj. The browser switched both ways between English and Russian across process restarts in languages-josrnldq. Project generation, history, catalogue and model were unchanged. Release 1.0.0 was attached to an immutable publication.

- Four capacities, group rights, private edits, archives, undo and recovery passed in Roles-5r7yprsq. The mixed queue, independent file view, copies, diagnostics, favourites and narrow browser layout passed in ISM-bq8csqml. CFIHOS-EXE-2uutmavx verified 2,009 + 8 classes and 1,388 + 317 attributes across restart.
- Сервер-8w53zkfr passed Desktop transfer, restore, conflict, return, R3 publication and 12 HTTP exports before and after restore. All paths refer to .local/tmp. Missing ClassRules, unknown schema, duplicates and broken references failed as expected.
- Accepted for local preview only. The previous launcher matched its backup before replacement. The root SomaStart.exe hash matches the tested executable. Native launcher menu interaction, clean Windows installation, gates 40–42 and AVEVA import remain unverified.

## Exchange regression on schema 1.0.0

| Route | Read | Load | Apply |
|---|---|---|---|
| CSV → PostgreSQL 17.12 | 22 tables | Separate database, R1/R2 and repeat R1 | Queries returned optional FEED and required detailed design, unit and passport. Client checked four then five digits |
| Excel → PostgreSQL 17.12 | 22 sheets | Second database, same rows | Same field and expression outcomes |
| CSV → Synapse 2.2.0-beta.1 | 22 tables | Isolated project, R1/R2 and repeat R1 | Cards matched after restart. Geometry unchanged |
| Excel → Synapse 2.2.0-beta.1 | 22 sheets | Isolated project, same publications | Card checks passed with unchanged geometry |

The Synapse bundle was index-DDIcI49n.js. These tests used the legacy synthetic station. Exchange of extended definitions including compositions is pending I34–I42.

## Local SHA-256

- artifacts/start/14570d8ad8/SomaStart.exe · 346641e8d6ca7972bd20d88627ac1c9cfbc7a532f8d078129f10633a3d5df5da
- artifacts/server/14570d8ad8/SomaServer-1.0.0-preview.10-win64.zip · f63b25c93cd47a7e48f00f8a0e3ccfb63ee94e59677ad1d8d4510c08ef45bb0f
- Previous launcher at artifacts/start/cf5e2c28de/SomaStart.exe · 6e0c22fc0d7d2503991e20bb0825d6b7c5312a3d56a46c29ddea950daf13902f
