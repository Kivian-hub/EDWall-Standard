import {chromium} from '../../.local/synapse-lab/node_modules/playwright-core/index.mjs';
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
    assert.match(await p.innerText('#canvas'),/Pumpe/);
    const snap=()=>p.evaluate(()=>JSON.stringify([current.generation,M]));
    const before=await snap();
    await p.click('#canvas [data-act=network]');
    await p.selectOption('#netDepth','1');
    const counts=()=>p.evaluate(()=>['g','line'].map(tag=>document.querySelectorAll('#netView svg '+tag).length));
    const original=await counts();
    assert.ok(original[0]>=5&&original[1]>=4);
    const flowNode=p.locator('#netView g[data-node^="attributes/"]').filter({hasText:'FLOW'}).first();
    await flowNode.click();
    await p.click('#netSiblings');
    const fewer=await counts();
    assert.equal(fewer[0],2);
    assert.ok(fewer[1]>0&&fewer[1]<original[1]);
    await p.click('#netUndo');
    assert.deepEqual(await counts(),original);
    await p.fill('#netQuery','FLOW');
    assert.deepEqual(await counts(),fewer);
    await p.fill('#netQuery','');
    await flowNode.click();
    await p.click('#netStar');
    await p.locator('#netStar').filter({hasText:'★'}).waitFor();
    await p.selectOption('#netFilter','stars');
    assert.deepEqual(await counts(),fewer);
    await flowNode.dblclick({modifiers:['Control']});
    assert.equal(await p.innerText('#netTitle'),'FLOW');
    await p.click('#netMode');
    assert.ok(await p.locator('#netView table button').count()>1);
    await p.click('#netBack');
    assert.deepEqual(await counts(),fewer);
    await p.click('#netReset');
    assert.ok((await counts())[0]>original[0]);
    await p.screenshot({path:'network.png'});
    await p.click('#netClose');
    assert.equal(await snap(),before);
    await p.fill('#magnitude','7');
    await p.click('#evaluateLevel');
    await p.locator('#levelPreview').filter({hasText:keys.role==='author'?'Preferred':'Желательно'}).waitFor();
    await p.screenshot({path:'maturity.png',animations:'disabled'});
    if(keys.role==='author'){
        await p.locator('[data-act=permissible][data-key]:not([data-key=""])').first().click();
        assert.equal(await p.locator('select[name="Discipline"]').count(),1);
    await p.screenshot({path:'property.png',animations:'disabled'});
        await p.keyboard.press('Escape');
    }
    await p.click('[data-page=registers]');
    await p.selectOption('#registerGroup','taxonomy');
    await p.locator('#taxGrid [data-act=gridProperty]').first().waitFor();
    await p.screenshot({path:'taxonomy.png',animations:'disabled'});
    assert.equal(await p.locator('#taxGrid [data-act=gridProperty]').count(),4);
    assert.equal((await p.innerText('#taxGrid')).split('☑').length,3);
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
            await p.waitForFunction(id=>Object.values(M.definitions).some(r=>r.Id===id||r.Id?.endsWith('|'+id)),id);
        };
        const [owner,attr]=await p.evaluate(()=>[Object.keys(C)[0],Object.keys(M.attributes)[0]]);
        const flow=await p.evaluate(()=>entries(M.attributes).find(([,a])=>a.code==='FLOW')[0]);
        await addRow('default','water',{Node:'node/Plant%7CArea',Target:'attribute/'+flow,Unit:'unit/H',Value:'0'});
        await addRow('node','Sub',{Parent:'node/Team%7CME'});
        await p.selectOption('#registerGroup','node');
        assert.match(await p.innerText('#registerRows'),/Team\|ME\|Sub/);
        for(const [group,fields] of Object.entries({schema:['GroupId'],instance:['Asset','DataIntent','GroupId'],
            template:['Conformance','SoftSystem'],convention:['Concept'],field:[]})){
            await p.selectOption('#registerGroup',group);
            await p.click('[data-act=register][data-key=""]');
            for(const name of fields){
                assert.equal(await p.locator(input(name)).evaluate(e=>e.tagName),'SELECT');
                await p.selectOption(input(name),'01');
            }
            if(group==='field'){
                await p.click('#useBacking');
                assert.equal(await p.inputValue(input('List')),'enumeration/SchemaInstancePropertyBackingList');
            }
            await p.keyboard.press('Escape');
        }
        await addRow('convention','SQL',{Concept:'01'});
        await addRow('mapping','map1',{Target:'class/'+owner,Convention:'convention/SQL',Code:'P'});
        await addRow('mapping','map2',{Target:'attribute/'+attr,Convention:'convention/SQL',Code:'P'});
        await p.fill('#lookupCode','p');
        assert.equal(await p.locator('#lookupResult button').count(),0);
        await p.fill('#lookupCode','P');
        assert.equal(await p.locator('#lookupResult button').count(),2);
        assert.match(await p.innerText('#lookupResult'),/Select a matching record/);
    await p.screenshot({path:'mapping.png',animations:'disabled'});
        await p.click('[data-page=matrix]');
        await p.click('[data-act=transpose]');
        await p.click('[data-act=range]');
        await p.fill(input('reason'),'Synthetic range');
        await p.click('#submit');
        await p.locator('#plan:visible').waitFor();
        const plan=await p.innerText('#plan');
        assert.equal(plan.split('Protected').length-1,2);
        assert.equal(plan.split('will change').length-1,10);
        const generation=await p.evaluate(()=>current.generation);
        await p.click('#submit');
        await p.waitForFunction(n=>current?.generation>n,generation);
        assert.equal(await p.evaluate(()=>Object.values(M.requirements).filter(r=>r.state==='required').length),10);
        const download=p.waitForEvent('download');
        await p.click('#matrixReport');
        const csv=await (await download).createReadStream();
        let report='';
        for await(const chunk of csv)report+=chunk.toString('utf8');
        assert.equal(report.split('\r\n').length,13);
        assert.equal(report.split('"required"').length-1,10);
        assert.equal(report.split('"optional"').length-1,2);
        const [excel]=await Promise.all([p.waitForEvent('download'),p.click('#matrixExcel')]);
        assert.equal(excel.suggestedFilename(),'Matrix.xlsx');
        await excel.saveAs('Matrix.xlsx');
        await p.screenshot({path:'range.png'});
        const stale=await p.evaluate(async generation=>{
            try{await api({op:'apply',action:'range',project:current.id,generation,reason:'Stale',
                objects:Object.keys(C).join(','),columns:Object.keys(M.attributes).join(','),stage,state:'optional'});}
            catch(e){return e.message;}
        },generation);
        assert.match(stale,/Conflict/);
        const states=selector=>p.locator(selector+' button.cell').evaluateAll(buttons=>
            Object.fromEntries(buttons.map(b=>[b.dataset.key,b.textContent])));
        const matrix=await states('#rows');
        assert.equal(Object.keys(matrix).length,12);
        await p.click('#navigation [data-page=classes]');
        const cards={};
        for(const obj of new Set(Object.keys(matrix).map(key=>key.split('/')[0]))){
            await p.locator('#nodes [data-act=pickClass][data-key="'+obj+'"]').click();
            Object.assign(cards,await states('#sub'));
        }
        assert.deepEqual(matrix,cards);
        console.log('All 12 matrix states matched class cards by class, property and stage');
        await p.click('[data-command=accept]');
        await p.locator('[data-command=take]').waitFor();
    }else{
        assert.equal(await p.evaluate(()=>M.definitions['convention/SQL'].Concept),'01');
        assert.match(await p.innerText('#registerRows'),/m³\/hr/);
        assert.equal(await p.evaluate(()=>Object.values(M.requirements).filter(r=>r.state==='required').length),10);
        assert.equal(await p.evaluate(()=>Object.keys(current.registers.defaults).length),1);
        assert.match(await p.innerText('#navigation'),/Справочные данные/);
        assert.equal(await p.locator('[data-act=register][data-key=""]').count(),0);
    }
    await p.screenshot({path:'units.png'});
    await p.click('#rail [data-id=find]');
    await p.click('#searchAll summary');
    await p.selectOption('#searchAll [name=field]','aspect');
    await p.selectOption('#searchAll [name=kind]','enumeration');
    await p.fill('#searchAll [name=q]','disciplines');
    await p.check('#searchAll [name=sensitive]');
    await p.click('#searchAll button');
    await p.locator('#hits .empty').waitFor();
    await p.uncheck('#searchAll [name=sensitive]');
    await p.click('#searchAll button');
    await p.locator('#hits .result').waitFor();
    assert.equal(await p.locator('#hits .result').count(),1);
    await p.screenshot({path:'aspect.png'});
    assert.deepEqual(errors,[]);
}catch(e){
    console.log(errors,await p.innerText('#message'),await p.evaluate(()=>[current?.name,Object.keys(M||{})]),await p.innerText('#problem'),await p.innerText('#toast'),await p.innerText('#canvas').then(v=>v.slice(0,360)));
    throw e;
}finally{await browser.close();}
