// Same Playwright runtime and startPortal entry point as Synapse's Desktop tests.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, readdir, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

import { registerHooks } from 'node:module';
const fmt = process.argv[2];
const lab = process.env.SOMA_LAB_SHA;
const base=resolve(import.meta.dirname,'../../.local/synapse-lab');
if(!lab) registerHooks({resolve(specifier, context, next) {
  if (/^[@a-z]/.test(specifier) && !specifier.startsWith('node:') &&
      context.parentURL?.startsWith(pathToFileURL(process.cwd()).href)) {
    return next(specifier, {...context, parentURL:pathToFileURL(join(base,'base/server.mjs')).href});
  }
  return next(specifier, context);
}});
const builds = new Map([
  ['2.2.0-beta.1/index-1Znl3uks.js','9be48dd123c33e3b8849db006a8d99ad79fc60efb0e611c21dc8d86c9c50f07d'],
  ['2.2.0-beta.1/index-BJh3poYB.js','d9cf7f0ecd2f63a36a675a5585fbdf4e01fab3bdf12ed2e349d1e8ad6f2600c0'],
  ['2.2.0-beta.1/index-DDIcI49n.js','b33bde7f566e546a23b1ca0261a180205c26879c0ee8dc4c3d6f931428816444'],
  ['2.2.0-beta.1/index-CWNdJ7qc.js','217942b25f14b9511e83a1415f1cce472849c72e938eadd801f9c447442f5d2c'],
  ['2.1.0/index-CbQGF74k.js','e2c183ccd288047daa5341719093e744a87e4cf439cecfc3d8663482dd692272'],
  ['2.2.0-beta.1/index-p_Lxzduv.js','ea045e927f724cec218df55f8ab90b345836b8b9cbfd92ca857f45c9541ee2f6'],
  ['2.2.0-beta.1/index-VTkPtMEw.js','0edea2f739f7e311a59ead695f30d99fbcb2875e91c00f26b1a758c06a7fc499']
]);
const {version} = JSON.parse(await readFile(resolve('package.json'),'utf8'));
const html = await readFile(resolve('dist/index.html'),'utf8');
const asset = html.match(/src="\/assets\/(index-[\w-]+\.js)"/)?.[1];
const digest = lab || builds.get(version+'/'+asset);
assert.ok(digest, 'Unverified Synapse build '+version+' '+asset);
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
assert.equal(hash(await readFile(resolve('dist/assets', asset))), digest);
console.log('Synapse',version,asset,digest);
assert.ok(process.permission.has('fs.write', resolve('tags.sqlite')));
assert.ok(!process.permission.has('fs.write', join(base, 'data/tags.sqlite')));
const { startPortal } = await import(pathToFileURL(resolve('server.mjs')));
const { chromium } = await import(pathToFileURL(join(base, 'node_modules/playwright-core/index.mjs')));
const code = '1140-UP-001';
const geometry = '0000000000000000000017';
const extra = lab ? ['ALT-007','SKIP-ALLOCATION','1140-P+-001-A','1140-P+-01','ALT-0099','1140-P+-0-1','1142-P+-001'] : [];
const site=process.env.SOMA_SITE_PREFIX;
const deferred=site==='1140';
const siteRows=site?['1140','01140','140'].flatMap(prefix=>[
  [prefix+'-UP-001A','Synapse-T-PUMP',true],[prefix+'-EM-020B','Synapse-T-MOTOR',true],
  [prefix+'-UP-002A','Synapse-T-MOTOR',false],[prefix+'-EM-021B','Synapse-T-PUMP',false]
]):[];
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
    headers:['Тег','Класс','Synapse_flow','Единица'], mapping:{1:'category'},
    rows:[[code,'Synapse-T-PUMP','125','м³/ч'],['1140-EM-001','Synapse-T-PUMP','120','м³/ч'],
      ['01140-UP-001','Synapse-T-PUMP','120','м³/ч'],['1140-UP-002','PUMP','120','м³/ч'],
      ...extra.map(tag=>[tag,'Synapse-T-PUMP','120','m3/h']),
      ...siteRows.map(([tag,category])=>[tag,category,'120','m3/h'])]
  });
  await api(path + '/api/tags/' + code + '/geometry', {globalId:geometry});
  return path;
}

async function openProject(path) {
  const page = await browser.newPage({viewport:{width:1500,height:960},locale:'ru-RU',serviceWorkers:'block'});
  await page.addInitScript(() => localStorage.setItem('synapse.language', 'ru'));
  page.setDefaultTimeout(process.env.SOMA_LAB_LARGE ? 30000 : 6000);
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === portal.url) return route.continue();
    unexpected.push(url.origin);
    return route.abort();
  });
  // Cold browser startup can outlast the interaction budget on a busy build host.
  const [bundle] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith('/assets/' + asset), {timeout:30000}),
    page.goto(portal.url + path, {timeout:30000})
  ]);
  assert.equal(hash(await bundle.body()), digest);
  await page.locator('#catalog-toggle-data').waitFor();
  return page;
}

async function section(page, name) {
  const toggle = page.locator('#catalog-toggle-' + name);
  if (await toggle.getAttribute('aria-expanded') !== 'true') await toggle.click();
}

try {
  portal = await launch();
  assert.ok(!portal.lanUrl);
  browser = await chromium.launch({executablePath:process.env.SOMA_BROWSER, headless:true, args:[
    '--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--disable-component-update','--disable-sync','--disable-breakpad','--disable-crash-reporter'
  ]});
  console.log('Chromium',browser.version(),portal.url);

  const path = await seed(fmt);
  const codes = [code,'1140-UP-002','1140-EM-001','01140-UP-001',...extra,...siteRows.map(([tag])=>tag)];
  const facts = () => Promise.all(codes.map(tag=>api(path+'/api/tags/'+tag)));
  const initial = await facts();
  const state = () => api(path+'/api/soma');
  let page = await openProject(path);
  async function upload(name, rejection='', repeat=false) {
    await section(page,'data');
    await page.locator('#soma-open').click();
    const dialog = page.locator('.soma-dialog');
    const csv = fmt==='csv';
    const file = resolve('..','Synapse-'+name+(csv?'':'.xlsx'));
    await dialog.locator(csv?'input[webkitdirectory]':'input[accept=".xlsx"]').setInputFiles(file);
    const apply = dialog.getByText('Применить',{exact:true});
    try {
      await dialog.getByText(rejection || (repeat?'уже сохранена':'Строк — '+((name==='R2'&&process.env.SOMA_SITE_ROWS)||process.env.SOMA_LAB_COUNT||252))).first().waitFor();
      if (rejection || repeat) {
        assert.ok(await apply.isDisabled());
        await dialog.getByText('Закрыть',{exact:true}).click();
      } else {
        assert.equal(await dialog.locator('tbody tr').count(),lab?27:22);
        await apply.click();
        await dialog.waitFor({state:'hidden'});
      }
    } catch(e) {console.error((await dialog.innerText()).slice(0,900));throw e;}
    console.log(fmt,name,rejection||'OK');
  }
  async function check(rev) {
    assert.equal((await state()).data.Manifest[0].revision,rev);
    assert.deepEqual(await facts(),initial);
    await section(page,'search');
    const card=page.locator('#tag-card .soma-card');
    for (const tag of codes) {
      await page.locator('#search').fill(tag);
      await page.locator('button.tag-button').filter({hasText:new RegExp('^'+tag.replaceAll('+','\\+'))}).first().click();
      await page.locator('#tag-card').getByRole('heading',{name:new RegExp('^'+tag.replaceAll('+','\\+'))}).waitFor();
      const prefix=rev==='R1'?'1140':site||'01140';
      const expectedSite=siteRows.find(([value])=>value===tag);
      const ok = expectedSite ? expectedSite[2]&&tag.startsWith(prefix+'-') :
        tag===prefix+'-UP-001' ||
        (lab && (tag===extra[2] || tag===extra[5] || tag===(rev==='R1'||site?extra[0]:extra[4])));
      const result=tag===codes[1]?'Класс не определён':ok?'Соответствует':'Не соответствует';
      try {
        await card.getByText(result,{exact:ok}).first().waitFor();
        if(tag===codes[1]){
          const {data}=await state();
          const equipment=data.Classes.find(c=>c.role==='equipment'&&c.code==='PUMP');
          assert.ok(equipment&&!data.ClassRules.some(r=>r.class_id===equipment.id));
          const pick=card.getByLabel('Класс Soma');
          await pick.selectOption(equipment.id);
          await card.getByText('Правило не назначено',{exact:true}).waitFor();
          assert.equal(await card.locator('.soma-class').innerText(),equipment.name+' · '+equipment.id+' / equipment');
          assert.equal(await card.getByText('Соответствует',{exact:true}).count(),0);
          await card.screenshot({path:resolve(rev+'-no-rule.png'),animations:'disabled'});
          if(process.env.SOMA_LAB_LIMITED){
            const motor=data.Classes.find(c=>c.role==='tag'&&c.code==='MOTOR');
            await pick.selectOption(motor.id);
            await card.getByText('Проверка недоступна',{exact:true}).waitFor();
            await card.locator('.soma-v2 .soma-warning').filter({hasText:'не поддерживает'}).waitFor();
            assert.equal(await card.getByText('Не соответствует',{exact:true}).count(),0);
            await card.screenshot({path:resolve(rev+'-limitation.png'),animations:'disabled'});
          }
          await pick.selectOption('');
          await card.locator('.soma-class').filter({hasText:/^Класс не определён$/}).waitFor();
          assert.deepEqual((await state()).choices,[]);
          assert.deepEqual(await facts(),initial);
        }
        if(lab && tag===extra[2]){
          const details=card.locator('.soma-v2');
          for(const section of await details.all()) await section.evaluate(el=>el.open=true);
          for(const part of ['Alternate','Validation Allocation','Area, Code','X01','1,10','AREA','North'])
            assert.ok((await card.innerText()).includes(part),part);
          await page.setViewportSize({width:1500,height:1750});
          await card.screenshot({path:resolve(rev+'-templates.png'),animations:'disabled'});
          await page.setViewportSize({width:1500,height:960});
        }
        if (tag!==code) continue;
        await card.getByLabel('Дисциплина').selectOption({label:'Механика'});
        for(const [stage,need] of [['FEED','Необязательно'],['РД','Обязательно'],['Поставка','Паспорт насоса']]) {
          await card.getByLabel('Стадия').selectOption({label:stage});
          await card.getByText(need).first().waitFor();
          if(stage!=='Поставка') {
            const text=await card.innerText();
            for (const part of ['Расход','125',need]) assert.ok(text.includes(part),text);
            await card.screenshot({path:resolve(rev+stage+'.png'),animations:'disabled'});
          }
        }
      } catch(e){console.error(await card.textContent());throw e;}
    }
    console.log(fmt,rev,'cards OK');
  }
  await upload('R1');
  await upload('R1','',true);
  await check('R1');
  const saved = await state();
  for(const [name,reason] of [['missing','ClassRules'],['schema','9.9.9'],
    ['duplicate','повтор ключа'],['broken','UNKNOWN'],...(lab?[['position','position'],['changed','package_id'],
      ['role','role'],['purpose','purpose']]:[])]) {
    await upload(name,reason);
    assert.deepEqual(await state(),saved);
  }
  if(!deferred)await upload('R2');
  await upload('R1-repeat','',true);
  await page.close();
  await portal.close();
  portal=await launch();
  assert.ok(!portal.lanUrl);
  page=await openProject(path);
  await check(deferred?'R1':'R2');
  assert.deepEqual(unexpected,[]);
} finally {
  try { await browser?.close(); }
  finally { await portal?.close(); }
}
