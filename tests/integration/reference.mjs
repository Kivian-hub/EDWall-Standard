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
await p.context().addCookies([{url,name:'soma_ui',value:'ru'}]);
const errors=[];
p.on('pageerror',e=>errors.push(e.message));
p.setDefaultTimeout(25000);
await p.route('**/*',r=>{
    if(new URL(r.request().url()).origin===url) return r.continue();
    errors.push('external'); return r.abort();
});
try{
    await p.goto(url);
    await p.fill('#token',keys.editor);
    await p.press('#token','Enter');
    await p.locator('article').waitFor();
    await p.selectOption('#projects',keys.id);
    await p.waitForFunction(id=>current?.id===id,keys.id);
    await p.fill('#findClass','CFIHOS-30000521');
    await p.locator('#nodes [data-act=pickClass]').first().click();
    await p.click('#canvas [data-act=network]');
    await p.selectOption('#netDepth','4');
    const total=async()=> (await p.innerText('#netCount')).match(/[0-9]+/g).map(Number);
    const [shown,size,edges]=await total();
    assert.ok(size>100&&shown===100&&edges>0);
    assert.equal(await p.locator('#netView svg g').count(),shown);
    assert.equal(await p.locator('#netView svg line').count(),edges);
    await p.screenshot({path:'graph.png'});
    await p.click('#netMode');
    assert.equal(await p.locator('#netView tbody tr').count(),Math.min(1000,size));
    await p.fill('#netQuery','NO_MATCH_123456789');
    assert.equal((await total())[0],1);
    await p.click('#netClose');
    await p.click('[data-page=matrix]');
    await p.click('[data-act=transpose]');
    await p.locator('[data-act=gridNext]').waitFor();
    const initial=await p.evaluate(()=>matrixSlice.cols);
    await p.click('[data-act=gridNext]');
    const next=await p.evaluate(()=>matrixSlice.cols);
    assert.equal(new Set([...initial,...next]).size,16);
    const exact=await p.evaluate(()=>M.attributes[matrixSlice.cols[0]].code);
    await p.fill('#search',exact);
    await p.screenshot({path:'matrix.png'});
    for(const [id,ext] of [['matrixExcel','xlsx'],['matrixReport','csv']]){
        const [file]=await Promise.all([p.waitForEvent('download'),p.click('#'+id)]);
        await file.saveAs('Matrix.'+ext);
    }
    assert.deepEqual(errors,[]);
    console.log({shown,size,edges},'graph, list, filter, matrix paging and downloads passed');
}catch(e){
    console.log(errors, await p.innerText('#toast'),await p.locator('#netCount').allTextContents());
    throw e;
}finally{await browser.close();}
