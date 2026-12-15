import assert from 'node:assert/strict';
import {chromium} from 'file:///D:/Synapse/Portal/node_modules/playwright-core/index.mjs';
let input='';
for await(const chunk of process.stdin)input+=chunk;
const {url,keys}=JSON.parse(input);
const browser=await chromium.launch({executablePath:process.env.SOMA_BROWSER,headless:true,args:[
    '--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--disable-component-update','--disable-sync','--disable-breakpad','--disable-crash-reporter']});
const p=await browser.newPage({viewport:{width:1440,height:900},serviceWorkers:'block'});
p.setDefaultTimeout(8000);
const errors=[];
p.on('pageerror',e=>errors.push(e.message));
await p.route('**/*', r=>{
    if(new URL(r.request().url()).origin===url)return r.continue();
    errors.push('external');return r.abort();
});
const click=s=>p.locator(s).first().click();
const action=a=>click('button[data-act="'+a+'"]');
const go=async page=>{await click('[data-page="'+page+'"]');await p.waitForSelector('article[data-page="'+page+'"]');};
const field=k=>p.locator('#editForm [name="'+k+'"]');
const change=async (k,v)=>field(k).fill(v);
const pick=async (k,label)=>field(k).selectOption({label});
const fill=async values=>{for(const [k,v] of Object.entries(values))await change(k,v);};
async function save() {
    await change('reason','Учебная проверка');
    const generation=await p.innerText('#context');
    await click('#submit');
    await p.locator('#plan:visible').waitFor();
    await click('#submit');
    await p.locator('#dialog').waitFor({state:'hidden'});
    await p.waitForFunction(prev=>document.getElementById('context').textContent!==prev,generation);
    await p.locator('article').waitFor();
}
async function create(name,cfihos=false) {
    await click('#newProject');
    await change('name',name);
    if(cfihos){
        await field('mode').selectOption('some');
        await p.fill('#libSearch','CFIHOS-30000521');
        assert.equal(await p.locator('#matches input').count(),2);
        for(const row of await p.locator('#matches input').all())await row.check();
    }
    await click('#submit');
    await p.locator('#title').filter({hasText:name}).waitFor();
    await p.locator('article').waitFor();
}
async function shot(name){
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await p.screenshot({path:name+'.png',fullPage:true});
}
try {
    await p.goto(keys.url);
    await p.locator('article').waitFor();
    await shot('classes');
    await go('tags');
    await click('#canvas td [data-act=rule]');
    assert.equal(await p.locator('#sequence .step').count(),6);
    await p.locator('#sample pre').filter({hasText:'1140-UP-001'}).waitFor();
    await p.fill('#sample input','1140-EM-001');
    await p.locator('#sample p').filter({hasText:'Блок'}).waitFor();
    await shot('rule');
    await p.keyboard.press('Escape');
    await go('profiles');
    await action('profile');
    assert.ok(await p.locator('#mappings .entry').count()>0);
    await p.keyboard.press('Escape');
    await go('classes');
    await p.setViewportSize({width:390,height:844});await shot('phone');
    await p.setViewportSize({width:1440,height:900});
    await click('#newProject');
    await change('name','Проект от R1');
    await field('mode').selectOption('published');
    await click('#submit');
    await p.locator('#title').filter({hasText:'Проект от R1'}).waitFor();
    await p.locator('article').waitFor();
    await create('Ручная модель');
    await action('class');await fill({name:'Насос',code:'P'});await save();
    await action('child');await fill({name:'Дочерний насос',code:'CP'});await save();
    await action('class');await field('role').selectOption('document');
    await fill({name:'Паспорт',code:'DOC'});await save();
    await go('attributes');await action('attribute');
    await field('kind').selectOption('decimal');
    await fill({code:'FLOW',ru:'Расход',definition:'Номинальный расход',quantity:'Расход',unit:'м³/ч',low:'0',high:'100'});
    await save();
    await go('terms');
    for(const [g,name] of [['stages','РД'],['disciplines','Механика'],['sources','Опросный лист']]){
        await click('[data-act=group][data-key='+g+']');await action('term');await change('name',name);await save();
    }
    await go('matrix');
    await p.getByRole('button',{name:'Насос',exact:true}).first().click();
    await action('requirement');
    await pick('discipline','Механика');await pick('source','Опросный лист');
    await save();
    await go('documents');await action('document');
    await field('document').selectOption({index:1});await pick('discipline','Механика');await save();
    await go('classes');await shot('manual');
    await create('Станция CFIHOS',true);
    await p.fill('#findClass','30000521');
    await p.locator('#nodes button').filter({hasText:'Центробежный насос'}).first().click();
    await shot('inherited');
    await go('attributes');await click('#rows [data-act=attribute]');
    await change('ru','Локальное имя');await save();
    await click('#rows [data-act=attribute]');await action('restore');await save();
    await go('library');
    await p.fill('#search','30000521');
    await action('card');
    await p.locator('#controls').getByText('Свойства · 260',{exact:true}).waitFor();
    await p.keyboard.press('Escape');
    await go('matrix');await shot('matrix');
    await click('#newProject');
    await change('name','Полная библиотека');
    await field('mode').selectOption('all');
    await click('#submit');
    await p.locator('#title').filter({hasText:'Полная библиотека'}).waitFor({timeout:30000});
    await go('attributes');await action('issues');
    await p.getByText('Найдено · 35',{exact:true}).waitFor();
    await click('#validate');
    await p.locator('#message').filter({hasText:'Уточните справочники'}).waitFor();
    await go('classes');
    await p.fill('#findClass','CFIHOS-30000521');
    await p.locator('#nodes button').filter({hasText:'Центробежный насос'}).first().click();
    await shot('full');
    assert.deepEqual(errors,[]);
    console.log('Chromium',browser.version(),'manual model, masks, matrix, CFIHOS, override and restore OK');
} catch(e) {
    console.error(errors,await p.innerText('#problem'),await p.innerText('#message'));
    await p.screenshot({path:'failure.png'});throw e;
} finally {await browser.close();}
