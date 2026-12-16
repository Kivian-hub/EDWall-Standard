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
    if(keys.role==='author'){
        await p.locator('[data-act=class][data-key=""]').first().click();
        await p.selectOption(input('role'),'general');
        await p.fill(input('code'),'PUMP');
        await p.fill(input('name'),'Generic pump');
        await p.fill(input('sortOrder'),'0');
        await p.selectOption(input('abstract'),'yes');
        await save();
        await p.locator('#canvas h1').filter({hasText:'Generic pump'}).waitFor();
        await p.click('#sub [data-act=permissible]');
        const {attr,targets}=await p.evaluate(()=>({
            attr:Object.keys(M.attributes).find(k=>M.attributes[k].code==='REF'),
            targets:Object.keys(C).filter(k=>C[k].role==='tag'&&C[k].code!=='CHILD')}));
        await p.selectOption(input('attr'),attr);
        await p.fill(input('label'),'Driven by');
        await p.selectOption(input('validation'),'Association');
        await p.fill(input('relation'),'Drives');
        await p.selectOption(input('targets'),targets);
        await save();
        await p.locator('#sub summary').filter({hasText:'Drives · 3'}).click();
        await p.locator('#sub [data-act=association]').filter({hasText:'CHILD'}).click();
        await p.locator('#sub [data-act=association]').filter({hasText:'Generic pump'}).click();
        await p.locator('#sub summary').filter({hasText:'Drives · 3'}).waitFor();
        await p.screenshot({path:'association.png'});
        const assignments=()=>p.evaluate(()=>Object.keys(M.definitions).filter(k=>k.startsWith('property/')).length);
        assert.equal(await assignments(),1);
        await p.locator('#sub [data-act=permissible][data-key="'+attr+'"]').click();
        const passport=await p.evaluate(()=>Object.keys(C).find(k=>C[k].role==='document'));
        await p.selectOption(input('alsoAssign'),passport);
        await save();
        await p.waitForFunction(key=>!!M.definitions[key],'property/'+passport+'/'+attr);
        assert.equal(await assignments(),2);
        await p.click('[data-command=accept]');
        await p.locator('[data-command=take]').waitFor();
    }else{
        await p.locator('#nodes [data-act=pickClass]').filter({hasText:'Generic pump'}).click();
        assert.match(await p.innerText('#canvas'),/Абстрактный/);
        assert.match(await p.innerText('#sub'),/Driven by/);
        assert.equal(await p.evaluate(()=>Object.keys(M.definitions).filter(k=>k.startsWith('property/')).length),2);
        await p.screenshot({path:'reopened.png'});
    }
    assert.deepEqual(errors,[]);
}catch(e){
    console.log(errors,await p.innerText('#problem'),await p.innerText('#toast'));
    throw e;
}finally{await browser.close();}
