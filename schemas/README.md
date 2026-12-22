# Schemas

Versioned machine-readable schemas for reference library mapping and standard exchange.

- **Reference library mapping** (CFIHOS 2.0.0 Extended import profile and keys included, proprietary data excluded):
  - [cfihos/2.0.0/profile.json](cfihos/2.0.0/profile.json)
  - [cfihos/2.0.0/keys.json](cfihos/2.0.0/keys.json)
- **Standard exchange**:
  - [1.0.0](exchange/1.0.0/README.md) ([schema.json](exchange/1.0.0/schema.json)) — 22 core tables for CSV and XLSX packages ([export overview](../docs/EXPORT.md))
  - [1.1.0](exchange/1.1.0/README.md) ([schema.json](exchange/1.1.0/schema.json)) — full EDWall-3D publication and ordered class masks (23 tables)
  - [2.0.0](exchange/2.0.0/README.md) ([schema.json](exchange/2.0.0/schema.json)) — extended Synapse copy (27 tables)
  - [3.0.0](exchange/3.0.0.md) — local archive bundle with stable unit definitions

A breaking format change requires a new schema version. Keep the earlier version to interpret published records. For repeat exports, [compare data by key](../docs/EXPORT.md#compare-exports).
