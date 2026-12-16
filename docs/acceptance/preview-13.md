# Local preview.13

16 December 2026 · clean ae0ff76b5b · Windows 11 x64, Python 3.14.7, PyInstaller 6.22.3, Chromium 159.0.8154.6. Verified for local testing with synthetic projects. No publication. [Functional coverage and limits](I24-I26.md).

## Reproduction

Run `python -B tools/check.py` (93 tests). Build tools/build_start.py and tools/server_candidate.py using .local/desktop-env/Scripts/python.exe -B and --local-cfihos. Run `python -B -m tests.integration.NAME` with the EXE for launch and the server ZIP for the other modules. Paths below are relative to .local/tmp.

| Module | Evidence | Observed result |
|---|---|---|
| launch | launch-s7w0h81o | Two isolated processes authenticated, opened the project and shut down |
| registers | registers-jp3kn_yu | English author and Russian reader across restart. Graph filtering, actual SVG edges and second network, nested membership and default, matrix 10 changes and 2 exceptions, stale request refused. Matrix.csv read back as 12 records. See network.png and range.png under author/Браузер |
| hierarchy | hierarchy-vib5i_17 | General and descendant associations persisted |
| composition | composition-0n9sjpz4 | Private change set and reopen passed |
| languages | languages-pih8ah8b | Model, generation, history and catalogue preserved |
| management | Roles-3t88jdx9 | Four capacities, teams, undo and recovery passed |
| ism | ISM-jiua88tt | Mixed import, Viewer, search, grid, 390 px layout passed |
| reference | CFIHOS-EXE-wg8qtxxr | 2009 + 8 classes, 1388 + 317 attributes, source identity after restart |
| server | Сервер-mubezdxg | Desktop transfer, restore, R3, stale write rejection, 12 matching exports before and after restore |

## Legacy standard exchange 1.0.0

| Route | Read | Load | Application |
|---|---|---|---|
| CSV → PostgreSQL 17.12 | 22 tables | Isolated database, R1, R2, repeat R1 | Queries returned FEED optional, detailed design required, flow unit, passport and four then five digits |
| XLSX → PostgreSQL 17.12 | 22 sheets | Second database, same sequence | Same queries, requirements and rule checks passed |
| CSV → Synapse 2.2.0-beta.1 | 22 tables | Separate project, both revisions and repeat | Cards verified on restart, geometry unchanged |
| XLSX → Synapse 2.2.0-beta.1 | 22 sheets | Independent project, both revisions and repeat | Cards matched, geometry unchanged |

Missing ClassRules, schema 9.9.9, duplicate IDs and broken references rejected on all routes. No extended exchange, AVEVA import, production deployment or closure of roadmap 40–42.

## SHA-256 and rollback

- SomaStart.exe at root and artifacts/start/ae0ff76b5b/SomaStart.exe · bc6b956c8da6229d528a8b9743fe3884c7e9b03a752777eeddb74df5c1c54429
- artifacts/server/ae0ff76b5b/SomaServer-1.0.0-preview.13-win64.zip · 71b1c1d8f6ac4122ab59e8b374536987a0e8c5c7e0527b76bbb04056fbd42bbf
- Before replacement the root matched artifacts/start/ddf24757a3/SomaStart.exe · c3f4c356494cf0839970b21aea46082f8f60d745ee30e9954afcd9675d1ad4bb. For rollback use that launcher with a pre-change project copy.
