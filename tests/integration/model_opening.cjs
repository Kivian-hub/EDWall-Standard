'use strict';
// Hold the first model response so a fast machine also exercises the opening state.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('src/server/app.js', 'utf8');
const identity = source.slice(source.indexOf('function actorLabel('), source.indexOf('function launchPreference('));
const refresh = source.slice(source.indexOf('let refreshSerial='), source.indexOf("el('emptyNew').onclick"));
const fields = new Map();
function el(id) {
    if (!fields.has(id)) fields.set(id, {id, replaceChildren() {}});
    return fields.get(id);
}
el('bar').children = ['title', 'refresh', 'export', 'useAll', 'totals', 'jobs'].map(el);

async function check() {
    let rejectOpen, opening;
    const started = new Promise(resolve => { opening = resolve; });
    const context = {
        el, current: null, standardPortable: {}, document: {body: {dataset: {}}}, Option: function (label, id) { this.value = id; }, warn() {},
        api: ({op}) => {
            if (op === 'list') return {user: 'portable', projects: [{id: 'one', name: 'Plant', revision: 'R9'}]};
            assert.equal(op, 'open');
            opening();
            return new Promise((resolve, reject) => { rejectOpen = reject; });
        },
    };
    const result = vm.runInNewContext(identity + refresh + '\nrefresh()', context);
    await started;
    assert.match(el('identity').textContent, /Local operator/);
    assert.equal(context.ownsCheckout({owner: 'portable'}), true);
    assert.equal(context.ownsCheckout({owner: 'portable-reviewer'}), false);
    assert.equal(context.ownsCheckout({owner: el('identity').textContent}), false);
    for (const id of ['export', 'useAll', 'totals', 'jobs']) assert.equal(el(id).hidden, true, id);
    assert.equal(el('title').hidden, false);
    assert.match(el('title').textContent, /Opening/);
    assert.equal(el('navigation').hidden, true);
    rejectOpen(Error('read failed'));
    await assert.rejects(result, /read failed/);
    assert.equal(el('title').textContent, '');
    assert.equal(el('refresh').hidden, false);
    assert.equal(el('export').hidden, true);
}

check().catch(error => { console.error(error); process.exitCode = 1; });
