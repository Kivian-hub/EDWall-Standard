import assert from 'node:assert/strict';
import {chromium} from '../../.local/synapse-lab/node_modules/playwright-core/index.mjs';
let input='';
for await(const chunk of process.stdin)input+=chunk;
const {url,keys}=JSON.parse(input);
const browser=await chromium.launch({executablePath:process.env.SOMA_BROWSER,headless:true,args:[
    '--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--disable-component-update','--disable-sync','--disable-breakpad','--disable-crash-reporter']});
const p=await browser.newPage({viewport:{width:1440,height:900},serviceWorkers:'block'});
await p.context().addCookies([{url,name:'soma_ui',value:keys.locale}]);
const errors=[];
p.on('pageerror',e=>errors.push(e.message));
p.setDefaultTimeout(8000);
await p.route('**/*',r=>{
    if(new URL(r.request().url()).origin===url)return r.continue();
    errors.push('external');return r.abort();
});
const click=s=>p.locator(s).first().click();
const field=n=>'#editForm [name="'+n+'"]';
async function save() {
    await p.fill(field('reason'),'Synthetic layer check');
    const generation=await p.evaluate(()=>current.generation);
    await click('#submit');
    await p.locator('#plan:visible').waitFor();
    await click('#submit');
    await p.locator('#dialog').waitFor({state:'hidden'});
    await p.waitForFunction(prev=>!!current&&current.generation!==prev,generation);
    await p.locator('article').waitFor();
}
try {
    await p.goto(url);
    await p.fill('#token',keys.author);
    await p.press('#token','Enter');
    await p.locator('article').waitFor();
    await p.selectOption('#projects',keys.id);
    await p.waitForFunction(id=>current?.id===id,keys.id);
    await p.locator('[data-command=take],[data-command=discard]').first().waitFor();
    if(await p.locator('[data-command=take]').count())await click('[data-command=take]');
    await p.locator('[data-command=discard]').waitFor();
    const key=await p.evaluate(()=>Object.keys(M.attributes).find(k=>M.attributes[k].code==='FLOW'));
    const state=()=>p.evaluate(k=>({layers:Object.keys(M.layers[k]).sort(),
        name:M.attributes[k].ru,high:M.attributes[k].high}),key);
    const open=async()=>{
        await click('[data-page="attributes"]');
        await p.waitForSelector('article[data-page="attributes"]');
        await click('#rows [data-act=attribute][data-key="'+key+'"]');
        await p.locator(field('layer')).waitFor();
    };
    const revert=async level=>{
        await open();
        await click('[data-act=restore][data-key="'+key+'/'+level+'"]');
        await save();
    };
    assert.deepEqual(await state(),{layers:['base','project'],name:'Расход',high:'100.00'});
    await open();
    assert.deepEqual(await p.locator(field('layer')+' option').evaluateAll(o=>o.map(x=>x.value)),
        ['project','customer','corporate']);
    await p.selectOption(field('layer'),'corporate');
    await p.fill(field('ru'),'Корпоративный расход');
    await save();
    assert.deepEqual(await state(),{layers:['base','corporate','project'],name:'Расход',high:'100.00'});
    await open();
    await p.selectOption(field('layer'),'customer');
    await p.fill(field('ru'),'Расход заказчика');
    await save();
    assert.deepEqual(await state(),{layers:['base','corporate','customer','project'],name:'Расход',high:'100.00'});
    await p.screenshot({path:'layers.png'});
    await revert('project');
    assert.deepEqual(await state(),{layers:['base','corporate','customer'],name:'Расход заказчика',high:'100.00'});
    await revert('customer');
    assert.deepEqual(await state(),{layers:['base','corporate'],name:'Корпоративный расход',high:'100.00'});
    await revert('corporate');
    assert.deepEqual(await state(),{layers:['base'],name:'Расход',high:'120.00'});
    if(keys.locale==='ru'){
        assert.match(await p.innerText('#rows'),/Основа|Условная основа/);
    }
    assert.deepEqual(errors,[]);
    console.log('Layer precedence, revert and base restoration OK ·',keys.locale);
} catch(e) {
    console.error(errors,await p.innerText('#problem'),await p.innerText('#message'));
    await p.screenshot({path:'failure.png'});throw e;
} finally {await browser.close();}
