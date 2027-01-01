import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {join} from 'node:path';

const {chromium}=createRequire(import.meta.url)(process.env.SOMA_PLAYWRIGHT||'../../.local/synapse-lab/node_modules/playwright-core');
const [root,mode]=process.argv.slice(2);
let url='';
for await(const chunk of process.stdin)url+=chunk;
const publish=mode==='publish';
const [entry,review]=publish?JSON.parse(url):[url];
const browser=await chromium.launch({executablePath:process.env.SOMA_BROWSER,args:[
    '--disable-background-networking','--proxy-server=http://127.0.0.1:1','--disable-component-update']});
const page=await browser.newPage({viewport:{width:1280,height:844},serviceWorkers:'block'});
const errors=[];
page.setDefaultTimeout(5500);
page.on('pageerror',e=>{errors.push(e.message);console.error(e);});
await page.route(/^https?:/,route=>{
    if(new URL(route.request().url()).origin===new URL(entry).origin)return route.continue();
    errors.push('External request');
    return route.abort();
});
const q=s=>page.locator(s).first();
const press=async s=>{
    await q(s).waitFor();
    await q(s).press('Enter');
};
const focus=s=>q(s).evaluate(e=>e===document.activeElement);
const shot=async name=>page.screenshot({path:join(root,mode+'-'+name+'.png')});
try{
    await page.goto(entry);
    await q('article:visible').waitFor();
    assert.match(await q('#title').innerText(),/R2/);
    if(mode.endsWith('editor')&&await q('[data-command=take]').isVisible()){
        await press('[data-command=take]');
        await q('[data-command=discard]').waitFor();
    }
    if(publish){
        await q('#findClass').fill('MOTOR');
        await press('#findClass');
        await press('[data-act=graphRoot]');
        await press('[data-act=connect]');
        await q('[name=equipment]').selectOption({index:1});
        await q('#why input').fill('Synthetic installation');
        await press('#submit');
        await q('#plan:visible').waitFor();
        await press('#submit');
        await q('[data-edge^="installation:"]').waitFor();
        assert.match(await q('#title').innerText(),/R3/);
        await press('[data-page=revision]');
        const action=async op=>{
            await q('#reason').fill('Synthetic workflow');
            await press('[data-op='+op+']');
        };
        await action('review');
        await q('#title').filter({hasText:'Under review'}).waitFor();
        const reviewer=await browser.newPage({serviceWorkers:'block'});
        await reviewer.route(/^https?:/,route=>new URL(route.request().url()).origin===new URL(entry).origin?route.continue():route.abort());
        await reviewer.goto(review);
        await reviewer.locator('#reason').fill('Synthetic review',{timeout:5500});
        await reviewer.locator('[data-op=approved]').press('Enter',{timeout:5500});
        await reviewer.locator('#title').filter({hasText:'Approved'}).waitFor({timeout:5500});
        await press('#refresh');
        await q('[data-op=published]').waitFor();
        assert.match(await q('#publishSummary').innerText(),/R3/);
        await action('published');
        await q('#title').filter({hasText:'Published'}).waitFor();
        assert.equal(await page.locator('#edition option').count(),3);
        console.log('R3 relationship preview, save, approval and publication OK');
    }else{
        await press('[data-page=registers]');
        await press('#canvas details:has(#unitRun) summary');
        await press('#unitRun:enabled');
        await q('#unitResult:not(:empty)').waitFor();
        assert.match(await q('#unitResult').innerText(),/^3\.6 м³/);
        await shot('units');
        await q('#unitTo').selectOption('U-K-ABS');
        await press('#unitRun:enabled');
        await q('#unitResult:not(:empty)').waitFor();
        assert.match(await q('#unitResult').innerText(),/compatible/);
        await press('[data-page=classes]');
        await q('#findClass').fill('CHILD');
        await press('#findClass');
        assert.match(await q('#canvas h1').innerText(),/Насос 2/);
        await press('[data-page=matrix]');
        await q('#search').fill('FLOW');
        await q('#stage').selectOption({label:'FEED'});
        const source='#rows tr td:nth-child(2) [data-act=cellSource]';
        await press(source);
        assert.match(await q('#controls').innerText(),/FLOW/);
        assert.match(await q('#controls').innerText(),/Опросный лист/);
        await page.keyboard.press('Escape');
        assert(await focus(source));
        await press('[data-act=graphRoot]');
        await q('#relDirection').selectOption('out');
        await q('#relType').selectOption('class_parent');
        const edge='[data-edge^="class_parent:"]';
        await q(edge).waitFor();
        assert.equal(await page.locator('[data-edge]').count(),1);
        const card=edge+' [data-rel=card]';
        await page.locator(card).last().press('Enter');
        assert.equal(await q('#canvas h1').innerText(),'Насос');
        await page.keyboard.press('Escape');
        await q(edge).waitFor();
        assert(await page.locator(card).last().evaluate(e=>e===document.activeElement));
        assert.equal(await q('#findClass').inputValue(),'CHILD');
        for(const lang of ['en','ru','en']){
            if(await q('html').getAttribute('lang')!==lang){
                await press('#settings');
                await q('#language').selectOption(lang);
                await press('#saveLanguage');
                await q('html[lang='+lang+'] #relType').waitFor();
            }
            assert.equal(await q('#relType').inputValue(),'class_parent');
            assert.equal(await q('#relDirection').inputValue(),'out');
            await q('#relDirection').selectOption('in');
            await q('#relationGraph .empty').waitFor();
            assert.match(await q('#relationGraph .empty').innerText(),lang==='ru'?/Связей нет/:/No relationships/);
            await q('#relationGraph').evaluate(e=>e.scrollIntoView({block:'start'}));
            await shot(lang+'-empty');
            await q('#relDirection').selectOption('out');
            await q(edge).waitFor();
            assert.equal(await q('#findClass').inputValue(),'CHILD');
            assert.equal(await q('#relSearch button').innerText(),lang==='en'?'Find node':'Найти узел');
            assert(!await page.locator('body').innerText().then(s=>s.includes('[[t:')));
            assert.equal(await page.locator('[data-act=connect]').count(),mode.endsWith('reader')?0:1);
            for(const width of [1280,800]){
                await page.setViewportSize({width,height:844});
                await q('#relType').focus();
                await page.keyboard.press('Tab');
                await page.keyboard.press('Shift+Tab');
                assert(await focus('#relType'));
                await q('#relationGraph').evaluate(e=>e.scrollIntoView({block:'start'}));
                assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
                await shot(lang+'-'+width);
            }
            await press('#viewFile');
            await q('#fileInput').setInputFiles(join(root,'invalid.xlsx'));
            await page.waitForSelector('#fileInput:enabled');
            const error=await q('#fileError').innerText();
            assert.equal(error,lang==='ru'?'Повреждённая книга Excel.':'Corrupt workbook Excel.');
            console.log(mode,lang,'invalid XLSX:',error);
            await shot(lang+'-error');
            await q('#fileInput').setInputFiles(join(root,'standard.xlsx'));
            await q('#fileTable').waitFor();
            assert.match(await q('#filePreview').innerText(),/R2/);
            if(mode.endsWith('reader'))assert.equal(await page.locator('#saveCopy').count(),0);
            await page.keyboard.press('Escape');
            assert(await focus('#viewFile'));
            for(const sample of ['bad','good']){
                await press('#viewFile');
                await press('#ismWizard');
                await q('#queueInput').setInputFiles(join(root,sample+'.xlsx'));
                await press('#previewQueue');
                await q('#queueReport h1').waitFor();
                if(sample==='bad'){
                    const message=await q('#queueError').innerText();
                    assert.match(message,/2.*Id/);
                    assert(await q('#applyQueue').isHidden());
                    console.log(mode,lang,message);
                }else{
                    assert.match(await q('#queueReport').innerText(),/001/);
                    assert.equal(await q('#queueError').innerText(),'');
                    if(mode.endsWith('reader'))assert(await q('#applyQueue').isHidden());
                }
                await page.keyboard.press('Escape');
            }
        }
        await q('#relType').selectOption('');
        await q('#relDirection').selectOption('both');
        await q('#relSearch input').fill('MOTOR');
        await press('#relSearch input');
        await press('[data-rel=path]');
        await q('[data-rel=clear]').waitFor();
        assert(await page.locator('[data-edge]').count()>1);
        await press('[data-rel=back]');
        assert.equal(await q('#search').inputValue(),'FLOW');
        await q('#canvas').evaluate(e=>e.scrollIntoView({block:'start'}));
        await shot('matrix');
        assert.equal(await q('#stage option:checked').innerText(),'FEED');
        assert.equal(await q('#findClass').inputValue(),'CHILD');
        await page.keyboard.press('F8');
        await press('[data-do=field]');
        await q('#dialog[open]').waitFor();
        assert(await page.evaluate(()=>document.activeElement.matches('[name=state],[name=en]')||
            !!document.activeElement.querySelector('[name=state],[name=en]')));
        console.log(mode,'diagnostic',await page.evaluate(()=>document.activeElement.outerHTML.slice(0,170)));
        await page.keyboard.press('Escape');
        assert(await focus('[data-do=field]'));
        await press('[data-page=revision]');
        await q('#revA').selectOption('R1');
        await q('#revB').selectOption('R2');
        await press('#compareRev');
        await q('#delta').waitFor();
        assert.match(await q('#delta').innerText(),/CHILD-A|Similar code/);
        if(await q('[data-command=discard]').isVisible()){
            await press('[data-command=discard]');
            await q('[data-command=take]').waitFor();
        }
        console.log(mode,'S1-S4 navigation, roles, preview, R1/R2 OK');
    }
    assert.deepEqual(errors,[]);
}catch(e){
    console.error(await q('#problem').textContent(),await q('#message').textContent());
    console.error((await q('body').innerText()).slice(0,1300));
    await shot('failure');
    throw e;
}finally{await browser.close();}
