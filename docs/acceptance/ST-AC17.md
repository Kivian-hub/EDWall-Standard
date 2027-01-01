# Named RDL changes in Standard Server

30 December 2026 · ST-AC17 · developer verification on a local PC. Baseline 79933c0af574f376bf8004a8f8833e5946cfd419 with this card's changes. Independent acceptance belongs to a separate consumer.

## Using the register

Create a fresh local training office with the Server command `init`. For each project P (NPS or KOT) issue separate keys with `issue` for its eight accounts. For NPS the names are nps-owner, nps-r17, nps-r07, nps-r06, nps-r05, nps-publisher, nps-r01 and nps-r02. For KOT use the kot- prefix. Keep keys private.

Run `EDWall-Standard-Server.exe OFFICE register-ranges P FOLDER MANIFEST_SHA256`. The last folder component must be P. Check the manifest hash against the independent input inventory first. The manifest is SHA256SUMS.txt. The four files in its original folder layout are EDWall-RDL-1.1.xlsx, PBS.xlsx, Control.xlsx and Tags.csv. Registration stores the sources and inactive assignments. The register starts empty.

Start `EDWall-Standard-Server.exe OFFICE serve --stdin` and open its loopback address on a PC. The owner (R05) approves each returned assignment ID. The operator (R17) activates it. Use the assigned account's key to open the register again after access changes. The approver and the access owner are separate people in this workflow.

1. The author (R07) checks the assigned RDL. The result contains the project scope, class and property use, DN, dates, range intersections, affected owners, missing values, six charts in Excel and a printable preflight. The four initial records are Base, CR-01, CR-03 and CR-04.
2. For Base, enter a reason and send the record to R06. The reviewer checks the original sources before confirming. R05 independently recalculates and approves. The second R07 account publishes this approved revision in the isolated register. The author can now save the E02 for Audit.
3. Send CR-03 and CR-04 for assessment. They stay under review. Send CR-01 to R06. The check shows the two intersections with RG03 and allows a return. R05 can inspect the returned record. R07 receives the comment, enters the reply as the reason and creates the replacement. CR-02 retains the original note, receipt, author and reply. The previous record stays returned.
4. Repeat the Base route for CR-02. Inspect the L14 boundary and the final document results before deciding. The decision date comes from IM-04. Download the exact E02 document after publication. R05 can send its title to the assigned R01 and R02 recipients, who can open the published rule. History shows transitions. Checks and transfers show the evidence for each decision.
5. Stop the server with Enter and restart it on the same folder. Check saved views, earlier revisions and download hashes. Withdraw the author assignment as R17 and verify that a fresh session also loses access.

## Withdrawal and reappointment

Withdrawal invalidates the assignment, saved views and pending shares. Refresh the owner and operator sign-ins after withdrawal. Stop Server with Enter and use `EDWall-Standard-Server.exe OFFICE rotate nps-r07` to replace the author's key. Repeating register-ranges with the exact originals only verifies them and returns the same IDs. Changed sources are rejected. Start the same office again and use the existing assignment ID for a new owner approval and operator activation. Rotation can also occur after approval. Activation requires both events after the most recent withdrawal.

Check that the previous key, earlier request generation and previous delivery are unusable. The new login can recalculate, open a fresh link and export the assigned records. Former E02 downloads remain in history. Their bytes cannot be reissued under the replacement assignment. Files previously saved outside the Server cannot be recalled.

## Developer results

The two project copies came from the local EPC 1.2 training sets. A previous Server returned 403 for the assigned upload in both projects. The new Server passed the same upload, the named register actions and a separate browser run from empty offices. The tests used Windows, Python 3.14 and Edge 159. The register was exercised in Russian for NPS and English for KOT, with keyboard operation, Atlas and EIMS, both themes, window changes and 200% zoom.

| Check | NPS | KOT |
| --- | ---: | ---: |
| Input tag rows | 6,113 | 9,519 |
| Mapped tags | 6,097 | 9,495 |
| Affected IDs per proposal | 261 | 379 |
| Affected modules | 10 | 12 |
| Missing A3 values retained | 128 | 177 |
| Positions needing review in 8101 revisions 00 / 01 / 02 | 12 / 4 / 0 | 12 / 4 / 0 |

RG03 conflicts with RG01 at 7090–7099 and RG02 at 7100–7109. RG04 assigns 7200–7299 to V02. IM-04 is dated 18 October 2026 and applies from 20 October. The 19 October check held L14. The 20 and 21 October checks passed. The original mask, profile and units remain unchanged. The earlier E02 stayed byte-identical after the correction and restart.

Negative checks covered cross-project access, substituted sources, unapproved publication, self-review, a stale version, forged receipts, title sharing with an unauthorized recipient, saved views and withdrawal. See the local card evidence in flow2, web1 and logs. Run `python -B -m pytest tests/unit/test_range_control.py` for the self-contained synthetic cases.

These actions use the named Server register. Desktop and Portable retain their existing identity models. A Standard preflight does not confer an Audit decision. The consumer must separately confirm actual import and use. No installation or public release was performed.
