import {chromium} from '../../.local/synapse-lab/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {readdir} from 'node:fs/promises';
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
p.setDefaultTimeout(6500);
await p.route('**/*',r=>{
    if(new URL(r.request().url()).origin===url) return r.continue();
    errors.push('external'); return r.abort();
});
async function task(name,fn) {
    const start=performance.now();
    await fn();
    console.log(name,Math.round(performance.now()-start),'ms');
    await p.screenshot({path:name+'.png'});
}
async function login(role){
    if(keys.entry)return p.goto(keys.entry);
    if(keys.url) return p.goto(role==='editor'?keys.url:keys.reader);
    await p.goto(url);
    await p.fill('#token',keys[role]);
    await p.press('#token','Enter');
}
try {
    if(keys.role!=='reader'){
    await login('editor');
    await p.locator('article').waitFor();
    console.log(browser.version());
    if(keys.entry){
        await p.selectOption('#projects',{index:0});
        await p.waitForFunction(()=>current?.reference);
    }
    await task('roles',async()=>{
        await p.fill('#findClass','CFIHOS-30000521');
        for(const role of ['Оборудование','Функциональные позиции']){
            await p.locator('#nodes > details').filter({hasText:role}).locator('button').last().click();
            assert.ok((await p.innerText('.crumbs')).startsWith(role));
        }
    });
    await p.selectOption('#projects',keys.id);
    await p.locator('article').waitFor();
    if(keys.entry){
        await p.click('[data-command=take]');
        await p.locator('[data-command=discard]').waitFor();
    }
    await task('uses',async()=>{
        await p.click('#navigation [data-page=tags]');
        assert.match(await p.innerText('#canvas'),/насос/i);
    });
    await task('versions',async()=>{
        await p.click('#bar [data-page=revision]');
        await p.locator('#comparison select').first().selectOption('R1');
        await p.locator('#comparison select').nth(1).selectOption('R2');
        await p.locator('#comparison button').first().click();
        await p.locator('#delta tr').filter({hasText:'Длина'}).first().waitFor();
    });
    await p.click('#navigation [data-page=classes]');
    const tool=k=>p.click('#rail [data-id='+k+']');
    const find=async(q,kind='attributes')=>{
        await p.fill('#searchAll [name=q]',q);
        await p.selectOption('#searchAll [name=kind]',kind);
        await p.click('#searchAll button');
        await p.locator('#hits .result').first().waitFor();
    };
    await tool('find');
    await find('UNIT');
    await p.click('#searchAll summary');
    await p.selectOption('#searchAll [name=field]','id');
    await p.check('#searchAll [name=regex]');
    await find('\\bUNIT\\b');
    assert.equal(await p.locator('#hits .result').count(),1);
    await p.check('#searchAll [name=invert]');
    await p.screenshot({path:'search.png',animations:'disabled'});
    await find('UNIT');
    for(const row of await p.locator('#hits .result').allTextContents()){
        assert.match(row,/Атрибуты/);assert.doesNotMatch(row,/UNIT/);
    }
    await p.uncheck('#searchAll [name=invert]');
    await p.fill('#searchAll [name=q]','(.*)+ZZZZZZ');
    await p.click('#searchAll button');
    await p.locator('#hits').filter({hasText:'Превышено время'}).waitFor();
    await find('UNIT');
    await p.click('#hits [data-do=uses]');
    const uses=await p.innerText('#discovery');
    assert.match(uses,/Насос/);assert.match(uses,/Двигатель/);assert.match(uses,/Блок 1/);
    await p.screenshot({path:'dependencies.png'});
    await p.click('#discovery [data-do=return]');
    await p.click('#hits [data-do=jump]');
    const unit=await p.inputValue('#attribute');
    await p.fill('#name','Несохранённое название');
    await p.setViewportSize({width:1280,height:620});
    await p.click('#panels');
    for(const section of ['#inspector','#discovery'])assert.equal(await p.locator(section).isVisible(),false);
    await p.keyboard.press('F8');
    for(const section of ['#inspector','#discovery'])assert.equal(await p.locator(section).isVisible(),true);
    const savedScroll=await p.evaluate(()=>{
        const pane=document.getElementById('inspector');
        pane.scrollTop=80;
        return pane.scrollTop;
    });
    assert.ok(savedScroll>0);
    await p.click('#opened [data-id^="classes/"][data-do=tab]');
    await p.click('#opened [data-id^="attributes/"][data-do=tab]');
    assert.equal(await p.inputValue('#attribute'),unit);
    assert.equal(await p.inputValue('#name'),'Несохранённое название');
    assert.equal(await p.locator('#inspector').evaluate(e=>e.scrollTop),savedScroll);
    await p.setViewportSize({width:1440,height:900});
    await p.click('#opened .star');
    await p.locator('#favTop').filter({hasText:'(1)'}).waitFor();
    await p.click('#refresh');
    await p.locator('#favTop:visible').filter({hasText:'(1)'}).waitFor();
    await p.click('#favTop');
    assert.equal(await p.locator('#discovery .result').count(),1);
    p.once('dialog',d=>d.accept('Временный'));
    await p.click('[data-do=list][data-id="1"]');
    await p.locator('#favTop').filter({hasText:'Временный (1)'}).waitFor();
    await p.click('[data-do=branch]');
    await p.locator('[data-do=ungroup][data-id=classes]').waitFor();
    await p.click('#selectionReport summary');
    await p.selectOption('#reportEdition','R1');
    for(const fmt of ['CSV','XLSX']){
        const [download]=await Promise.all([p.waitForEvent('download'),p.click('[data-do=report][data-id='+fmt+']')]);
        assert.equal(download.suggestedFilename(),'Favourites-R1.'+fmt.toLowerCase());
        await download.saveAs(download.suggestedFilename());
    }
    await p.screenshot({path:'favourites.png',animations:'disabled'});
    await p.click('[data-do=starsTree]');
    assert.ok(await p.locator('#nodes button').count()>0);
    assert.doesNotMatch(await p.innerText('#nodes'),/Двигатель/);
    await p.click('#favTop');
    await p.click('[data-do=starsTree]');
    await p.click('#favTop');
    await p.click('[data-do=ungroup][data-id=classes]');
    await p.locator('#favTop').filter({hasText:'Временный (1)'}).waitFor();
    for(const id of [3,4]){
        p.once('dialog',d=>d.accept());
        await p.click('[data-do=list][data-id="'+id+'"]');
        await p.locator('#favTop').filter({hasText:id===3?'Временный (0)':'Основной (1)'}).waitFor();
    }
    await p.click('#discovery [data-do=jump]');
    assert.equal(await p.inputValue('#attribute'),unit);
    assert.notEqual(await p.inputValue('#name'),'Несохранённое название');
    const flags=await p.evaluate(()=>{
        const copy=structuredClone(current);
        const [a,b,c,d]=copy.catalog.classes.map(x=>x.id);
        copy.catalog.parents=[[b,a],[c,b]];
        copy.events=[{revision:copy.revision,changes:{diff:{classes:{
            [d]:{before:null,after:{}},removed:{before:{code:'Gone'},after:null}
        },definitions:{
            ['class/'+b]:{before:{abstract:false},after:{abstract:true}},
            'unit/missing':{before:{Id:'missing'},after:null}
        }}}}];
        const r=Object.values(copy.model.rules)[0];
        r.order.push(r.order[0]);
        const graph=dependencies(copy);
        const get=id=>graph.nodes.get('classes/'+id);
        graph.annotate([{group:'classes',key:b,obj:b}]);
        return [get(a).descendant,get(b).status,get(c).ancestor===get(b).uid,get(d).status,get('removed').status,
            get(a).below.length,get(b).issues.length,graph.nodes.get('unit/missing').status,graph.nodes.get('blocks/'+r.order[0]).links.filter(l=>l.target.startsWith('rules/')).length>=2];
    });
    assert.deepEqual(flags,[true,'modified',true,'added','deleted',1,1,'deleted',true]);
    await p.click('#validate');
    await p.locator('#level').waitFor();
    await p.screenshot({path:'validation.png',animations:'disabled'});
    await p.click('#ruleTree > summary');
    await p.click('#ruleTree [data-id=pending]');
    await p.selectOption('#level','suggestion');
    assert.match(await p.innerText('#discovery'),/не определено требование/);
    await p.setViewportSize({width:800,height:768});
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await p.screenshot({path:'window.png',fullPage:true});
    await p.click('#discovery [data-do=clear]');
    assert.equal(await p.locator('.noted').count(),0);
    assert.equal(await p.locator('#fieldIssues > *').count(),0);
    await tool('browse');
    await p.click('#navigation [data-page=classes]');
    const col=p.locator('#sub th').first();
    for(const order of ['ascending','descending',null]){
        await col.click();assert.equal(await col.getAttribute('aria-sort'),order);
    }
    await col.press('Shift+F10');
    const searches=p.locator('dialog[open] input[type=search]');
    const visible=p.locator('#sub table').first().locator('tbody tr:visible');
    const total=await visible.count();
    assert.ok(total>0);
    await searches.first().fill('UNMATCHED-123456');
    assert.equal(await visible.count(),0);
    await p.locator('dialog[open] button').first().click();
    assert.equal(await visible.count(),total);
    await p.locator('dialog[open] input[type=checkbox]').first().uncheck();
    await p.locator('dialog[open] button').last().click();assert.ok(await col.isHidden());
    await p.setViewportSize({width:1440,height:900});
    const before=await p.locator('#projects option').count();
    const folder='../exchange/SQL-R1';
    await p.click('#viewFile');
    await p.setInputFiles('#fileInput',(await readdir(folder)).map(f=>folder+'/'+f));
    await p.selectOption('#fileTable','Requirements');
    await p.locator('#fileRows [data-record]').first().click();
    await p.locator('#fileCard [data-ref]').first().click();
    assert.match(await p.innerText('#fileCard'),/Classes/);
    assert.equal(await p.inputValue('#fileTable'),'Classes');
    await p.click('#prevTable');
    assert.equal(await p.inputValue('#fileTable'),'Requirements');
    assert.match(await p.innerText('#fileCard'),/class_id/);
    await p.click('#prevTable');
    assert.ok(await p.locator('#fileRows [data-record]').count()>0);
    await p.click('#closeViewer');
    await p.locator('#viewer > *').first().waitFor({state:'detached'});
    await p.click('#refresh');
    await p.locator('article').waitFor();
    assert.equal(await p.locator('#projects option').count(),before);
    await p.click('#viewFile');
    await p.setInputFiles('#fileInput','../exchange/Synapse-R2.xlsx');
    await p.fill('#fileQuery','no matching class');
    for(const format of ['CSV','XLSX']){
        const [file]=await Promise.all([p.waitForEvent('download'),p.click('#convert'+format)]);
        assert.equal(file.suggestedFilename(),'Standard-R2-1.0.0.'+(format==='CSV'?'zip':'xlsx'));
        assert.equal(await file.failure(),null);
    }
    await p.click('#saveCopy summary');
    await p.fill('#copyTitle','Из книги R2');
    await p.screenshot({path:'viewer.png'});
    await p.click('#copyFile');
    await p.locator('#title').filter({hasText:'Из книги R2'}).waitFor();
    await p.screenshot({path:'copy.png',animations:'disabled'});
    assert.equal(await p.locator('#projects option').count(),before+1);
    assert.match(await p.innerText('#sub'),/Расход/);
    await p.click('#viewFile');
    await p.click('#ismWizard');
    await p.setInputFiles('#queueInput',['../ism functional class attributes.csv','../ISM Functional Classes.csv','../A.xlsx']);
    await p.click('[data-up="2"]');
    await p.setInputFiles('#queueInput',{name:'ISM Attributes.csv',mimeType:'text/csv',buffer:Buffer.from('Id,Name\n001,Rate')});
    await p.click('#previewQueue');
    await p.locator('[data-conflict]').waitFor();
    assert.ok(await p.isHidden('#applyQueue'));
    await p.selectOption('[data-conflict]','incoming');
    await p.click('#previewQueue');
    await p.locator('#applyQueue').waitFor();
    assert.match(await p.innerText('#queueReport'),/001/);
    assert.match(await p.innerText('#queueReport'),/Rate/);
    await p.locator('#queueCells [data-details]').last().click();
    assert.match(await p.innerText('#queueCard'),/Rate/);
    await p.click('#queueBack');
    await p.screenshot({path:'queue.png'});
    await p.click('#applyQueue');
    await p.selectOption('#ismSheet','ISM Attributes');
    assert.match(await p.innerText('#definitionRows'),/Расход/);
    await p.click('#refresh');
    await p.locator('#ismSheet').waitFor();
    await p.selectOption('#ismSheet','ISM Functional Class Attributes');
    assert.match(await p.innerText('#definitionRows'),/PUMP/);
    console.log('Mixed input queue, preview, new ISM project and reload OK');
    await p.goto('about:blank');
    }
    if(!keys.entry||keys.role==='reader'){
    await login('reader');
    await p.locator('article').waitFor();
    await p.selectOption('#projects',keys.id);
    await p.locator('#favTop:visible').filter({hasText:'(0)'}).waitFor();
    assert.ok(await p.isDisabled('#name'));
    await p.click('#viewFile');
    await p.setInputFiles('#fileInput',keys.workbook||'../exchange/SQL-R1.xlsx');
    await p.locator('#fileTable').waitFor();
    assert.equal(await p.locator('#copyFile').count(),0);
    await p.click('#closeViewer');
    await p.locator('#viewer > *').first().waitFor({state:'detached'});
    const count=await p.locator('#projects option').count();
    const dir=keys.workbook?resolve(keys.workbook,'../..'):'..';
    await p.click('#viewFile');
    await p.click('#ismWizard');
    await p.setInputFiles('#queueInput',['ISM Functional Classes.csv','A.xlsx'].map(name=>resolve(dir,name)));
    await p.click('#previewQueue');
    await p.click('#queueCells [data-details="0"]');
    assert.match(await p.innerText('#queueCard'),/PUMP/);
    await p.click('#queueCard [data-details="1"]');
    assert.match(await p.innerText('#queueCard'),/001/);
    assert.ok(await p.isHidden('#applyQueue'));
    await p.screenshot({path:'temporary.png'});
    await p.click('#queueBack');
    await p.click('#dismiss');
    await p.locator('#viewer > *').first().waitFor({state:'detached'});
    assert.equal(await p.locator('#projects option').count(),count);
    console.log('Viewer CSV/XLSX, temporary definition cards and independent R2 copy OK');
    console.log('links, search, draft, tabs, favourites, diagnostics, grid, 800px and reader OK');
    }
    assert.deepEqual(errors,[]);
} catch(e) {
    console.log(errors,await p.locator('#fileError').allTextContents(),(await p.innerText('#message')), (await p.innerText('article')).slice(0,600));
    throw e;
} finally {await browser.close();}
