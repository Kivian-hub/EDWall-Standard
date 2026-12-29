'use strict';
// Restore only the synthetic profile produced by tests.integration.server_recovery.
const assert=require('node:assert/strict');
const {once}=require('node:events');
const fs=require('node:fs');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {execFileSync,spawn}=require('node:child_process');
const {chromium}=require(process.env.EDWALL_PLAYWRIGHT_CORE || 'playwright-core');
const [sample,folder,executable]=process.argv.slice(2);
const digest=data=>createHash('sha256').update(data).digest('hex');
const expected=JSON.parse(fs.readFileSync(path.join(sample,'verified.json')));
const archive=path.join(sample,'server.zip');
assert.equal(digest(fs.readFileSync(archive)),expected.archive);
assert.equal(expected.restored,true);
fs.mkdirSync(folder);
const root=path.join(folder,'copy');
const env={cwd:path.resolve(__dirname,'../..'),windowsHide:true};
const program=executable || process.env.PYTHON || 'python';
const args=executable?[root]:['-B','soma_server.py',root];
const cli=(...params)=>execFileSync(program,args.concat(params),env).toString().trim();
cli('restore',archive,expected.archive);
const tokens={author:cli('rotate','author'),reader:cli('rotate','reader')};
const server=spawn(program,args.concat('serve','--stdin'),env);
server.stderr.pipe(process.stderr);
const stopped=once(server,'exit');
const errors=[],reports=[],recovery=[],references=[];
const ui='edwall.interface.v1',tone='tectum.ui.theme';
let browser;

async function run(){
    const [line]=await Promise.race([once(server.stdout,'data'),stopped]);
    const url=new URL(line.toString().trim());
    assert.equal(url.hostname,'127.0.0.1');
    browser=await chromium.launch({channel:'msedge',headless:true,args:[
        '--disable-background-networking','--disable-sync','--no-proxy-server',
        '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
    for(const lang of ['ru','en']){
        const context=await browser.newContext({serviceWorkers:'block'});
        await context.addCookies([{name:'soma_ui',value:lang,url:url.href}]);
        let unavailable;
        await context.route(/^https?:/i,route=>{
            const target=new URL(route.request().url());
            if(target.origin!==url.origin){errors.push('unexpected network request');return route.abort();}
            return target.pathname===unavailable?route.abort('connectionrefused'):route.continue();
        });
        const page=await context.newPage();
        page.setDefaultTimeout(10000);
        const diagnostics=[];
        page.on('pageerror',error=>diagnostics.push(error.message));
        page.on('console',message=>{
            if(['warning','error'].includes(message.type()))diagnostics.push(message.text());
        });
        try{
            for(unavailable of ['/app.js','/management.js','/api']){
                await page.goto(url.href);
                let notice;
                if(unavailable==='/api'){
                    await page.fill('#token',tokens.reader);
                    await page.press('#token','Enter');
                    await page.waitForSelector('#message');
                    notice=await page.innerText('#message');
                    assert.match(notice,lang==='ru'?/последние изменения/:/latest changes/);
                }else{
                    assert(await page.isDisabled('#token'));
                    assert(await page.isDisabled('#login button'));
                    assert(await page.isVisible('#startupNotice'));
                    notice=await page.innerText('#startupNotice');
                    assert.match(notice,lang==='ru'?/обновите страницу/:/reload the page/);
                }
                assert(await page.isHidden('#workspace'));
                assert.doesNotMatch(await page.innerText('body'),/is not defined|Failed to fetch|TypeError|undefined|\[\[t:/);
                const label=lang+'-unavailable-'+unavailable.slice(1);
                await page.screenshot({path:path.join(folder,label+'.png')});
                recovery.push({lang,unavailable,notice,diagnostics:diagnostics.splice(0)});
            }
            unavailable=null;
            await page.fill('#token','private-training-marker');
            await page.press('#token','Enter');
            const reference=page.locator('#message').filter({hasText:lang==='ru'?'Номер обращения':'Reference number'});
            await reference.waitFor();
            const note=await reference.innerText();
            const number=note.match(/[0-9]{6}-[0-9]{6}-[0-9]{6}/)[0];
            const lookup=execFileSync(program,[...(executable?[]:['-B','soma_server.py']),
                '--language',lang,root,'support',number],env).toString('utf8');
            assert(lookup.includes(number));
            assert.match(lookup,lang==='ru'?/Список проектов/:/List projects/);
            assert.doesNotMatch(lookup+note,/private-training-marker|[0-9a-f]{32}|\.sqlite|ST-EW|[A-Za-z]:\\/);
            await page.screenshot({path:path.join(folder,lang+'-reference.png')});
            references.push({lang,number,note,lookup,console:diagnostics.splice(0)});
            await page.fill('#token',tokens.reader);
            await page.press('#token','Enter');
            await page.locator('#canvas h1').first().waitFor();
            assert(await page.isDisabled('#name'));
            assert.deepEqual(diagnostics,[]);
        }finally{await context.close();}
    }
    assert.equal(recovery.length,6);
    assert.equal(new Set(references.map(item=>item.number)).size,2);
    const settings=[['eims','dark','eims','dark'],['atlas','light','atlas','light'],
        ['eims','auto','eims','system'],['unknown','unknown','atlas','system']];
    for(const lang of ['ru','en'])for(const role of ['author','reader']){
        for(const [storedUi,storedTone,family,theme] of settings){
            const label=[lang,role,storedUi,storedTone].join('-');
            const scale=role==='reader'?2:1;
            const context=await browser.newContext({viewport:{width:1480,height:880},colorScheme:'light',
                deviceScaleFactor:scale,serviceWorkers:'block',storageState:{cookies:[],origins:[
                    {origin:url.origin,localStorage:[{name:tone,value:storedTone},{name:ui,value:storedUi}]}]}});
            context.on('weberror',e=>errors.push(e.error().message));
            await context.route(/^https?:/i,route=>{
                if(new URL(route.request().url()).origin===url.origin)return route.continue();
                errors.push('unexpected network request');
                return route.abort();
            });
            await context.addCookies([{name:'soma_ui',value:lang,url:url.href}]);
            const page=await context.newPage();
            page.setDefaultTimeout(10000);
            try{
                await page.goto(url.href);
                await page.fill('#token',tokens[role]);
                await page.press('#token','Enter');
                await page.locator('#canvas h1').first().waitFor();
                const prefs=()=>page.evaluate(([family,tone])=>{
                    const r=document.documentElement;
                    return [r.lang,r.dataset.interface,r.dataset.themePref,r.dataset.theme,
                        localStorage.getItem(family),localStorage.getItem(tone)];
                },[ui,tone]);
                const initial=await prefs();
                assert.deepEqual(initial,[lang,family,theme,theme==='system'?'light':theme,storedUi,storedTone]);
                assert.equal(await page.isDisabled('#name'),role==='reader');
                await page.fill('#findClass','PUMP');
                const field=role==='author'?'#name':'#findClass';
                if(role==='author')await page.fill(field,'Pending · изменение');
                await page.focus(field);
                await page.locator(field).evaluate(node=>node.setSelectionRange(1,4));
                const cdp=await context.newCDPSession(page);
                await cdp.send('Emulation.setPageScaleFactor',{pageScaleFactor:1.25});
                const read=()=>page.evaluate(()=>{
                    const e=id=>document.getElementById(id),focus=document.activeElement;
                    return {filter:e('findClass').value,attribute:e('attribute').value,
                        draft:e('name').value,enabled:!e('fields').disabled,context:e('context').textContent,
                        selection:[focus.id,focus.selectionStart,focus.selectionEnd],
                        device:devicePixelRatio,zoom:visualViewport.scale,
                        work:Array.from(e('work').querySelectorAll('button:not([hidden])')).map(b=>b.textContent)};
                });
                const before=await read();
                assert.equal(before.filter,'PUMP');
                assert.equal(before.enabled,role==='author');
                assert.deepEqual(before.selection,[field.slice(1),1,4]);
                assert.equal(before.device,scale);
                assert.ok(before.zoom>1.2);
                const changes=[];
                for(const [appearance,mode,system] of [
                    ['atlas','dark','light'],['eims','light','dark'],
                    ['atlas','system','dark'],['eims','system','light']]){
                    await page.selectOption('#headerInterface',appearance);
                    await page.selectOption('#headerTheme',mode);
                    await page.emulateMedia({colorScheme:system});
                    const visible=mode==='system'?system:mode;
                    await page.waitForFunction(v=>document.documentElement.dataset.theme===v,visible);
                    const actual=await prefs();
                    assert.deepEqual(actual,[lang,appearance,mode,visible,appearance,mode]);
                    assert.deepEqual(await read(),before,label);
                    changes.push(actual);
                }
                const shown=await page.innerText('#context');
                assert.doesNotMatch(shown,/ST-EW|undefined|\[\[t:|[0-9a-f]{32}/);
                await page.screenshot({path:path.join(folder,label+'.png')});
                reports.push({label,initial,before,changes});
                console.log(label,changes.length,'preserved draft, focus, selection, filter, zoom and permissions');
            }catch(error){
                await page.screenshot({path:path.join(folder,label+'-error.png')});
                throw error;
            }finally{await context.close();}
        }
    }
    assert.equal(reports.length,16);
    assert.deepEqual(errors,[]);
}
run().finally(async()=>{
    server.stdin.end('\n');
    if(browser)await browser.close();
    const [code]=await stopped;
    fs.writeFileSync(path.join(folder,'report.json'),JSON.stringify({reports,recovery,references,errors,code},null,2));
    assert.equal(code,0);
}).catch(error=>{console.error(error);process.exitCode=1;});
