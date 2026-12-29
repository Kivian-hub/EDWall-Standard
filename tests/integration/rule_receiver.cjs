// Compare the actual local 3D importer with the issued Standard publications.
// Each input format gets a new project. Only browser controls activate revisions.
'use strict';
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const {chromium} = require('playwright-core');
const [app, files, reports, destination, mode] = process.argv.slice(2);
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const read = (dir, name) => JSON.parse(fs.readFileSync(path.join(dir, name)));
const result = {app:hash(fs.readFileSync(app)), cases:[], network:[], errors:[], warnings:[]};
const save = () => fs.writeFileSync(path.join(destination,'result.json'),JSON.stringify(result,null,2));
const selected = ['Synapse-R2-1.0.0','EDWall-3D-R2-1.1.0','EDWall-3D-R3-1.1.0',
    'EDWall-3D-R4-1.1.0','EDWall-3D-R5-1.1.0','EDWall-3D-R6-1.1.0','Synapse-R1-2.0.0','Synapse-R2-2.0.0'];
const leak = /ST-EW|TD-EW|\[\[t:|\bundefined\b|\b[a-f0-9]{32,64}\b|evidencePolicy|dataSheet|ClassRules|\bpackage_id\b/;
async function test(browser,lang,format) {
    const ru = lang==='ru', folder=path.join(destination,lang+'-'+format);
    fs.mkdirSync(folder);
    const page = await browser.newPage({offline:true,serviceWorkers:'block',viewport:{width:1440,height:980}});
    page.setDefaultTimeout(9000);
    page.on('pageerror',e=>result.errors.push(e.message));
    page.on('console',m=>{if(['error','warning'].includes(m.type()))result.warnings.push(m.text());});
    await page.route(/^https?:/i,r=>{result.network.push(r.request().url());return r.abort();});
    const dialog=page.locator('.soma-dialog');
    const state=()=>page.evaluate(()=>window.__TECTUM_RUNTIME__.getCatalog().soma.state());
    const open=async()=>{
        await page.locator('#workflow-nav .workflow-advanced > summary').press('Enter');
        await page.locator('#workflow-nav .workflow-advanced-menu').getByRole('button',{name:/EDWall-Standard/}).press('Enter');
        await dialog.waitFor();
    };
    try {
        await page.goto(pathToFileURL(app).href+'?lang='+lang+(ru?'&ui=eims&theme=dark':'&ui=atlas&theme=light'));
        await page.getByRole('button',{name:/New empty project|Новый пустой проект/}).press('Enter');
        await page.waitForFunction(()=>!document.getElementById('soma-open').disabled);
        await open();
        for (const key of selected) {
            const rows=read(files,key+'.rows.json'), report=read(reports,key+'.json')[lang];
            const h=rows.Manifest[0], version=h.schema_version, unsupported=version==='2.0.0';
            assert.equal(report.transfer.packageId,h.package_id);
            const before=await state();
            const source=path.join(files,key+(format==='CSV'?'':'.xlsx'));
            await dialog.locator(format==='CSV'?'input[webkitdirectory]':'input[accept=".xlsx"]').setInputFiles(source);
            const commit=dialog.locator(':scope > button').last();
            if(unsupported) await dialog.getByText(/не поддерживает выгрузку|cannot open a Synapse/).first().waitFor();
            else await dialog.locator('.soma-preview tbody tr').nth(Object.keys(rows).length-1).waitFor();
            let text=await dialog.innerText();
            fs.writeFileSync(path.join(folder,key+'.txt'),text);
            await page.screenshot({path:path.join(folder,key+'.png')});
            assert.doesNotMatch(text,leak);
            assert.equal(await commit.isDisabled(),unsupported);
            assert.deepEqual(await state(),before);
            const record={lang,format,key,id:h.package_id,previewUnchanged:true,supported:!unsupported};
            if(unsupported) {
                assert.match(text,/Synapse 2\.0\.0/);
                assert.match(text,/EDWall-3D 1\.1\.0/);
                record.previous=before.active;
            } else {
                await commit.press('Enter');
                await dialog.waitFor({state:'hidden'});
                const after=await state();
                assert.equal(after.active,h.package_id);
                // The receiver sorts by key. Compare every typed field and all duplicate counts.
                assert.deepEqual(Object.keys(after.data).sort(),Object.keys(rows).sort());
                const canonical=table=>table.map(r=>JSON.stringify(Object.entries(r).sort(([a],[b])=>a.localeCompare(b)))).sort();
                record.sums={};
                for(const [name,data] of Object.entries(rows)){
                    if(name==='Schema'&&version==='1.0.0'){
                        // This receiver normalises the profile enum in its in-memory schema only.
                        const pick=items=>items.find(r=>r.table_name==='Manifest'&&r.column_name==='profile');
                        const source=pick(data),target=pick(after.data.Schema);
                        assert.equal(source.constraints,'{"enum":["SQL","Synapse"]}');
                        assert.equal(target.constraints,'{"enum":["SQL","Tectum"]}');
                        record.profileDictionary={source:source.constraints,receiver:target.constraints};
                        source.constraints=target.constraints;
                    }
                    const got=canonical(after.data[name]);
                    assert.deepEqual(got,canonical(data),name);
                    record.sums[name]=hash(JSON.stringify(got));
                }
                record.tables=Object.keys(after.data).length;
                record.counts=Object.fromEntries(Object.entries(after.data).map(([name,data])=>[name,data.length]));
                record.rows=Object.values(record.counts).reduce((a,b)=>a+b,0);
                await open();
                const current=await dialog.innerText();
                fs.writeFileSync(path.join(folder,key+'-active.txt'),current);
                await page.screenshot({path:path.join(folder,key+'-active.png')});
                assert.doesNotMatch(current,leak);
                if (report.transfer.blockingEvidence.length) {
                    assert.equal(report.transfer.automaticCoverage,false);
                    for (const view of [text,current]) assert.match(view,/PUMP · FLOW · FEED · (Certificate · Required for acceptance|Сертификат · Обязательно для приёмки)/);
                    record.wrongCompletion=/Check complete\.|Проверка завершена\./.test(text);
                    record.maskNames=['Pump alternative','Pump series'].filter(name=>text.includes(name)&&current.includes(name));
                    if(mode!=='baseline') {
                        assert.equal(record.wrongCompletion,false);
                        for(const view of [text,current]) {
                            assert.match(view,ru?/Часть требований нужно проверить отдельно|Соответствие всем требованиям не подтверждено/:
                                /Some checks must be completed separately|does not confirm compliance with all requirements/);
                        }
                        if(['R4','R5','R6'].includes(h.revision))assert.equal(record.maskNames.length,2);
                    }
                }
                assert.equal(after.history.length,before.history.length+1);
                if(['R5','R6'].includes(h.revision)){
                    const values=after.data.ListValues.filter(r=>['001','002'].includes(r.code));
                    assert.equal(values.length,2);
                    assert.equal(new Set(values.map(r=>r.list_id)).size,2);
                    assert.equal(new Set(values.map(r=>r.id)).size,2);
                    assert.equal(values.filter(r=>r.code==='001').length,h.revision==='R5'?2:1);
                    const names=after.data.Translations.filter(r=>values.some(v=>v.list_id===r.target_id));
                    assert.equal(names.filter(r=>r.language==='ru'&&r.name==='Категория').length,2);
                    assert.equal(names.filter(r=>r.language==='en'&&r.name==='Category').length,2);
                    record.dictionaries=values.map(({id,name,code})=>({id,name,code}));
                }
            }
            console.log(JSON.stringify(record));
            result.cases.push(record);save();
        }
    } catch (e) {
        console.error('Visible dialog', (await dialog.innerText({timeout:1000}).catch(()=>'' )).slice(0,900));
        await page.screenshot({path:path.join(folder,'failure.png')});
        throw e;
    } finally {await page.close();}
}
async function main() {
    fs.mkdirSync(destination);
    const browser=await chromium.launch({channel:'msedge',headless:true,args:['--disable-background-networking',
        '--disable-component-update','--disable-sync','--proxy-server=http://127.0.0.1:1','--host-resolver-rules=MAP * ~NOTFOUND']});
    try {
        for(const lang of ['en','ru'])for(const fmt of ['XLSX','CSV'])await test(browser,lang,fmt);
        assert.deepEqual(result.network,[]);assert.deepEqual(result.errors,[]);assert.deepEqual(result.warnings,[]);
        assert.equal(result.cases.length,32);
    } finally {await browser.close();save();}
}
main().catch(e=>{console.error(String(e).slice(0,1200),e.stack?.split('\n').slice(-5));process.exitCode=1;});
