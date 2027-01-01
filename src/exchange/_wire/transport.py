# EDWall contributors, Apache-2.0. Adapted for in-package exchange.
"""Local directory transport. No path from a manifest is opened before validation."""
import errno
import os
import re
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

from .validation import (MIB, PROFILES, SCHEMAS, ContractError, digest, limit,
                         parse, require, validate)

MAX_FILE = 1024 * MIB
MAX_TOTAL = 4 * MAX_FILE
MAX_FILES = 10_000
MAX_MANIFEST = 4 * MIB


def safe_path(path):
    validate(path, SCHEMAS["manifest"]["definitions"]["file"]["properties"]["path"], "files.path")
    for part in path.split("/"):
        require(not re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])", part.split(".")[0]),
                "files.path", "non-device path")


def envelope(raw, project, training):
    limit(len(raw), MAX_MANIFEST, "manifest")
    m = parse(raw)
    require(type(m) is dict, "manifest")
    require(m.get("schemaVersion") == "1.0.0" and m.get("payloadVersion") in ("1.0.0", "1.1.0")
            and isinstance(m.get("kind"), str) and m["kind"] in PROFILES,
            "manifest", "registered decoder", "UNSUPPORTED_SCHEMA")
    if type(m.get("files")) is list:
        limit(len(m["files"]), MAX_FILES, "files")
    validate(m, SCHEMAS["manifest"], "manifest")
    require(m["projectId"] == project and all(i["projectId"] == project for i in m["inputs"]),
            "project", "same project", "PROJECT_MISMATCH")
    require(not m["synthetic"] or training, "synthetic", "explicit test mode", "ACCESS_DENIED")
    require(m["producer"]["name"] == PROFILES[m["kind"]]["producer"], "producer")
    paths, directories = set(), {}
    total = 0
    for entry in m["files"]:
        path = entry["path"]
        safe_path(path)
        require(path.lower() not in paths, "files", "unique paths")
        paths.add(path.lower())
        for parent in Path(path).parents:
            name = parent.as_posix()
            require(directories.setdefault(name.lower(), name) == name, "files", "consistent case")
        limit(entry["bytes"], MAX_FILE, "file")
        total += entry["bytes"]
        limit(total, MAX_TOTAL, "files")
    require(not paths.intersection(directories), "files", "no directory aliases")
    return m


def _check(path, directory=False):
    s = path.lstat()
    require(not getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            and (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink == 1),
            "files", "ordinary local entries")
    return s


def _read(path, maximum):
    limit(_check(path).st_size, maximum, "file")
    with path.open("rb") as stream:
        data = stream.read(min(maximum + 1, 1024 * 1024))
        chunks = [data]
        size = len(data)
        while data:
            limit(size, maximum, "file")
            data = stream.read(min(maximum + 1 - size, 1024 * 1024))
            chunks.append(data)
            size += len(data)
        return b"".join(chunks)


def check_files(m, files):
    require({i["path"] for i in m["files"]} == files.keys(), "files", "exact inventory")
    for entry in m["files"]:
        data = files[entry["path"]]
        require(type(data) is bytes and len(data) == entry["bytes"] and digest(data) == entry["sha256"],
                "files", "byte length and SHA-256", "DIGEST_MISMATCH")


def read_directory(root, project, training):
    root = Path(root).absolute()
    try:
        for part in (*reversed(root.parents), root):
            _check(part, True)
        raw = _read(root / "manifest.json", MAX_MANIFEST)
        m = envelope(raw, project, training)
        expected = {"manifest.json", *(f["path"] for f in m["files"])}
        dirs = {p.as_posix() for name in expected for p in Path(name).parents}
        found = set()
        pending = [root]
        while pending:
            for path in pending.pop().iterdir():
                name = path.relative_to(root).as_posix()
                if name in dirs:
                    _check(path, True)
                    pending.append(path)
                else:
                    require(name in expected, "files", "listed files only")
                    found.add(name)
        require(found == expected, "files", "all listed files")
        files = {}
        for entry in m["files"]:
            name = entry["path"]
            require(_check(root / name).st_size == entry["bytes"], "files", "size", "DIGEST_MISMATCH")
            files[name] = _read(root / name, entry["bytes"])
        check_files(m, files)
        return raw, files
    except OSError:
        raise ContractError(locator="directory", expected="readable package") from None


def write_directory(root, raw, files, project, training):
    """Publish a verified local copy without replacing a previous directory."""
    root = Path(root).absolute()
    for part in reversed(root.parents):
        _check(part, True)
    if os.path.lexists(root):
        existing = read_directory(root, project, training)
        require(existing == (raw, files), "target", "identical retry", "IDEMPOTENCY_CONFLICT")
        return
    with TemporaryDirectory(dir=root.parent) as temp:
        stage = Path(temp) / "package"
        stage.mkdir()
        for name, data in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (stage / "manifest.json").write_bytes(raw)
        require(read_directory(stage, project, training) == (raw, files), "stage", "identical bytes",
                "DIGEST_MISMATCH")
        try:
            stage.rename(root)
        except OSError as exc:
            # A concurrent publication reports EEXIST on Windows and can
            # report ENOTEMPTY on Linux. Revalidate the winner in both cases.
            if exc.errno not in {errno.EEXIST, errno.ENOTEMPTY}:
                raise ContractError(locator="directory", expected="writable package target") from exc
            existing = read_directory(root, project, training)
            require(existing == (raw, files), "target", "identical retry", "IDEMPOTENCY_CONFLICT")
