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
    await p.goto(keys.entry||url);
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
    await p.click('#bar [data-page=revision]');
    await p.click('#versions details summary >> nth=0');
    if(keys.role==='author'){
        await p.selectOption('#basePick',keys.base);
        await p.click('#addBase');
        assert.equal(await p.locator('#basePick').count(),0);
        await p.check('#abstractPart');
        await p.click('#planBases');
        await p.locator('#saveBases').waitFor();
        assert.match(await p.innerText('#baseResult'),/FLOW/);
        await p.screenshot({path:'plan.png'});
        const [download]=await Promise.all([p.waitForEvent('download'),p.click('#saveDiff')]);
        await download.saveAs('changes.csv');
        p.once('dialog',d=>d.accept('Synthetic test'));
        await p.click('#saveBases');
        await p.click('[data-command=accept]');
        await p.locator('[data-command=take]').waitFor();
    }else{
        await p.locator('#required0').waitFor();
        assert.match(await p.innerText('#versions'),/Композиция/);
        assert.equal(await p.isChecked('#abstractPart'),true);
        assert.equal(await p.evaluate(()=>current.catalog.classes.length),5);
        await p.click('#planBases');
        await p.locator('#saveDiff').waitFor();
        assert.equal(await p.locator('#saveBases').count(),0);
        await p.screenshot({path:'reopened.png'});
        await p.click('#versions > details > summary >> nth=1');
        await p.setInputFiles('#fileA',keys.csv);
        await p.setInputFiles('#fileB',keys.excel);
        await p.click('#comparePackages');
        await p.locator('#fileFlag').waitFor();
        assert.match(await p.innerText('#fileChanges'),/· 0/);
        await p.screenshot({path:'packages.png'});
    }
    assert.deepEqual(errors,[]);
}finally{await browser.close();}
