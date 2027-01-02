"""EDWall-Standard Server CLI and managed HTTPS worker."""
from src.i18n import tr, select_language, LANGUAGES
import argparse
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
from src.support.server import lookup


def error_message(exc):
    """Do not send file paths, catalogue diagnostics or driver details to the console."""
    if isinstance(exc, zipfile.BadZipFile):
        return tr("Cannot read file")
    if isinstance(exc, FileExistsError):
        return tr("Specify a new directory.")
    if isinstance(exc, (OSError, sqlite3.Error)):
        return tr("Storage error.")
    message = str(exc)
    if message.startswith("[") or ".soma.sqlite" in message:
        return tr("Project database integrity failure.")
    return message


def local(value):
    path = Path(value).resolve()
    if not path.name or path.drive.startswith("\\\\"):
        raise ValueError(tr("Select a local folder or file."))
    return path


def main():
    if len(sys.argv) == 1 and sys.platform == "win32":
        from src.server.first_run import start_training
        sys.exit(start_training())
    options = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    options.add_argument("--language", choices=LANGUAGES, default="en")
    select_language(options.parse_known_args()[0].language)
    parser = argparse.ArgumentParser(parents=[options], allow_abbrev=False, description=tr('EDWall-Standard Server · local installation'))
    parser.add_argument("root")
    commands = parser.add_subparsers(dest="command", required=True)
    for cmd, args in {"init": [], "check": [], "issue": ["name"], "rotate": ["name"],
                      "role": ["name", "role"], "grant": ["project", "name", "role"], "import": ["file"],
                      "export": ["project", "folder"], "backup": ["file"],
                      "register-ranges": ["project", "folder", "sha256"],
                      "setup-ranges": ["folder"], "replace-range-key": [],
                      "register": ["file"], "support": ["number"], "restore": ["file", "sha256"]}.items():
        sub = commands.add_parser(cmd)
        for name in args:
            sub.add_argument(name)
    serving = commands.add_parser("serve")
    serving.add_argument("--stdin", action="store_true")
    serving.add_argument("--lan", nargs=4, metavar=("IP/PREFIX", "PORT", "CERT", "KEY"))
    args = parser.parse_args()
    cmd = args.command
    root = local(args.root)
    if cmd in ("setup-ranges", "replace-range-key"):
        from src.server.range_setup import launch
        return launch(root, local(args.folder) if cmd == "setup-ranges" else None)
    if cmd == "restore":
        restore(root, local(args.file), args.sha256)
        return
    if cmd == "init":
        if not root.is_dir() or any(root.iterdir()):
            root.mkdir()
    elif not (root / "access.sqlite").is_file() or not (root / "projects").is_dir():
        raise ValueError(tr('Server installation not found.'))
    if cmd == "support":
        print(lookup(root, args.number))
        return
    with exclusive(root) as office:
        if cmd in ("issue", "rotate"):
            print(office.issue(args.name, rotate=cmd == "rotate"))
        elif cmd == "register-ranges":
            from src.server import authority, range_control
            print(authority.encode(range_control.provision(office.db, args.project, local(args.folder), args.sha256)))
        elif cmd == "register":
            from src.exchange.recheck import parse
            from src.server import authority
            authority.configure(office.db, parse(local(args.file).read_bytes()))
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
            lan = None
            if args.lan:
                ip, port, cert, key = args.lan
                lan = (ip, int(port), local(cert), local(key))
            with listen(office, lambda: args.language, lan=lan) as server:
                print(server.scheme + "://127.0.0.1:" + str(server.server_port), flush=True)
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
    # Redirected Windows output otherwise uses the machine's legacy code page.
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, sqlite3.Error, ProjectError, ValueError, zipfile.BadZipFile) as exc:
        sys.exit(tr('Error EDWall-Standard Server · {0}').format(error_message(exc)))
