import {chromium} from 'file:///D:/Synapse/Portal/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';
import {readdir} from 'node:fs/promises';
let input='';
for await(const chunk of process.stdin) input+=chunk;
const {url,keys}=JSON.parse(input);
const browser=await chromium.launch({executablePath:process.env.SOMA_BROWSER, headless:true,
    args:['--disable-background-networking','--no-proxy-server','--disable-component-update',
          '--disable-sync','--disable-breakpad','--disable-crash-reporter',
          '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
const p=await browser.newPage({viewport:{width:1440,height:900},serviceWorkers:'block'});
if(keys.role==='reader')await p.context().addCookies([{url,name:'soma_ui',value:'ru'}]);
const errors=[];
p.on('pageerror',e=>errors.push(e.message));
p.setDefaultTimeout(6500);
await p.route('**/*',r=>{
    if(new URL(r.request().url()).origin===url) return r.continue();
    errors.push('external'); return r.abort();
});
try {
    await p.goto(url);
    await p.fill('#token',keys[keys.role]);
    await p.press('#token','Enter');
    await p.locator('article').waitFor();
    await p.selectOption('#projects',keys.id);
    await p.waitForFunction(id=>current?.id===id,keys.id);
    if(keys.role==='author'){
        await p.click('[data-command=take]');
        await p.locator('[data-command=discard]').waitFor();
    }
    const input=name=>'#editForm [name="'+name+'"]';
    const save=async()=>{
        await p.fill(input('reason'),'Synthetic check');
        await p.click('#submit');
        await p.locator('#plan:visible').waitFor();
        await p.click('#submit');
        await p.locator('#dialog').waitFor({state:'hidden'});
        await p.waitForFunction(()=>current?.generation>0);
    };
    await p.locator('#nodes [data-act=pickClass]').filter({hasText:/^Pump$/}).click();
    assert.match(await p.innerText('#canvas'),/Pumpe/);
    await p.fill('#magnitude','7');
    await p.click('#evaluateLevel');
    await p.locator('#levelPreview').filter({hasText:keys.role==='author'?'Preferred':'Желательно'}).waitFor();
    if(keys.role==='author'){
        await p.locator('[data-act=permissible][data-key]:not([data-key=""])').first().click();
        assert.equal(await p.locator('select[name="Discipline"]').count(),1);
        await p.keyboard.press('Escape');
    }
    await p.click('[data-page=registers]');
    await p.selectOption('#registerGroup','unit');
    await p.click('#registerRows [data-key="unit/H"]');
    await p.locator('#canvas [data-key="measure/V"]').first().click();
    assert.equal(await p.inputValue('#registerGroup'),'measure');
    await p.selectOption('#registerGroup','unit');
    if(keys.role==='author'){
        await p.locator('[data-act=register][data-key="unit/H"]').click();
        await p.fill(input('Symbol'),'m³/hr');
        await p.fill(input('reason'),'Synthetic');
        await p.click('#submit');
        await p.locator('#plan:visible').waitFor();
        assert.match(await p.innerText('#plan'),/FLOW/);
        await p.keyboard.press('Escape');
        assert.match(await p.innerText('#registerRows'),/m³\/h(?!r)/);
        await p.locator('[data-act=register][data-key="unit/H"]').click();
        await p.fill(input('Symbol'),'m³/hr');
        await save();
        await p.locator('#registerRows').filter({hasText:'m³/hr'}).waitFor();
        const addRow=async(group,id,fields)=>{
            await p.selectOption('#registerGroup',group);
            await p.click('[data-act=register][data-key=""]');
            await p.fill(input('Id'),id);
            for(const [k,v] of Object.entries(fields)){
                if(await p.locator(input(k)).evaluate(e=>e.tagName)==='SELECT')await p.selectOption(input(k),v);
                else await p.fill(input(k),v);
            }
            await save();
            await p.waitForFunction(id=>Object.values(M.definitions).some(r=>r.Id===id),id);
        };
        const [owner,attr]=await p.evaluate(()=>[Object.keys(C)[0],Object.keys(M.attributes)[0]]);
        await addRow('convention','SQL',{});
        await addRow('mapping','map1',{Target:'class/'+owner,Convention:'convention/SQL',Code:'P'});
        await addRow('mapping','map2',{Target:'attribute/'+attr,Convention:'convention/SQL',Code:'P'});
        await p.fill('#lookupCode','p');
        assert.equal(await p.locator('#lookupResult button').count(),0);
        await p.fill('#lookupCode','P');
        assert.equal(await p.locator('#lookupResult button').count(),2);
        assert.match(await p.innerText('#lookupResult'),/Select a matching record/);
        await p.click('[data-command=accept]');
        await p.locator('[data-command=take]').waitFor();
    }else{
        assert.match(await p.innerText('#registerRows'),/m³\/hr/);
        assert.match(await p.innerText('#navigation'),/Справочные данные/);
        assert.equal(await p.locator('[data-act=register][data-key=""]').count(),0);
    }
    await p.screenshot({path:'units.png'});
    assert.deepEqual(errors,[]);
}catch(e){
    console.log(errors,await p.innerText('#message'),await p.evaluate(()=>[current?.name,Object.keys(M)]),await p.innerText('#problem'),await p.innerText('#toast'),await p.innerText('#canvas').then(v=>v.slice(0,360)));
    throw e;
}finally{await browser.close();}
