# Local preview.16 · 16 December 2026

Windows 11 x64, Python 3.14.7, PyInstaller 6.22.3, Chromium 159.0.8154.6, synthetic data. Built from clean 61fc7e86babd8121a8d6bc9faf6ff49c9a469c6e after 110 passing tests. Both build scripts used the local desktop environment and --local-cfihos. No remote release.

| File | SHA-256 |
|---|---|
| SomaStart.exe and artifacts/start/61fc7e86ba/SomaStart.exe | c6037c2c868386b2c497b8ef474f031efcc545ce667a728463a534b0104a2a87 |
| artifacts/server/61fc7e86ba/SomaServer-1.0.0-preview.16-win64.zip | ac6c65b5e0f096046eaed32d2e6b8dcebf355c9f30a057f8695b7e4c1ac4acea |

The root executable matched [preview.15](preview-15.md) before replacement. Verified both new files against their manifests and the new root against its original. Roll back with the previous executable, server archive and pre-change project copies. The separate lab is optional.

## Isolated Synapse copies

The packaged Server passed [extended exchange](synapse-2.md) under .local/synapse-lab/qa-t11sfrl6. Run tests.integration.synapse_lab as a Python module with the ZIP path. Restore and read the browser downloads before running the two receiver tests. CSV and Excel each passed preview, storage, application, eight negative cases, replay, restart and exact comparison to published typed cells. The 27 tables include 44 definitions, two continuation rows, six properties, eight templates and sixteen parts. The extended build lives under .local/synapse-lab/build-cq46lg80. The version 1 tests also use a local unmodified QA fixture. The installed portal and its dependencies are outside both test paths.

Open artifacts/synapse-lab/Start Synapse Lab.cmd from this workspace. The lab opens a loopback address and has two synthetic projects, DEMO-02 csv and DEMO-02 xlsx. Both start at R2. To review R1 use the history. Each saved project was reopened over the local HTTP interface with 27 tables and eight template assignments. Close with Enter in the console. The launcher needs this workspace, Python and Node. Lab samples and card captures are under artifacts/synapse-lab. No production acceptance or LAN deployment.

## Other checks

Use python -B -m tests.integration followed by the module suffix and the ZIP path, for example `python -B -m tests.integration.naming artifacts/server/61fc7e86ba/SomaServer-1.0.0-preview.16-win64.zip`. Launch takes the EXE path instead.

| Module | Working directory under .local/tmp | Result |
|---|---|---|
| launch | launch-kt5s_srz | English and Russian launches, authentication, shutdown |
| server | Сервер-sw7q8hmz | Legacy R1 and R2 returned to Desktop, restore, team, CSV and Excel applied after restart |
| naming | naming-5lx1p4yt | Repeated occurrence, aspect and search |
| extensions | extensions-vzi40k7q | Nested configuration and persisted values |
| registers | registers-6a_su_vw | Reference data and graph |
| hierarchy | hierarchy-peqqoxm9 | Class links and roles |
| composition | composition-drug0r1x | Pins and comparison |
| languages | languages-maz937v0 | Both directions, unchanged history, generation and data |
| management | Roles-khuq62co | Four capacities, undo, teams and recovery |
| ism | ISM-g1hs4de1 | Viewer, copy, mixed queue, search, favourites and narrow viewport |
| reference | CFIHOS-EXE-mrhlg5_4 | 2009 + 8 classes, 1388 + 317 attributes, mixed project after restart |

The remaining [coverage gaps](I43-I44.md) still apply outside the measured cases. Earlier roadmap stages 40–42 remain open.
