"""Build a separate onedir Windows server from a clean local revision."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from candidate import git, ROOT, VERSION, reference_args, reference_options, write_distribution_metadata


def main():
    include_reference = reference_options()
    if git("status", "--porcelain") or sys.platform != "win32":
        raise SystemExit("Clean Windows checkout required")
    revision = git("rev-parse", "HEAD").decode().strip()
    out = ROOT / "artifacts/server" / revision[:10]
    if not include_reference:
        out /= "no-rdl"
    scratch = ROOT / ".local/tmp"
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch, prefix="server-") as directory:
        src = Path(directory)
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", revision))) as archive:
            archive.extractall(src)
        env = os.environ.copy()
        for key in ("TEMP", "TMP", "TMPDIR", "PYINSTALLER_CONFIG_DIR", "XDG_CACHE_HOME",
                    "PYTHONUSERBASE", "APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE"):
            path = src / "build" / key
            path.mkdir(parents=True)
            env[key] = str(path)
        original_pythonpath = env.pop("PYTHONPATH", None)
        packages = None
        candidates = []
        if os.environ.get("TECTUM_PACKAGES"):
            candidates.append(Path(os.environ["TECTUM_PACKAGES"]))
        if original_pythonpath:
            candidates.extend(Path(entry) for entry in original_pythonpath.split(os.pathsep) if entry)
        candidates.append(ROOT / ".local/python-packages")
        for candidate in candidates:
            if (candidate / "PyInstaller/__main__.py").is_file():
                packages = candidate
                break
        if packages is not None:
            env["PYTHONPATH"] = str(packages)
        cmd = [sys.executable, "-B", "-m", "PyInstaller", "--onedir", "--console",
               "--icon", "docs/images/edwall.ico",
               "--name", "EDWall-Standard-Server", "--noupx", "--log-level", "WARN"]
        for version in ("1.0.0", "1.1.0", "2.0.0"):
            cmd.extend(["--add-data", f"schemas/exchange/{version}/schema.json;schemas/exchange/{version}"])
        for file in ("index.html", "style.css", "tokens.css", "workbench.css", "print.css", "app.js", "studio.js", "forms.js", "registers.js", "dependencies.js", "relationships.js", "discovery.js", "management.js", "search.js"):
            cmd.extend(["--add-data", "src/server/" + file + ";src/server"])
        cmd.extend(["--add-data", "schemas/units/1.0.0/schema.json;schemas/units/1.0.0"])
        cmd.extend(reference_args(src, include_reference))
        subprocess.run(cmd + ["soma_server.py"], cwd=src, env=env, check=True)
        folder = src / "dist/EDWall-Standard-Server"
        write_distribution_metadata(src, folder, revision, include_reference)
        # The generic desktop packager removes all redistributable DLLs, including
        # the interpreter's own dependencies. Ship only CPython's app-local copies.
        for dll in ("vcruntime140.dll", "vcruntime140_1.dll"):
            shutil.copyfile(Path(sys.base_prefix) / dll, folder / "_internal" / dll)
        shutil.copyfile(src / "docs/THIRD-PARTY-NOTICES-Server.txt", folder / "THIRD-PARTY-NOTICES.txt")
        out.mkdir(parents=True, exist_ok=True)
        name = f"EDWall-Standard-Server-{VERSION}-win64" + ("" if include_reference else "-no-rdl")
        path = Path(shutil.make_archive(str(out / name),
                                        "zip", folder.parent, folder.name))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        (out / "SHA256SUMS.txt").write_text(digest + "  " + path.name + "\n", "ascii")
        print(path, digest)


if __name__ == "__main__":
    main()
