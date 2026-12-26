// Run from a local checkout with Playwright Core and Edge already installed.
'use strict';
const assert = require('node:assert/strict');
const { spawn, execFileSync } = require('node:child_process');
const { once } = require('node:events');
const { mkdtempSync } = require('node:fs');
const { tmpdir } = require('node:os');
const path = require('node:path');
const { chromium } = require('playwright-core');

async function check() {
    const env = { cwd: path.resolve(__dirname, '..'), windowsHide: true };
    const python = process.env.PYTHON || 'python';
    const folder = mkdtempSync(path.join(tmpdir(), 'standard-atlas-'));
    const args = ['-B', 'soma_server.py', path.join(folder, 'office')];
    const cli = (...params) => execFileSync(python, args.concat(params), env).toString().trim();
    cli('init');
    const token = cli('issue', 'engineer');
    cli('role', 'engineer', 'Creator');
    const server = spawn(python, args.concat('serve', '--stdin'), env);
    server.stderr.pipe(process.stderr);
    const stopped = once(server, 'exit');
    let browser;
    try {
        const [line] = await Promise.race([once(server.stdout, 'data'), stopped]);
        const url = new URL(line.toString().trim());
        assert.equal(url.hostname, '127.0.0.1');
        browser = await chromium.launch({ channel: 'msedge', args: ['--disable-background-networking'] });
        const page = await browser.newPage({ locale: 'en-US', serviceWorkers: 'block' });
        const errors = [];
        page.on('pageerror', e => errors.push(e.message));
        await page.route(/^https?:/, route => {
            if (new URL(route.request().url()).origin === url.origin) return route.continue();
            errors.push('unexpected outbound request');
            return route.abort();
        });
        await page.goto(url.href);
        await page.fill('#token', token);
        await page.press('#token', 'Enter');
        await page.click('#sampleProject');
        await page.getByRole('button', {name: 'Electric Motor', exact: true}).first().click();
        for (const lang of ['en', 'ru']) {
            if (lang === 'ru') {
                await page.click('#settings');
                await page.selectOption('#language', lang);
                await page.click('#saveLanguage');
                await page.waitForFunction(() => document.documentElement.lang === 'ru');
            }
            for (const family of ['atlas', 'eims']) for (const theme of ['light', 'dark']) {
                await page.selectOption('#headerInterface', family);
                assert.equal(await page.locator('html').getAttribute('data-interface'), family);
                assert.equal(await page.evaluate(() => localStorage.getItem('edwall.interface.v1')), family);
                await page.selectOption('#headerTheme', theme);
                for (const width of [1440, 1024, 720, 390, 320]) {
                    await page.setViewportSize({width, height: 860});
                    await page.waitForFunction(() => document.querySelector('#context')?.textContent.trim());
                    const layout = await page.evaluate(() => ({
                        width: document.documentElement.scrollWidth,
                        height: document.querySelector('#headerInterface').offsetHeight,
                    }));
                    assert.ok(layout.width <= width + 1, JSON.stringify({width, family, theme, lang, layout}));
                    if (width <= 740) assert.ok(layout.height >= 48);
                    const overflow = await page.evaluate(() => ['title','context'].filter(id => {
                        const e = document.getElementById(id);
                        return !e.clientWidth || e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1;
                    }));
                    assert.deepEqual(overflow, [], [width, family, theme, lang].join(' '));
                }
                const star = page.locator('#opened button.star');
                assert.match(await star.getAttribute('aria-label'), /Electric Motor/);
                for (const key of ['Enter', 'Space']) {
                    const next = (await star.getAttribute('aria-pressed')) === 'false';
                    await star.press(key);
                    await page.locator('#opened .star[aria-pressed=' + next + ']:focus').waitFor({ timeout: 5000 });
                    const rect = await star.boundingBox();
                    assert.ok(rect.width >= 44 && rect.height >= 44);
                }
                await page.setViewportSize({width:1440,height:860});
                await page.emulateMedia({media: 'print'});
                const pathText = await page.locator('#canvas .crumbs').innerText();
                assert.match(pathText, /Process Unit.*Rotating Equipment/s);
                await page.pdf({format: 'A4', path: path.join(folder, lang + '-' + family + '-' + theme + '.pdf')});
                await page.emulateMedia({media: 'screen'});
                if (lang === 'ru' && family === 'atlas' && theme === 'light') {
                    await page.screenshot({path:path.join(folder, 'server-ru.png')});
                }
                console.log('PASS', lang, family, theme);
            }
        }
        assert.deepEqual(errors, []);
        console.log('Evidence', folder);
    } finally {
        server.stdin.end('\n');
        if (browser) await browser.close();
        assert.equal((await stopped)[0], 0);
    }
}

check().catch(error => { console.error(error); process.exitCode = 1; });
