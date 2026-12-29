import {chromium} from '../../.local/synapse-lab/node_modules/playwright-core/index.mjs';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
let input='';
for await(const chunk of process.stdin) input+=chunk;
const {url,keys}=JSON.parse(input);
const browser=await chromium.launch({executablePath:process.env.SOMA_BROWSER, headless:true,
    args:['--disable-background-networking','--no-proxy-server','--disable-component-update',
          '--disable-sync','--disable-breakpad','--disable-crash-reporter',
          '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
const p=await browser.newPage({viewport:{width:1440,height:900},serviceWorkers:'block'});

const errors=[];
p.on('pageerror',e=>errors.push(e.message));
p.setDefaultTimeout(6500);
await p.route('**/*',r=>{
    if(new URL(r.request().url()).origin===url) return r.continue();
    errors.push('external'); return r.abort();
});
try {
    await p.goto(url);
    await p.fill('#token',keys.guest);
    await p.press('#token','Enter');
    await p.locator('article').waitFor();
    await p.selectOption('#projects',keys.id);
    await p.waitForFunction(id=>current?.id===id,keys.id);
    await p.click('[data-page=profiles]');
    await p.selectOption('#draftSchema','2.0.0');
    await p.click('#checkDraft');
    await p.locator('#draftStatus').filter({hasText:'No known schema conflicts'}).waitFor();
    await p.click('[data-page=export]');
    assert.equal(await p.inputValue('#schemaVersion'),'1.0.0');
    await p.click('#inventory');
    await p.locator('#manifest:has-text("General")').waitFor();
    assert.ok(await p.isHidden('#csv') && await p.isHidden('#xlsx'));
    await p.selectOption('#schemaVersion','2.0.0');
    assert.ok(await p.isHidden('#downloads'));
    for(const name of ['R1','R2','R1-repeat']){
        const rev=name.slice(0,2);
        await p.selectOption('#edition',rev);
        await p.click('#inventory');
        await p.locator('#manifest:has-text("ClassTemplates")').waitFor();
        assert.ok((await p.innerText('#manifest')).includes(rev+' · Basic format · 2.0.0'));
        if(name==='R1') await p.screenshot({path:'inventory.png',animations:'disabled'});
        for (const fmt of ['csv','xlsx']){
            const [file]=await Promise.all([p.waitForEvent('download'),p.click('#'+fmt)]);
            const ext=fmt==='csv'?'.zip':'.xlsx';
            assert.equal(file.suggestedFilename(),'Standard-'+rev+'-2.0.0'+ext);
            await file.saveAs(resolve('Synapse-'+name+ext));
        }
    }
    assert.deepEqual(errors,[]);
} finally {
    await browser.close();
}
