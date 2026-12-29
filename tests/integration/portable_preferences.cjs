'use strict';
// Exercise the actual Portable startup and the existing explicit preference setters.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const code = ['source.js', 'portable.js']
    .map(file => fs.readFileSync(path.resolve(__dirname, '../../src/portable', file), 'utf8')).join('\n');
const language = 'tectum.portable.language';
const theme = 'tectum.ui.theme';
const prefs = new Map([[language, 'ru'], [theme, 'dark']]);

function launch(search, storage = prefs) {
    const element = () => ({
        classList: { toggle() {} }, dataset: {}, content: { cloneNode() {} },
        add() {}, addEventListener() {}, append() {}, setAttribute() {}, replaceChildren() {},
        after() {}, insertBefore() {}, querySelector() { return null; },
    });
    const document = {
        createElement: element, createTextNode: element, getElementById: element,
        addEventListener() {},
        documentElement: element(), head: element(), body: element(),
    };
    const localStorage = {
        getItem: name => storage.get(name),
        setItem: (name, value) => storage.set(name, value),
    };
    const context = {
        document, location: { search }, URLSearchParams, localStorage, portableAtlasCss: '',
        window: element(), Option: function () {}, matchMedia: element,
    };
    vm.runInNewContext(code, context);
    return [document.documentElement.lang, document.documentElement.dataset.theme, context.standardPortable];
}

const [lang, mode, app] = launch('?lang=en&theme=light');
assert.deepEqual([lang, mode], ['en', 'light']);
assert.equal(prefs.get(language), 'ru');
assert.equal(prefs.get(theme), 'dark');
assert.deepEqual(launch('').slice(0, 2), ['ru', 'dark']);
assert.deepEqual(launch('?lang=de&theme=system').slice(0, 2), ['ru', 'dark']);
assert.deepEqual(launch('?lang=en&lang=ru&theme=light&theme=dark').slice(0, 2), ['ru', 'dark']);
assert.deepEqual(launch('?lang=en').slice(0, 2), ['en', 'dark']);
assert.deepEqual(launch('?lang=ru&theme=dark', null).slice(0, 2), ['ru', 'dark']);
app.changeLanguage('ru');
app.setTheme('dark');
app.changeLanguage('en');
app.setTheme('light');
assert.deepEqual(launch('').slice(0, 2), ['en', 'light']);
const family = 'edwall.interface.v1';
assert.equal(app.getAppearance(), 'atlas');
app.setAppearance('eims');
assert.equal(prefs.get(family), 'eims');
assert.equal(launch('?ui=atlas')[2].getAppearance(), 'atlas');
assert.equal(launch('?ui=atlas&ui=eims')[2].getAppearance(), 'eims');
assert.equal(launch('?ui=classic')[2].getAppearance(), 'eims');
assert.equal(launch('?ui=eims&theme=auto', null)[2].getTheme(), 'system');
assert.equal(launch('?ui=eims', null)[2].getAppearance(), 'eims');
assert.equal(launch('', null)[2].getAppearance(), 'atlas');
assert.equal(launch('')[2].getAppearance(), 'eims');
