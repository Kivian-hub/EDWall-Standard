"""Build a standalone Tectum Standard HTML from the installed offline dependencies."""

import argparse
import base64
import io
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.i18n import tr, using_language

PORTABLE = ROOT / "src/portable"
SERVER = ROOT / "src/server"
LOCAL = ROOT.parent / ".local/codex"
PYODIDE_FILES = (
    "pyodide.js", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip",
)
DEPENDENCIES = ("openpyxl", "xlsxwriter", "et_xmlfile")
SOURCE_PACKAGES = ("adapters", "exchange", "model", "portable", "server")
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
    for path in sorted(source.glob("*.py")):
        yield path.relative_to(ROOT), path
    for name in SOURCE_PACKAGES:
        for path in sorted((source / name).rglob("*.py")):
            if path == source / "model/ru.py":
                continue
            yield path.relative_to(ROOT), path
    for path in sorted((ROOT / "schemas").rglob("*.json")):
        yield path.relative_to(ROOT), path
    for name in DEPENDENCIES:
        package = packages / name
        metadata = sorted(packages.glob(f"{name}-*.dist-info"))
        if not (package / "__init__.py").is_file() or len(metadata) != 1:
            raise FileNotFoundError(f"Install the offline {name} package under {packages}")
        for directory in (package, metadata[0]):
            for path in sorted(directory.rglob("*")):
                if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
                    continue
                if path.suffix in {".pyd", ".so", ".dll"}:
                    raise ValueError(f"Portable dependency contains native code: {path}")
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
    scripts = ["globalThis.standardPortable = parent.standardPortable;"]
    for name in referenced:
        scripts.append(translate((SERVER / name).read_text(encoding="utf-8"), locale))
    scripts.append("standardPortable.attach(window);")
    return translate(template[:closing.start()], locale) + "\n" + "\n".join(map(inline_script, scripts)) + "\n</html>"


def data_tag(name, value):
    encoded = base64.b64encode(value).decode("ascii")
    return f'<script id="portable-file-{name}" type="application/octet-stream">{encoded}</script>'


def runtime_file(path):
    value = path.read_bytes()
    if path.suffix in {".js", ".mjs"}:
        return re.sub(rb"(?m)^//# sourceMappingURL=[^\r\n]*(?:\r?\n)?", b"", value)
    return value


def build(output, pyodide, packages):
    locales = json.dumps({locale: localized_interface(locale) for locale in ("en", "ru")}, ensure_ascii=False)
    locales = locales.replace("<", r"\u003c")
    output.parent.mkdir(parents=True, exist_ok=True)
    scratch = NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=output.parent, delete=False)
    pending = Path(scratch.name)
    try:
        with scratch as html:
            html.write(f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
                       f'<meta http-equiv="Content-Security-Policy" content="{CSP}">\n'
                       '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
                       '<title>Tectum Standard Portable</title>\n</head>\n<body>\n')
            for name in (*PYODIDE_FILES, "LICENSE"):
                html.write(data_tag(name, runtime_file(pyodide / name)) + "\n")
            html.write(data_tag("worker.js", (PORTABLE / "worker.js").read_bytes()) + "\n")
            html.write(data_tag("standard-sources.zip", source_archive(packages)) + "\n")
            html.write(inline_script(f"globalThis.portableAssets = {locales};") + "\n")
            for name in ("runtime.js", "folder.js", "portable.js"):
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
    parser.add_argument("--packages", type=Path, default=LOCAL / "python-packages")
    options = parser.parse_args()
    build(options.output, options.pyodide, options.packages)
