# Schemas

Versioned machine-readable schemas for reference library mapping and standard exchange.

- **Reference library mapping** (CFIHOS 2.0.0 Extended import profile, supplied separately without proprietary data):
  - [cfihos/2.0.0/profile.json](cfihos/2.0.0/profile.json)
  - [cfihos/2.0.0/keys.json](cfihos/2.0.0/keys.json)
- **Standard exchange**:
  - [1.0.0](exchange/1.0.0/README.md) ([schema.json](exchange/1.0.0/schema.json)) — 22 core tables for CSV and XLSX packages ([export overview](../docs/EXPORT.md))
  - [2.0.0](exchange/2.0.0/README.md) ([schema.json](exchange/2.0.0/schema.json)) — extended Synapse copy (27 tables)
  - [3.0.0](exchange/3.0.0.md) — local archive bundle with stable unit definitions

Incompatible format changes introduce a new schema version while keeping previous versions intact so published revisions remain reproducible.
