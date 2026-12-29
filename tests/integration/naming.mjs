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
    await p.click('[data-act=tab][data-key=tags]');
    const check=async (expected)=>{
        const row=p.locator('section').filter({has:p.locator('input[name="sample"]')}).last();
        assert.match(await row.innerText(),keys.role==='author'?/Validation and allocation/:/Проверка и присвоение/);
        await row.getByLabel('AREA',{exact:true}).fill('1140');
        await row.getByLabel('NUMBER',{exact:true}).fill('1');
        await row.locator('input[name="sample"]').fill(expected);
        await row.locator('.testName').click();
        await row.locator('pre').filter({hasText:expected}).waitFor();
        if(keys.role==='author')assert.match(await row.locator('pre').innerText(),/Matches/);
    };
    if(keys.role==='author'){
        await check('1140-P+-001');
    await p.screenshot({path:'pump.png',animations:'disabled'});
        await p.click('[data-act=nameGroup][data-key=occurrence]');
        await p.click('[data-act=registerLink][data-key="occurrence/4"]');
        await p.click('[data-act=register][data-key="occurrence/4"]');
        await p.fill(input('FixedValue'),'/');
        await save();
        await p.waitForFunction(()=>M.definitions['occurrence/4'].FixedValue==='/');
        await p.click('[data-act=registerLink][data-key="template/Pump"]');
        await p.click('[data-act=orderTemplate]');
        const steps=p.locator('#templateSteps .step');
        await steps.nth(3).getByRole('button',{name:'Move up'}).press('Enter');
        assert.match(await steps.nth(2).innerText(),/Dash.*\//);
        await steps.nth(2).dragTo(steps.nth(3));
        assert.match(await steps.nth(3).innerText(),/Dash.*\//);
        await steps.nth(3).getByRole('button',{name:'Move up'}).click();
        await p.screenshot({path:'order.png'});
        await save();
        await p.waitForFunction(()=>M.definitions['occurrence/4'].SortOrder===3);
        await p.click('[data-command=accept]');
        await p.locator('[data-command=take]').waitFor();
    }else{
        await check('1140-/P+001');
        assert.equal(await p.locator('[data-act=orderTemplate]').count(),0);
        await p.click('[data-page=profiles]');
        await p.click('#checkDraft');
        await p.locator('#draftStatus').filter({hasText:'Basic format 1.0.0'}).waitFor();
        assert.match(await p.innerText('#draftStatus'),/P → Pump/);
        await p.screenshot({path:'naming.png'});
        await p.click('#rail [data-id=find]');
        await p.click('#searchAll summary');
        await p.selectOption('#searchAll [name=field]','aspect');
        await p.fill('#searchAll [name=q]','Plant');
        await p.click('#searchAll button');
        await p.locator('#hits [data-do=jump]').filter({hasText:'AREA'}).waitFor();
        await p.click('#hits [data-do=uses]');
        await p.locator('#discovery [data-id="occurrence/1"]').first().waitFor();
    }
    assert.deepEqual(errors,[]);
}catch(e){
    console.log(errors,await p.innerText('#message'),await p.evaluate(()=>[current?.name,Object.keys(M||{})]),await p.innerText('#problem'),await p.innerText('#toast'),await p.innerText('#canvas').then(v=>v.slice(0,360)));
    throw e;
}finally{await browser.close();}
