# ST-EWMOD · local development check

30 December 2026 · Standard on Windows · starting commit `eca60b6571c2a400a6c985fe6a35a277b1055c62`. This check uses isolated training copies. Release, installation and independent acceptance remain separate.

## Scoped Server operation

Use separate accounts for the register and the whole-project editor. A register account cannot fall back to catalogue, attachment, job, permission or project operations. Use the Server command `register FILE` on a stopped, backed-up test office after issuing the local accounts. The operator supplies a trusted UTF-8 JSON file. Provide the following four sections.

* `principals` maps existing local account names to lists of R01–R17 roles. `projects` maps each name to an explicit list of allowed projects. A technical operator has only R17.
* `records` contains objects with a unique `id`, an immutable `scope`, a `fields` object and a lower-case SHA-256 digest in `source`. For a range issue, include the E02 object under `fields.E02`. Hash the exact bytes returned by `src.exchange.issued.encode`. The project and latest effective revision must match the scope.
* `assignments` contains objects with `id`, `account`, `role`, `record`, `scope`, `actions` and `fields`. The last two are lists. A record scope contains `project`, `organization`, `contract`, `discipline`, `module`, `package`, `revision`, `object_type` (standard) and `object_id`. The assignment adds one exact `status`. Use a separate assignment per phase. No roles or approvals are taken from uploaded rule data.

The file does not activate access. The R05 policy owner approves an assignment ID, then a different R17 operator activates it. Neither may authorize themselves. The operator may withdraw it. Withdrawal invalidates the account generation and removes stored views and deliveries for that account. A fresh sign-in reads the current permissions. Revoke access to already downloaded files through the local document controls.

Use four separate people and enter a reason at every step.

| State | Action | Authorized role | Result |
| --- | --- | --- | --- |
| draft | prepare | R07 | review |
| review | review or return | R02, R06 or R16 | reviewed or returned |
| reviewed | approve | R05 | approved |
| approved | publish_approved | R07 | published |
| published | issue_range | R07 with the E02 field | Download the recorded E02 bytes for Audit |

Give each participant `search` for the register screen and only the appropriate actions and fields. A returned record stays in history. Register a corrected revision separately. Read, export, attachment, history, personal views and targeted sharing are distinct checks. Sharing requires R05 and the recipient's live access to each field. Only the named technical account can open the technical activity log.

The existing full-project Server workflow also checks the recorded authors and reviewers before approval and publication. For E22–E24 proposals, submit the package and revision, then use `proposalReview` during review with the current project generation, packageId, revision, decision (`recommend` or `return`) and reason. `proposalsList` shows the stored review. A receipt or recommendation leaves published rules unchanged. Portable and local Desktop remain single-operator workflows. Separate local steps do not prove separate identities.

## Reproduction and observations

* M01 and M02. Provision two scopes within each of two isolated offices. Exercise all 17 role accounts, including an excluded supplier, contractor and unpublished submission. Compare database contents before and after a refused operation. Check the open session and a fresh request after withdrawal. The forbidden fields and records were absent from the authorized projections. Self-review, early publication and cross-project requests were refused. The recorded sequence preserved actors and reasons.
* M03. Use **Open file** and **Check RDL, PBS and number ranges**. Select the project RDL workbook, PBS.xlsx, Control.xlsx and Tags.csv together. Check the project and revision before continuing. The E02 download here is a preview. Use the scoped register for controlled issue. Each training set had 20 overlaps in two intervals. Lines L12, L14 and L15 in revision 01 stayed on hold. An issue on 20 October had no retroactive effect. Audit owns the document decision.
* M06. Read a full set of 22 CSV tables or its workbook. Create a separate draft, close and reopen it, then take it for editing. The bundled example and both training pairs retained identical model content within each pair, with distinct project IDs. An absent Rules.csv was named. Mixed revisions were refused. The model keeps class-specific sources for reused slots.
* M09. Inspect the worksheet mapping, usage and exception lists. The two sets contained 6,113 and 9,519 IDs. Each of the two proposed changes affected 261 and 379 IDs respectively. Values and masks were preserved. Reference sheets remain identified as references. Rule generation is limited to the mapped profile.
* M14 and M20. Exercise the scope checks on the 102 matrix cells and 242 action IDs per project. Compare visible records, counters and exports. The technical account sees technical events. In the Standard workbook check the six charts, the revisions and separate confirmation and comment filters. Follow the source link in the printable HTML. Print in Edge with the document page size. Both A4 pages retain selectable text. Other modules' measures, model imagery and the combined S07 report require separate verification.
* M17. On independent installations, use the prior Server binary, save the office, move a copy through the new version, then restore the prior backup under the prior binary. Check permissions, pending work, attachments, job state and repeated export. A changed archive checksum was rejected. Use the linked backup with its exact version for rollback.
* Desktop checks cover keyboard focus, window changes, both themes, English and Russian, Atlas and EIMS, plus the Qt diagnostic export sequence. Browser checks include a 200% zoom stress case. Source workbooks are opened read-only. The spreadsheet reader warns that an unsupported validation extension would be lost on save. No source workbook is saved.
* Repeat the unit suite with `python -B tools/check.py`. Local package reading covers CSV and XLSX in the Portable and Server paths. The local Contracts reader rejected four legacy E03 envelopes containing project codes and accepted four new envelopes using native project IDs. The workbook and projection bytes did not change. Project codes are in external bindings. Keep these E03 packages separate from the existing E04, E11, E16 and E17 chain. External application, SQL deployment and independent checks are separate. Addressed E04 revisions have distinct hashes. Retain the first revision for earlier decisions and pair each issue with its own field list.
