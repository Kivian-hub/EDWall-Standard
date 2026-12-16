"""Build a private offline Windows installer from pinned, locally accepted binaries."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from candidate import ROOT, git

KIT = ROOT / "tools/setup"
DESKTOP = ("v1.0.0-rc.2/373f3bbfd0/Soma-1.0.0-rc.2-win64.zip",
           "f9602e73656f7b4b1bd7cd00ccdfe0cec5574b9bdf9169c5351fe3ba6866738b")
SERVER = ("server/b30c2a73dc/SomaServer-1.0.0-preview.20-win64.zip",
          "91dfe97fb512bf2cc9d30529cb2505545542436a8d8719af064bb288a4b428a8")
TRAINING = ("start/b30c2a73dc/SomaStart.exe",
            "d1d9b1c967b16ba39f01d7e6de202b66978adf34b3533698dcf2c4286b91fa48")
REFERENCE = "cfihos-2.0.0.sqlite"


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inputs(spec):
    name, expected = spec
    path = ROOT / "artifacts" / name
    if digest(path) != expected or (path.parent / "SHA256SUMS.txt").read_text().split() != [expected, path.name]:
        raise ValueError("Unexpected input " + name)
    return path


def compile_app(work, name, file, revision, checksum="", files=None):
    from src.ru_ui import MESSAGES
    sources = [KIT / "Window.cs", KIT / file]
    labels = sorted(set(re.findall(r'\bT\("([^"]+)"\)', "".join(s.read_text("utf8") for s in sources))))

    def dictionary(values):
        return "new Dictionary<string,string> {" + ",".join(
            "{" + json.dumps(key) + "," + json.dumps(value) + "}" for key, value in values.items()) + "}"

    strings = work / "Strings.cs"
    from src.i18n import LANGUAGES
    strings.write_text("using System.Collections.Generic;\nstatic class Strings {\n"
                       f'public const string Revision="{revision}", Digest="{checksum}", Language={json.dumps(LANGUAGES["ru"])};\n'
                       "public static readonly Dictionary<string,string> Ru=" +
                       dictionary({label: MESSAGES[label] for label in labels}) + ";\n"
                       "public static readonly Dictionary<string,string> Files=" + dictionary(files or {}) + ";\n}\n",
                       "utf8")
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    args = [str(compiler), "/nologo", "/target:winexe", "/optimize+", "/platform:x64", "/codepage:65001",
            "/win32icon:Soma.ico", "/out:" + name, "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
            "/r:System.IO.Compression.dll", "/r:System.Core.dll"]
    if files:
        args.append("/resource:payload.zip,payload")
    subprocess.run([*args, *map(str, sources), str(strings)], cwd=work, check=True)
    return work / name


def build(trial):
    if not trial and git("status", "--porcelain"):
        raise SystemExit("Build the setup from a clean revision.")
    revision = "trial" if trial else git("rev-parse", "HEAD").decode().strip()
    parent = ROOT / ".local/tmp"
    sys.path.insert(0, str(ROOT))
    with tempfile.TemporaryDirectory(dir=parent, prefix="winsetup-") as tmp:
        work = Path(tmp)
        for key in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME", "XDG_CACHE_HOME"):
            os.environ[key] = tmp
        from PySide6.QtWidgets import QApplication
        from src.ui.appearance import mark
        from src.server.rdl import HASH
        app = QApplication([])
        if not mark(256).save(str(work / "Soma.ico"), "ICO"):
            raise ValueError("Missing icon")
        app.quit()
        controller = compile_app(work, "Soma.exe", "Control.cs", revision)
        payload = work / "payload.zip"
        files = {}
        with ZipFile(payload, "w", compression=ZIP_DEFLATED, compresslevel=6) as package:
            def add(name, data, compression=ZIP_DEFLATED):
                if (name.startswith("/") or ":" in name or "\\" in name or ".." in name.split("/") or
                        ".local" in name.split("/") or name.casefold() in {k.casefold() for k in files}):
                    raise ValueError(name)
                files[name] = hashlib.sha256(data).hexdigest().upper()
                package.writestr(name, data, compress_type=compression)

            add("Soma.exe", controller.read_bytes())
            add("Guide.txt", (ROOT / "docs/SETUP.md").read_text("utf8").encode("utf-8-sig"))
            add("SomaStart.exe", inputs(TRAINING).read_bytes(), ZIP_STORED)
            for spec, folder, dest in [(DESKTOP, "Soma", "Desktop"), (SERVER, "SomaServer", "Server")]:
                with ZipFile(inputs(spec)) as source:
                    for entry in source.infolist():
                        if entry.is_dir():
                            continue
                        base, rel = entry.filename.split("/", 1)
                        if base != folder:
                            raise ValueError(entry.filename)
                        data = source.read(entry)
                        if rel.endswith("/" + REFERENCE):
                            if hashlib.sha256(data).hexdigest() != HASH:
                                raise ValueError("Unexpected bundled library")
                            continue
                        add(dest + "/" + rel, data)
            library = (ROOT / ".local/library" / REFERENCE).read_bytes()
            if hashlib.sha256(library).hexdigest() != HASH:
                raise ValueError("Unexpected local library")
            add(REFERENCE, library)
        result = compile_app(work, "SomaSetup.exe", "Setup.cs", revision, digest(payload).upper(), files)
        if not trial and (git("status", "--porcelain") or git("rev-parse", "HEAD").decode().strip() != revision):
            raise SystemExit("Sources changed during build.")
        out = Path(tempfile.mkdtemp(dir=parent, prefix="setup-test-")) if trial else ROOT / "artifacts/setup" / revision[:10]
        if not trial:
            out.mkdir(parents=True)
        path = out / result.name
        shutil.copyfile(result, path)
        (out / "SHA256SUMS.txt").write_text(f"{digest(path)}  {result.name}\n", "ascii")
        print(path, path.stat().st_size, digest(path), flush=True)


if __name__ == "__main__":
    build(sys.argv[1:] == ["--trial"])
