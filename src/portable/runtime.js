(() => {
    "use strict";

    const resources = [
        "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json",
        "python_stdlib.zip", "standard-sources.zip",
    ];

    function embeddedBytes(name) {
        const source = document.getElementById(`portable-file-${name}`);
        if (!source) throw new Error(`Missing embedded file: ${name}`);
        const binary = atob(source.textContent);
        const bytes = new Uint8Array(binary.length);
        for (let index = 0; index < binary.length; index++) {
            bytes[index] = binary.charCodeAt(index);
        }
        return bytes;
    }

    globalThis.createPortableEngine = function () {
        const url = URL.createObjectURL(new Blob([
            embeddedBytes("pyodide.js"), "\n;\n", embeddedBytes("worker.js"),
        ], {type: "text/javascript"}));
        let worker;
        try {
            worker = new Worker(url);
        } finally {
            URL.revokeObjectURL(url);
        }

        const pending = new Map();
        let nextId = 0;
        let failure;
        let ready;

        worker.addEventListener("message", ({data}) => {
            const task = pending.get(data.id);
            if (!task) return;
            pending.delete(data.id);
            if (data.error) task.reject(new Error(data.error));
            else task.resolve(data.result);
        });

        function stop(message) {
            if (failure) return;
            failure = new Error(message);
            worker.terminate();
            for (const task of pending.values()) task.reject(failure);
            pending.clear();
        }

        worker.addEventListener("error", event => {
            event.preventDefault();
            stop(event.message || "The Portable worker stopped.");
        });
        worker.addEventListener("messageerror", () => stop("The Portable worker returned an unreadable response."));

        function exchange(type, fields, transfer = []) {
            if (failure) return Promise.reject(failure);
            return new Promise((resolve, reject) => {
                const id = ++nextId;
                pending.set(id, {resolve, reject});
                try {
                    worker.postMessage({id, type, ...fields}, transfer);
                } catch (error) {
                    pending.delete(id);
                    reject(error);
                }
            });
        }

        async function request(message) {
            if (failure) throw failure;
            if (!ready) {
                const assets = Object.fromEntries(resources.map(name => [name, embeddedBytes(name)]));
                ready = exchange("initialize", {assets}, Object.values(assets).map(bytes => bytes.buffer));
            }
            await ready;
            return exchange("request", {message});
        }

        request.dispose = () => stop("The Portable workspace has been closed.");
        return request;
    };
})();
