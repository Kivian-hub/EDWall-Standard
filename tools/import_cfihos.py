"""Import the pinned local Extended release. Never replace an existing library."""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.adapters.library import LIBRARY, import_library, open_library


def main():
    try:
        created = import_library()
        with open_library() as db:
            print("Создана библиотека" if created else "Библиотека уже проверена, изменений нет")
            print(LIBRARY)
            print("Таблиц, строк, TERMINATED:",
                  *db.execute("SELECT count(*),sum(rows),sum(terminated) FROM catalog").fetchone())
            print("Точные связи:", db.execute("SELECT count(*) FROM link").fetchone()[0])
            for kind, count in db.execute("SELECT kind,count(*) FROM issue GROUP BY kind"):
                print(kind, count)
    except (OSError, sqlite3.Error, ValueError) as exc:
        sys.exit(f"CFIHOS: {exc}")


if __name__ == "__main__":
    main()
