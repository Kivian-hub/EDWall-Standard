import {chromium} from '../../.local/synapse-lab/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';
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
    if(keys.entry){
        await p.goto(keys.entry);
        await p.waitForFunction(()=>document.getElementById('login').hidden||document.getElementById('message').textContent);
    }else await p.goto(url);
    if(!keys.entry){
        await p.fill('#token',keys[keys.role]);
        await p.press('#token','Enter');
    }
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
    await p.click('[data-act=tab][data-key="instance/Equipment"]');
    if(keys.role==='author'){
        await p.click('#validate');
        await p.locator('#validationHistory summary').first().click();
        await p.locator('#validationHistory .result summary').first().click();
        assert.match(await p.innerText('#validationHistory'),/Private check/);
        await p.click('[data-do=policy]');
        await p.selectOption(input('configuration'),'off');
        await save();
        await p.waitForFunction(()=>current.policy.configuration==='off');
        await p.click('[data-page=classes]');
        await p.click('[data-act=tab][data-key="instance/Equipment"]');
        await p.click('[data-act=configuration]');
        const refs=p.locator('[data-field="field/Ref"] input');
        await refs.first().fill('A01');
        await p.click('.newRow');
        await refs.last().fill('A01');
        await p.fill(input('reason'),'Test');
        await p.click('#submit');
        await p.locator('#problem').filter({hasText:'Duplicate field value'}).waitFor();
        await refs.last().fill('B02');
        await p.locator('[data-field="field/Sizes"] input').last().fill('1,10');
        await save();
        await p.locator('#sub').filter({hasText:'B02'}).waitFor();
    await p.screenshot({path:'instance.png',animations:'disabled'});
        await p.click('[data-page=registers]');
        await p.selectOption('#registerGroup','namespace');
        await p.screenshot({path:'namespace.png'});
        await p.selectOption('#registerGroup','schema');
        await p.click('[data-act=designSchema]');
        const row=p.locator('#designer [data-group="layout/Items"]');
        const field=row.locator('[data-part=field]');
        await field.last().locator('[data-shift="-1"]').click();
        await field.first().dragTo(field.last());
        await field.last().locator('[data-size=Width]').fill('2');
        const handle=await field.last().locator('.resizeField').boundingBox();
        await p.mouse.move(handle.x+5,handle.y+5);
        await p.mouse.down();
        await p.mouse.move(handle.x+5,handle.y+31,{steps:3});
        await p.mouse.up();
        await p.locator('#sampleForm [data-field="field/Sizes"].span2 textarea').waitFor();
        await p.screenshot({path:'schema.png'});
        await save();
        await p.waitForFunction(()=>current?.model.definitions['field/Sizes'].Height==='2');
        await p.click('[data-page=revision]');
        const manager=p.locator('details').filter({has:p.locator('[data-act=migrateSchema][data-key="instance/Equipment"]')}).last();
        await manager.locator('summary').first().click();
        await manager.locator('[data-act=activateSchema]').click();
        assert.equal(await p.inputValue(input('Schema')),'schema/Basis');
        await p.fill(input('Id'),'Site');
        await p.selectOption(input('Target'),{index:1});
        await save();
        await p.waitForFunction(()=>current?.model.definitions['instance/Site']);
        await p.click('[data-page=revision]');
        await manager.locator('summary').first().click();
        await manager.locator('[data-act=migrateSchema][data-key="instance/Equipment"]').click();
        await p.selectOption(input('schema'),'schema/BasisV2');
        await save();
        await p.waitForFunction(()=>current?.model.definitions['instance/Equipment'].Schema==='schema/BasisV2');
        await p.click('[data-command=undo]');
        await p.waitForFunction(()=>current?.model.definitions['instance/Equipment'].Schema==='schema/Basis');
        await p.click('[data-page=classes]');
        await p.click('[data-act=tab][data-key="instance/Equipment"]');
        await p.click('[data-act=configuration]');
        for(let i=3;i<=11;i++){
            await p.click('.newRow');
            await refs.last().fill('A'+String(i).padStart(2,'0'));
        }
        await p.click('#configurationFields [data-page-step="-1"]');
        assert.equal(await refs.first().inputValue(),'A01');
        await save();
        await p.locator('#sub').filter({hasText:'B02'}).waitFor();
        await p.click('[data-command=accept]');
        await p.locator('[data-command=take]').waitFor();
        await p.click('#validate');
        await p.locator('#validationHistory').filter({hasText:keys.entry?'desktop':'author'}).waitFor();
        await p.waitForFunction(()=>current.validationHistory.length===2);
    }else{
        await p.locator('[data-act=tab][data-key="instance/Site"]').waitFor();
        assert.equal(await p.evaluate(()=>current.validationHistory.length),1);
        assert.equal(await p.evaluate(()=>current.validationHistory[0].private),false);
        assert.match(await p.innerText('#sub'),/B02/);
        assert.match(await p.innerText('#sub'),/1,10/);
        await p.click('#sub [data-page-step="1"]');
        assert.match(await p.innerText('#sub'),/A11/);
        assert.doesNotMatch(await p.innerText('#sub'),/B02/);
        assert.equal(await p.locator('[data-act=configuration]').count(),0);
        await p.click('[data-act=tab][data-key="instance/Project"]');
        assert.doesNotMatch(await p.innerText('#sub'),/B02/);
        await p.click('#rail [data-id=find]');
        await p.click('#searchAll summary');
        await p.selectOption('#searchAll [name=field]','extension');
        await p.fill('#searchAll [name=q]','B02');
        await p.click('#searchAll button');
        await p.locator('#hits [data-do=jump]').filter({hasText:'Pump'}).waitFor();
        assert.equal(await p.locator('#hits .result').count(),1);
        await p.selectOption('#searchAll [name=field]','detail');
        await p.selectOption('#searchAll [name=kind]','namespace');
        await p.fill('#searchAll [name=q]','urn:demo:plant');
        await p.click('#searchAll button');
        await p.locator('#hits [data-do=jump]').filter({hasText:'plant'}).click();
        assert.equal(await p.inputValue('#registerGroup'),'namespace');
    }
    assert.deepEqual(errors,[]);
}catch(e){
    console.log(errors,await p.innerText('#message'),await p.evaluate(()=>[current?.name,Object.keys(M||{})]),await p.innerText('#problem'),await p.innerText('#toast'),await p.innerText('#canvas').then(v=>v.slice(0,360)));
    throw e;
}finally{await browser.close();}
