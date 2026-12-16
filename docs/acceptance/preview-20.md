# Local acceptance · 1.0.0-preview.20

16 December 2026 · [Plan](../ISM-PLAN.md) · [Criterion review](I01-I44-audit.md) · [Earlier evidence](preview-19.md)

**Decision.** The 40 in-scope local scenarios passed with the limits below. Workhub (I35) and AVEVA compatibility (I38) are excluded. SQL (I39 and I40) remains deferred. This is a local Windows preview. No installed Synapse instance, actual project data or external release was used.

## Build and recovery

Clean Git b30c2a73dcdfbd9f41417bad4a8ed31269f73ee0, Windows 11 x64 26300, Python 3.14.7, PyInstaller 6.22.3, Chromium 159.0.8154.6. Use the Desktop interpreter with -B to run tools/server_candidate.py, tools/build_start.py and tools/candidate.py, each with --local-cfihos. Check SHA256SUMS.txt next to each package.

| Path under Soma | SHA-256 |
|---|---|
| artifacts/start/b30c2a73dc/SomaStart.exe | d1d9b1c967b16ba39f01d7e6de202b66978adf34b3533698dcf2c4286b91fa48 |
| artifacts/server/b30c2a73dc/SomaServer-1.0.0-preview.20-win64.zip | 91dfe97fb512bf2cc9d30529cb2505545542436a8d8719af064bb288a4b428a8 |
| artifacts/v1.0.0-preview.20/b30c2a73dc/Soma-1.0.0-preview.20-win64.zip | 561cc1508fd164a4d6d9e6c5c61831dfa3f4975f2376999aee284253c26a360a |

An intermediate build from c3fd1e48b5 passed package checks. A final I09 review identified a missing read-only card in the raw definition queue. Rebuild from b30c2a73dc for this feature. Before each root replacement the existing executable matched the retained artifact, first dc92fed606 and then c3fd1e48b5 (40abddb3b1e8d29032eee329558aef2f8f5cc148ca5c9e0d85f0b3291fdfd298). The final root copy matched the first row. For rollback restore [preview.19](preview-19.md) with the corresponding closed workspace backup including access and working copies. Keep lab slots separate.

## Restored workspace · I43

Run python -B -m tests.integration.review with the Server ZIP. Generate a synthetic pump station and site, R1, R2, roles, favourite list, shortcut and a pinned dependency. Check the backup digest before restoration to a new installation. Compare the returned SQLite content and the input workbook digest. No edits or lock remained after discard. Evidence under .local/tmp/review-j890clr5 and artifacts/acceptance/preview-20/index.html. The latter includes 23 reference pages with a task view and a restored view each, plus the temporary queue card. All labels below refer to observations after recovery. The designer and grid examples use separate synthetic fixtures for the editing steps.

| View | Restored state | Difference or boundary |
|---|---|---|
| S01 | PUMP opened for editing | New private checkout |
| S02 | Local label in permissible assignment | Form, separate save |
| S03 | Shift+F10 opened column controls | Transient menu |
| S04 | FLOW returned by attribute search | Current project only |
| S05 | Validation panel ran | Engineer sign-off stays separate |
| S06 | Pumps private list present | Per identity |
| S07 | Public shortcut available | Shared catalogue on Server |
| S08 | Observer in access dialog | Administrator session |
| S09 | R1/R2 length change visible | Immutable publications |
| S10 | Site still pinned to R1 with R2 available | Update requires a decision |
| S11 | Reader saw pump hierarchy | No checkout, disabled name |
| S12 | FLOW attribute matched | Authoring constraints can exceed receiver checks |
| S13 | m³/h retained | No implied conversion |
| S14 | External 01 returned two targets | Selection required |
| S15 | Passport preferred at level 7 | Independent of design stage |
| S16 | Taxonomy grid with discipline available | Separate graph for network navigation |
| S17 | SVG edges present | Bounded view |
| S18 | Validation and allocation purpose retained | No live sequence reservation |
| S19 | urn:demo:plant visible | Identity includes namespace |
| S20 | Items group in nested designer | Class configuration |
| S21 | X01 on activated instance | Scoped to the configured objects |
| S22 | ClassTemplates record to Classes and back | Reader has no Save copy. Queue cards cover the first 2,000 preview rows |
| S23 | R2 manifest included ClassTemplates | Extended receiver required |

## Regression evidence

Run python -B tools/check.py (131 tests) and python -B -m tests.integration.MODULE with the Server ZIP. For launch pass the EXE and its manifest. Roots below are relative to .local/tmp. Disposable local results can be regenerated. The tests use English and Russian author and reader sessions across the suite. They do not cover every screen at every width and role combination.

| Module | Evidence | Result |
|---|---|---|
| launch | launch-gc9mq03z and launch-0hid2_et | Two launches per EXE, sign-in, persistent project, both languages and shutdown |
| ism | ISM-a931xzin | F8, tabs, linked cards, both queue roles, reports, diagnostic markers, keyboard controls and 390 px layout |
| review | review-j890clr5 | All 23 views, closed checkout, unchanged input and original SQLite content |
| synapse_lab | .local/synapse-lab/qa-4qotkb7v | Restored R1/R2 downloads, receiver restart and project return |
| server | Сервер-njlekiao | Backup restore, reviewer return, R3, earlier publications, legacy receivers and return to Desktop |
| management | Roles-p_szpz0s | Revoked reader loses the network dialog, project access, tabs and inspector. Rechecked roles, undo, teams and recovery |
| extensions | extensions-zf706gq6 | Class forms, layout, migration, paging and reader |
| naming | naming-wgcijdox | Shared block, local override and reorder |
| languages | languages-d84xxa6j | UI changes retained model, history, catalogue and generation |
| registers | registers-pp503_9t | All twelve filtered cells matched cards. Checked unit links, aspect codes, taxonomy, graph and maturity |
| hierarchy | hierarchy-x5c9f3ph | Reverse navigation and explicit relationship operations |
| composition | composition-u60jsz8o | Dependency order and comparison after restart |
| reference | CFIHOS-EXE-a_3ayajv | Large UI, filter and report checks with --ui |
| Desktop ZIP | desktop20-2nd4fwxf | Client bytes matched Git. README and version matched. Both launches preserved the project |

Qt editor sessions used --desktop with extensions-xrpu16vh, naming-yby1nw3v, registers-w5kzoi62, hierarchy-86bpnhl7, composition-wle454av and ISM-m0w7bxeo. Each exercised an English author and Russian reader. Native language and backup checks used Qt-languages-3dmqn9vu and tmpufowbymf. The reference --ui test retained 2,017 classes and 1,705 attributes. Both reports contained 2,017 equal rows. The sample graph showed 100 of 324 objects, with 595 edges in the graph data.

## Synapse · I41, I42 and I44

Local Synapse 2.2.0-beta.1 test copies under .local/synapse-lab only. For 2.0.0 use SOMA_LAB_SLOT=preview-20 and tests.integration.synapse_lab with the Server ZIP. The slot points to build-2a0texr7 with bundle SHA-256 22258b5b531d9af806941b9097fb4c61831e1ecd47a02d7ff2b845593e844c9a. The original slot remains build-cq46lg80. For 1.0.0 the server suite uses the isolated legacy bundle 9be48dd123c3. Each format has a separate recipient. Verify the reopened project after restore, positive and negative imports, repeated R1 and receiver restart.

| Route | Read | Load | Application |
|---|---|---|---|
| CSV 1.0.0 | 22 tables, 252 rows | Both editions identical, four bad sets refused | Correct and foreign tags, FEED, detailed design, passport and changed digits |
| Excel 1.0.0 | 22 sheets, 252 rows | Independent store, four bad sets refused | Same cases after restart with original geometry |
| CSV 2.0.0 | 27 tables, 377 rows | Exact records, eight invalid sets refused | Eleven tags, alternatives, configuration, missing rule, unknown class and stages |
| Excel 2.0.0 | 27 sheets, 377 rows | Independent store, eight invalid sets refused | Same cases, source facts and geometry unchanged |

Extended package evidence in qa-4qotkb7v. Additional tests.integration.synapse_lab runs used --large (qa-apdpqb0q, 7,474 rows) and --limited (qa-hqfakxsm). The latter adds an unsupported MOTOR expression. A failed supported alternative stays inconclusive when another cannot run. An explicit physical PUMP without a rule is distinct from an unknown class. The sites module used sites-h83kxnxt, two formats for each of three decisions and 23 synthetic tag cases per project. The accepted site used five digits, the local exception used three, and the deferred site retained four.

Open artifacts/synapse-lab/preview-20/index.html for both editions, downloads, 20 receiver captures and checksums. Start Synapse Lab 20.cmd uses only the named slot. Both local pages passed offline image, link and width checks at 390 and 1,440 pixels. The receiver supports a bounded expression subset and does not execute all dictionary constraints. These checks do not establish production scale, a clean independent Windows installation or approval for release. Separate roadmap stages 40–42 remain open.
