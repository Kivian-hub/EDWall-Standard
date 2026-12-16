# Synapse 2 · extended exchange

16 December 2026 · I27–I31, I34, I36–I37, I41–I44 · partial acceptance. Source changes based on 7d7a5b780b. Windows x64, Python 3.14, Node 24, Chromium 159. Synthetic data only.

## Isolation and reproduction

The receiver is a new Vite build of a previously isolated 2.2.0-beta.1 QA fixture inside Soma. The source fixture uses index-1Znl3uks.js, SHA-256 9be48dd123c33e3b8849db006a8d99ad79fc60efb0e611c21dc8d86c9c50f07d. It contains three demo assets and no operational databases. Offline dependencies were installed beneath .local/synapse-lab from the local npm cache. The installed portal is outside the build and test paths.

From the Soma root with the project's Python environment and local temporary directories, run the following commands. Building requires the local fixture and offline dependencies. A new build gets a new sandbox. Previous builds remain in place.

```
python -B -m tools.synapse_lab
python -B -m tools.synapse_lab --smoke
python -B -m unittest tests.unit.test_extended
python -B -m tests.integration.synapse_lab
python -B -m tools.synapse_lab --start
```

The last command opens the isolated portal on a dynamic loopback port. Press Enter in its console to close. Import only [schema 2.0.0](../../schemas/exchange/2.0.0/README.md) into this copy. In Soma use Profiles and Full standard, selecting Isolated copy in each. Unpack CSV first. The installed option remains the default for existing publications.

## Evidence

Source run .local/synapse-lab/source-z_6_xoep used the Server CLI, backup and restore, Chromium downloads of R1, R2 and R1 again, and a return to a separate project store. The restored database passed integrity and foreign key checks. Its returned project matched the source database dump. The receiver served index-DtjYmxA3.js, SHA-256 8df6b78aa67a64eeed32461a7ff80927a72d18a0048f73b59016f0b3a1100059.

| Route | Read | Store | Apply |
|---|---|---|---|
| CSV | 27 files and schema checked by the receiver | Two packages and two history rows. Every cell matched by primary key | R1 and reopened R2 matched the cases below |
| Excel | 27 sheets checked separately on a second copy | Same two publications with identical typed rows | Same cards after a separate restart |

- R1 accepted 1140-UP-001 and ALT-007. R2 accepted 01140-UP-001 and ALT-0099 instead. The foreign motor tag failed and the unmapped class remained unresolved.
- The second validation template accepted 1140-P+-001-A and rejected 1140-P+-01. Two dash positions shared one element. The scoped sequence retained Area and Code. The allocation-only literal SKIP-ALLOCATION failed validation.
- The pump showed the AREA property, North taxonomy, configuration X01 and 1,10, optional flow at FEED, required flow at detailed design and a passport at delivery. Nine source tags and the geometry link stayed unchanged.
- Each format rejected missing ClassRules, version 9.9.9, duplicate class, unknown attribute, position 79, expression tampering, unknown role and unknown purpose. The active state was unchanged after every rejection. R1 repeat did not duplicate or reactivate a package.
- Two source formats by two target formats retained every row in Soma. Recreating an effective draft retained the synthetic definitions. The taxonomy default test exposed an incomplete attribute reconstruction. Reusing full attribute decoding fixed it. A long Unicode definition crossed multiple cells and survived both receivers.

Production scale, unrestricted source expressions, all kinds of configured object, automatic number reservation and execution of every reference-data constraint remain unverified. No installed receiver upgrade, production import, remote release or closure of earlier roadmap stages 40–42.
