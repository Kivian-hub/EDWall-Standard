'use strict';

const portableProjectFile = /^[0-9a-f]{32}\.soma\.sqlite$/;
const portableOfficeFile = '.tectum-portable.sqlite';
const portableJournalFile = '.tectum-portable.pending.json';
const portableDigestPattern = /^[0-9a-f]{64}$/;

function portableDataFile(name) {
    return portableProjectFile.test(name) || name === portableOfficeFile;
}

function portableEncode(bytes) {
    if (typeof bytes.toBase64 === 'function') return bytes.toBase64();
    let binary = '';
    for (let i = 0; i < bytes.length; i += 32768) {
        binary += String.fromCharCode(...bytes.subarray(i, i + 32768));
    }
    return btoa(binary);
}

function portableDecode(encoded) {
    if (typeof Uint8Array.fromBase64 === 'function') return Uint8Array.fromBase64(encoded);
    return Uint8Array.from(atob(encoded), character => character.charCodeAt(0));
}

async function portableDigest(bytes) {
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
    return Array.from(digest, value => value.toString(16).padStart(2, '0')).join('');
}

async function openPortableFolder(directory) {
    const expected = new Map();
    let lease;
    let interrupted = false;
    const emptyDigest = await portableDigest(new Uint8Array());

    async function read(name) {
        try {
            const handle = await directory.getFileHandle(name);
            return await handle.getFile();
        } catch (error) {
            if (error.name === 'NotFoundError') return null;
            throw error;
        }
    }

    async function fileDigest(name) {
        const file = await read(name);
        return file === null ? null : portableDigest(await file.arrayBuffer());
    }

    async function checkSqliteFiles() {
        for await (const handle of directory.values()) {
            const match = /^(.*\.sqlite)-(wal|shm|journal)$/i.exec(handle.name);
            if (match && portableDataFile(match[1].toLowerCase())) throw Error('busy');
        }
    }

    async function replace(name, bytes, before) {
        if (await fileDigest(name) !== before) throw Error('changed');
        const handle = await directory.getFileHandle(name, {create: true});
        const stream = await handle.createWritable({mode: 'exclusive'});
        try {
            // Creating a new handle creates an empty file before the swap.
            const expectedDigest = before === null ? emptyDigest : before;
            if (await fileDigest(name) !== expectedDigest) throw Error('changed');
            await stream.write(bytes);
            await stream.close();
        } catch (error) {
            await stream.abort().catch(() => {});
            throw error;
        }
    }

    async function pendingEntries(file) {
        let value;
        try {
            value = JSON.parse(await file.text());
        } catch {
            throw Error('journal');
        }
        if (value?.version !== 1 || !Array.isArray(value.entries) || !value.entries.length) {
            throw Error('journal');
        }
        const names = new Set();
        for (const entry of value.entries) {
            if (typeof entry?.name !== 'string' || !portableDataFile(entry.name) || names.has(entry.name) ||
                (entry.before !== null && !portableDigestPattern.test(entry.before)) ||
                !portableDigestPattern.test(entry.after) || typeof entry.bytes !== 'string') {
                throw Error('journal');
            }
            names.add(entry.name);
            try {
                entry.data = portableDecode(entry.bytes);
            } catch {
                throw Error('journal');
            }
            if (await portableDigest(entry.data) !== entry.after) throw Error('journal');
        }
        return value.entries;
    }

    function projectFirst(left, right) {
        return Number(left.name === portableOfficeFile) - Number(right.name === portableOfficeFile);
    }

    async function recover(file) {
        const journalDigest = await portableDigest(await file.arrayBuffer());
        const entries = (await pendingEntries(file)).sort(projectFirst);
        const states = new Map();
        for (const entry of entries) {
            const actual = await fileDigest(entry.name);
            const placeholder = entry.before === null && actual === emptyDigest;
            if (actual !== entry.before && actual !== entry.after && !placeholder) throw Error('changed');
            states.set(entry.name, actual);
        }
        for (const entry of entries) {
            const actual = states.get(entry.name);
            if (actual !== entry.after) await replace(entry.name, entry.data, actual);
            expected.set(entry.name, entry.after);
        }
        if (await fileDigest(portableJournalFile) !== journalDigest) throw Error('changed');
        await directory.removeEntry(portableJournalFile);
    }

    async function commit(files, verifyProjects = false) {
        if (!files?.length) return;
        await checkSqliteFiles();
        if (verifyProjects) {
            for (const [name, digest] of expected) {
                if (portableProjectFile.test(name) && await fileDigest(name) !== digest) throw Error('changed');
            }
        }
        if (interrupted || await read(portableJournalFile)) throw Error('journal');
        const entries = [];
        const names = new Set();
        for (const file of files) {
            if (!portableDataFile(file.name) || names.has(file.name)) throw Error('journal');
            names.add(file.name);
            const before = expected.get(file.name) ?? null;
            if (await fileDigest(file.name) !== before) throw Error('changed');
            entries.push({name: file.name, before, after: await portableDigest(portableDecode(file.bytes)), bytes: file.bytes});
        }
        const contents = new TextEncoder().encode(JSON.stringify({version: 1, entries}));
        try {
            await replace(portableJournalFile, contents, null);
            await recover(await read(portableJournalFile));
        } catch (error) {
            interrupted = true;
            throw error;
        }
    }

    try {
        const name = '.tectum-portable.lock';
        const lock = await directory.getFileHandle(name, {create: true});
        if ((await lock.getFile()).size) throw Error('lock');
        try {
            lease = await lock.createWritable({mode: 'exclusive'});
        } catch (error) {
            if (error.name === 'NoModificationAllowedError') throw Error('lock');
            throw error;
        }
        // Browsers that silently ignore exclusive mode cannot promise one writer.
        const probe = await lock.createWritable({mode: 'exclusive'}).catch(error => {
            if (error.name === 'NoModificationAllowedError') return null;
            throw error;
        });
        if (probe) {
            await probe.abort();
            throw Error('exclusive');
        }
        await checkSqliteFiles();
        const pending = await read(portableJournalFile);
        if (pending?.size) await recover(pending);
        else if (pending) await directory.removeEntry(portableJournalFile);
        const files = [];
        for await (const handle of directory.values()) {
            if (!portableDataFile(handle.name)) continue;
            if (handle.kind !== 'file') throw Error('changed');
            const bytes = new Uint8Array(await (await handle.getFile()).arrayBuffer());
            expected.set(handle.name, await portableDigest(bytes));
            files.push({name: handle.name, bytes: portableEncode(bytes)});
        }
        return {files, commit, recovered: Boolean(pending?.size), close: () => lease.abort()};
    } catch (error) {
        if (lease) await lease.abort().catch(() => {});
        throw error;
    }
}
