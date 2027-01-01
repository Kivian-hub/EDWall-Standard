import assert from 'node:assert/strict';

export async function checkLinkedProperties(p, project=false) {
    const rows=p.locator('.relatedRow');
    const count=p.locator('#sub h2').first();
    const jump=p.locator('[data-act=relatedProperties]');
    const back=p.locator('[data-act=previousProperties]');
    async function pick(role,code) {
        await p.fill('#findClass',code);
        const root=p.locator('#nodes > details').filter({has:p.locator('summary.branch').filter({hasText:role})});
        await root.locator('button').last().click();
        assert.match(await p.innerText('#canvas'),new RegExp(code));
        assert.ok((await p.innerText('.crumbs')).startsWith(role));
    }
    async function checkEmpty(){
        assert.equal(await count.innerText(),'Свойства класса · 0');
        assert.ok(await p.isHidden('#propertyPanel'));
        assert.equal(await p.inputValue('#attribute'),'');
        assert.equal(await p.inputValue('#name'),'');
        assert.equal(await p.inputValue('#definition'),'');
        if(project){
            assert.ok(await p.isHidden('[data-op=edit]'));
            assert.ok(await p.isVisible('[data-op=review]'));
        }
        assert.doesNotMatch(await p.innerText('#sub'),/Задайте требования/);
    }
    async function checkProperties(n){
        assert.equal(await count.innerText(),'Свойства класса · '+n);
        assert.equal(await p.locator('#sub tbody tr').count(),n);
        assert.ok(await p.isVisible('#propertyPanel'));
        if(project)assert.ok(await p.isVisible('[data-op=edit]'));
        assert.equal(await p.inputValue('#name'),await p.locator('#sub tr.selectedRow [data-act=focus]').innerText());
    }
    const eq='Оборудование', tag='Функциональные позиции';
    await pick(eq,'CFIHOS-30000350');
    await checkEmpty();
    assert.equal(await rows.count(),1);
    assert.match(await rows.innerText(),/Функциональная позиция/);
    assert.match(await rows.innerText(),/Атрибутов · 4/);
    await p.screenshot({path:project?'project-empty.png':'high-pass.png',fullPage:true});
    const size=p.viewportSize();
    await p.setViewportSize({width:800,height:768});
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    if(!project)await p.screenshot({path:'high-pass-phone.png',fullPage:true});
    await jump.click();
    await checkProperties(4);
    assert.match(await p.innerText('.crumbs'),/^Функциональные позиции/);
    assert.match(await p.innerText('#sub'),/explosion protection gas group/);
    await p.setViewportSize(size);
    if(!project)await p.screenshot({path:'high-pass-tag.png',fullPage:true});
    await back.click();
    assert.equal(await p.inputValue('#findClass'),'CFIHOS-30000350');
    await checkEmpty();
    await pick(tag,'CFIHOS-30000668');
    await checkEmpty();
    assert.match(await rows.innerText(),/Оборудование/);
    assert.match(await rows.innerText(),/CFIHOS-30000496/);
    await jump.click();
    await checkProperties(7);
    assert.match(await p.innerText('.crumbs'),/^Оборудование/);
    await pick(eq,'CFIHOS-30000800');
    assert.equal(await rows.count(),2);
    for(const code of ['CFIHOS-30000800','CFIHOS-30000586']){
        const row=rows.filter({hasText:code});
        assert.match(await row.innerText(),/Атрибутов · 14/);
        await row.locator('button').click();
        await checkProperties(14);
        assert.equal(await p.locator('#canvas > .line code').innerText(),code);
        await back.click();
    }
    await pick(tag,'CFIHOS-30000923');
    assert.deepEqual(await rows.locator('b').allTextContents(),['Атрибутов · 1','Атрибутов · 0']);
    await jump.last().click();
    await checkEmpty();
    await back.click();
    await jump.first().click();
    await checkProperties(1);
    await pick(eq,'CFIHOS-30000106');
    await checkEmpty();
    assert.equal(await rows.count(),0);
    assert.match(await p.innerText('#sub'),/Связанных функциональных позиций в модели нет/);
    await pick(tag,'CFIHOS-30000521');
    await p.fill('#findClass','');
    console.log('Linked properties: both directions, multiple links, inherited, zero, unlinked, return OK');
}
