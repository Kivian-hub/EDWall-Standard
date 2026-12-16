# Synapse 2.0.0 · local receiver only

Use profile Synapse / 2. Select **Isolated copy** in the draft check and the published inventory. Send one Excel workbook or extract all 27 CSV files to a clean directory. The lab receiver accepts only this version. Keep [1.0.0](../1.0.0/README.md) for the existing portal.

The [schema](schema.json) retains the original 22 table layouts, adds the general class role and restricts the destination to Synapse. Existing cell escaping, null markers and typed strings are unchanged. There is no third exchange format.

| Additional table | Meaning |
|---|---|
| Definitions | One stable ID and record kind per definition. The payload is compact JSON text, with Unicode retained and keys sorted. Composition exports pinned source identities and checksums without its editable base snapshot. |
| DefinitionChunks | Append by position from 1 after the first 15,000 Unicode characters in Definitions. Parse only after joining. This keeps long definitions within the Excel cell limit. |
| ClassProperties | Nearest assignment per class and attribute, including not applicable. The source property holds cardinality, validation and local overrides. |
| ClassTemplates | Effective class assignments in order from 1 with the declaring class, purpose and either a full ECMAScript validation expression or a limitation. Allocation and None do not contribute validation expressions. |
| TemplateParts | Occurrences in order from 1. Two occurrences may share an element. A source resolves to an attribute of the receiving class. Settings retain local overrides and sequence scope. |

The package ID binds all cells. For each row hash the UTF-8 encoding of the compact JSON array containing the table name and the row object without package_id. Sort object keys lexicographically. Encode the resulting SHA-256 values as lowercase hex, sort them and hash their concatenation with SHA-256. This detects accidental changes across files. It provides no proof of authorship.

The legacy class mask and supported validation alternatives are combined by logical OR. Match the entire tag with case preserved. Check raw spellings too. A failed match with a non-executable alternative gives an unavailable result. Expressions over the supported limit, unsupported regex constructs and source constraints that cannot be represented are reported in the inventory. Allocation does not issue or reserve numbers.

Class cards show templates, property constraints, taxonomy paths and configuration values. Storage of other definitions does not imply execution of every constraint. The lab retains the existing 32 MiB and 100,000-row receiver limits. Effective project copies do not recreate live library links, working changes, permissions or approval history. See [acceptance](../../../docs/acceptance/synapse-2.md).
