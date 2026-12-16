"""Soma Server for a local Windows installation under D:/Soma."""
from src.i18n import tr, select_language, LANGUAGES
import argparse
import os
from pathlib import Path
import sqlite3
import sys
import threading
import zipfile

from src.adapters.backup import transfer
from src.adapters.projects import ProjectError, ProjectStore
from src.server.access import exclusive
from src.server.http import listen
from src.server.snapshot import backup, check, restore


def local(value):
    path = Path(value)
    if path.drive and path.drive.lower() != "d:":
        raise ValueError(tr('Use a local path under D:/Soma.'))
    path = path.resolve()
    if Path("D:/Soma") not in path.parents:
        raise ValueError(tr('Use a directory under D:/Soma.'))
    return path


def main():
    options = argparse.ArgumentParser(add_help=False)
    options.add_argument("--language", choices=LANGUAGES, default="en")
    select_language(options.parse_known_args()[0].language)
    parser = argparse.ArgumentParser(parents=[options], description=tr('Soma Server · local installation'))
    parser.add_argument("root")
    commands = parser.add_subparsers(dest="command", required=True)
    for cmd, args in {"init": [], "check": [], "issue": ["name"], "rotate": ["name"],
                      "role": ["name", "role"], "grant": ["project", "name", "role"], "import": ["file"],
                      "export": ["project", "folder"], "backup": ["file"],
                      "restore": ["file", "sha256"]}.items():
        sub = commands.add_parser(cmd)
        for name in args:
            sub.add_argument(name)
    commands.add_parser("serve").add_argument("--stdin", action="store_true")
    args = parser.parse_args()
    cmd = args.command
    root = local(args.root)
    temp = Path("D:/Soma/.local/tmp")
    temp.mkdir(parents=True, exist_ok=True)
    for name in ("TEMP", "TMP", "TMPDIR"):
        os.environ[name] = str(temp)
    if cmd == "restore":
        restore(root, local(args.file), args.sha256)
        return
    if cmd == "init":
        root.mkdir()
    elif not (root / "access.sqlite").is_file() or not (root / "projects").is_dir():
        raise ValueError(tr('Server installation not found.'))
    with exclusive(root) as office:
        if cmd in ("issue", "rotate"):
            print(office.issue(args.name, rotate=cmd == "rotate"))
        elif cmd == "role":
            office.set_role(args.name, args.role)
        elif cmd == "grant":
            office.grant(args.project, args.name, args.role)
        elif cmd == "import":
            print(transfer(local(args.file), office.store).id)
        elif cmd == "export":
            folder = local(args.folder)
            if folder == root or root in folder.parents:
                raise ValueError(tr('Specify a separate folder for Desktop.'))
            print(transfer(office.store.path(args.project), ProjectStore(folder)).id)
        elif cmd == "backup":
            print(backup(office, local(args.file)))
        elif cmd == "check":
            for key in check(office):
                print(key, office.store.open(key).name)
            for grant in office.db.execute("SELECT project,name,role FROM grants ORDER BY project,name"):
                print(*grant)
        elif cmd == "serve":
            check(office)
            with listen(office, lambda: args.language) as server:
                print("http://127.0.0.1:" + str(server.server_port), flush=True)
                if args.stdin:
                    def wait_for_stop():
                        sys.stdin.readline()
                        server.shutdown()
                    threading.Thread(target=wait_for_stop, daemon=True).start()
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ProjectError, ValueError, zipfile.BadZipFile) as exc:
        sys.exit(tr('Error Soma Server · {0}').format(exc))
