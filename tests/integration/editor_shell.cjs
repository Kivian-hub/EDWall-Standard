'use strict';

const assert = require('node:assert/strict');
const {execFileSync, spawn} = require('node:child_process');
const {mkdtempSync, mkdirSync} = require('node:fs');
const path = require('node:path');
const {createInterface} = require('node:readline');
const {once} = require('node:events');
const {chromium} = require('playwright-core');

const text = {
    en: {search:'Search and commands', create:'New model', save:'Save now',
         accept:'Check in', import:'Import definitions', validate:'Validate model'},
    ru: {search:'Поиск и команды', create:'Новая модель', save:'Сохранить сейчас',
         accept:'Принять правки', import:'Импорт определений', validate:'Проверить модель'},
};

async function setAppearance(page, frame, lang, theme, mode) {
    await frame.locator('#settings').click();
    await frame.locator('#language').selectOption(lang);
    await frame.locator('#theme').selectOption(theme);
    await frame.locator('#saveLanguage').click();
    // The previous language finishes at 800 px, where the section picker replaces the navigation buttons.
    const navigation=page.viewportSize().width===800?'#sectionPicker':'#navigation button';
    const selector='html[lang='+lang+'][data-theme='+theme+'] '+navigation;
    await (mode==='portable'?page.frameLocator('iframe'):frame).locator(selector).first().waitFor();
    return mode==='portable'?page.frames()[1]:frame;
}

async function palette(frame, query, available=true) {
    await frame.locator('#openPalette').focus();
    await frame.locator('#openPalette').press('Control+k');
    const input=frame.locator('#paletteInput');
    await input.waitFor();
    const first=frame.locator('#paletteList [role=option]').first();
    await first.evaluate(row=>row.dataset.first='yes');
    await input.press('ArrowUp');
    await input.press('ArrowDown');
    assert.equal(await input.getAttribute('aria-activedescendant'),'palette-option-0');
    assert.equal(await frame.locator('#paletteList [aria-selected=true]').getAttribute('data-first'),'yes');
    await input.fill(query);
    const option=frame.locator('#paletteList [role=option]').filter({hasText:query}).first();
    assert.equal(await option.isVisible(),available,query);
    if(available)assert.ok(await input.getAttribute('aria-activedescendant'));
    await input.press('Escape');
}

async function buttonsInView(frame) {
    return frame.evaluate(()=>{
        return ['saveWork','accept'].map(command=>{
            const button=document.querySelector('[data-command='+command+']');
            const r=button.getBoundingClientRect();
            return r.top>=0 && r.bottom<=innerHeight && r.left>=0 && r.right<=innerWidth &&
                button.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        });
    });
}

async function checkContrast(frame) {
    const ratio=await frame.locator('#bar [data-page=export]').evaluate(button=>{
        function luminance(color){
            return color.match(/\d+/g).slice(0,3).map(s=>Number(s)/255)
                .map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4)
                .reduce((l,n,i)=>l+n*[.2126,.7152,.0722][i],0);
        }
        const css=getComputedStyle(button);
        const levels=[luminance(css.color),luminance(css.backgroundColor)].sort((a,b)=>b-a);
        return (levels[0]+.05)/(levels[1]+.05);
    });
    assert.ok(ratio>=4.5, 'Export button contrast '+ratio);
    return ratio.toFixed(2);
}


async function checkGraphZoom(page,frame,lang){
    await frame.locator('#canvas [data-act=network]').first().click();
    const dialog=frame.locator('#networkDialog');
    const view=dialog.locator('#netView');
    const depth=await dialog.locator('#netDepthControl').evaluate(label=>{
        const text=label.querySelector('span').getBoundingClientRect();
        const input=label.querySelector('select').getBoundingClientRect();
        const center=box=>box.top+box.height/2;
        return {aligned:Math.abs(center(text)-center(input))<2,
                beside:text.right<=input.left,inside:input.right<=label.closest('dialog').getBoundingClientRect().right};
    });
    assert.deepEqual(depth,{aligned:true,beside:true,inside:true});
    const label=dialog.locator('#netScale');
    const node=view.locator('g[data-node] rect').first();
    const out=dialog.getByRole('button',{name:lang==='ru'?'Отдалить':'Zoom out',exact:true});
    const plus=dialog.getByRole('button',{name:lang==='ru'?'Приблизить':'Zoom in',exact:true});
    assert.equal(await label.innerText(),'100%');
    const baseline=await node.boundingBox();
    const count=await view.locator('g[data-node]').count();
    const links=await view.locator('line').count();
    await plus.click();
    assert.equal(await label.innerText(),'110%');
    assert.ok((await node.boundingBox()).width>baseline.width);
    await out.click();
    assert.equal(await label.innerText(),'100%');
    await view.scrollIntoViewIfNeeded();
    const bounds=await view.boundingBox();
    await page.mouse.move(bounds.x+bounds.width/2,bounds.y+Math.min(bounds.height/2,80));
    await page.mouse.wheel(0,-120);
    await label.filter({hasText:'110%'}).waitFor();
    await page.mouse.wheel(0,120);
    await label.filter({hasText:'100%'}).waitFor();
    if(lang==='en'){
        for(let i=0;i<5;i++)await out.click();
        assert.equal(await label.innerText(),'50%');
        assert.ok(await out.isDisabled());
        for(let i=0;i<5;i++)await plus.click();
        assert.equal(await label.innerText(),'100%');
        for(let level=0;level<10;level++)await plus.click();
        assert.equal(await label.innerText(),'800%');
        assert.ok(await plus.isDisabled());
        await dialog.locator('#netFit').click();
        assert.equal(await label.innerText(),'100%');
    }
    await plus.click();
    await dialog.locator('#netMode').click();
    await dialog.locator('#netZoom').waitFor({state:'hidden'});
    await dialog.locator('#netMode').click();
    assert.equal(await label.innerText(),'110%');
    assert.equal(await view.locator('g[data-node]').count(),count);
    assert.equal(await view.locator('line').count(),links);
    await dialog.locator('#netFit').click();
    assert.equal(await label.innerText(),'100%');
    return {count,links};
}


async function exercise(page, frame, mode, output) {
    const snap=async name=>{if(output)await page.screenshot({path:path.join(output,mode+'-'+name+'.png')});};
    await frame.locator('#emptySample').waitFor();
    await frame.locator('#emptySample').click();
    await frame.locator('#sampleNext').waitFor();
    await frame.locator('#sampleDismiss').click();
    await frame.locator('#bar [data-page=export]').click();
    await frame.locator('#edition').selectOption('R2');
    for(const destination of ['EDWall-3D','archive','Synapse']){
        await frame.locator('#destination').selectOption(destination);
        assert.ok(await frame.locator('#downloads').isHidden());
        assert.equal(await frame.locator('#schemaVersion').isHidden(),destination==='EDWall-3D');
        await frame.locator('#inventory').click();
        await frame.locator('#manifest table').waitFor();
        assert.equal(await frame.locator('#manifest tbody tr').count(),destination==='EDWall-3D'?23:22);
        assert.equal(await frame.locator('#bundleCSV').isVisible(),destination==='archive');
        assert.equal(await frame.locator('#csv').isVisible(),destination!=='archive');
        if(destination==='archive')assert.match(await frame.locator('#inventoryNotes').innerText(),/3\.0\.0/);
    }
    await frame.locator('#navigation [data-page=classes]').click();
    const sampleGraph=await checkGraphZoom(page,frame,'en');
    assert.ok(sampleGraph.count>1 && sampleGraph.links>0);
    await frame.locator('#netZoomIn').click();
    await snap('en-1366-sample-graph');
    await frame.locator('#netClose').click();
    await frame.locator('#newProject').click();
    await frame.locator('#projectFields [name=name]').fill('Shell audit model');
    await frame.locator('#submit').click();
    await frame.locator('#title').filter({hasText:'Shell audit model'}).waitFor();

    await palette(frame,text.en.save,false);
    await frame.locator('[data-command=take]').click();
    await frame.locator('[data-command=saveWork]').waitFor();
    await frame.locator('#tree [data-act=class]').click();
    await frame.locator('#editForm [name=name]').fill('Synthetic pump');
    await frame.locator('#editForm [name=code]').fill('UX-PUMP');
    await frame.locator('#editForm [name=reason]').fill('Synthetic release test');
    await frame.locator('#submit').click();
    await frame.locator('#plan:visible').waitFor();
    await frame.locator('#submit').click();
    await frame.locator('#nodes').getByText('Synthetic pump',{exact:true}).waitFor();
    await frame.locator('[data-command=accept]').waitFor();

    for(const lang of ['en','ru']){
        const family=lang==='ru'?'eims':'atlas';
        await frame.locator('#headerInterface').selectOption(family);
        frame=await setAppearance(page,frame,lang,lang==='ru'?'dark':'light',mode);
        assert.equal(await frame.locator('html').getAttribute('data-interface'),family);
        assert.match(await frame.locator('#nodes').innerText(),/Synthetic pump/);
        for(const width of [1366,800]){
            const narrow=width===800;
            const variant=lang+'-'+width;
            await page.setViewportSize({width,height:narrow?844:768});
            const section=frame.locator('#navigation [data-page=classes]');
            if(narrow){
                const picker=frame.locator('#sectionPicker');
                await picker.selectOption('matrix');
                await picker.focus();
                await picker.selectOption('classes');
                assert.equal(await picker.inputValue(),'classes');
                assert.ok(await frame.locator('#canvas :focus').count());
            }else{
                await section.focus();
                await section.press('Enter');
                assert.equal(await frame.evaluate(()=>document.activeElement.dataset.page),'classes');
            }
            assert.equal(await section.getAttribute('aria-current'),'page');
            for(const action of ['create','save','accept','import','validate']){
                await palette(frame,text[lang][action]);
            }
            assert.equal((await frame.locator('#openPalette').innerText()).includes(text[lang].search),true);
            const firstContrast=await checkContrast(frame);
            const menu=frame.locator('#projectActions > summary');
            if(narrow)await menu.click();
            await frame.locator('#importDefinitions').click();
            const importer=frame.getByRole('dialog',{name:text[lang].import});
            await importer.waitFor();
            assert.equal(await frame.locator('#previewQueue').isDisabled(),true);
            await snap(variant+'-import');
            await frame.locator('#dismiss').click();
            if(narrow)await menu.click();
            await checkGraphZoom(page,frame,lang);
            await snap(variant+'-graph');
            await frame.locator('#netClose').click();
            await frame.evaluate(()=>window.scrollTo(0,document.documentElement.scrollHeight));
            assert.deepEqual(await buttonsInView(frame),[true,true],variant);
            const sizes=await frame.evaluate(()=>[scrollY,document.documentElement.scrollWidth,innerWidth]);
            assert.ok(sizes[1]<=sizes[2],variant+' horizontal overflow: '+sizes);
            if(narrow)assert.ok(sizes[0]>0,variant+' did not scroll');
            await snap(variant+'-edit');
            console.log(mode,variant,'focus, import, graph zoom, commands and scroll OK. Contrast',firstContrast);
        }
    }

    await frame.locator('[data-command=saveWork]').click();
    await frame.waitForFunction(()=>!document.getElementById('workspace').inert);
    await frame.locator('[data-command=accept]').click();
    await frame.locator('[data-command=take]').waitFor();
    assert.match(await frame.locator('#nodes').innerText(),/Synthetic pump/);
    await palette(frame,text.ru.save,false);
    const next=frame.locator('#workCommands [data-command=workflow]');
    await next.click();
    assert.equal(await frame.evaluate(()=>document.activeElement.id),'reason');
    assert.equal(await frame.locator('article').getAttribute('data-page'),'revision');
    await frame.locator('#reason:visible').waitFor();
    assert.equal(await frame.locator('#narrowPanes [data-pane=properties]').getAttribute('aria-pressed'),'true');
    await snap('ru-800-review');
    await frame.locator('#sectionPicker').selectOption('classes');
    await frame.locator('#narrowPanes [data-pane=browse]').click();
    await frame.locator('#nodes:visible').waitFor();
    assert.match(await frame.locator('#nodes').innerText(),/Synthetic pump/);
    console.log(mode,'saved, checked in and opened review');
}

async function runServer(executable) {
    const scratch=mkdtempSync(path.join(process.env.EDWALL_TEST_ROOT,'server-ui-'));
    const data=path.join(scratch,'data');
    const run=(...args)=>execFileSync(executable,[data,...args],{encoding:'utf8',cwd:scratch}).trim();
    run('init');
    const key=run('issue','shelltest');
    run('role','shelltest','Creator');

    const server=spawn(executable,[data,'serve','--stdin'],{cwd:scratch,stdio:['pipe','pipe','inherit']});
    const terminated=once(server,'exit');
    const reader=createInterface({input:server.stdout});
    let browser, timer;
    try {
        const [url]=await Promise.race([once(reader,'line'),terminated.then(([code])=>{
            throw Error('Server exited during startup: '+code);
        }),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Server start timed out')),20000);})]);
        clearTimeout(timer);
        const origin=new URL(url).origin;
        assert.match(origin,/^http:\/\/127\.0\.0\.1:\d+$/);
        browser=await chromium.launch({executablePath:process.env.EDWALL_BROWSER,headless:true,
            args:['--no-proxy-server','--disable-background-networking',
                  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
        const page=await browser.newPage({viewport:{width:1366,height:768},serviceWorkers:'block'});
        page.setDefaultTimeout(10000);
        const errors=[];
        page.on('pageerror',error=>errors.push(error.message));
        await page.route(/^https?:/,route=>{
            if(new URL(route.request().url()).origin===origin)return route.continue();
            errors.push('External request: '+route.request().url());
            return route.abort();
        });
        await page.goto(url);
        await page.locator('#token').fill(key);
        await page.locator('#token').press('Enter');
        const screens=path.join(scratch,'screens');
        mkdirSync(screens);
        await exercise(page,page.mainFrame(),'server',screens);
        assert.deepEqual(errors,[]);
        console.log('Packaged Server screenshots saved to',screens);
    } finally {
        clearTimeout(timer);
        if(browser)await browser.close();
        if(server.exitCode===null)server.stdin.end('\n');
        const [code]=await terminated;
        reader.close();
        assert.equal(code,0);
    }
}

module.exports={exercise};
if(require.main===module)runServer(path.resolve(process.argv[2])).catch(error=>{
    console.error(error);
    process.exitCode=1;
});
