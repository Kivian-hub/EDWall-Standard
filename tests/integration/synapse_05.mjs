// Same Playwright runtime and startPortal entry point as Synapse's Desktop tests.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, readdir, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const base = 'D:/Synapse/Portal';
const asset = 'index-BF3lj0Qn.js';
const digest = '439ec69dd20fbe7cf33994ec177581d120439a5d6209654f1d42ffe948f9545f';
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
assert.equal(hash(await readFile(join(base, 'dist/assets', asset))), digest);
assert.ok(process.permission.has('fs.write', resolve('tags.sqlite')));
assert.ok(!process.permission.has('fs.write', join(base, 'data/tags.sqlite')));
const { startPortal } = await import(pathToFileURL(join(base, 'server.mjs')));
const { chromium } = await import(pathToFileURL(join(base, 'node_modules/playwright-core/index.mjs')));
const code = '1140-UP-001';
const geometry = '0000000000000000000017';
const paths = {};
const unexpected = [];
const launch = () => startPortal({ port: 0, dbPath: resolve('tags.sqlite'), lanConfigPath: resolve('lan.json') });
let portal;
let browser;

async function api(path, body) {
  const url = new URL(path, portal.url);
  assert.equal(url.origin, portal.url);
  const response = await fetch(url, {redirect: 'error', ...(body && {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)
  })});
  const data = await response.json();
  assert.ok(response.ok, path + ' ' + JSON.stringify(data));
  return data;
}

async function seed(format) {
  const {path} = await api('/api/projects', {name: 'DEMO-02 ' + format});
  assert.match(path, /^\/projects\/[a-z0-9-]+$/);
  assert.deepEqual((await api(path + '/api/tags')).tags, []);
  await api(path + '/api/excel-import', {
    name:'Замер А', source:'Замер А.xlsx', sheet:'Факт', tagColumn:0, headerRow:1,
    headers:['Тег','Класс','Synapse-FLOW','Единица'], mapping:{1:'category'},
    rows:[[code,'Synapse-T-PUMP','125','м³/ч'],['1140-UP-002','PUMP','120','м³/ч']]
  });
  await api(path + '/api/tags/' + code + '/geometry', {globalId:geometry});
  return path;
}

async function openProject(path) {
  const page = await browser.newPage({viewport:{width:1500,height:960},serviceWorkers:'block'});
  page.setDefaultTimeout(6000);
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === portal.url) return route.continue();
    unexpected.push(url.origin);
    return route.abort();
  });
  const bundle = page.waitForResponse(r => r.url().endsWith('/assets/' + asset));
  await page.goto(portal.url + path);
  assert.equal(hash(await (await bundle).body()), digest);
  await page.locator('#catalog-toggle-data').waitFor();
  return page;
}

async function section(page, name) {
  const toggle = page.locator('#catalog-toggle-' + name);
  if (await toggle.getAttribute('aria-expanded') !== 'true') await toggle.click();
}

async function card(page, label, tag = code) {
  await section(page,'search');
  await page.locator('#search').fill(tag);
  await page.getByRole('button', {name:tag,exact:true}).first().click();
  const panel = page.locator('#tag-card');
  await panel.getByRole('heading', {name:tag,exact:true}).waitFor();
  await panel.getByText(tag === code ? '125' : '120',{exact:true}).first().waitFor({state:'attached'});
  const text = await panel.textContent();
  await panel.screenshot({path:resolve(label+'.png'),animations:'disabled'});
  assert.ok(text.includes('Замер А.xlsx') && text.includes('Synapse-FLOW') && text.includes('м³/ч'));
  assert.ok(text.includes(tag === code ? 'Synapse-T-PUMP' : 'PUMP'));
  assert.doesNotMatch(text,/FEED|обязател|редакци|RULE-01|ClassRules|стади[яию]/i);
  return text;
}

async function saveSource(page, filename) {
  await section(page,'data');
  await page.locator('#excel-open').click();
  await page.locator('#excel-file').setInputFiles(filename);
  const sheet = page.locator('#excel-sheet');
  await sheet.waitFor();
  assert.equal(await page.locator('#excel-file').getAttribute('multiple'), null);
  assert.deepEqual(await page.locator('#excel-import-mode option').evaluateAll(opts=>opts.map(o=>o.value)),
    ['registry','table-source']);
  if (filename.endsWith('.xlsx')) await sheet.selectOption({label:'Manifest'});
  await page.locator('#excel-header-row').fill('1');
  await page.locator('#excel-import-mode').selectOption('table-source');
  assert.equal(await page.locator('#excel-tag-column').inputValue(), '');
  const [reply] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith('/api/excel-import') && r.request().method()==='POST'),
    page.locator('#excel-submit').click()
  ]);
  assert.equal(reply.status(),201,await reply.text());
  const result = await reply.json();
  assert.equal(result.kind,'table-source');
  await page.locator('#excel-dialog').waitFor({state:'hidden'});
  if (await page.locator('#excel-tables-close').isVisible()) await page.locator('#excel-tables-close').click();
  return result;
}

try {
  portal = await launch();
  assert.ok(!portal.lanUrl);
  browser = await chromium.launch({executablePath:process.env.SOMA_BROWSER, headless:true, args:[
    '--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--disable-component-update','--disable-sync','--disable-breakpad','--disable-crash-reporter'
  ]});
  console.log('Chromium',browser.version(),portal.url);
  const initial = {};
  const snapshots = {};
  const fact = async path => Promise.all([code,'1140-UP-002'].map(tag=>api(path+'/api/tags/'+tag)));
  const state = async (path,format,phase) => {
    const actual = await fact(path);
    assert.deepEqual(actual,initial[format]);
    const {tables} = await api(path+'/api/excel-tables');
    const sources = tables.filter(t=>t.source !== 'Замер А.xlsx');
    const count = sources.reduce((n,t)=>n+t.rowCount,0);
    console.log(format, phase, sources.length, 'tables,', count, 'rows');
    return sources;
  };
  for (const format of ['xlsx','csv']) {
    const path = paths[format] = await seed(format);
    const page = await openProject(path);
    initial[format] = await fact(path);
    const [known, ambiguous] = initial[format];
    assert.equal(known.category,'Synapse-T-PUMP');
    assert.deepEqual(known.geometryIds,[geometry]);
    assert.equal(known.excelAttributes.find(a=>a.label==='Synapse-FLOW').value,'125');
    assert.equal(ambiguous.category,'PUMP');
    assert.deepEqual(ambiguous.geometryIds,[]);
    snapshots[format] = await card(page,format+'-before');
    for (const rev of ['R1','R2']) {
      if (format === 'xlsx') {
        await saveSource(page,resolve(rev,rev+'.xlsx'));
        if (rev === 'R1') {
          const replay = await saveSource(page,resolve('R1/R1.xlsx'));
          assert.equal(replay.reused,true);
        }
      } else {
        const files = (await readdir(rev)).filter(f=>f.endsWith('.csv') && f!=='ClassRules.csv');
        assert.equal(files.length,21);
        for (const file of files) {
          try {
            const result = await saveSource(page,resolve(rev,file));
            assert.equal(Boolean(result.reused),rev==='R2' && file==='Hierarchy.csv',file);
          }
          catch(error) {console.error(rev,file,await page.locator('#excel-summary').textContent());throw error;}
        }
        // R2 reuses the empty Hierarchy source. No revision can be inferred from its rows.
        const partial = await state(path,format,rev+' without ClassRules');
        assert.equal(partial.length,rev==='R1'?21:42);
        await saveSource(page,resolve(rev,'ClassRules.csv'));
        if (rev==='R1') {
          const replay = await saveSource(page,resolve('R1/ClassRules.csv'));
          assert.equal(replay.reused,true);
        }
      }
      const saved = await state(path,format,rev);
      assert.equal(saved.length,rev==='R1'?22:(format==='csv'?43:44));
      assert.equal(await card(page,format+'-'+rev),snapshots[format]);
    }
    await page.close();
  }
  paths.incomplete = await seed('incomplete');
  const broken = await openProject(paths.incomplete);
  initial.incomplete = await fact(paths.incomplete);
  await saveSource(broken,resolve('R1/Incomplete.xlsx'));
  const subset = await state(paths.incomplete,'incomplete','without ClassRules');
  assert.equal(subset.length,21);
  assert.ok(!subset.some(row=>row.sheet==='ClassRules'));
  await broken.close();
  await portal.close();
  portal = await launch();
  assert.ok(!portal.lanUrl);
  for (const format of ['xlsx','csv']) {
    const page = await openProject(paths[format]);
    assert.equal((await state(paths[format],format,'restart')).length,format==='csv'?43:44);
    assert.equal(await card(page,format+'-restart'),snapshots[format]);
    await card(page,format+'-ambiguous','1140-UP-002');
    await page.close();
  }
  await writeFile('paths.json',JSON.stringify(paths));
  assert.deepEqual(unexpected,[]);
  console.log('No off-origin browser requests. Cards and geometry references unchanged.');
} finally {
  try { await browser?.close(); }
  finally { await portal?.close(); }
}
