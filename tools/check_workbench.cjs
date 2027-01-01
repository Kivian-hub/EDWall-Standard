// Run from a local checkout with Playwright Core and Edge already installed.
'use strict';
const assert = require('node:assert/strict');
const { spawn, execFileSync } = require('node:child_process');
const { once } = require('node:events');
const { mkdtempSync } = require('node:fs');
const { tmpdir } = require('node:os');
const path = require('node:path');
const { chromium } = require('playwright-core');
const checkRequirementPreview = require('../tests/integration/requirement_preview.cjs');

async function checkHierarchy(page, lang) {
    const tree = page.locator('#nodes');
    const row = tree.locator('.classRow').filter({hasText:'Rotating Equipment'}).first();
    const toggle = row.locator('.toggleClass');
    const choose = row.locator('[data-act=pickClass]');
    const motor = tree.locator('[data-act=pickClass]').filter({hasText:'Electric Motor'}).first();
    await motor.waitFor();
    assert.equal(await tree.locator('summary button, button button').count(), 0);
    assert.match(await toggle.getAttribute('aria-label'), lang === 'ru' ? /Показать или скрыть/ : /Toggle child classes/);
    assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
    const box = await toggle.boundingBox(), target = await choose.boundingBox();
    assert.ok(box.width >= 32 && box.height >= 32 && target.height >= 32);
    assert.ok(target.x - box.width - box.x >= 3);
    await toggle.press('Space');
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    assert.equal(await motor.isVisible(), false);
    assert.equal(await motor.getAttribute('aria-current'), 'true');
    await choose.press('Enter');
    assert.equal(await choose.getAttribute('aria-current'), 'true');
    assert.equal(await choose.evaluate(b => b === document.activeElement), true);
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    await page.fill('#findClass', 'Electric Motor');
    assert.equal(await motor.isVisible(), true);
    await page.fill('#findClass', '');
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    await toggle.press('Enter');
    assert.equal(await motor.isVisible(), true);
    await motor.press('Space');
    assert.equal(await motor.evaluate(b => b === document.activeElement), true);
    assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
    if (process.env.EDWALL_AXE_CORE) {
        // Local axe-core/axe.min.js only. No npm downloads or external scripts.
        if (!await page.evaluate(() => Boolean(window.axe))) {
            await page.evaluate(require('node:fs').readFileSync(process.env.EDWALL_AXE_CORE, 'utf8'));
        }
        const checks = await page.evaluate(async () => {
            const result = await window.axe.run('#nodes', {
                runOnly: {type: 'rule', values: ['nested-interactive', 'button-name', 'target-size']}
            });
            return Object.fromEntries(['violations', 'incomplete', 'passes'].map(key => [key,
                result[key].map(rule => ({id:rule.id, nodes:rule.nodes.map(node => node.target)}))]));
        });
        console.log('Hierarchy axe', lang, JSON.stringify(checks));
        assert.deepEqual(checks.violations, []);
        assert.ok(checks.passes.some(rule => rule.id === 'nested-interactive'));
    }
}

async function checkNarrowHierarchy(page) {
    await page.locator('#narrowPanes [data-pane=browse]').press('Enter');
    const row = page.locator('#nodes .classRow').filter({hasText: 'Rotating Equipment'}).first();
    const toggle = row.locator('.toggleClass');
    const target = row.locator('[data-act=pickClass]');
    await toggle.waitFor();
    const box = await toggle.boundingBox(), selection = await target.boundingBox();
    assert.ok(box.width >= 44 && box.height >= 44 && selection.height >= 44);
    await toggle.press('Space');
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    await toggle.press('Enter');
    await page.locator('#findClass').fill('Electric Motor');
    await page.locator('#findClass').press('Enter');
    assert.equal(await page.locator('#workspace').getAttribute('data-active-pane'), 'model');
    assert.ok(await page.evaluate(() => document.querySelector('#canvas').contains(document.activeElement)));
    await page.locator('#narrowPanes [data-pane=browse]').press('Enter');
    await page.locator('#findClass').fill('');
    await page.locator('#narrowPanes [data-pane=model]').press('Enter');
}

async function check() {
    const env = { cwd: path.resolve(__dirname, '..'), windowsHide: true };
    const python = process.env.PYTHON || 'python';
    const folder = mkdtempSync(path.join(tmpdir(), 'standard-workbench-'));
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
            for (const family of ['studio']) for (const theme of ['light', 'dark']) {
                assert.equal(await page.locator('#headerInterface').count(),0);
                assert.equal(await page.locator('html').getAttribute('data-interface'), family);
                assert.equal(await page.evaluate(() => localStorage.getItem('edwall.interface.v1')), null);
                await page.selectOption('#headerTheme', theme);
                await checkHierarchy(page, lang);
                await checkRequirementPreview(page, lang);
                for (const width of [1440, 1024, 720, 800, 683]) {
                    await page.setViewportSize({width, height: 860});
                    await page.waitForFunction(() => document.querySelector('#context')?.textContent.trim());
                    const layout = await page.evaluate(() => ({
                        width: document.documentElement.scrollWidth,
                        height: document.querySelector('#headerTheme').offsetHeight,
                    }));
                    assert.ok(layout.width <= width + 1, JSON.stringify({width, family, theme, lang, layout}));
                    if (width <= 740) assert.ok(layout.height >= 48);
                    const overflow = await page.evaluate(() => ['title','context'].filter(id => {
                        const e = document.getElementById(id);
                        return !e.clientWidth || e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1;
                    }));
                    assert.deepEqual(overflow, [], [width, family, theme, lang].join(' '));
                    if (width === 800) await checkNarrowHierarchy(page);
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
                if (lang === 'ru' && family === 'studio' && theme === 'light') {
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
