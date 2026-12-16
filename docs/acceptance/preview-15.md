# Local preview.15

16 December 2026 · 8768a3ee4e · 106 unit tests, Windows 11 x64, Python 3.14.7, PyInstaller 6.22.3. [Coverage matrix](I43-I44.md). Synthetic data only. No remote publication.

Build from the clean revision with .local/desktop-env/Scripts/python.exe -B, tools/build_start.py and tools/server_candidate.py with --local-cfihos. Run python -B -m tests.integration.NAME with the EXE for launch and the ZIP for the other modules. Test inputs and results under .local/tmp.

| Module | Evidence | Result |
|---|---|---|
| launch | launch-qhfii6dm | Two isolated launches passed |
| extensions | extensions-bp5fe_oj | Severity setting, duplicate rejection and instance isolation passed |
| naming | naming-iek1gpmq | Author and reader, restart and Synapse preflight passed |
| server | Сервер-2bhnnh0j then Сервер-a_xkus90 | First receiver run stopped at unknown JS digest. Rechecked build, retained digest verification and repeated both formats on restored server. Passed |
| registers | registers-kq0l1pn8 | Dictionaries, network and matrix passed |
| hierarchy | hierarchy-h7wf45fi | Class and association passed |
| composition | composition-puvzj86d | Pins, comparison and restart passed |
| languages | languages-22d13rch | English and Russian switch and release passed |
| management | Roles-f53rm27z | Access, working copy and archives passed |
| ism | ISM-14buipld | Local editor, viewer, downloads and queue passed |
| reference | CFIHOS-EXE-2365a5h3 | 2009 + 8 classes, 1388 + 317 attributes, mixed project reopened |

The installed portal changed during testing. Its title now reads CadLink 2.2.0-beta.1. The Synapse schema file matched Soma 1.0.0 byte for byte. The importer accepts profile Synapse / 1. Added the actual local asset index-1Znl3uks.js digest 9be48dd123c33e3b8849db006a8d99ad79fc60efb0e611c21dc8d86c9c50f07d to the test harness only. The unchanged Soma archive passed on the new copy. Neither installed portal files nor its working data were modified.

- Root and artifacts/start/8768a3ee4e/SomaStart.exe SHA-256 a7a6ebe827c5b4c8400e7c90e1078ad8ef87e5ee5efe791b991b224339041523
- artifacts/server/8768a3ee4e/SomaServer-1.0.0-preview.15-win64.zip SHA-256 43d1d44beef7a388773e47ecf5d110a48fd1752202a068b8881e3308fd5339fa
- Verified the root against [preview.14](preview-14.md) before replacement. Roll back with that launcher and a pre-change project copy.
