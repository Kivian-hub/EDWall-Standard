"""Build a standalone EDWall-Standard HTML from the installed offline dependencies."""

import argparse
import base64
from copy import copy
import hashlib
from html import escape
import io
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.i18n import tr, using_language
from src.version import PORTABLE_VERSION

PORTABLE = ROOT / "src/portable"
SERVER = ROOT / "src/server"


def _default_packages():
    explicit = os.environ.get("TECTUM_PACKAGES")
    if explicit:
        return Path(explicit)
    for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if entry:
            candidate = Path(entry)
            if (candidate / "openpyxl" / "__init__.py").is_file():
                return candidate
    return ROOT / ".local/python-packages"
PYODIDE_FILES = (
    "pyodide.js", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip",
)
MACHOLIB_NOTICE = "ctypes/macholib/README.ctypes"
LIBRARY_OMISSIONS = frozenset({
    "ctypes/macholib/fetch_macholib", "ctypes/macholib/fetch_macholib.bat",
    MACHOLIB_NOTICE, "tomllib/mypy.ini", "_pyrepl/mypy.ini", "site-packages/README.txt",
})
PACKAGING_NOTE = (
    "EDWall retains the CPython runtime and all library modules unchanged. "
    "The packaged library omits development scripts, type-checker settings and a directory guide. "
    "The original macholib notice is reproduced separately below."
)
DEPENDENCIES = ("openpyxl", "xlsxwriter", "et_xmlfile")
SOURCE_PACKAGES = ("adapters", "exchange", "model", "portable", "server", "translations")
EXCLUDED = {
    "model/ru.py", "server/browser.py", "server/http.py", "server/launch.py",
    "adapters/cfihos.py", "adapters/library.py", "adapters/postgres.py",
}
SCRIPT_REF = re.compile(r'<script defer src="/([a-z0-9_.-]+)"></script>')
STYLE_REF = re.compile(r'<link rel="stylesheet" href="/([a-z0-9_.-]+)">')
TRANSLATION = re.compile(r"\[\[t:([^\]]+)\]\]")
CSP = (
    "default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; style-src 'unsafe-inline'; "
    "img-src data: blob:; worker-src blob:; frame-src 'self' blob:; connect-src 'none'; "
    "base-uri 'none'; form-action 'none'; object-src 'none'"
)


def source_files(packages):
    source = ROOT / "src"
    versions = {name.lower(): version for name, version in re.findall(
        r"^([\w-]+)==([\d.]+)", (ROOT / "requirements.txt").read_text("utf-8"), re.MULTILINE)}
    for name in ("LICENSE", "NOTICE"):
        yield Path(name), ROOT / name
    for path in (source / "demo.py", source / "i18n.py", source / "ru_ui.py"):
        yield path.relative_to(ROOT), path
    for name in SOURCE_PACKAGES:
        for path in sorted((source / name).rglob("*.py")):
            if path.relative_to(source).as_posix() in EXCLUDED:
                continue
            yield path.relative_to(ROOT), path
    for path in sorted((ROOT / "schemas").rglob("*.json")):
        if path.relative_to(ROOT / "schemas").parts[0] != "cfihos":
            yield path.relative_to(ROOT), path
    for name in DEPENDENCIES:
        package = packages / name
        metadata = sorted(packages.glob(f"{name}-*.dist-info"))
        if not (package / "__init__.py").is_file() or len(metadata) != 1:
            raise FileNotFoundError(f"Install the offline {name} package under {packages}")
        if metadata[0].name != f"{name}-{versions[name]}.dist-info":
            raise ValueError(f"Unexpected version of {name}")
        for path in sorted(package.rglob("*.py")):
            yield path.relative_to(packages), path
        for path in sorted(metadata[0].rglob("*")):
            if path.is_file() and path.name.startswith(("LICEN", "COPYING", "AUTHORS")):
                yield path.relative_to(packages), path


def source_archive(packages):
    if not (PORTABLE / "engine.py").is_file():
        raise FileNotFoundError("The Portable engine is missing.")
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for relative, path in source_files(packages):
            member = ZipInfo(relative.as_posix())
            archive.writestr(member, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def translate(text, locale):
    with using_language(locale):
        return TRANSLATION.sub(lambda match: tr(match[1]), text.replace("[[language]]", locale))


def inline_script(source):
    safe_source = re.sub(r"</script", r"<\\/script", source, flags=re.IGNORECASE)
    return f"<script>\n{safe_source}\n</script>"


def localized_interface(locale):
    template = (SERVER / "index.html").read_text(encoding="utf-8")
    referenced = SCRIPT_REF.findall(template)
    if not referenced or len(referenced) != len(set(referenced)):
        raise ValueError("The Standard web shell must reference each local script exactly once.")
    template = SCRIPT_REF.sub("", template)
    template, count = STYLE_REF.subn(
        lambda match: "<style>\n" + (SERVER / match[1]).read_text(encoding="utf-8") + "\n</style>",
        template,
    )
    if not count or re.search(r"<(script|link)\b", template, re.IGNORECASE):
        raise ValueError("The Standard web shell contains unresolved resource tags.")
    closing = re.search(r"</html>\s*$", template)
    if closing is None:
        raise ValueError("The Standard web shell is missing its closing tag.")
    search = json.dumps(translate((SERVER / "search.js").read_text(encoding="utf-8"), locale))
    scripts = [f"""globalThis.standardPortable = parent.standardPortable;
function createPortableSearchWorker() {{
    const url = URL.createObjectURL(new Blob([{search}], {{type: 'text/javascript'}}));
    try {{ return new Worker(url); }} finally {{ URL.revokeObjectURL(url); }}
}}"""]
    for name in referenced:
        scripts.append(translate((SERVER / name).read_text(encoding="utf-8"), locale))
    scripts.append("standardPortable.attach(window);")
    return translate(template[:closing.start()], locale) + "\n" + "\n".join(map(inline_script, scripts)) + "\n</html>"


def data_tag(name, value):
    encoded = base64.b64encode(value).decode("ascii")
    return f'<script id="portable-file-{name}" type="application/octet-stream">{encoded}</script>'


def distribution_library(value):
    """Repackage the pinned input without mutating the offline installation."""
    output = io.BytesIO()
    with ZipFile(io.BytesIO(value)) as original, ZipFile(output, "w") as target:
        names = original.namelist()
        if not LIBRARY_OMISSIONS.issubset(names) or len(names) != len(set(names)):
            raise ValueError("Review the changed standard library layout before packaging.")
        credits = original.read(MACHOLIB_NOTICE).decode("utf-8")
        target.comment = original.comment
        for member in original.infolist():
            if member.filename not in LIBRARY_OMISSIONS:
                target.writestr(copy(member), original.read(member), compresslevel=9)
    return output.getvalue(), credits


def runtime_assets(pyodide):
    # Package the very same bytes that passed verification, including the license.
    files = {}
    for line in (PORTABLE / "pyodide.sha256").read_text("ascii").splitlines():
        expected, name = line.split()
        data = (pyodide / name).read_bytes()
        if name in files or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected offline runtime input: {name}")
        files[name] = data
    if set(files) != {*PYODIDE_FILES, "LICENSE"}:
        raise ValueError("Unexpected offline runtime file list.")
    for name in ("pyodide.js", "pyodide.asm.mjs"):
        files[name] = re.sub(rb"(?m)^//# sourceMappingURL=[^\r\n]*(?:\r?\n)?", b"", files[name])
    files["python_stdlib.zip"], credits = distribution_library(files["python_stdlib.zip"])
    return files, credits


def build(output, pyodide, packages, third_party_notices=None):
    assets, credits = runtime_assets(pyodide)
    locales = json.dumps({locale: localized_interface(locale) for locale in ("en", "ru")}, ensure_ascii=False)
    locales = locales.replace("<", r"\u003c")
    notices = [(ROOT / name).read_text("utf-8") for name in ("NOTICE", "LICENSE")]
    notices.append("Pyodide 314.0.7 source (MPL-2.0)\nhttps://github.com/pyodide/pyodide/tree/314.0.7")
    notices.append(assets["LICENSE"].decode("utf-8"))
    third_party = third_party_notices.read_text("utf-8") if third_party_notices else ""
    old_note = "The EDWall packager does not edit the CPython runtime or its standard library."
    if old_note in third_party:
        notices.append(third_party.replace(old_note, PACKAGING_NOTE))
    else:
        notices.extend((third_party, PACKAGING_NOTE))
    notices.append(credits)
    output.parent.mkdir(parents=True, exist_ok=True)
    scratch = NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=output.parent, delete=False)
    pending = Path(scratch.name)
    try:
        with scratch as html:
            html.write(f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
                       f'<meta http-equiv="Content-Security-Policy" content="{CSP}">\n'
                       '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
                       f'<meta name="version" content="{PORTABLE_VERSION}">\n'
                       '<title>EDWall-Standard Portable</title>\n</head>\n<body>\n')
            mark = (ROOT / "docs/images/edwall.svg").read_text("utf-8").strip()
            mark = mark.replace('="240"', '="46"').replace('role="img" aria-label="EDWall"', 'aria-hidden="true"')
            html.write(f'<template id="product-mark">{mark}</template>\n')
            workbench = "\n".join((SERVER / name).read_text(encoding="utf-8")
                              for name in ("tokens.css", "workbench.css", "print.css"))
            html.write(inline_script(f"globalThis.portableWorkbenchCss = {json.dumps(workbench)};") + "\n")
            html.write('<template id="portable-licenses">' + escape("\n\n".join(notices)) + '</template>\n')
            for name in (*PYODIDE_FILES, "LICENSE"):
                html.write(data_tag(name, assets[name]) + "\n")
            html.write(data_tag("worker.js", (PORTABLE / "worker.js").read_bytes()) + "\n")
            html.write(data_tag("standard-sources.zip", source_archive(packages)) + "\n")
            html.write(inline_script(f"globalThis.portableAssets = {locales};") + "\n")
            for name in ("runtime.js", "folder.js", "transfer.js", "source.js", "portable.js"):
                html.write(inline_script((PORTABLE / name).read_text(encoding="utf-8")) + "\n")
            html.write("</body>\n</html>\n")
        pending.replace(output)
    finally:
        pending.unlink(missing_ok=True)
    print(f"Built {output} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--pyodide", required=True, type=Path, help="Directory of the pinned local Pyodide runtime")
    parser.add_argument("--packages", type=Path, default=_default_packages())
    parser.add_argument("--third-party-notices", type=Path, help="Verified notices for the distributed runtime")
    options = parser.parse_args()
    build(options.output, options.pyodide, options.packages, options.third_party_notices)
