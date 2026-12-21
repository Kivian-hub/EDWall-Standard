# Tests

- `unit/` — unit and service tests covering the domain model, inheritance, units, tagging masks, exchange contracts, Server API, Portable worker protocol, and UI shell invariants.
- `fixtures/` — synthetic datasets with known expected outputs:
  - [DEMO-02 control fixture](fixtures/control/README.md) (`R1` / `R2` rules from [TAGGING](../docs/TAGGING.md) and [EXPORT](../docs/EXPORT.md))
  - [Release 1.3 graph & unit fixtures](fixtures/release13/README.md)
- `integration/workbook.py` — XLSX reader helper shared by exchange round-trip tests.

The full suite requires **Node.js** on PATH for the browser code. CI uses Node.js 24. Check with `node --version`. Follow [the setup instructions](../CONTRIBUTING.md) first. A successful run has zero skipped tests.

From the repository root run the following command.

```powershell
python -B -m unittest discover -s tests/unit -v
```

Tests run offline on synthetic data only and create temporary directories for test data.
