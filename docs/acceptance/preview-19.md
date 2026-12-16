# Local acceptance · 1.0.0-preview.19

16 December 2026 · [Plan](../ISM-PLAN.md) · [Screen review](I43-I44.md) · [Extended lab](synapse-2.md)

The current Synapse scope passed the local scenarios below. Clean application source dc92fed60688ddc7eaf7e3a9066aff4f2388e10b on Windows 11 x64 26300, Python 3.14.7, PyInstaller 6.22.3 and Chromium 159.0.8154.6. Only synthetic projects and the local reference library were used. The follow-up changes are tests and documentation.

## Packages and rollback

| Path under Soma | SHA-256 |
|---|---|
| artifacts/start/dc92fed606/SomaStart.exe | 51348296a81deddba7e82cfaef1109320e5bacf5e22ed8bcc522aa9e21191575 |
| artifacts/server/dc92fed606/SomaServer-1.0.0-preview.19-win64.zip | eb359e04cd54977a7db57e4d6e2a29c08d97984c4156cf85e1f1ec64aa07d43c |
| artifacts/v1.0.0-preview.19/dc92fed606/Soma-1.0.0-preview.19-win64.zip | 06013e7c4c16c8b0fa643bfc8d0385465d13602a8695ea40a7551a78da1d5b1c |

Use the Desktop interpreter to run tools/server_candidate.py and tools/build_start.py with --local-cfihos, then tools/candidate.py. Check each sibling SHA256SUMS.txt. Both the old root executable and retained [preview.18](preview-18.md) artifact matched a7834ae5a2695a5db672987deec2531af8000b999b9f6d92b49ab45e81c62239 before replacement. The new root file matched the preview.19 artifact after replacement. For rollback restore the previous program and a whole closed workspace backup together. Keep access and working-copy data with the projects.

## Reproduction

Run `python -B tools/check.py` and `python -B -m tests.integration.<module> <archive>` with the Server ZIP, except launch which takes the EXE. Local evidence directories are relative to .local/tmp unless specified. These directories are disposable.

| Module | Directory | Verified result |
|---|---|---|
| launch | launch-dbzh8lzf, launch-kmpyhe8i | English and Russian UI, sign-in boundary, persistent synthetic model and clean shutdown |
| management | Roles-l8ot9x9w | Four user roles, private edits, shortcut rights, recovery and undo |
| extensions | extensions-02ddss7n | Scoped fields, layout changes, migration, paging and reopening |
| naming | naming-7znfuca2 | Shared element, local override and reorder |
| ism | ISM-kibpauh7 | Queue, viewer disposal, repeated links, state labels, issue propagation, reports and 390 px layout |
| synapse_lab | .local/synapse-lab/qa-1jnnuekl | Download from restored Server, return project, independent receiver checks |
| server | Сервер-t8lh7n8k | Backup rejection, restore, reviewer return, R3, prior publications, legacy receiver and Desktop return |
| languages | languages-dmqac5v2 | Both directions retained model, history, catalogue and generation |
| registers | registers-4234opn1, registers-bxsog1hl | Range, reports, units, taxonomy, network, maturity and case-sensitive aspect search in both languages |
| hierarchy | hierarchy-m3kvp6jc | Single reverse reference followed by explicit second assignment, verified by a reader |
| composition | composition-_d4ro4jx | Pinned versions, order and comparison survived restart |
| reference | CFIHOS-EXE-9_a2kt3z, CFIHOS-EXE-3nblkbk3 | Copy and inheritance retained 2,017 classes and 1,705 attributes. Add --ui for the graph and matrix checks |
| Packaged Qt | desktop19-45g_slq8 | Extracted ZIP, version and README matched, all ten client files matched Git, two launches and unchanged SQLite content |

The launcher test normally reads the adjacent manifest. For the root copy pass artifacts/start/dc92fed606/SHA256SUMS.txt as a second argument. The test verifies both name and digest. The initial root invocation had no adjacent manifest and stopped before starting the program.

## Synapse 2.2.0-beta.1

Only isolated copies under .local/synapse-lab were used. The legacy client bundle digest starts with 9be48dd123c3 and the extended bundle with 8df6b78aa67a. The first extended navigation in qa-3tgssgs_ exceeded six seconds before import. The browser harness now waits up to 30 seconds for navigation and the verified bundle. Fresh CSV and Excel runs passed without relaxing the model checks.

| Format and schema | Read | Persist | Apply after restart |
|---|---|---|---|
| CSV 1.0.0 | 22 tables, 252 rows | Both revisions, four invalid sets rejected | Pump and foreign class, R2 digits, FEED, detailed design and passport |
| Excel 1.0.0 | 22 sheets, 252 rows | Separate project, same checks | Same behaviour, four source tags and geometry preserved |
| CSV 2.0.0 | 27 tables, 377 rows | Exact keyed records, eight invalid sets rejected | Eleven tags, alternative templates, configuration, stages, passport and geometry |
| Excel 2.0.0 | 27 sheets, 377 rows | Independent project, same checks | Same behaviour and source facts, repeated R1 did not supersede R2 |

A second run with `python -B -m tests.integration.synapse_lab --large` used the source generator and a 7,474-row model in qa-_jjyqngu. Both receivers passed exact storage, rejection and restart checks. [Three site decisions](I14-I16.md) used six further independent copies and 23 synthetic tag cases per project. The receiver does not reserve sequence numbers. The validator supports a bounded expression subset. Stored configuration and dictionaries do not imply execution of every authoring constraint by the receiver.

Under artifacts/synapse-lab/preview-19, open index.html for R1 and R2, both Excel and zipped CSV sets, twelve receiver captures and file checksums. Under artifacts/acceptance/preview-19, open index.html for 23 pairs. Both pages passed link, image and width checks at 390 and 1,440 px.

The results apply to this Windows host. They do not establish a clean independent installation, performance on a production dataset or a stable release. Original roadmap 40–42 remain separate. No publication or installed Synapse change.
