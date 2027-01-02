"""Local-only training workspace for the Windows Server executable."""
from contextlib import contextmanager
import os
import tempfile
import threading
from pathlib import Path
import sqlite3

from src.adapters.projects import ProjectError
from src.server.access import exclusive
from src.server.http import listen
from src.server.launch import LocalLogin
from src.server.snapshot import check


@contextmanager
def practice(home):
    """Create once. Never take ownership of a team server or grant review rights."""
    owner = "practice"
    marker = "personal-workspace"
    if not home.exists():
        home.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=home.parent) as work:
            stage = Path(work) / "new"
            stage.mkdir()
            with exclusive(stage) as office:
                office.issue(owner)
                office.set_role(owner, "Creator")
            (stage / marker).write_text(owner, encoding="ascii")
            stage.rename(home)
    for name in (marker, "access.sqlite", "lock.sqlite", "projects"):
        path = home / name
        if not path.exists() or path.resolve() != path:
            raise ValueError
    if (home / marker).read_text(encoding="ascii") != owner:
        raise ValueError
    with exclusive(home) as office:
        check(office)
        if list(office.db.execute("SELECT name FROM users")) != [(owner,)]:
            raise ValueError
        with listen(office, lambda: "en") as server:
            server.service = LocalLogin(server.service, office, [owner])
            worker = threading.Thread(target=server.serve_forever, args=(0.1,))
            worker.start()
            try:
                ticket = server.service.ticket(owner)
                yield f"http://127.0.0.1:{server.server_port}/#open={ticket}"
            finally:
                server.shutdown()
                worker.join()


def start_training():
    print("EDWall Standard · Local practice / Учебный проект на этом компьютере")
    print("For team access, use your administrator's address and personal key.")
    print("Для совместной работы запросите у администратора адрес и личный ключ.")
    try:
        base = os.environ.get("LOCALAPPDATA")
        if not base or not Path(base).is_absolute():
            raise ValueError
        parent = Path(base).resolve()
        home = parent / "EDWall" / "Standard" / "Training"
        if home.resolve() != home or parent.drive.startswith("\\\\"):
            raise ValueError
        with practice(home) as url:
            os.startfile(url)
            print("Projects / Проекты   %LOCALAPPDATA%\\EDWall\\Standard\\Training")
            print("Save your work and close the browser tab before stopping.")
            print("Перед остановкой сохраните работу и закройте вкладку.")
            input("Press Enter to stop / Для остановки нажмите Enter. ")
    except (OSError, sqlite3.Error, ProjectError, ValueError):
        print("Cannot open the practice workspace. Check the folder and close any other instance.")
        print("Проверьте доступ к папке учебного проекта и закройте вторую копию программы.")
        input("Press Enter to close / Для выхода нажмите Enter. ")
        return 1
    return 0
