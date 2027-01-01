// Offline developer checks on the built Portable file. All fixture paths are explicit.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');
const [candidate, project, csv, packet, output] = process.argv.slice(2);
const raw = fs.readFileSync(csv);
const packetData = JSON.parse(fs.readFileSync(packet));
const digest = bytes => require('node:crypto').createHash('sha256').update(bytes).digest('hex');
const keys = raw.toString().trim().split(/\r?\n/);
const columns = keys[0].split(',');
const sample = Object.fromEntries(keys[2].split(',').map((x,n) => [columns[n],x]));
const {project_id, site_id, position_id, instance_id, revision, document_id, tag,
    standard_revision, publication_sha256, stage_id, class_id, property_id, requirement_id} = sample;
const name = project_id + '.soma.sqlite';
const db = fs.readFileSync(path.join(project,name));
const database = {name, encoded:db.toString('base64')};
const reference = {schema:'edwall.source.v1',module:'Standard',packet:packetData.sha256,
    position:2,tag:sample.work_id,anchor:{project:project_id, site:site_id,position:position_id,
        instance:instance_id,revision,document:document_id,tag,cell:path.basename(csv)+'#B3',source:digest(raw),
        standard:{revision:standard_revision,publicationSha256:publication_sha256,stageId:stage_id,classId:class_id,
            propertyId:property_id,requirementId:requirement_id}}};
const source = pathToFileURL(candidate).href;
const evidence = {candidate:digest(fs.readFileSync(candidate)),database:digest(db),csv:digest(raw),
    packet:digest(fs.readFileSync(packet)),cases:[],notes:[],errors:[]};
const write = (file,data) => fs.writeFileSync(path.join(output,file),JSON.stringify(data,null,2));
const input = data => ({name:'Reference.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(data))});
const errors = evidence.errors;
function installFolder({name,encoded}) {
    const bytes = Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
    window.testAccess = 'granted';
    window.testCalls = [];
    window.showDirectoryPicker = async options => {
        if (options.mode !== 'read') throw new Error('Write requested');
        return {
            queryPermission:async () => window.testAccess,
            getFileHandle:async (key, opts) => {
                window.testCalls.push({key,opts});
                if (opts?.create) throw Error('create');
                if (key !== name || window.testMissing) throw new DOMException(key,'NotFoundError');
                return {name,kind:'file',getFile:async()=>new File([window.replaced ? new Uint8Array(24):bytes],key)};
            }
        };
    };
}

async function exercise(browser,lang,ui,theme,width,scenario) {
    const label = [lang,ui,theme,width,scenario].join('-');
    const context = await browser.newContext({viewport:{width,height:844},offline:true,serviceWorkers:'block'});
    context.on('weberror',event=>errors.push(label + ' ' + event.error().message));
    await context.route(/^https?:/i, route=>{errors.push('Network request');return route.abort();});
    await context.addInitScript(installFolder,database);
    const ref = structuredClone(reference);
    const url = source + '?lang=' + lang + '&ui=' + ui + '&theme=' + theme;
    let page;
    const parent = await context.newPage();
    const file = ['file','packet','key','limit','oversize'].includes(scenario);
    try {
        if (file) {
            page = parent;
            await page.goto(url);
            if (scenario === 'packet') ref.packet = '3'.repeat(64);
            if (scenario === 'key') ref.position = 3;
            const link = input(ref);
            if (scenario === 'oversize' || scenario === 'limit') {
                const padding = 65536 + (scenario === 'oversize' ? 1 : 0) - link.buffer.length;
                link.buffer = Buffer.concat([link.buffer,Buffer.alloc(padding,32)]);
            }
            await page.setInputFiles('#sourceFile',link);
            if (scenario !== 'oversize') {
                await page.waitForSelector('#sourceChoosePacket:visible');
                await page.setInputFiles('#sourcePacket',packet);
            }
        } else {
            if (scenario === 'document') ref.anchor.document += '-replaced';
            if (scenario === 'revision') ref.anchor.standard.revision = 'R2';
            if (scenario === 'project') ref.anchor.project = '1'.repeat(32);
            if (scenario === 'invalid') ref.anchor.nested = {};
            if (scenario === 'controls') ref.anchor.tag += '\u0080';
            if (scenario === 'missing') ref.anchor.standard.requirementId += 'X';
            if (scenario === 'cell') ref.anchor.cell = 'sources.csv#B2';
            await parent.goto(pathToFileURL(path.join(output,'origin.html')).href);
            const target = url + '#edwall-source=' + '1'.repeat(32);
            const popup = parent.waitForEvent('popup');
            await parent.evaluate(({target,ref})=>{
                window.answers = [];
                window.onmessage = e => {
                    if (e.source !== window.receiver || e.data.type !== 'edwall.source.ready.v1' ||
                        e.data.nonce !== '1'.repeat(32) || e.data.receiver !== 'Standard') throw Error('ready');
                    const port = window.port = e.ports[0];
                    port.onmessage = e=>window.answers.push(e.data);
                    port.postMessage(ref);
                };
                window.receiver = window.open(target);
            },{target,ref});
            page = await popup;
        }
        page.setDefaultTimeout(12000);
        const show = id => page.locator('#'+id).waitFor({state:'visible'});
        const shot = async name => {
            const root = page.locator('#portable-home');
            await root.screenshot({path:path.join(output,label+'-'+name+'.png')});
            assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
        };
        const waitReply = async n => {
            await parent.waitForFunction(n=>window.answers.length===n,n,{timeout:8000});
            return parent.evaluate(()=>window.answers.at(-1));
        };
        const checkEmpty = async () => {
            assert.equal(await page.locator('#sourceResult').textContent(),'');
            assert.doesNotMatch(await page.locator('body').innerText(), /M-102|SN-002|Motor-002|stock-002|a4fa1700|0bf474de/);
        };
        if (!['invalid','packet','key','controls','oversize'].includes(scenario)) {
            await show('sourceProject');
            await checkEmpty();
            if (scenario === 'denied') await page.evaluate(()=>window.testAccess='denied');
            await page.locator('#sourceProject').press('Enter');
            if (!['denied','project'].includes(scenario)) {
                await show('sourceChooseDocument');
                await page.setInputFiles('#sourceDocument',scenario === 'digest' ?
                    {name:path.basename(csv),mimeType:'text/csv',buffer:Buffer.concat([raw,Buffer.from(' ')])} : csv);
            }
        }
        if (['file','live','revoked','changed','rights','replay','limit'].includes(scenario)) {
            await show('sourceResult');
            assert.equal(await page.evaluate(()=>document.activeElement.id),'sourceResult');
            assert.equal(await page.evaluate(()=>document.documentElement.dataset.interface),ui);
            const visible = await page.innerText('#sourceResult');
            for (const text of ['R1','POWER','1 kW','90 kW','M-102','SN-002','Motor-002','stock-002','sources.csv#B3','88.0 kW',
                lang==='en'?'Required':'Обязательно']) assert.ok(visible.includes(text),text);
            assert.doesNotMatch(visible,/R2|89 kW|undefined|stock-001|edwall.source|a4fa1700|0bf474de|ST-EW/);
            assert.equal(await page.locator('iframe').count(),0);
            if (!file) assert.deepEqual(await waitReply(1),{selected:true});
            await shot('view');
            if (scenario === 'live' || file) {
                if (file) await page.keyboard.press('Escape');
                else await page.locator('#sourceBack').press('Enter');
                if (!file) assert.deepEqual(await waitReply(2),{back:true});
                await show('sourceOpen');
            } else {
                if (scenario === 'rights') await page.evaluate(()=>window.testAccess='denied');
                if (scenario === 'changed') await page.evaluate(()=>window.replaced=true);
                if (scenario === 'revoked') await parent.evaluate(()=>window.port.postMessage({revoked:true}));
                if (scenario === 'replay') await parent.evaluate(ref=>window.port.postMessage(ref),ref);
                await show('sourcePrompt');
                await shot('closed');
            }
        } else {
            await page.waitForFunction(()=>document.querySelector('#sourceView .controls button:not([hidden])')?.id==='sourceBack');
            const msg = await page.innerText('#sourcePrompt');
            assert.ok(msg.length > 20);
            assert.equal(/[А-Яа-яЁё]/.test(msg), lang === 'ru');
            if (!file) {
                const reason = {invalid:'missing',controls:'missing',cell:'document',digest:'document'}[scenario] || scenario;
                assert.deepEqual(await waitReply(1),{selected:false,reason});
            }
            await shot('refusal');
        }
        await checkEmpty();
        const help = page.locator('#portable-support');
        if (['file','live','limit'].includes(scenario)) {
            assert.ok(await help.isHidden());
        } else {
            await help.locator('summary').press('Enter');
            await page.waitForFunction(()=>!document.querySelector('#portable-support button').disabled);
            const text = await help.locator('pre').textContent();
            const lines = text.split('\n');
            assert.equal(lines.length,5);
            assert.equal(lines[4].split(' · ')[1],await page.innerText('#sourcePrompt'));
            const stage = lines[3].split(' · ')[1];
            const stages = [
                [['invalid','controls','oversize'], /reference from EDWall|ссылки из EDWall/],
                [['denied','project'], /project folder|папки проекта/],
                [['key','packet'], /Audit review|сверки Audit/],
                [['digest'], /original CSV|исходного CSV/],
                [['document','cell','revision','missing'], /published requirement|опубликованного требования/],
                [['rights','changed','revoked','replay'], /open requirement|открытого требования/]
            ];
            assert.match(stage,stages.find(([scenarios])=>scenarios.includes(scenario))[1]);
            assert.doesNotMatch(text,/M-102|stock-002|Motor-002|sources\.csv|SN-002|\.sqlite|[a-f0-9]{32}|edwall\.[a-z]+|ST-EW|undefined/i);
            assert.ok(await help.locator('pre').evaluate(node=>node.scrollHeight<=node.clientHeight+1));
            await checkEmpty();
            evidence.notes.push({label,text});
            await page.keyboard.press('Escape');
            assert.ok(await help.isHidden());
            assert.equal(await help.locator('pre').textContent(),'');
        }
        assert.ok(await page.evaluate(()=>window.testCalls.every(call=>!call.opts?.create)));
        evidence.cases.push({label,prompt:await page.locator('#sourcePrompt').innerText(),
            answers:file?[]:await parent.evaluate(()=>window.answers)});
        console.log('PASS',label);
    } catch (error) {
        if (page) {
            console.log(await page.locator('#portable-home').innerText());
            await page.screenshot({path:path.join(output,label+'-failure.png')});
        }
        throw error;
    } finally { await context.close(); }
}

async function run() {
    fs.mkdirSync(output);
    fs.writeFileSync(path.join(output,'origin.html'),'<!doctype html><title>Reference check</title>');
    write('reference.json',reference);
    const browser=await chromium.launch({channel:'msedge',headless:true,args:[
        '--disable-background-networking','--disable-sync','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND']});
    try {
        for(const lang of ['en','ru']) {
            for(const ui of ['atlas','eims']) for(const theme of ['light','dark']) {
                const width = (ui === 'atlas') === (theme === 'light') ? 800 : 1440;
                await exercise(browser,lang,ui,theme,width,theme === 'dark' ? 'file' : 'live');
            }
            for(const scenario of ['denied','invalid','project','document','digest','packet','key','revision','cell',
                'revoked','changed','rights','replay','controls','missing','limit','oversize']) {
                await exercise(browser,lang,'atlas',lang === 'ru' ? 'dark' : 'light',800,scenario);
            }
        }
        assert.deepEqual(errors,[]);
    } finally {
        await browser.close();
        write('results.json',evidence);
        console.log(evidence.cases.length,'cases',errors);
    }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
