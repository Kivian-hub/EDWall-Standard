import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'file:///D:/Synapse/Portal/node_modules/playwright-core/index.mjs';

let input='';
for await(const chunk of process.stdin) input+=chunk;
const {url,keys}=JSON.parse(input);
const browser=await chromium.launch({executablePath:process.env.SOMA_BROWSER,headless:true,
    args:['--disable-background-networking','--no-proxy-server','--disable-component-update',
          '--disable-sync','--disable-breakpad','--disable-crash-reporter',
          '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
try {
    const p=await browser.newPage({viewport:{width:1366,height:768},serviceWorkers:'block'});
    const errors=[];
    p.on('pageerror',e=>errors.push(e.message));
    p.setDefaultTimeout(10000);
    await p.route('**/*',r=>new URL(r.request().url()).origin===url?r.continue():r.abort());
    if(keys.locale==='ru') {
        const cookie=JSON.parse(await readFile('../browser-en/preference.json','utf8'));
        assert.ok(cookie.expires>Date.now()/1000);
        await p.context().addCookies([cookie]);
    }
    await p.goto(url);
    assert.equal(await p.locator('html').getAttribute('lang'),keys.locale);
    await p.fill('#token',keys.editor);
    await p.press('#token','Enter');
    await p.locator('article').waitFor();
    await p.selectOption('#projects',keys.id);
    const state=async code=>{
        await p.locator('html[lang='+code+'] article:visible').waitFor();
        await p.waitForFunction(id=>current?.id===id,keys.id);
        assert.equal(await p.innerText('#newProject'),code==='en'?'＋ New model':'＋ Новая модель');
        assert.equal(await p.evaluate(()=>document.body.innerText.includes('[[t:')),false);
        assert.equal(await p.evaluate(()=>document.body.scrollWidth>innerWidth),false);
        await p.screenshot({path:code+'.png'});
        return p.evaluate(()=>JSON.stringify([current.model,current.events,current.catalog,current.generation]));
    };
    const before=await state(keys.locale);
    await p.click('#settings');
    await p.screenshot({path:'settings.png'});
    const next=keys.locale==='en'?'ru':'en';
    await p.selectOption('#language',next);
    await p.click('#saveLanguage');
    assert.equal(await state(next),before);
    const cookie=(await p.context().cookies()).find(c=>c.name==='soma_ui');
    assert.equal(cookie.value,next);
    await writeFile('preference.json',JSON.stringify(cookie));
    if(next==='en'&&!keys.legacy){
        await p.click('#bar [data-page=revision]');
        await p.click('#tagRelease button');
        await p.locator('#versions td').getByText('1.0.0',{exact:true}).waitFor();
        assert.equal(await stateForRelease(),before);
        await p.screenshot({path:'release.png'});
    }
    async function stateForRelease(){
        return p.evaluate(()=>JSON.stringify([current.model,current.events,current.catalog,current.generation]));
    }
    assert.deepEqual(errors,[]);
    console.log(keys.locale,next,'model, history, catalogue, generation unchanged');
} finally { await browser.close(); }
