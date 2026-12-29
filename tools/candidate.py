"""Build only from a clean Git archive into a new local artifact folder."""
import argparse
import hashlib
import io
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.version import VERSION


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def reference_options():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--local-cfihos", action="store_true",
                        help="Include the reference data for local pilot use only.")
    return parser.parse_args().local_cfihos


def reference_args(src, include_reference):
    """Local trials only. Public builds must never collect private libraries implicitly."""
    if not include_reference:
        return ["--exclude-module", "src.model.ru"]
    sys.path.insert(0, str(src))
    from src.server.rdl import HASH, BUNDLED
    LIBRARY = ROOT / '.local/library' / BUNDLED.name
    with LIBRARY.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASH:
            raise SystemExit("Unexpected CFIHOS library")
    return ["--add-data", str(LIBRARY) + ";src/server"]


def write_distribution_metadata(src, folder, revision, include_reference):
    for name in ("LICENSE", "NOTICE"):
        shutil.copyfile(src / name, folder / name)
    guide = (src / "docs/STANDARD.md").read_text(encoding="utf-8")
    base = f"https://github.com/Kivian-hub/EDWall-Standard/blob/{revision}/"
    for name in ("SUPPORT.md", "SECURITY.md"):
        guide = guide.replace("../" + name, base + name)
    (folder / "README.md").write_text(guide, encoding="utf-8")
    (folder / "VERSION.txt").write_text(VERSION + "\n" + revision + "\n", "ascii")
    if not include_reference:
        # Windows supplies UCRT. Users install the official Microsoft VC++ runtime.
        for path in folder.rglob("*.dll"):
            name = path.name.lower()
            if name in {"ucrtbase.dll", "opengl32sw.dll"} or re.fullmatch(
                    r"(?:api-ms-win-.+|(?:msvcp|vcruntime|concrt|vcomp|vcamp)140(?:_.+)?)\.dll", name):
                path.unlink()


def main():
    include_reference = reference_options()
    if git("status", "--porcelain"):
        raise SystemExit("Build requires a clean checkout")
    revision = git("rev-parse", "HEAD").decode().strip()
    out = ROOT / "artifacts" / ("v" + VERSION) / revision[:10]
    if not include_reference:
        out /= "no-rdl"
    scratch = ROOT / ".local/tmp"
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch, prefix="build-") as directory:
        src = Path(directory)
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", revision))) as archive:
            archive.extractall(src)
        cmd = reference_args(src, include_reference)
        subprocess.run([sys.executable, "-B", "tools/build_desktop.py", *cmd], cwd=src, check=True)
        folder = src / ".local/desktop-rc/Soma"
        write_distribution_metadata(src, folder, revision, include_reference)
        out.mkdir(parents=True, exist_ok=True)
        name = f"Soma-{VERSION}-win64" + ("" if include_reference else "-no-rdl")
        archive = Path(shutil.make_archive(str(out / name),
                                           "zip", folder.parent, folder.name))
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        (out / "SHA256SUMS.txt").write_text(checksum + "  " + archive.name + "\n", "ascii")
        print(archive, checksum)


if __name__ == "__main__":
    main()
