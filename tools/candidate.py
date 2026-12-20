"""Build only from a clean Git archive into a new local artifact folder."""
import hashlib
import io
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.3.0-rc.1"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def local_reference(cmd, src):
    """Local trials only. Public builds must never collect private libraries implicitly."""
    if "--local-cfihos" not in sys.argv:
        return
    sys.path.insert(0, str(src))
    from src.server.rdl import HASH, BUNDLED
    LIBRARY = ROOT / '.local/library' / BUNDLED.name
    with LIBRARY.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASH:
            raise SystemExit("Unexpected CFIHOS library")
    cmd.extend(["--add-data", str(LIBRARY) + ";src/server"])


def main():
    if git("status", "--porcelain"):
        raise SystemExit("Build requires a clean checkout")
    revision = git("rev-parse", "HEAD").decode().strip()
    out = ROOT / "artifacts" / ("v" + VERSION) / revision[:10]
    with tempfile.TemporaryDirectory(dir=ROOT / ".local/tmp", prefix="build-") as directory:
        src = Path(directory)
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", revision))) as archive:
            archive.extractall(src)
        cmd = []
        local_reference(cmd, src)
        subprocess.run([sys.executable, "-B", "tools/build_desktop.py", *cmd], cwd=src, check=True)
        folder = src / ".local/desktop-rc/Soma"
        shutil.copyfile(src / "docs/STANDARD.md", folder / "README.md")
        (folder / "VERSION.txt").write_text(VERSION + "\n" + revision + "\n", "ascii")
        out.mkdir(parents=True, exist_ok=True)
        archive = Path(shutil.make_archive(str(out / ("Soma-" + VERSION + "-win64")),
                                           "zip", folder.parent, folder.name))
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        (out / "SHA256SUMS.txt").write_text(checksum + "  " + archive.name + "\n", "ascii")
        print(archive, checksum)


if __name__ == "__main__":
    main()
