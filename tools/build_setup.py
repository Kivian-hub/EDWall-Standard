"""Build a private offline Windows installer from pinned, locally accepted binaries."""
import hashlib
import io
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
DESKTOP = ("v1.0.0-rc.3/ddc2b2ac71/Soma-1.0.0-rc.3-win64.zip",
           "31862af572947948eb9af7cea8b8cf7176eb7b11379c9ce06480327142031f9e")
SERVER = ("server/7e508e264a/SomaServer-1.0.0-preview.21-win64.zip",
          "6aa3d20a4013f216f972f72dd3635a1299a3ae0669245abaebfa51e5b2542e71")
TRAINING = ("start/ddc2b2ac71/SomaStart.exe",
            "689201c3e6de96f2120712ec1ea7b80631cf115bfac911c4a133a13796d07da6")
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


def previous_files():
    old = inputs(("setup/9de3ea0382/SomaSetup.exe",
                  "8f5e822eab9a7fffb5debdf055534e88ec7567548a4d44ea738dbc51b6c7a2f1")).read_bytes()
    with ZipFile(io.BytesIO(old[old.index(b"PK\x03\x04"):old.rindex(b"PK\x05\x06")+22])) as package:
        return {name: hashlib.sha256(package.read(name)).hexdigest().upper() for name in package.namelist()}


def compile_app(work, name, file, revision, checksum="", files=None):
    from src.ru_ui import MESSAGES
    sources = [KIT / "Window.cs", KIT / "Machine.cs", KIT / file]
    if files:
        sources.append(KIT / "Deployment.cs")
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
                       "public static readonly Dictionary<string,string> Previous=" +
                       dictionary(previous_files() if files else {}) + ";\n"
                       "public static readonly Dictionary<string,string> Files=" + dictionary(files or {}) + ";\n}\n",
                       "utf8")
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    args = [str(compiler), "/nologo", "/utf8output", "/target:winexe", "/optimize+", "/platform:x64", "/codepage:65001",
            "/win32icon:Soma.ico", "/out:" + name, "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
            "/r:System.IO.Compression.dll", "/r:System.Core.dll", "/r:System.ServiceProcess.dll",
            "/r:System.Security.dll", "/r:Microsoft.CSharp.dll"]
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
        service = compile_app(work, "SomaService.exe", "Service.cs", revision)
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
            add("Server/SomaService.exe", service.read_bytes())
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
