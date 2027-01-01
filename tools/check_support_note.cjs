// Exercise the installed local Portable HTML with synthetic refusals only.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');
const [candidate, out] = process.argv.slice(2);
const seen = [], errors = [], numbers = new Set();
const privateText = 'Ana Smith test@example.org D:\\Private\\Motor-002.docx ' + 'b'.repeat(64);
const forbidden = /Ana Smith|test@example|Motor-002|Private|[a-f0-9]{32}|edwall\.[a-z]+|ST-EW|NotAllowedError|Traceback|undefined|\[\[t:|[a-z]:\\|[a-z]+_[a-z]+/i;
const langOf = text => /[а-яё]/i.test(text) ? 'ru' : 'en';

async function exercise(browser, lang, ui, theme, width, scale) {
    const id = [lang,ui,theme,width,scale].join('-');
    const context = await browser.newContext({offline:true,serviceWorkers:'block',
        viewport:{width,height:scale === 2 ? 384 : 720},deviceScaleFactor:scale});
    context.on('weberror', event => errors.push(event.error().message));
    await context.route(/^https?:/i, route => {errors.push('HTTP'); return route.abort();});
    try {
        const page = await context.newPage();
        page.setDefaultTimeout(7000);
        let downloads = 0;
        page.on('download', () => downloads++);
        await page.addInitScript(value => {
            let request = 0;
            window.showDirectoryPicker = async () => {
                throw new DOMException(value, ++request === 1 ? 'AbortError' : 'NotAllowedError');
            };
        }, privateText);
        await page.goto(pathToFileURL(candidate).href + '?lang=' + lang + '&ui=' + ui + '&theme=' + theme);
        const folder = page.locator('#portable-home .primary');
        const preview = page.locator('#portable-support pre');
        const toggle = page.locator('#portable-support summary');
        const save = page.locator('#portable-support button');
        const language = page.locator('#portable-home .controls select').first();
        const capture = async (step, index) => {
            const key = id + '-' + step;
            await toggle.waitFor();
            assert.equal(await save.isEnabled(), false);
            assert.equal(await preview.textContent(), '');
            await toggle.press('Enter');
            await page.waitForFunction(() => !document.querySelector('#portable-support button').disabled);
            const text = await preview.textContent();
            const lines = text.split('\n');
            assert.equal(lines.length,5);
            assert.equal(lines[0], 'EDWall-Standard Portable ' + await page.locator('meta[name=version]').getAttribute('content'));
            assert.equal(langOf(text),lang);
            const number = lines[1].split(' · ')[1];
            assert.match(number,/^\d{6}-\d{6}-\d{6}$/);
            assert.ok(!numbers.has(number));
            numbers.add(number);
            const at = lines[2].split(' · ')[1];
            assert.equal(new Date(at).toISOString(),at);
            assert.match(lines[3],step === 'folder' ? /project folder|папки проекта/ : /reference from EDWall|ссылки из EDWall/);
            const message = await page.innerText(step === 'folder' ? '#portable-status' : '#sourcePrompt');
            assert.equal(lines[4].split(' · ')[1],message);
            assert.doesNotMatch(await page.innerText('body'),forbidden);
            const sizes = await page.locator('#portable-support').evaluate(panel => ({
                overflow:document.documentElement.scrollWidth - innerWidth,
                controls:[...panel.querySelectorAll('pre,summary,button')].map(node => [
                    node.offsetHeight,node.scrollWidth-node.clientWidth,node.scrollHeight-node.clientHeight
                ])
            }));
            assert.ok(sizes.overflow <= 0 && sizes.controls.every(([h,x,y]) => h >= 44 && x <= 1 && y <= 1),JSON.stringify(sizes));
            if (step === 'folder') {
                await language.selectOption(lang === 'en' ? 'ru' : 'en');
                const translated = await preview.textContent();
                assert.notEqual(langOf(translated),lang);
                assert.ok(translated.includes(number) && translated.includes(at));
                await language.selectOption(lang);
                assert.equal(await preview.textContent(),text);
            }
            await page.screenshot({path:path.join(out,key+'.png'),fullPage:true});
            await page.pdf({path:path.join(out,key+'.pdf'),format:'A4',displayHeaderFooter:false});
            await toggle.press('Enter');
            await page.waitForFunction(() => document.querySelector('#portable-support button').disabled);
            assert.equal(await preview.textContent(),'');
            assert.equal(downloads,index);
            await toggle.press('Enter');
            await page.waitForFunction(() => !document.querySelector('#portable-support button').disabled);
            assert.equal(await preview.textContent(),text);
            const pending = page.waitForEvent('download');
            await save.press('Enter');
            const file = await pending;
            assert.equal(file.suggestedFilename(),'Standard-' + number + '.txt');
            const target = path.join(out,key+'.txt');
            await file.saveAs(target);
            assert.equal(fs.readFileSync(target,'utf8'),text);
            assert.equal(downloads,index + 1);
            seen.push({key,number,sizes,filename:file.suggestedFilename()});
        };
        await folder.press('Enter');
        assert.equal(await toggle.isVisible(),false);
        await folder.press('Enter');
        await capture('folder',0);
        await page.setInputFiles('#sourceFile',{name:'Ana Smith.json',mimeType:'application/json',buffer:Buffer.from(privateText)});
        await page.locator('#sourceView #portable-support').waitFor();
        await capture('link',1);
        await page.keyboard.press('Escape');
        assert.equal(await toggle.isVisible(),false);
        assert.equal(await preview.textContent(),'');
        assert.equal(await page.evaluate(() => document.activeElement.id),'sourceOpen');
        assert.equal(await page.evaluate(() => JSON.stringify(localStorage).includes('Smith')),false);
        console.log('PASS',id);
    } finally { await context.close(); }
}

async function main() {
    fs.mkdirSync(out);
    const browser=await chromium.launch({channel:'msedge',headless:true,args:[
        '--disable-background-networking','--disable-sync','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND']});
    try {
        for (const lang of ['en','ru']) for (const ui of ['atlas','eims']) {
            for (const [width,scale] of [[683,1],[800,1],[512,2],[1024,1]]) {
                await exercise(browser,lang,ui,ui === 'atlas' ? 'light' : 'dark',width,scale);
            }
        }
        assert.deepEqual(errors,[]);
    } finally {
        await browser.close();
        fs.writeFileSync(path.join(out,'support.json'),JSON.stringify({seen,errors},null,2));
    }
}
main().catch(error => {console.error(error);process.exitCode=1;});
