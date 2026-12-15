"""Offline CFIHOS 2.0 Extended inspection. Writes only to standard output."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.adapters.cfihos import PROFILE, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / ".local/sources/cfihos-2.0")
    parser.add_argument("--json", action="store_true", help="Include field rules and sheet XML hashes")
    args = parser.parse_args()
    try:
        profile = json.loads(PROFILE.read_text(encoding="utf-8"))
        tables = verify(args.folder, profile)
    except ValueError as exc:
        sys.exit(f"CFIHOS: {exc}")
    if args.json:
        for sheet, values in tables.items():
            profile["tables"][sheet]["sheet_xml_sha256"] = values["sheet_xml_sha256"]
        print(json.dumps(profile, indent=2, ensure_ascii=True))
        return
    print("CFIHOS Extended 2.0.0 | 4 SHA-256 OK")
    print("Fields    Rows  Terminated  Sheet")
    for sheet, item in tables.items():
        print(f"{item['fields']:6} {item['rows']:7} {item['terminated']:11}  {sheet}")
    totals = [sum(t[key] for t in tables.values()) for key in ("fields", "rows", "terminated")]
    print(f"{totals[0]:6} {totals[1]:7} {totals[2]:11}  Total: {len(tables)} tables")


if __name__ == "__main__":
    main()
