'use strict';
const assert = require('node:assert/strict');

module.exports = async function checkRequirementPreview(page, lang) {
    const section=async name=>{
        const picker=page.locator('#sectionPicker');
        if(await picker.isVisible())await picker.selectOption(name);
        else await page.locator('#navigation [data-page='+name+']').click();
    };
    await section('matrix');
    await page.locator('#stage').selectOption({label:'FEED'});
    await page.locator('#requirementPreview summary').click();
    const attribute = page.locator('#sampleAttribute option').filter({hasText:/^FLOW ·/});
    await page.locator('#sampleAttribute').selectOption(await attribute.getAttribute('value'));
    const input = page.locator('#sampleValues');
    const check = page.locator('#sampleCheck');
    const status = page.locator('#requirementPreview [role=status]');
    await check.click();
    await status.filter({hasText:lang === 'ru' ? 'Нет объектов' : 'No sample'}).waitFor();
    const pasted='A'.repeat(32763)+'\tPUMP\t120\tм³/ч\nP-002\tPUMP';
    await input.focus();
    await input.page().keyboard.insertText(pasted);
    assert.equal(await input.inputValue(),pasted);
    await check.press('Enter');
    await status.filter({hasText:lang==='ru'?'Допустимо до 200 строк':'Use at most 200 rows'}).waitFor();
    assert.equal(await page.locator('#sampleResults tbody tr').count(),0);
    assert.equal(await input.inputValue(),pasted);
    const complete='🟢'.repeat(32763)+'\tPUMP';
    await input.fill(complete);
    await check.press('Space');
    await status.filter({hasText:'1 / 1'}).waitFor();
    assert.equal(await page.locator('#sampleResults tbody td').first().textContent(),'🟢'.repeat(32763));
    await input.fill('P-001\tPUMP\t120\tм³/ч\nP-002\tPUMP\nP-003\tUNKNOWN');
    await check.click();
    await status.filter({hasText:'2 / 3'}).waitFor();
    const rows = page.locator('#sampleResults tbody tr');
    assert.equal(await rows.count(), 3);
    const labels = lang === 'ru'
        ? ['Значение проверено', 'Значение отсутствует', 'Ошибка вычисления']
        : ['Value checked', 'Missing value', 'Evaluation error'];
    assert.deepEqual(await rows.locator('td:nth-child(3)').allTextContents(), labels);
    await page.locator('#sampleKeep').click();
    assert.ok(await input.evaluate(el=>el===document.activeElement));
    await input.fill('P-001\tPUMP\nP-004\tPUMP\tNaN\tм³/ч');
    assert.equal(await rows.count(), 0);
    await check.click();
    await status.filter({hasText:'2 / 2'}).waitFor();
    assert.equal(await rows.count(), 4);
    assert.equal(await rows.first().locator('td:nth-child(3)').textContent(), labels[1]);
    assert.deepEqual(await rows.locator('td:nth-child(4)').allTextContents(),
        [labels[0],lang==='ru'?'Новый объект':'New object',labels[1],labels[2]]);
    assert.doesNotMatch(await rows.nth(1).innerText(),/[A-Z]+_[A-Z]+/);
    await page.locator('#sampleForget').click();
    assert.equal(await rows.count(), 0);
    assert.ok(await page.locator('#sampleForget').isHidden());
    await section('classes');
};
