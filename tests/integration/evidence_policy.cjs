'use strict';
// Drive a synthetic sample with R2 unmodified and R3 requiring a pump certificate.
const assert=require('node:assert/strict');
const path=require('node:path');

module.exports=async function evidenceScenario(page,editor,label,lang,folder) {
    const el=selector=>editor.locator(selector);
    const ru=lang==='ru';
    const terms=ru?['Сертификат','Блокирует','Запись в реестре']:['Certificate','Blocking','Register entry'];
    const report={label,lang,steps:[]};
    const visibleMessage=async selector=>{
        const bounds=await el(selector).evaluate(message=>{
            const form=message.closest('form');
            const {top,bottom}=message.getBoundingClientRect();
            const header=form.querySelector(':scope > .line').getBoundingClientRect().bottom;
            const footer=form.querySelector('footer').getBoundingClientRect().top;
            return {header,top,bottom,footer};
        });
        report[selector]=bounds;
        assert.ok(bounds.header<=bounds.top&&bounds.top<bounds.bottom&&bounds.bottom<=bounds.footer,
            selector+' '+JSON.stringify(bounds));
    };
    const observe=async (name,selector,...words)=>{
        const panel=el(selector);
        await panel.scrollIntoViewIfNeeded();
        const text=await panel.innerText();
        for(const word of words)assert.ok(text.includes(word),name+' · '+word+' · '+text);
        assert.doesNotMatch(text,/evidencePolicy|dataSheet|\bcriticality\b(?![ \n])/u);
        assert.doesNotMatch(text,/\b[a-f0-9]{32,64}\b|\[\[t:|\bundefined\b|(?:ST-|TD-)EW[A-Z]+/u);
        report.steps.push({name,text});
        await page.screenshot({path:path.join(folder,label+'-'+name+'.png')});
    };
    const section=async name=>{
        const picker=el('#sectionPicker');
        if(await picker.isVisible())await picker.selectOption(name);
        else await el('#navigation [data-page='+name+'],#bar [data-page='+name+']').first().click();
    };
    await section('export');
    await el('#edition').selectOption('R3');
    for (const [destination,version] of [['Synapse','1.0.0'],['Synapse','2.0.0'],['archive','1.0.0']]) {
        await el('#destination').selectOption(destination);
        await el('#schemaVersion').selectOption(version);
        await el('#inventory').click();
        await el('#inventoryError:visible').waitFor();
        await observe(destination+version,'#inventoryError','PUMP','FLOW','FEED',terms[0],terms[1]);
        for (const name of ['csv','xlsx','bundleCSV','bundleXLSX','send3D'])assert.ok(await el('#'+name).isHidden());
    }
    await el('#destination').selectOption('EDWall-3D');
    await el('#inventory').click();
    await el('#inventoryNotes:visible').waitFor();
    await observe('inventory','#inventoryNotes','PUMP','FLOW','FEED',terms[0],terms[1],
        ru?'Проверьте документы отдельно':'Review the records separately');
    await el('#ruleReport summary').press('Enter');
    await observe('rules','#ruleReport','PUMP · FLOW · FEED',terms[0],'Plant equipment tag',
        ru?'Требуется отдельная проверка':'Separate review required');
    await el('#ruleReport summary').press('Enter');
    for(const type of ['csv','xlsx']){
        const [download]=await Promise.all([page.waitForEvent('download'),el('#'+type).click()]);
        const name=download.suggestedFilename();
        assert.match(name,/^EDWall-3D-R3-1\.1\.0\.(zip|xlsx)$/);
        await download.saveAs(path.join(folder,label,name));
        assert.equal(await download.failure(),null);
    }
    if(!await el('#viewFile').isVisible())await el('#projectActions summary').first().click();
    await el('#viewFile').click();
    // Deliver the previous dialog's queued close after re-opening in the same turn.
    await el('#viewer').evaluate(async dialog=>{
        const closed=new Promise(resolve=>dialog.addEventListener('close',resolve,{once:true}));
        dialog.querySelector('#closeViewer').click();
        dialog.ownerDocument.getElementById('viewFile').click();
        await closed;
    });
    await el('#fileInput').setInputFiles(path.join(folder,label,'EDWall-3D-R3-1.1.0.xlsx'));
    await el('#fileTable').selectOption('StandardSnapshot');
    await observe('reopen','#fileRows','PUMP · FLOW · FEED',terms[0],terms[1],
        ru?'Опубликованный стандарт':'Published standard');
    await el('#closeViewer').click();
    await el('#edition').selectOption('R2');
    await el('#destination').selectOption('Synapse');
    await el('#inventory').click();
    await el('#csv:visible').waitFor();
    assert.ok(!(await el('#inventoryNotes').innerText()).includes(terms[0]));
    await section('revision');
    await el('#revA').selectOption('R2');
    await el('#revB').selectOption('R3');
    await el('#compareRev').click();
    await el('#delta td').first().waitFor();
    await observe('comparison','#delta',terms[0],terms[1],'PUMP','FLOW','FEED');

    await el('[data-command=take]').click();
    await el('[data-command=saveWork]').waitFor();
    await section('matrix');
    await el('#stage').selectOption({label:'FEED'});
    const cell=el('#rows tr').filter({hasText:'FLOW'}).locator('[data-act=requirement]').first();
    await cell.click();
    const form=name=>el('#editForm [name='+name+']');
    assert.equal(await form('evidence').inputValue(),'certificate');
    assert.equal(await form('criticality').inputValue(),'blocking');
    await form('criticality').selectOption('advisory');
    await form('reason').fill('Supplier record');
    await el('#submit').click();
    await el('#problem').filter({hasText:ru?'обязательных':'Required'}).waitFor();
    await visibleMessage('#problem');
    await observe('declined','#problem',ru?'блокирующим':'blocking evidence');
    await el('#cancel').click();
    await cell.press('Enter');
    assert.equal(await form('criticality').inputValue(),'blocking');
    await form('evidence').selectOption('register');
    await form('reason').fill('Supplier record');
    await el('#submit').click();
    await el('#plan:visible').waitFor();
    await visibleMessage('#plan');
    await el('#submit').click();
    await el('[data-command=accept]').waitFor();
    await el('#stage').selectOption({label:'FEED'});
    await el('#requirementPreview summary').press('Enter');
    const attr=el('#sampleAttribute option').filter({hasText:/^FLOW ·/});
    await el('#sampleAttribute').selectOption(await attr.getAttribute('value'));
    await el('#sampleValues').fill('P-01\tPUMP\t120\tм³/ч\nP-02\tPUMP\nP-03\tUNKNOWN');
    await el('#sampleCheck').press('Space');
    await el('#sampleResults tbody tr').first().waitFor();
    await observe('sample','#sampleResults',terms[1],terms[2],ru?'Значение проверено':'Value checked',
        ru?'Значение отсутствует':'Missing value',ru?'Ошибка вычисления':'Evaluation error');
    assert.ok(await el('html').evaluate(h=>h.scrollWidth<=h.ownerDocument.defaultView.innerWidth));
    await el('[data-command=accept]').click();
    await el('[data-command=take]').waitFor();
    await section('revision');
    const change=el('#events li[data-event-state=edit] details').first();
    await change.locator('summary').click();
    const history=await change.innerText();
    for(const term of [terms[0],terms[2]])assert.ok(history.includes(term),history);
    assert.doesNotMatch(history,/evidencePolicy|dataSheet|[a-f0-9]{32}/);
    report.history=history;
    await section('matrix');
    await el('#stage').selectOption({label:'FEED'});
    await el('#rows tr').filter({hasText:'FLOW'}).locator('[data-act=cellSource]').first().click();
    await observe('source','#controls',terms[1],terms[2]);
    await el('#close').click();
    return report;
};
