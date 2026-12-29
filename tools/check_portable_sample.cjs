// Run with a freshly built Portable HTML, local Playwright Core and Edge.
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');
const checkRequirementPreview = require('../tests/integration/requirement_preview.cjs');

async function checkProjectTools(page, editor, lang, snap=async()=>{}) {
    const field = id => editor.locator('#'+id);
    const more = field('moreActions');
    const reveal = async () => {
        if (await more.isVisible() && await more.getAttribute('aria-expanded') === 'false') await more.click();
    };
    const checkDialog = async id => {
        const dialog = field(id);
        await dialog.waitFor();
        assert.ok(await dialog.evaluate(e => e.scrollWidth <= e.clientWidth + 1 &&
            e.getBoundingClientRect().right <= e.ownerDocument.documentElement.clientWidth + 1), id);
        await snap(id);
    };
    await reveal();
    await field('totals').press('Enter');
    await checkDialog('totalsDialog');
    const text = await field('totalsText').innerText();
    assert.match(text,lang === 'ru' ? /Классы: 21\b/ : /Classes: 21\b/);
    const count = Number(text.split(': ').pop());
    assert.ok(count > 21);
    await field('totalsClose').click();
    await reveal();
    await field('attachments').click();
    await field('attachmentsEmpty').waitFor();
    const upload = buffer => field('attachmentFile').setInputFiles({name:'Note-001.txt',mimeType:'text/plain',buffer});
    const notice = editor.locator('#attachmentsDialog [data-action-message]');
    await upload(Buffer.from([255, 0]));
    await notice.waitFor();
    assert.match(await notice.innerText(), /UTF-8/);
    await upload(Buffer.alloc(40001,65));
    await notice.waitFor();
    assert.match(await notice.innerText(), lang === 'ru' ? /слишком большое/ : /too large/);
    const note = 'P-001\nПроверить расход 120 м³/ч\n<b>plain text</b>';
    await upload(Buffer.from(note));
    await editor.locator('#attachmentContent:focus').waitFor();
    assert.equal(await field('attachmentName').inputValue(),'Note-001.txt');
    assert.equal(await field('attachmentContent').inputValue(),note);
    await field('attachmentAdd').click();
    const open = editor.locator('#attachmentList li button:first-child');
    await open.click();
    await field('attachmentPreview').waitFor();
    assert.equal(await field('attachmentPreview').textContent(),note);
    assert.equal(await editor.locator('#attachmentPreview b').count(),0);
    await checkDialog('attachmentsDialog');
    const [download] = await Promise.all([page.waitForEvent('download'),field('attachmentDownload').click()]);
    assert.equal(download.suggestedFilename(),'Note-001.txt');
    assert.equal(require('node:fs').readFileSync(await download.path(),'utf8'),note);
    const remove = editor.locator('#attachmentList li button:last-child');
    for (const accept of [false,true]) {
        page.once('dialog', d=>accept ? d.accept() : d.dismiss());
        await remove.click();
        if (!accept) assert.equal(await open.count(),1);
    }
    await field('attachmentsEmpty').waitFor();
    assert.ok(await field('attachmentPreview').isHidden());
    assert.ok(await field('attachmentDownload').isHidden());
    await field('attachmentClose').click();
    await reveal();
    await field('jobs').click();
    await field('jobStart').click();
    const done = editor.locator('#jobList li').filter({hasText: lang === 'ru' ? /Готово/ : /Done/}).first();
    await done.waitFor();
    assert.match(await done.innerText(),lang === 'ru' ? /версия \d+/ : /version \d+/);
    assert.ok((await done.innerText()).endsWith(' '+count));
    await checkDialog('jobsDialog');
    await field('jobsClose').click();
    if (await more.isVisible() && await more.getAttribute('aria-expanded') === 'true') await more.click();
    console.log('PASS',lang,'totals, text round trip, input limits, remove, completed calculation',count);
}

async function checkTransferRow(page, editor, lang) {
    const inventory = editor.locator('#inventory'), transfer = editor.locator('#send3D');
    await editor.locator('#bar [data-page=export]').click();
    await editor.locator('#destination').selectOption('EDWall-3D');
    assert.ok(await transfer.isHidden());
    await inventory.press('Enter');
    await transfer.waitFor();
    for (const expected of ['inventory', 'send3D']) {
        if (expected === 'send3D') await page.keyboard.press('Tab');
        const visible = await transfer.evaluate(button => {
            const doc = button.ownerDocument;
            const panel = doc.getElementById('narrowPanes').getBoundingClientRect();
            const limit = panel.height ? panel.top : doc.defaultView.innerHeight;
            const controls = [doc.getElementById('inventory'), button];
            const row = controls.map(item => item.getBoundingClientRect());
            return {
                active: doc.activeElement.id,
                sameRow: Math.abs(row[0].top - row[1].top) < 1 && row[0].right < row[1].left,
                clear: row.every((rect, i) => rect.height >= 44 && rect.bottom + 6 <= limit &&
                    [rect.top + 2, rect.bottom - 2].every(y =>
                        doc.elementFromPoint(rect.left + rect.width / 2, y) === controls[i])),
            };
        });
        assert.deepEqual(visible, {active: expected, sameRow: true, clear: true});
    }
    await editor.locator('#destination').selectOption('Synapse');
    assert.equal(await editor.locator('#destination option:checked').textContent(),
        lang === 'ru' ? 'Базовый формат' : 'Basic format');
    for (const version of ['1.0.0', '2.0.0']) {
        const schema = editor.locator('#schemaVersion');
        await schema.selectOption(version);
        assert.ok((await schema.locator('option:checked').textContent()).includes(version));
    }
    assert.doesNotMatch(await editor.locator('body').innerText(), /synapse/i);
    assert.ok(await transfer.isHidden());
}

async function check(browser, file, lang, width) {
    const context = await browser.newContext({
        viewport: {width, height: 844}, serviceWorkers: 'block', offline: true
    });
    const errors = [];
    context.on('weberror', e => errors.push(e.error().message));
    await context.route(/^https?:/i, route => {
        errors.push('Unexpected HTTP request');
        return route.abort();
    });
    try {
        const page = await context.newPage();
        page.setDefaultTimeout(15000);
        await page.addInitScript(() => {
            window.folderRequests = 0;
            window.showDirectoryPicker = async () => {
                const name = ++window.folderRequests === 1 ? 'AbortError' : 'NotAllowedError';
                throw new DOMException(name, name);
            };
        });
        await page.goto(file + '?lang=' + lang);
        const sample = page.locator('#portable-sample');
        const folder = page.locator('#portable-home .primary');
        assert.equal(await page.locator('html').getAttribute('lang'), lang);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        assert.equal(await sample.isEnabled(), true);
        await folder.press('Enter');
        assert.equal(await page.locator('#portable-status').isVisible(), false);
        await folder.press('Enter');
        assert.match(await page.innerText('#portable-status'), lang === 'ru' ? /Разрешите/ : /Allow/);
        assert.equal(await page.locator('iframe').count(), 0);
        await sample.press('Space');
        const editor = page.frameLocator('iframe');
        await editor.locator('#sampleGuide').waitFor({timeout: 60000});
        await editor.locator('#sampleDismiss').click();
        await checkProjectTools(page, editor, lang);
        assert.equal(await editor.locator('#nodes summary button').count(), 0);
        assert.ok(await editor.locator('#nodes .toggleClass').count() > 0);
        await checkRequirementPreview(editor, lang);
        await checkTransferRow(page, editor, lang);
        await editor.locator('[data-command=take]').press('Enter');
        await editor.locator('[data-command=saveWork]').waitFor();
        const localName = lang === 'ru' ? 'Локальный пользователь' : 'Local operator';
        assert.equal(await editor.locator('#identity').textContent(), localName);
        const owner = await editor.locator('#workCommands strong').innerText();
        assert.ok(owner.endsWith(' · ' + localName), owner);
        const versions = await editor.locator('#versions').textContent();
        assert.ok(versions.includes(localName));
        assert.doesNotMatch(versions, /\bportable(?:-reviewer)?\b/);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        const toolbar = page.locator('#portable-toolbar');
        assert.equal(await toolbar.locator('strong').innerText(), lang === 'ru' ? 'Временный пример' : 'Temporary sample');
        const menu = toolbar.locator('#folderToggle');
        if (await menu.isVisible()) await menu.click();
        const actions = toolbar.locator('#folderCommands button:visible');
        assert.equal(await actions.count(), 1);
        for (const discard of [false, true]) {
            let message;
            page.once('dialog', async dialog => {
                message = dialog.message();
                await (discard ? dialog.accept() : dialog.dismiss());
            });
            await actions.click();
            assert.match(message, lang === 'ru' ? /сбросить все изменения/ : /discard all changes/);
            if (!discard) assert.equal(await editor.locator('#workspace').isVisible(), true);
        }
        await sample.waitFor();
        assert.equal(await page.locator('iframe').count(), 0);
        assert.equal(await page.evaluate(() => window.folderRequests), 2);
        assert.deepEqual(errors, []);
        console.log('PASS', lang, width, 'cancel, denial, isolated sample, discard');
    } finally {
        await context.close();
    }
}

async function main() {
    assert(process.argv[2], 'Specify a built Portable HTML file');
    const file = pathToFileURL(path.resolve(process.argv[2])).href;
    const browser = await chromium.launch({channel: 'msedge', args: ['--disable-background-networking']});
    try {
        await check(browser, file, 'en', 1440);
        await check(browser, file, 'ru', 390);
    } finally {
        await browser.close();
    }
}

module.exports = checkProjectTools;
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });
