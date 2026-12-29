import assert from 'node:assert/strict';
import {checkLinkedProperties} from './linked.mjs';
import {resolve} from 'node:path';
import { chromium } from '../../.local/synapse-lab/node_modules/playwright-core/index.mjs';

let input = '';
for await (const chunk of process.stdin) input += chunk;
const {url, keys, revision} = JSON.parse(input);
const browser = await chromium.launch({executablePath:process.env.SOMA_BROWSER,headless:true,args:[
    '--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--disable-component-update','--disable-sync','--disable-breakpad','--disable-crash-reporter'
]});
const external = [];
let checkedLinks=false;
async function login(name) {
    const p = await browser.newPage({serviceWorkers:'block'});
    await p.context().addCookies([{url,name:'soma_ui',value:'ru'}]);
    p.setDefaultTimeout(6500);
    await p.route('**/*', r => {
        if (new URL(r.request().url()).origin === url) return r.continue();
        external.push(r.request().url());
        return r.abort();
    });
    await p.goto(url);
    await p.fill('#token', keys[name]);
    await p.click('#login button');
    await p.locator('#identity').getByText(name,{exact:true}).waitFor();
    if(['guest','alex','bob'].includes(name)){
        await p.locator('article').waitFor();
        if(await p.inputValue('#projects')==='cfihos-2.0.0'){
            if(name==='guest')assert.ok(await p.isHidden('#useAll'));
            if(name==='guest' && revision==='R3' && !checkedLinks){
                await checkLinkedProperties(p);
                checkedLinks=true;
            }
            await p.selectOption('#projects',{index:1});
            await p.locator('#title').filter({hasText:'Условная станция'}).waitFor();
        }
    }
    return p;
}
async function action(p, title, expected) {
    await p.fill('#reason','Условно · ' + title);
    await p.getByRole('button',{name:title,exact:true}).click();
    await p.locator(expected).waitFor();
}
async function field(p) {
    await p.locator('article').waitFor();
    const option = p.locator('#attribute option').filter({hasText:'UNIT ·'});
    await p.selectOption('#attribute',await option.getAttribute('value'));
}
try {
    const guest = await login('guest');
    await field(guest);
    assert.ok(await guest.isDisabled('#name'));
    assert.equal(await guest.locator('#actions button').count(),0);
    assert.equal(await guest.locator('#projects option:not([value="cfihos-2.0.0"])').count(),1);
    const reviewer = await login('ira');
    await reviewer.getByText(/нет доступных/).waitFor();
    const other = await login('oleg');
    await other.getByText(/нет доступных/).waitFor();
    const a = await login('alex'), b = await login('bob');
    await field(a);
    await field(b);
    assert.equal(await a.locator('#projects option:not([value="cfihos-2.0.0"])').count(),1);
    const original = await a.inputValue('#name');
    await b.fill('#name','Второй вариант');
    await action(b,'Проверить изменения','#commit:visible');
    await a.fill('#name',original + ' А');
    await action(a,'Проверить изменения','#commit:visible');
    await a.click('#commit');
    await a.locator('#events li').filter({hasText:'Правка · alex'}).first().waitFor({state:'attached'});
    await b.getByText(/Конфликт/).waitFor();
    assert.equal(await b.inputValue('#name'),'Второй вариант');
    assert.ok(await b.isHidden('#commit'));
    await b.click('#refresh');
    await b.locator('#message').waitFor({state:'hidden'});
    // The list request clears the warning before the project snapshot arrives.
    await b.locator('article').waitFor({state:'visible'});
    assert.equal(await b.inputValue('#name'),original + ' А');
    await action(a,'На согласование','#title:has-text("На согласовании")');
    await other.click('#refresh');
    await other.waitForLoadState('networkidle');
    assert.equal(await other.locator('#projects option').count(),0);
    await reviewer.click('#refresh');
    await field(reviewer);
    assert.ok((await reviewer.innerText('#title')).includes(revision));
    assert.equal(await reviewer.inputValue('#name'),original + ' А');
    assert.ok(await reviewer.isDisabled('#name'));
    await action(reviewer,'Вернуть','#message:has-text("нет доступных")');
    await b.click('#refresh');
    await b.locator('#title:has-text("Возвращено")').waitFor();
    await field(b);
    await b.fill('#name', original + ' Б');
    await action(b,'Проверить изменения','#commit:visible');
    await b.click('#commit');
    await b.locator('#events li').filter({hasText:'Правка · bob'}).first().waitFor({state:'attached'});
    await action(b,'На согласование','#title:has-text("На согласовании")');
    await reviewer.click('#refresh');
    await field(reviewer);
    assert.equal(await reviewer.inputValue('#name'),original + ' Б');
    await action(reviewer,'Согласовать','#title:has-text("Согласовано")');
    await b.click('#refresh');
    await b.locator('#title:has-text("Согласовано")').waitFor();
    await action(b,'Опубликовать','#title:has-text("Опубликовано")');
    await guest.reload();
    await guest.locator('#login').waitFor();
    const again = await login('guest');
    await field(again);
    assert.equal(await again.inputValue('#name'),original + ' Б');
    assert.ok((await again.innerText('#title')).includes('Опубликовано'));
    if (revision === 'R3') {
        await again.click('[data-page=revision]');
        await again.selectOption('#revA','R2');
        await again.selectOption('#revB','R3');
        await again.click('#compareRev');
        await again.locator('#delta').filter({hasText:original+' Б'}).waitFor();
        await again.click('[data-page=classes]');
        await again.click('[data-key=network]');
        await again.locator('.hub').waitFor();
        assert.equal(await again.locator('#sub [data-act=connect]').count(),0);
        await again.click('[data-page=export]');
        await again.selectOption('#edition','R1');
        assert.deepEqual(await again.locator('#destination option').evaluateAll(options=>options.map(o=>o.value)),['Synapse','EDWall-3D','archive']);
        await again.click('#inventory');
        await again.locator('#manifest:has-text("ClassRules")').waitFor();
    await again.screenshot({path:'export.png',animations:'disabled'});
        for (const ext of ['csv','xlsx']) {
            const [download] = await Promise.all([again.waitForEvent('download'),again.click('#'+ext)]);
            assert.equal(download.suggestedFilename(),'Standard-R1-1.0.0.'+(ext==='csv'?'zip':ext));
            await download.saveAs(resolve(download.suggestedFilename()));
        }
    }
    assert.deepEqual(external,[]);
    console.log(browser.version(),revision,'roles, conflict before save, return, correction, publish, reopen OK');
} finally {
    await browser.close();
}
