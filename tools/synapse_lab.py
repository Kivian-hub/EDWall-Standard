"""Build a Synapse 2 receiver from a clean offline fixture in the Soma workspace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from src.exchange.contract import LAB_SPEC

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / ".local/synapse-lab"
SOURCE = ROOT / "tools/synapse"


def copy_receiver(base, path):
    if not (base.resolve().is_relative_to(LAB.resolve()) and path.resolve().is_relative_to(LAB.resolve())
            and LAB.resolve().is_relative_to(ROOT)):
        raise ValueError("Expected a local fixture and a new lab directory")
    path.mkdir()
    for name in ("src", "db", "public", "dist"):
        shutil.copytree(base / name, path / name)
    for file in [*base.glob("*.mjs"), base / "package.json", base / "soma-schema.json"]:
        shutil.copyfile(file, path / file.name)
    for rel in ("launcher/portal.ico", "data/tags.csv", "data/scan-properties.json", "data/plant-room.ifc"):
        (path / rel).parent.mkdir(exist_ok=True)
        shutil.copyfile(base / rel, path / rel)


def environment(path):
    env = {k:v for k,v in os.environ.items() if not k.startswith(("PORTAL_", "NODE_"))}
    for key in ("TEMP", "TMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE"):
        env[key] = str(path)
    env["NODE_DISABLE_COMPILE_CACHE"] = "1"
    env["npm_config_cache"] = str(LAB / "cache")
    env["npm_config_offline"] = "true"
    return env


def patch(file, *changes):
    content = file.read_text(encoding="utf8")
    for before, after in changes:
        if content.count(before) != 1:
            raise RuntimeError(f"Unexpected fixture {file.name} · {before}")
        content = content.replace(before, after)
    file.write_text(content, encoding="utf8", newline="\n")


def manifest(slot):
    if not re.fullmatch(r"(?:active|preview-[0-9]+)",slot):
        raise ValueError("Invalid lab slot")
    return LAB / (slot + ".json")


def build(slot="active"):
    metadata = manifest(slot)
    base = LAB / "base"
    if not base.resolve().is_relative_to(ROOT):
        raise RuntimeError("Expected the local Synapse fixture")
    original = base / "dist/assets/index-1Znl3uks.js"
    if hashlib.sha256(original.read_bytes()).hexdigest() != "9be48dd123c33e3b8849db006a8d99ad79fc60efb0e611c21dc8d86c9c50f07d":
        raise RuntimeError("Unexpected receiver build")
    folder = Path(tempfile.mkdtemp(dir=LAB, prefix="build-"))
    path = folder / "portal"
    copy_receiver(base, path)
    for src, target in (("extended.mjs","extended.mjs"),("details.js","src/details.js"),
                        ("extended-ru.json","src/extended-ru.json")):
        shutil.copyfile(SOURCE / src, path / target)
    (path / "soma-schema.json").write_text(json.dumps(LAB_SPEC, indent=2), encoding="utf8")
    shutil.copyfile(path / "dist/index.html", path / "index.html")
    patch(path / "index.html", ('crossorigin src="/assets/index-1Znl3uks.js"', 'src="/src/main.js"'),
          ('<link rel="stylesheet" crossorigin href="/assets/index--1kHrHSu.css">', ''),
          ('<title>CadLink</title>', '<title>Synapse · Soma 2 lab</title>'))
    patch(path / "server.mjs", ("await enableLan(explicit);", "throw new TagSetError(403, 'Local lab only');"))
    patch(path / "soma-contract.mjs", ("import schema", "import {verifyExtended} from './extended.mjs';\nimport schema"),
          ("['CadLink','Synapse'].includes(head.profile)&&head.profile_version==='1'",
           "head.profile==='Synapse'&&head.profile_version==='2'"),
          ("1.0.0 / CadLink / 1", "2.0.0 / Synapse / 2"), ("1.0.0", "2.0.0"),
          (" 22 таб", " 27 таб"), (" 22 зап", " 27 зап"),
          (" 164 ", " '+expected.length+' "), ("  return data;", "  verifyExtended(data,check);\n  return data;"))
    patch(path / "soma-model.mjs", ("export const states", "import {effectiveRules} from './extended.mjs';\nexport const states"),
          ("new Map(d.ClassRules.map(r=>[r.class_id,r]))","effectiveRules(d)"),
          ("return {resolveClass,ruleFor", "return {rules,resolveClass,ruleFor"))
    patch(path / "soma-snapshot.mjs", ("d.ClassRules.filter", "[...model.rules.values()].filter"))
    patch(path / "src/soma-worker.js",
          ("import {fullPattern}", "import {matcher} from '../extended.mjs';\nimport {fullPattern}"),
          ("fullPattern(expression)", "matcher(expression,fullPattern)"))
    patch(path / "soma-mask-node.mjs",
          ("import {fullPattern}", "import {matcher} from './extended.mjs';\nimport {fullPattern}"),
          ("fullPattern(workerData.expression)", "matcher(workerData.expression,fullPattern)"))
    patch(path / "src/en.json", (" 22 файлами CSV", " 27 файлами CSV"), (" 22 CSV files", " 27 CSV files"),
          ("Схема 1.0.0", "Схема 2.0.0"), ("Schema 1.0.0", "Schema 2.0.0"))
    patch(path / "src/soma-ui.js", (" 22 ", " 27 "), ("1.0.0 · Synapse 1", "2.0.0 · Synapse 2"))
    patch(path / "src/soma-card.js",
          ("import {activeRows", "import {showDetails} from './details.js';\nimport {activeRows"),
          ("node('code',rule.expression)", "node('code',rule.expression.alternatives?.join(' | ')??rule.expression)"),
          ("  const controls=", "  showDetails(container,d,cls,node);\n  const controls="))
    command = "import {build} from 'vite';await build({logLevel:'warn',build:{target:'esnext'}})"
    subprocess.run(["node","--input-type=module","-e",command], cwd=path, env=environment(folder), check=True)
    html = (path / "dist/index.html").read_text(encoding="utf8")
    asset = re.search(r'src="/assets/(index-[\w-]+\.js)"', html)[1]
    key = hashlib.sha256((path / "dist/assets" / asset).read_bytes()).hexdigest()
    metadata.write_text(json.dumps(dict(build=folder.name, asset=asset, sha256=key)), encoding="utf8")
    print(path, asset, key)


def start(smoke=False, slot="active"):
    active = json.loads(manifest(slot).read_text(encoding="utf8"))
    folder = (LAB / active["build"]).resolve()
    if not folder.is_relative_to(LAB) or not re.fullmatch(r"build-[a-z0-9_-]+", folder.name):
        raise ValueError("Unknown build")
    run = folder / ("smoke" if smoke else "sandbox")
    if not run.exists():
        copy_receiver(folder / "portal", run)
        shutil.copyfile(SOURCE / "start.mjs", run / "start.mjs")
    asset = run / "dist/assets" / active["asset"]
    if not run.resolve().is_relative_to(folder) or hashlib.sha256(asset.read_bytes()).hexdigest() != active["sha256"]:
        raise ValueError("Unexpected lab build")
    cmd = ["node", "--permission", "--allow-fs-read=*", f"--allow-fs-write={run}", "--allow-worker", "start.mjs"]
    with subprocess.Popen(cmd, cwd=run, env=environment(run), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            url = proc.stdout.readline().decode().strip()
            if not re.fullmatch(r"http://127[.]0[.]0[.]1:[0-9]+", url):
                raise RuntimeError("Missing lab address")
            print("Synapse 2 lab", url, flush=True)
            if smoke:
                from http.client import HTTPConnection
                conn = HTTPConnection("127.0.0.1", int(url.rsplit(":",1)[1]), timeout=10)
                try:
                    conn.request("GET", "/")
                    response = conn.getresponse()
                    assert response.status == 200 and active["asset"].encode() in response.read()
                finally:
                    conn.close()
            else:
                os.startfile(url)
                input("Press Enter to stop the local lab. ")
        finally:
            proc.communicate(input=b"stop\\n", timeout=30)
            if proc.returncode:
                raise RuntimeError("Lab stopped with an error")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--slot", default="active")
    args = parser.parse_args()
    if args.start or args.smoke:
        start(args.smoke,args.slot)
    else:
        build(args.slot)
