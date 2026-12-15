"""Disposable Windows cluster. Never connect to an existing PostgreSQL installation."""

import os
import secrets
import socket
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql


@contextmanager
def isolated_postgres():
    root = Path(__file__).resolve().parents[2]
    work = (root / ".local" / "qa" / "04").resolve()
    binary = Path(os.environ.get("SOMA_PG_BIN", work / "pgsql" / "bin")).resolve()
    if not work.is_relative_to(root) or not binary.is_relative_to(Path("D:/Soma").resolve()):
        raise RuntimeError("Use only the local Soma test workspace")
    work.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="run-", dir=work) as folder:
        run = Path(folder)
        data = run / "data"
        env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
        for key in ("TMP", "TEMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "HOME"):
            env[key] = folder

        def execute(tool, *args):
            # The Windows server inherits open pipes from pg_ctl. Use a local file instead.
            with (run / f"{tool}-{args[0].strip('-')}.log").open("w+b") as out:
                result = subprocess.run(
                    [binary / (tool + ".exe"), *args], env=env, cwd=run,
                    creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                    stdout=out, stderr=subprocess.STDOUT,
                )
                out.seek(0)
                output = out.read()
            if result.returncode:
                raise RuntimeError(f"{tool} failed: {output.decode('utf8', 'replace')}")
            return output

        if b" 17." not in execute("postgres", "--version"):
            raise RuntimeError("PostgreSQL 17 required")
        admin_password = secrets.token_hex(24)
        loader_password = secrets.token_hex(24)
        pwfile = run / "init.pw"
        pwfile.write_text(admin_password + "\n", encoding="ascii")
        try:
            execute("initdb", "-D", data, "--no-locale", "-E", "UTF8", "-A", "scram-sha-256",
                    "-U", "soma_admin", "--pwfile", pwfile)
        finally:
            pwfile.unlink()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        params = dict(host="127.0.0.1", hostaddr="127.0.0.1", port=port, connect_timeout=5,
                      client_encoding="UTF8", sslmode="disable", gssencmode="disable", autocommit=True)
        log = run / "server.log"
        try:
            execute("pg_ctl", "start", "-w", "-D", data, "-l", log,
                    "-o", f"-h 127.0.0.1 -p {port} -c log_min_error_statement=panic")
            admin = dict(**params, user="soma_admin", password=admin_password)
            with psycopg.connect(**admin, dbname="postgres") as db:
                actual = Path(db.execute("SHOW data_directory").fetchone()[0]).resolve()
                if actual != data.resolve() or db.info.server_version // 10000 != 17:
                    raise RuntimeError("Unexpected test server")
                db.execute("CREATE DATABASE soma_04")
                db.execute(sql.SQL("CREATE ROLE soma_loader LOGIN PASSWORD {}").format(
                    sql.Literal(loader_password)))
            with psycopg.connect(**admin, dbname="soma_04") as owner:
                yield owner, dict(**params, dbname="soma_04", user="soma_loader", password=loader_password)
        finally:
            if (data / "postmaster.pid").exists():
                execute("pg_ctl", "stop", "-D", data, "-m", "fast", "-w")
