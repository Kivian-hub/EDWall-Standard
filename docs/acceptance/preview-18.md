# Local preview.18 · 16 December 2026

Built in D:/Soma on Windows 11 x64 from clean 4c8370f5056df48d25bfae6ef16d9b84ac2c64e3. Python 3.14.7, PyInstaller 6.22.3, Chromium 159. The pre-build check ran 124 tests. All projects were synthetic. No external publication, installed Synapse or live data.

| Artifact | SHA-256 verified against manifest |
|---|---|
| SomaStart.exe and artifacts/start/4c8370f505/SomaStart.exe | a7834ae5a2695a5db672987deec2531af8000b999b9f6d92b49ab45e81c62239 |
| artifacts/server/4c8370f505/SomaServer-1.0.0-preview.18-win64.zip | 4a42cbed10fcc5ca1f6f898b49776e3d559b40128b5acf51f2364ec80c52e818 |
| artifacts/v1.0.0-preview.18/4c8370f505/Soma-1.0.0-preview.18-win64.zip | ae65a6d1669c7fac8db9f5846bb10256bcbf2edb372af8c4ce953996112cee7c |

Run tools/server_candidate.py and tools/build_start.py with --local-cfihos and tools/candidate.py with the Desktop interpreter. The standalone Qt archive uses a separately prepared local library. The root executable matched [preview.17](preview-17.md) before replacement and the new manifest afterwards. Keep the previous artifacts and backups of the entire closed workspace for rollback. Folder permissions and undo history use new access database tables.

## Reproduction and evidence

Use `python -B -m tests.integration.<module>` with the ZIP for Server or the EXE for launch. Evidence folders under .local/tmp unless specified. The [Desktop source procedure](I43-I44.md) separately exercises the full editor from Qt.

| Module | Directory | Result |
|---|---|---|
| launch | launch-g0yqnfmw | English and Russian startup, identity rejection, demo persistence and shutdown |
| management | Roles-h2kleonk | Four roles, undo and redo, recovery, shortcut and branch permissions |
| extensions | extensions-jknu7tx3 | Scope, live resize, activation, migration, undo, paging and restart |
| naming | naming-wixed3xc | Repeated occurrence, purpose, local override and order |
| ism | ISM-71ffolbk | Queue decisions, viewer, selection report, rule filters, grid reset and 390 px layout |
| synapse_lab | .local/synapse-lab/qa-qq5rutmn | Restored extended publications, separate CSV and Excel receiver projects |
| server | Сервер-miboxq84 | Corrupt backup refused, restored permissions, reviewer return and R3 publication, legacy Synapse and Desktop transfers |
| languages | languages-j0ly7085 | Both language directions preserved the model, history, catalogue and generation |
| registers | registers-sn3uw27b | Properties, measures, external IDs, maturity, taxonomy, matrix and network |
| hierarchy | hierarchy-lb6elbs0 | Author changes reopened under the reader account |
| composition | composition-2xvupccn | Pins, saved changes and comparison after restart |
| reference | CFIHOS-EXE-l8_87hk8 | 2,009 + 8 classes, 1,388 + 317 attributes and source UID after restart |
| Qt package | desktop18-luu1cg0s | Both language launches from the extracted ZIP retained the project and passed SQLite comparisons |

The packaged Qt check compared the version, README and all ten client assets against the Git build. An initial working-tree comparison differed only on search.js line endings. The Git blob matched exactly. The Qt package startup check does not simulate every native menu action. The source-level Qt checks substitute an automated browser for process launch.

## Synapse acceptance

Separate disposable copies of 2.2.0-beta.1 under .local/synapse-lab. The restored server returned original project contents and R1 after R2. The large synthetic repeat used `python -B -m tests.integration.synapse_lab --large` in qa-he71di6_ with 2,009 classes and 1,705 attributes. The large generator ran from source. The 377-row test used packaged Server.

| Route | Reading | Storage | Application after restart |
|---|---|---|---|
| CSV 1.0.0 | 22 files, 252 rows | R1 and R2 matched, four corrupt inputs refused | Original pump and foreign class, R2 digits, requirements, passport and geometry passed |
| Excel 1.0.0 | 22 sheets, 252 rows | Independent project, matching two editions, four rejections | Same original and revised checks with unchanged facts |
| CSV 2.0.0 | 27 files, 377 and 7,474 rows | Both sizes matched by key. Eight rejections per size. Replay left R2 active | Eleven tags, template alternatives, configuration, stages, passport and geometry passed |
| Excel 2.0.0 | 27 sheets, 377 and 7,474 rows | Separate projects matched by key. Eight rejections per size. No duplicate | Same eleven source facts and geometry, with the expected change in matching rules |

Local examples in artifacts/synapse-lab/preview-18/index.html include both editions and twelve receiver card captures. The original interactive lab projects were left intact. The 23 paired screen references are in artifacts/acceptance/preview-18/index.html. Both pages passed image decoding, link checks and overflow checks at widths of 390 and 1,440 px.

No independent Windows installation, production-scale guarantee, number allocation or external publication is claimed. Roadmap 40–42 retain separate gates.
