# IFC4 draft and interrupted save checks

28 December 2026. Local development exercise on Windows, using a working copy based on `fe7abeaf26f0a4f5781fd15b23815a2f753db5c8`. Independent acceptance remains open.

## Equipment check

The local tool reads the complete EDWall-3D 1.1.0 export. It verifies the publication and recomputes the tables from that revision. Use the [English and Russian instructions](../EXPORT.md#prepare-an-ids-draft-for-ifc4). The reviewed selection is bound to the exact package, stage, rule, IFC mapping and code list.

Run `python -B -m pytest -rs tests/unit/test_ids.py`. For the additional synthetic check use `python -B tests/integration/ids_projection.py OUTPUT CONTROL_IFC` with a fresh output directory and the offline web-ifc reader available to Node. The external control model has five IFC4 pumps and one valve. Each identifier is a single text value in TrainingSupply.DesignCode. For the explicitly selected equipment class, the native preview and a reader of the generated draft agreed on every object.

| Object | Recorded value | Result |
| --- | --- | --- |
| P-001 | 001 | Accepted code |
| P-002 | 002 | Accepted code |
| P-003 | Missing | Missing value |
| P-004 | 003 | Outside the closed list |
| P-005 | 1 | Different from 001 |
| P-006 | Valve | Outside the pump selection |

Both languages and all three input forms produced the same XML bytes. Changing the mapping, selecting the wrong stage, adding a certificate or changing a table after publication cannot silently change a reviewed draft. A new export needs another review. The tool did not validate against an external IDS schema or run IfcTester. The model owner's mapping, independent validation and review of all excluded checks remain necessary.

## Interrupted save and permissions

Run `node tests/integration/server_interrupted.cjs OUTPUT SERVER_EXE` with local Playwright and Edge. The test provisions an isolated server and two synthetic projects. English and Russian sessions retain their prior appearance choices. After a successful edit, only the last response byte is removed before delivery to the browser. The form keeps the draft and asks the operator to check the latest changes. A fresh read finds one change, the obsolete retry conflicts and history stays unchanged. Revoking access between preview and save rejects the operation and clears the open session. Reinstating access restores the earlier record.

The reader can inspect and export the assigned publication, but cannot edit or approve. A reviewer outside the review window cannot open or export. The local project operator may work alone. Actions performed under that identity do not establish independent approval. A separate compiled-server exercise changed the submitter's role to reviewer after a restart. Only return for changes remained available. Two attempts to approve the same submission failed and the assigned separate reviewer supplied the one successful decision. These results cover synthetic local permissions. A real organizational identity provider was outside this exercise.
