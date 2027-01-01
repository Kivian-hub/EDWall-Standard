// Run in the file-backed parent. The editor itself is an iframe with a srcdoc URL.
function open3DTransfer(selection, exportWorkbook, fresh, report) {
    const {project, revision, destination, schemaVersion} = selection;
    if (location.protocol !== 'file:' || window.top !== window || !crypto.subtle ||
        !project || !revision || destination !== 'EDWall-3D' || schemaVersion !== '1.1.0' || !fresh()) {
        report('unavailable');
        return;
    }
    const nonce = Array.from(crypto.getRandomValues(new Uint8Array(16)),
        byte => byte.toString(16).padStart(2, '0')).join('');
    const suite = /\/Apps\/Standard\/[^/]+$/i.test(location.pathname);
    const target = new URL(suite ? '../3D/EDWall-3D.html' : 'EDWall-3D.html', location.href);
    target.searchParams.set('lang', document.documentElement.lang === 'ru' ? 'ru' : 'en');
    target.searchParams.set('theme', document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light');
    const family = document.documentElement.dataset.interface;
    if (['atlas', 'eims', 'studio'].includes(family)) target.searchParams.set('ui', family);
    target.hash = 'edwall-standard=' + nonce;

    let child, port, timer, closed = false, sent = false;
    function finish(state, digest) {
        if (closed) return;
        closed = true;
        clearTimeout(timer);
        window.removeEventListener('message', ready);
        window.removeEventListener('pagehide', cancel);
        port?.close();
        if (state) report(state, digest);
    }
    function cancel() { finish(null); }
    function acknowledge(data, sha256) {
        if (closed) return;
        if (!data || data.type !== 'edwall.portable.receipt.v1' ||
            data.nonce !== nonce || Object.keys(data).length !== 5) return finish('invalid');
        if (data.status === 'rejected' && data.count === 0 && (data.sha256 === sha256 || data.sha256 === '')) {
            return finish('rejected');
        }
        if (data.status !== 'received' || data.count !== 23 || data.sha256 !== sha256) return finish('invalid');
        finish('received', sha256);
    }
    async function ready(event) {
        if (closed || port || !event.isTrusted || event.source !== child || event.origin !== 'null' ||
            event.data?.type !== 'edwall.portable.ready.v1' || event.data.nonce !== nonce ||
            event.data.receiver !== '3D' || event.ports.length !== 1) return;
        window.removeEventListener('message', ready);
        clearTimeout(timer);
        port = event.ports[0];
        port.onmessageerror = () => finish('invalid');
        timer = setTimeout(() => finish('failed'), 180000);
        try {
            if (!fresh()) return finish('changed');
            report('preparing');
            const bytes = await exportWorkbook();
            if (closed) return;
            if (!(bytes instanceof ArrayBuffer) || !bytes.byteLength) return finish('failed');
            if (bytes.byteLength > 32 * 1024 * 1024) return finish('oversize');
            const hash = await crypto.subtle.digest('SHA-256', bytes);
            const sha256 = Array.from(new Uint8Array(hash),
                byte => byte.toString(16).padStart(2, '0')).join('');
            if (closed) return;
            if (!fresh()) return finish('changed');
            port.onmessage = reply => acknowledge(reply.data, sha256);
            port.postMessage({type:'edwall.portable.send.v1', nonce, sender:'Standard',
                receiver:'3D', sha256, bytes, standard:{project, revision}, count:23}, [bytes]);
            sent = true;
            clearTimeout(timer);
            timer = setTimeout(() => finish('unconfirmed'), 180000);
            report('waiting', sha256);
        } catch { finish(sent ? 'unconfirmed' : 'failed'); }
    }

    // Keep opening synchronous with the click. Nothing private goes to window.postMessage.
    try { child = window.open(target.href, '_blank'); } catch { /* Popup policy. */ }
    if (!child) return finish('unavailable');
    window.addEventListener('message', ready);
    window.addEventListener('pagehide', cancel);
    timer = setTimeout(() => finish('unavailable'), 30000);
    report('opening');
    return cancel;
}
