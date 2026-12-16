# Local preview.17 · 16 December 2026

Built on Windows 11 x64 from clean 61cdc2d4eb969ff76b634948f2c1c045eb277340 with Python 3.14.7, PyInstaller 6.22.3 and the local CFIHOS option. 114 tests passed before the build. All project data below is synthetic. Both the original and extended receiver tests use fixtures inside Soma. Nothing was published externally.

| Local artifact | Verified SHA-256 |
|---|---|
| SomaStart.exe and artifacts/start/61cdc2d4eb/SomaStart.exe | f21a2bcfdc0bab7d9513906aa9aff6bd2d6b32b5d80a73ec3964ac67ff2f42bd |
| artifacts/server/61cdc2d4eb/SomaServer-1.0.0-preview.17-win64.zip | 3d581112dc0a262071fae11dc213fdbe8912b100eb720c5b2ae00c83ddcdee9e |

The root executable matched [preview.16](preview-16.md) before replacement and the new manifest afterwards. Keep the previous build and pre-change project and access database copies for rollback. Server startup adds an independent validation_runs history table.

## Receiver checks

The [extended exchange procedure](synapse-2.md) ran against the packaged server ZIP under .local/synapse-lab/qa-tbb6qmo3. R1 and R2 each contained 377 rows across 27 tables. R1 was downloaded again after R2. The restored source database and the returned project matched. Both preview.16 sample workbooks remained readable. The installed Synapse portal was outside all tests.

| Format | Read | Storage | Application |
|---|---|---|---|
| CSV | All 27 files decoded in Chromium | Two revisions, exact typed cells, replay preserved R2 | Eleven source tags, pump and alternate rules, stages, passport and geometry passed after restart |
| Excel | All 27 sheets decoded in a separate receiver | Same rows, two history entries and no duplicate | Same results on the second project and after restart |

Both receivers rejected the eight corrupt inputs in the procedure and retained the previous state. The new cases included a source with a bounded string pattern, numeric size, sign and zero padding. The tag 1140-P+-0-1 matched and 1142-P+-001 failed the permitted area. Validation does not issue new numbers. Production data, arbitrary expressions and the full receiver limits were not tested.

For a manual replay, open artifacts/synapse-lab/Start Synapse Lab.cmd and choose **Preview 17 · CSV** or **Preview 17 · XLSX**. R2 is active. The two projects and 11 tags per project reopened over loopback and their complete R2 rows matched the distributed workbook. Use the history for R1. Enter in the console stops the lab. The lab needs the local workspace, Node and Python. The examples and a gallery of 12 card captures are in artifacts/synapse-lab/preview-17. All links and each gallery mode were checked in Chromium, including a 390 px layout.

## Packaged regressions

Run each module with `python -B -m tests.integration.<module>` followed by the Server ZIP. The launch module takes the EXE instead. The following directories are under .local/tmp.

| Module | Evidence | Result |
|---|---|---|
| launch | launch-vawi26kb | English and Russian, same project on restart, browser authentication and shutdown |
| server | Сервер-s67ord0q | Legacy 22-table Excel and CSV on isolated 2.2.0-beta.1 copies, both revisions and foreign tags, backup recovery, Desktop and roles |
| extensions | extensions-7msa50x3 | [Validation history](I32.md), independent private check and public result |
| naming | naming-_oojwib4 | [Keyboard and drag reorder](I27-I28.md), local occurrence settings after restart |
| ism | ISM-jcsuzbu3 | [Personal reports](I01-I09.md), identical CSV and Excel rows, queue, copy, narrow layout |
| languages | languages-a4q0mcjx | Both directions without changing data or history |
| management | Roles-zzufhsnk | Four capacities, check-in, undo and recovery |
| registers | registers-1cy6mlih | Reference data and graph |
| hierarchy | hierarchy-elp23393 | Class hierarchy and links |
| composition | composition-2rtzm43j | Pins, comparison and saved edits |
| reference | CFIHOS-EXE-fhex67x5 | Mixed local project, restart, 2009 + 8 classes and 1388 + 317 attributes |

The [coverage review](I43-I44.md) remains partial. These checks do not close earlier roadmap stages 40–42.

## Larger synthetic receiver test after the build

Run `python -B -m tests.integration.synapse_lab --large`. In .local/synapse-lab/qa-ezhu1mqb, the source generator on 61cdc2d4eb published two synthetic revisions with 2,009 classes, 1,705 attributes, 408 effective template assignments and 816 parts. Each package had 7,474 rows. One hundred additional children inherited the pump templates. These counts resemble a reference library, but no CFIHOS records were used in this fixture.

The CSV and Excel projects each read all tables, stored two revisions identical by primary key, kept the active revision on all eight rejection cases and applied the eleven station checks after restart. Geometry remained unchanged. This test used the Soma source generator and the built receiver, separate from the 377-row packaged-server recovery run. No claim about enterprise throughput or the 100,000-row limit.
