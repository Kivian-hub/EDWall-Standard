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
    if(keys.url) return p.goto(role==='editor'?keys.url:keys.reader);
    await p.goto(url);
    await p.fill('#token',keys[role]);
    await p.press('#token','Enter');
}
const cmd=op=>'[data-command="'+op+'"]';
async function open(role){
    await login(role);
    await p.locator('article').waitFor();
    await p.selectOption('#projects',keys.id);
    await p.locator('#title').filter({hasText:'R1'}).waitFor();
}
try{
    await open('author');
    assert.ok(await p.isHidden('#newProject'));
    await p.click(cmd('take'));
    await p.click('#tree [data-act=class]');
    const field=k=>'#editForm [name="'+k+'"]';
    for(const code of ['P100','P101']){
        await p.fill(field('name'),'Насос '+code);
        await p.fill(field('code'),code);
        await p.fill(field('reason'),'Условные данные');
        await p.click('#submit');
        await p.locator('#plan:visible').waitFor();
        await p.click(code==='P100'?'#again':'#submit');
        await p.locator('#nodes').getByText('Насос '+code).waitFor();
    }
    await p.click(cmd('undo'));
    await p.locator('#nodes').getByText('Насос P101').waitFor({state:'detached'});
    await p.locator('#nodes').getByText('Насос P100').waitFor();
    assert.doesNotMatch(await p.innerText('#nodes'),/P101/);
    await p.click(cmd('redo'));
    await p.locator('#nodes').getByText('Насос P101').waitFor();
    await p.click(cmd('undo'));
    await p.locator('#nodes').getByText('Насос P101').waitFor({state:'detached'});
    await Promise.all([p.waitForResponse(r=>r.request().postData()?.includes('saveWork')),p.click(cmd('saveWork'))]);
    await p.locator('article').waitFor();
    await p.screenshot({path:'work.png'});
    await open('reader');
    assert.ok(await p.isHidden(cmd('take')));
    assert.ok(await p.isDisabled('#name'));
    assert.doesNotMatch(await p.innerText('#nodes'),/P100/);
    await open('creator');
    assert.match(await p.innerText('#work'),/author/);
    assert.ok(await p.isVisible('#newProject'));
    await p.click('[data-id=catalogue]');
    await p.click('[data-folder=public] '+cmd('link'));
    await p.locator('[data-folder=public] .shortcut').waitFor();
    await p.screenshot({path:'catalogue.png'});
    await p.click('[data-folder=public] '+cmd('unlink'));
    await p.locator('[data-folder=loose] .shortcut').waitFor();
    p.once('dialog',d=>d.accept('Instruments'));
    await p.click('[data-folder=public] '+cmd('folder'));
    const branch=p.locator('[data-folder=public] [data-folder]').filter({hasText:'Instruments'});
    await branch.locator(cmd('link')).click();
    await branch.locator(cmd('destination')).click();
    await branch.locator('[name=target]').selectOption('public');
    await p.locator('[data-folder=public] > .shortcut').waitFor();
    await open('administrator');
    await p.click('#manageAccess');
    await p.fill('#accessDialog [name=title]','Технологи');
    await p.click(cmd('team'));
    await p.locator('#accessDialog [name=team] option').first().waitFor({state:'attached'});
    await p.selectOption('#accessDialog [name=name]','author');
    await p.click(cmd('join'));
    await p.getByText('Технологи · author').waitFor();
    const access=p.locator('#accessDialog');
    await access.locator('[name=project]').uncheck();
    await p.click(cmd('descendants'));
    assert.ok(await access.locator('[name=project]').isChecked());
    await access.locator('[name=subject]').selectOption('reader');
    await access.locator('[name=shortcut]').selectOption(keys.id);
    await access.locator('[name=decision]').selectOption('deny');
    await p.click(cmd('placePermission'));
    await access.locator('td').filter({hasText:'reader'}).first().waitFor();
    await p.screenshot({path:'access.png'});
    await p.click(cmd('close'));
    p.once('dialog',d=>d.accept('Сохранённая проверка'));
    await p.click(cmd('recover'));
    await p.locator(cmd('take')).waitFor();
    await open('author');
    assert.doesNotMatch(await p.innerText('#nodes'),/P100/);
    if (!keys.legacy) {
        await p.click('#bar [data-page=revision]');
        await p.getByRole('button',{name:'Сохранённая проверка'}).click();
        await p.locator('#archiveDetails').getByText('Насос P100',{exact:true}).first().waitFor();
        await p.screenshot({path:'archive.png'});
        await open('reader');
        await p.click('#bar [data-page=revision]');
        assert.equal(await p.locator('[data-archive]').count(),0);
        await p.click('[data-id=catalogue]');
        await p.locator('[data-folder=loose] .shortcut').waitFor();
        assert.equal(await p.locator('[data-folder=public] .shortcut').count(),0);
        await p.click('#rail [data-id=catalogue]');
        await p.click('#navigation [data-page=classes]');
        await p.click('#canvas [data-act=network]');
        await p.locator('#netView g').first().waitFor();
        const post=(token,data)=>p.request.post(url+'/api',{headers:{Authorization:'Bearer '+token},data});
        const revoked=await post(keys.administrator,{op:'permission',subject:'reader',
            right:'read',decision:'deny',project:keys.id,projects:keys.id});
        assert.equal(revoked.status(),200);
        assert.equal((await post(keys.reader,{op:'open',project:keys.id})).status(),403);
        await p.locator('#networkDialog').waitFor({state:'detached'});
        await p.locator('#identity').filter({hasText:'reader'}).waitFor();
        await p.waitForFunction(()=>current===null&&availableProjects.length===0);
        assert.equal(await p.locator('#projects option,#opened button,#netView g,#nodes button').count(),0);
        assert.equal(await p.inputValue('#name'),'');
    }
    assert.deepEqual(errors,[]);
    console.log('4 capacities, repeat, undo, private work, folders, teams and recovery OK');
}catch(e){
    console.log(errors,await p.innerText('#message'),await p.innerText('#problem'),(await p.innerText('body')).slice(0,700));
    throw e;
}finally{await browser.close();}
