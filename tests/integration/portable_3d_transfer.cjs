'use strict';
// Exercise the file-backed parent without relying on local browser permissions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {createHash, webcrypto} = require('node:crypto');
const source = fs.readFileSync('src/portable/transfer.js', 'utf8');
const original = Buffer.from('workbook test bytes');
const hash = createHash('sha256').update(original).digest('hex');
const selection = {project:'0088-001',revision:'R2',destination:'EDWall-3D',schemaVersion:'1.1.0'};

function launch(options = {}) {
    const listeners = new Map(), timers = new Set(), sent = [], states = [];
    const child = {};
    let opened, calls = 0, stopped = false, current = true;
    const window = {
        open(url, name) {
            assert.equal(name,'_blank');
            opened = new URL(url);
            return options.block ? null : child;
        },
        addEventListener(name, fn) { listeners.set(name,fn); },
        removeEventListener(name, fn) {
            if (listeners.get(name) === fn) listeners.delete(name);
        },
    };
    window.top = window;
    const location = new URL(options.url || 'file:///C:/Portable/EDWall-Standard%20Portable.html?target=https://example.invalid/#old');
    const document = {documentElement:{lang:'ru',dataset:{theme:'dark',interface:options.family}}};
    const start = vm.runInNewContext(source + '\nopen3DTransfer', {
        window, document, location, URL, crypto:webcrypto, ArrayBuffer,
        setTimeout(fn) { timers.add(fn); return fn; },
        clearTimeout(fn) { timers.delete(fn); },
    });
    const port = {
        postMessage(packet, transfer) {
            assert.equal(transfer.length,1);
            assert.equal(transfer[0],packet.bytes);
            sent.push(packet);
        },
        close() { stopped = true; },
    };
    const bytes = async () => {
        calls++;
        if (options.stale) current = false;
        if (options.error) throw Error('export');
        return options.bytes || Uint8Array.from(original).buffer;
    };
    const cancel = start(options.data || selection, bytes, () => current, state => states.push(state));
    const nonce = opened?.hash.split('=')[1];
    const data = {type:'edwall.portable.ready.v1', nonce, receiver:'3D'};
    const ready = listeners.get('message');
    const event = {isTrusted:true,origin:'null',source:child,ports:[port],data};
    const receipt = {type:'edwall.portable.receipt.v1', nonce,sha256:hash,count:23,status:'received'};
    return {opened, nonce, states, sent, cancel, listeners, port, data, event, ready,
        pending:() => timers.size, timeout:() => [...timers][0](), stopped:() => stopped,
        calls:() => calls, respond:update => port.onmessage({data:{...receipt,...update}})};
}

async function check() {
    const atlas = launch({family:'atlas'});
    assert.equal(atlas.opened.search,'?lang=ru&theme=dark&ui=atlas');
    atlas.cancel();
    const eims = launch({family:'eims'});
    assert.equal(eims.opened.search,'?lang=ru&theme=dark&ui=eims');
    eims.cancel();
    const test = launch();
    assert.match(test.nonce,/^[0-9a-f]{32}$/);
    assert.equal(test.opened.href,'file:///C:/Portable/EDWall-3D.html?lang=ru&theme=dark#edwall-standard='+test.nonce);
    for (const forged of [{isTrusted:false}, {source:{}}, {origin:'https://example.invalid'}, {ports:[]},
        {ports:[test.port,test.port]}, ...[{type:'other'}, {nonce:''}, {receiver:'Audit'}].map(update =>
            ({data:{...test.data,...update}}))]) await test.ready({...test.event,...forged});
    assert.equal(test.calls(),0);
    await Promise.all([test.ready(test.event), test.ready(test.event)]);
    assert.equal(test.calls(),1);
    assert.equal(test.sent.length,1);
    const {bytes, ...envelope} = test.sent[0];
    assert.deepEqual(Buffer.from(bytes),original);
    assert.deepEqual(JSON.parse(JSON.stringify(envelope)),{type:'edwall.portable.send.v1',
        nonce:test.nonce,sender:'Standard',receiver:'3D',count:23,sha256:hash,
        standard:{project:'0088-001',revision:'R2'}});
    test.respond({});
    assert.equal(test.stopped(),true);
    assert.equal(test.listeners.size + test.pending(),0);
    assert.deepEqual(test.states,['opening','preparing','waiting','received']);

    const suite = launch({url:'file:///D:/EDWall/Apps/Standard/Standard.html'});
    assert.equal(suite.opened.pathname,'/D:/EDWall/Apps/3D/EDWall-3D.html');
    suite.timeout();
    assert.equal(suite.states.at(-1),'unavailable');
    assert.equal(suite.calls(),0);
    assert.equal(launch({block:true}).states[0],'unavailable');
    assert.equal(launch({url:'https://example.invalid/'}).opened,undefined);
    assert.equal(launch({data:{...selection,destination:'Synapse'}}).opened,undefined);
    for (const [options,expected] of [[{stale:true},'changed'],[{error:true},'failed'],
        [{bytes:new ArrayBuffer(0)},'failed'],[{bytes:new ArrayBuffer(33554433)},'oversize']]) {
        const probe = launch(options);
        await probe.ready(probe.event);
        assert.equal(probe.states.at(-1),expected);
        assert.equal(probe.sent.length,0);
        assert.ok(probe.stopped());
    }
    for (const update of [{nonce:'wrong'},{type:'wrong'},{sha256:'wrong'},{count:22},{status:'accepted'},
        {nonce:'wrong',status:'rejected',count:0},{additional:true}]) {
        const probe = launch();
        await probe.ready(probe.event);
        probe.respond(update);
        assert.equal(probe.states.at(-1),'invalid');
        assert.ok(probe.stopped());
    }
    const rejected = launch();
    await rejected.ready(rejected.event);
    rejected.respond({status:'rejected',count:0});
    assert.equal(rejected.states.at(-1),'rejected');
    const unconfirmed = launch();
    await unconfirmed.ready(unconfirmed.event);
    unconfirmed.timeout();
    assert.equal(unconfirmed.states.at(-1),'unconfirmed');
    const changed = launch();
    const preparing = changed.ready(changed.event);
    changed.cancel();
    await preparing;
    assert.equal(changed.sent.length,0);
    assert.ok(changed.stopped());
}

check().catch(error => { console.error(error); process.exitCode = 1; });
