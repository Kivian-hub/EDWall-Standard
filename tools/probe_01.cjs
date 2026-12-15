// Snapshot of the actual Desktop file reader. Never start the server or open a project.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { createHash } = require('node:crypto');
const vm = require('node:vm');

async function probe() {
  const file = 'D:/Synapse/Portal/dist/assets/index-BF3lj0Qn.js';
  const bundle = readFileSync(file);
  // The extraction markers and expected transformations apply only to this build.
  assert.equal(createHash('sha256').update(bundle).digest('hex'),
    '439ec69dd20fbe7cf33994ec177581d120439a5d6209654f1d42ffe948f9545f',
    'Synapse build changed. Inspect the new reader before running it.');
  const code = bundle.toString('utf8');
  const start = code.indexOf("var qf='");
  const end = code.indexOf(',Jf=typeof self', start);
  assert.ok(start >= 0 && end > start);
  const context = vm.createContext({
    self: {}, TextDecoder, TextEncoder, Uint8Array, ArrayBuffer, DataView,
    Blob, File, atob, btoa, setTimeout, clearTimeout, console
  });
  const worker = vm.runInContext(code.slice(start + 'var qf='.length, end), context);
  vm.runInContext(worker, context);
  async function read(name, bytes = readFileSync(name)) {
    let result;
    context.self.postMessage = message => { result = structuredClone(message); };
    await context.self.onmessage({ data: new File([bytes], name) });
    return result;
  }

  const csv = await read('probe.csv');
  const xlsx = await read('probe.xlsx');
  const header = ['Code', 'Name', 'Pattern', 'Note'];
  const note = '=A1, "РД"\nм³/ч';
  // These are observed differences, not the required semantics of Soma.
  assert.deepEqual(csv.sheets, [
    { sheet: 'CSV', data: [header, ['001', 'Насос', '^P\\+$', note]] }
  ]);
  assert.deepEqual(xlsx.sheets, [
    { sheet: 'Probe', data: [header, ['001', ' Насос ', '^P\\+$', note.replace('\n', '\r\n')]] },
    { sheet: 'Empty', data: [header] }
  ]);
  assert.equal((await read('empty.csv', '')).error, 'CSV-файл пуст.');
  assert.deepEqual(await read('probe.csv'), csv);
  console.log('Synapse reader only: CSV trimmed spaces, XLSX LF -> CRLF, empty CSV rejected, retry OK');
}

probe().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
