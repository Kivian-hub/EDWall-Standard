# Rule transfer and recipient checks, 28 December 2026

Local development exercise on Windows using the existing changes on fe7abeaf26f0a4f5781fd15b23815a2f753db5c8. Use a separate synthetic directory for every run. Keep samples, output, temporary data and browser profiles in the authorised local workspace. No installation or customer acceptance is implied.

## Reproduction

1. Run pytest tests/unit/test_rule_transfer.py. Run python -B tests/integration/rule_transfer.py SAMPLES with a new path. Read each file again and compare the typed cells, stable identifiers and the publication reference. Both physical formats must match before testing a receiver.
2. Run node tests/integration/synapse_rule_transfer.cjs SAMPLES SYNAPSE_RESULTS. The isolated Synapse 2 adapter is copied without changes. The host supplies the digest function. The adapter validates the actual decoded publication, rejects an altered list item and checks both a passing and a failing designation. An unrecognised designation under a partial alternative remains inconclusive.
3. With the local browser runtime and Playwright Core available, run node tests/integration/rule_receiver.cjs THREE_D_HTML SAMPLES SAMPLES RESULTS. The second copy of SAMPLES identifies the reports. This supports comparison with reports regenerated from exactly the same frozen publications. Use the optional last argument baseline only to capture previous behaviour. Verify the current version without that argument.
4. Compare English and Russian previews, applied editions and the package left active after a refusal. The reader sorts rows by key. The comparison retains all typed fields and duplicate counts. The 1.0.0 receiver normalises only the profile enumeration in its schema dictionary. The publication still names Synapse. Check each project identifier, revision and package identifier separately.

## Expected and observed development checks

The English and Russian inventory must distinguish one pending requirement from several. Check 1, 2, 5, 11, 21, 22, 25, 101, 111 and 121. In Russian, the last two digits distinguish 11 from 21. The tag check count uses a fixed label and the number of executable checks out of all validation masks.

- Synapse 1.0.0 retains 22 tables. The isolated Synapse 2.0.0 example contains 27 tables. Only eight assignments are for validation. Seven can run. The missing alternative for MOTOR is named MotorAlternative. Templates used only for numbering or with no purpose are outside this count. EDWall-3D refuses the isolated 2.0.0 format without changing the active publication.
- EDWall-3D 1.1.0 retains 23 tables. R3 requires a certificate for PUMP, FLOW, FEED. Value checks alone cannot show full compliance. Both Synapse profiles refuse this export. R4 retains Pump alternative and Pump series without executable expressions because of syntax and length. The earlier 3D browser reported a completed check and omitted both mask names. The current regression requires the names before and after applying the publication, with no such completion claim.
- R5 uses the same bilingual label and code 001 in two different lists. In R6 one list switches to 002. The other keeps 001 and its original value. R5 can still be exported unchanged. These are synthetic dictionary records. Real licensed dictionaries, approved translations, IDS validation, third-party installations and independent acceptance require distinct evidence.
