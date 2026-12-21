"use strict";

const runtimeDirectory = "https://runtime.portable.invalid/pyodide/";
let dispatch;
let queue = Promise.resolve();

async function initialize(assets) {
    const files = new Map([
        [new URL("pyodide.asm.wasm", runtimeDirectory).href, assets["pyodide.asm.wasm"]],
        [new URL("python_stdlib.zip", runtimeDirectory).href, assets["python_stdlib.zip"]],
    ]);
    // The WASM loader reads from this in-memory map without a network fallback.
    self.fetch = async request => {
        const target = typeof request === "string" || request instanceof URL ? request : request.url;
        const url = new URL(target, runtimeDirectory).href;
        const bytes = files.get(url);
        if (!bytes) throw new TypeError("The requested resource is outside the offline bundle.");
        const type = url.endsWith(".wasm") ? "application/wasm" : "application/octet-stream";
        return new Response(bytes, {headers: {"Content-Type": type}});
    };

    const moduleUrl = URL.createObjectURL(new Blob([assets["pyodide.asm.mjs"]], {type: "text/javascript"}));
    try {
        const py = await globalThis.loadPyodide({
            indexURL: runtimeDirectory,
            packageBaseUrl: runtimeDirectory,
            lockFileContents: JSON.parse(new TextDecoder().decode(assets["pyodide-lock.json"])),
            createPyodideModule: (await import(moduleUrl)).default,
        });
        py.FS.writeFile("/tmp/standard-sources.zip", assets["standard-sources.zip"]);
        py.runPython(`
import sys
from pathlib import Path
from zipfile import ZipFile

_source_root = Path("/tectum")
_source_root.mkdir()
_source_archive = Path("/tmp/standard-sources.zip")
with ZipFile(_source_archive) as archive:
    archive.extractall(_source_root)
_source_archive.unlink()
sys.path.insert(0, str(_source_root))
from src.portable.engine import dispatch as _portable_dispatch
`);
        dispatch = py.globals.get("_portable_dispatch");
        files.clear();
    } finally {
        URL.revokeObjectURL(moduleUrl);
    }
}

self.addEventListener("message", ({data}) => {
    queue = queue.then(async () => {
        try {
            let result;
            if (data.type === "initialize") {
                await initialize(data.assets);
            } else if (data.type === "request" && dispatch) {
                result = JSON.parse(dispatch(JSON.stringify(data.message)));
            } else {
                throw new Error("The Portable worker has not initialized.");
            }
            self.postMessage({id: data.id, result});
        } catch (error) {
            self.postMessage({id: data.id, error: error.message || String(error)});
        }
    });
});
