"""Load a local Soma publication using the PostgreSQL environment for credentials."""
import argparse
from pathlib import Path

import psycopg

from src.adapters.postgres import load, setup
from src.exchange.reader import read_package


def main():
    parser = argparse.ArgumentParser(description="Загрузка стандарта Soma в PostgreSQL")
    parser.add_argument("database")
    parser.add_argument("--port", type=int, default=5432)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--setup", action="store_true", help="Создать пустую схему soma")
    choice.add_argument("--package", type=Path, help="Папка CSV или книга XLSX")
    args = parser.parse_args()
    try:
        data = None if args.setup else read_package(args.package)
        with psycopg.connect(dbname=args.database, host="127.0.0.1", hostaddr="127.0.0.1",
                             port=args.port, autocommit=True, connect_timeout=5) as db:
            if args.setup:
                setup(db)
                print("Схема soma создана")
            else:
                header = data["Manifest"][0]
                print(header["project_id"], header["revision"],
                      "загружена" if load(db, data) else "уже загружена")
    except (ValueError, OSError, psycopg.Error) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
