'use strict';

// Keep only the last failure in memory. No filenames, reference fields, project
// identifiers or exception messages enter the note. Saving requires a preview.
function supportNote(language) {
    const labels = {
        en: {
            show:'Review details for support', save:'Save text file', number:'Reference number',
            time:'Time', step:'Action', reason:'Reason',
            notice:'Only the text below will be saved. No files are attached. Nothing is sent automatically.',
            link:'Open a reference from EDWall', review:'Check the Audit review',
            project:'Read the project folder', document:'Check the original CSV',
            lookup:'Find the published requirement', monitor:'Recheck the open requirement',
            folder:'Open a project folder for editing', sample:'Open the temporary sample'
        },
        ru: {
            show:'Посмотреть сведения для поддержки', save:'Сохранить текстовый файл', number:'Номер обращения',
            time:'Время', step:'Действие', reason:'Причина',
            notice:'Сохранится только текст ниже. Вложений нет. Автоматической отправки нет.',
            link:'Открытие ссылки из EDWall', review:'Проверка сверки Audit',
            project:'Чтение папки проекта', document:'Проверка исходного CSV',
            lookup:'Поиск опубликованного требования', monitor:'Повторная проверка открытого требования',
            folder:'Открытие папки проекта для изменения', sample:'Открытие временного примера'
        }
    };
    const panel = document.createElement('details');
    const summary = document.createElement('summary');
    const notice = document.createElement('p');
    const preview = document.createElement('pre');
    const save = document.createElement('button');
    panel.id = 'portable-support';
    panel.hidden = true;
    save.type = 'button';
    preview.tabIndex = 0;
    panel.append(summary, notice, preview, save);
    let active;
    function paint() {
        const t = labels[language()];
        summary.textContent = t.show;
        notice.textContent = t.notice;
        save.textContent = t.save;
        save.disabled = !active || !panel.open;
        preview.textContent = save.disabled ? '' : [
            'EDWall-Standard Portable ' + document.querySelector('meta[name=version]').content,
            t.number + ' · ' + active.number, t.time + ' · ' + active.time,
            t.step + ' · ' + t[active.step], t.reason + ' · ' + active.reason(language())
        ].join('\n');
    }
    function clear() {
        active = null;
        panel.hidden = true;
        panel.open = false;
        paint();
    }
    function show(container, step, reason) {
        clear();
        const number = Array.from(crypto.getRandomValues(new Uint32Array(3)),
            n => String(n % 1000000).padStart(6,'0')).join('-');
        active = {number, step, reason, time:new Date().toISOString()};
        container.append(panel);
        panel.hidden = false;
    }
    save.onclick = () => {
        if (!active || !panel.open || panel.hidden || save.disabled) return;
        const file = new Blob([preview.textContent], {type:'text/plain;charset=utf-8'});
        const url = URL.createObjectURL(file);
        const link = document.createElement('a');
        link.href = url;
        link.download = 'Standard-' + active.number + '.txt';
        document.body.append(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
    };
    panel.addEventListener('toggle', paint);
    return {clear, show, paint, panel};
}

// A reference carries a location only. Read one frozen rule from a separately
// selected local project without mounting the editor or granting write access.
function sourceMessages() {
    return {
        en: {
            open: 'Open a reference from EDWall', title: 'Published requirement',
            project: 'Select the Standard project folder', document: 'Select the original Audit CSV',
            packet: 'Select the original Audit review file',
            back: 'Back to EDWall', close: 'Close', ready: 'Choose the project folder to read the linked publication. Nothing will be saved.',
            csv: 'Choose the original CSV used in Audit. The file and source row must match the reference.',
            file: 'Choose the review file exported by Audit to verify the saved reference.',
            loading: 'Checking the publication and source row…', waiting: 'Waiting for the reference from EDWall…',
            invalid: 'This reference is incomplete or invalid. Save a new reference to Standard in EDWall.',
            denied: 'Access is no longer available. Check folder permissions and reopen the reference.',
            wrongProject: 'This folder does not contain the linked project. Open the reference with the original project folder.',
            revision: 'The source or published revision is missing, damaged or has changed. Check the CSV and restore the matching project copy.',
            wrongDocument: 'The source file, cell or document differs. Reopen the reference with the original CSV from Audit.',
            wrongPacket: 'The review or its row differs. Reopen the reference with the original review file from Audit.',
            missing: 'The referenced requirement is absent. Check the class, attribute and stage in the publication.',
            unavailable: 'The link is no longer active. Open it again from EDWall or use a saved reference.',
            unsupported: 'Open Standard in Microsoft Edge or Google Chrome to read a local project folder.',
            heading: 'Publication', published: 'Published on', rule: 'Class and attribute', state: 'Requirement',
            evidence: 'Evidence type', criticality: 'Criticality', dataSheet: 'Data sheet', register: 'Register entry',
            certificate: 'Certificate', blocking: 'Blocking', advisory: 'Advisory',
            source: 'Source of data', stage: 'Stage', owner: 'Defined by', low: 'Minimum', high: 'Maximum',
            required: 'Required', optional: 'Optional', notApplicable: 'Not applicable', undetermined: 'Undetermined',
            audit: 'Source row in Audit', asset: 'Site and position', instance: 'Instance', documentId: 'Document',
            cell: 'Cell', value: 'Recorded value', revisionLabel: 'Source revision', row: 'Record',
            note: 'Audit identifies the equipment and document. Standard defines the rule for the class.',
            size: 'This file is too large for the reference viewer. Open the original in its application.'
        },
        ru: {
            open: 'Открыть ссылку из EDWall', title: 'Опубликованное требование',
            project: 'Выбрать папку проекта Standard', document: 'Выбрать исходный CSV из Audit',
            packet: 'Выбрать исходный файл сверки Audit',
            back: 'Назад в EDWall', close: 'Закрыть', ready: 'Выберите папку проекта, чтобы прочитать указанную публикацию. Изменения в проект не вносятся.',
            csv: 'Выберите исходный CSV, использованный в Audit. Файл и строка должны совпадать со ссылкой.',
            file: 'Для проверки сохранённой ссылки выберите файл сверки, выгруженный из Audit.',
            loading: 'Проверяем публикацию и исходную строку…', waiting: 'Ожидаем ссылку из EDWall…',
            invalid: 'В ссылке отсутствуют или повреждены сведения. Снова сохраните ссылку на Standard в EDWall.',
            denied: 'Доступ утрачен. Проверьте права на папку и откройте ссылку заново.',
            wrongProject: 'В папке нет проекта из ссылки. Откройте ссылку с исходной папкой проекта.',
            revision: 'Редакция источника или публикации отсутствует, повреждена или изменилась. Проверьте CSV и восстановите нужную копию проекта.',
            wrongDocument: 'Файл, ячейка или документ не совпадают. Откройте ссылку с исходным CSV из Audit.',
            wrongPacket: 'Сверка или её строка не совпадают. Откройте ссылку с исходным файлом сверки из Audit.',
            missing: 'Указанного требования нет. Проверьте класс, атрибут и стадию в публикации.',
            unavailable: 'Ссылка больше не действует. Откройте её заново из EDWall или выберите сохранённую ссылку.',
            unsupported: 'Чтобы прочитать папку проекта, откройте Standard в Microsoft Edge или Google Chrome.',
            heading: 'Публикация', published: 'Дата публикации', rule: 'Класс и атрибут', state: 'Требование',
            evidence: 'Тип свидетельства', criticality: 'Критичность', dataSheet: 'Технический паспорт',
            register: 'Запись в реестре', certificate: 'Сертификат', blocking: 'Блокирует', advisory: 'Рекомендация',
            source: 'Источник данных', stage: 'Стадия', owner: 'Задаёт класс', low: 'Минимум', high: 'Максимум',
            required: 'Обязательно', optional: 'Необязательно', notApplicable: 'Не применяется', undetermined: 'Не определено',
            audit: 'Исходная строка в Audit', asset: 'Площадка и позиция', instance: 'Экземпляр', documentId: 'Документ',
            cell: 'Ячейка', value: 'Значение в строке', revisionLabel: 'Редакция источника', row: 'Запись',
            note: 'Оборудование и документ указаны в Audit. Standard задаёт требование для класса.',
            size: 'Файл слишком велик для просмотра по ссылке. Откройте оригинал в исходном приложении.'
        }
    };
}

function sourceValidation() {
    const safeString = v => typeof v === 'string' && v.trim() && v.length <= 240 && !/[\x00-\x1f\x7f-\x9f]/.test(v);
    const exactSourceFields = (v, keys) => !!v && typeof v === 'object' && !Array.isArray(v) &&
        Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v,k));
    const digest = v => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
    function validSourceLink(link) {
        if (!exactSourceFields(link,['schema','module','packet','position','tag','anchor']) ||
            link.schema !== 'edwall.source.v1' || link.module !== 'Standard' || !digest(link.packet) ||
            !Number.isInteger(link.position) || link.position < 1 || link.position > 100000 || !safeString(link.tag)) return false;
        const keys = ['project','site','position','instance','revision','document','tag','cell','source'];
        const a = link.anchor;
        const rule = ['revision','publicationSha256','stageId','classId','propertyId','requirementId'];
        return exactSourceFields(a,[...keys,'standard']) && keys.every(k => safeString(a[k])) && digest(a.source) &&
            exactSourceFields(a.standard,rule) && rule.every(k => safeString(a.standard[k])) && digest(a.standard.publicationSha256);
    }

    return {validSourceLink, exactSourceFields, safeString, digest};
}

async function auditMatches(file, link) {
    const packet = JSON.parse(await file.text());
    if (!sourceValidation().exactSourceFields(packet,['schema','sha256','payload']) || packet.schema !== 'edwall.audit.review.v1' ||
        packet.sha256 !== link.packet) return false;
    const bytes = new TextEncoder().encode(JSON.stringify(packet.payload));
    if (await portableDigest(bytes) !== link.packet) return false;
    const first = packet.payload.inputs?.[0], rows = packet.payload.rows;
    const row = rows?.[link.position - 1];
    return Array.isArray(rows) && rows.length <= 100000 && row && row.id === link.tag &&
        rows.filter(item => item?.id === link.tag).length === 1 &&
        Array.isArray(row.locators) && row.locators[0] === link.anchor.cell &&
        first?.sha256 === link.anchor.source;
}

// Reject concurrent saves and permission loss, including changes while the
// worker is reading the copy. No lock, database or history is written here.
async function readStableSource(state) {
    const {folder, name} = state;
    if (folder.queryPermission && await folder.queryPermission({mode:'read'}) !== 'granted') {
        throw new DOMException('', 'NotAllowedError');
    }
    for (const suffix of ['-wal','-shm','-journal','']) {
        try {
            await folder.getFileHandle(suffix ? name + suffix : portableJournalFile);
            throw Error('changed');
        } catch (e) { if (e.name !== 'NotFoundError') throw e; }
    }
    return (await folder.getFileHandle(name)).getFile();
}

function publishedSource({home, actions, instructions, language, idle, help, begin}) {
    const words = sourceMessages();
    const t = key => words[language()][key];
    const element = (tag, id = '', value = '') => {
        const node = document.createElement(tag);
        if (id) node.id = id;
        node.textContent = value;
        return node;
    };
    const view = element('section', 'sourceView');
    const heading = element('h2', 'sourceTitle');
    const prompt = element('p', 'sourcePrompt');
    const result = element('div', 'sourceResult');
    const controls = element('div', 'sourceActions');
    const project = element('button', 'sourceProject');
    const back = element('button', 'sourceBack');
    const open = element('button', 'sourceOpen');
    prompt.setAttribute('role','status');
    result.tabIndex = prompt.tabIndex = -1;
    controls.className = 'controls';
    view.hidden = true;
    view.setAttribute('aria-labelledby', heading.id);
    const style = element('style');
    style.textContent = [
        '#portable-home:has(#sourceView:not([hidden])){width:min(620px,100%)}',
        '#sourceView{overflow-wrap:anywhere}#sourceView h2{font-size:1.2rem;margin:14px 0}',
        '#sourceView h3{font-size:1rem;margin:16px 0 8px;color:var(--p-muted)}',
        '#sourceView dl{margin:0;display:grid;grid-template-columns:minmax(6em,2fr) minmax(7em,3fr);gap:6px 12px}',
        '#sourceView dt{color:var(--p-muted)}#sourceView dd{margin:0;font-weight:600}',
        '#sourceResult{padding:2px}#sourceActions{margin-top:12px}',
        '#sourceView button,#sourceOpen,#portable-support button{min-height:44px;max-width:100%;white-space:normal}',
        '#portable-support summary{min-height:44px;line-height:1.5;padding:10px 0;overflow-wrap:anywhere}',
        '#portable-home #portable-support pre{font:inherit;line-height:1.55;padding:12px;max-height:none;background:var(--p-bar);border:1px solid var(--p-border);border-radius:8px}',
        '@media print{#portable:has(#portable-support[open]) #portable-home *:not(:has(#portable-support),#portable-support,#portable-support pre){display:none!important}',
        '#portable:has(#portable-support[open]),#portable-home:has(#portable-support[open]){display:block;width:100%;padding:0;box-shadow:none;border:0;background:white;color:black}',
        '#portable-home #portable-support[open] pre{display:block;max-height:none;background:white;color:black;border:0;overflow:visible}}'
    ].join('\n');
    document.head.append(style);
    function picker(id, accept, button, onFile) {
        const input = element('input', id);
        input.type = 'file';
        input.accept = accept;
        input.hidden = true;
        home.append(input);
        button.onclick = () => input.click();
        input.onchange = () => {
            const file = input.files[0];
            input.value = '';
            if (file) onFile(file);
        };
    }
    const csv = element('button','sourceChooseDocument');
    const packet = element('button','sourceChoosePacket');
    controls.append(project, csv, packet, back);
    view.append(heading, prompt, result, controls);
    instructions.after(view);
    actions.insertBefore(open, actions.querySelector('label'));
    let current, port, timer;
    const opener = window.opener;
    const {validSourceLink: valid, safeString, digest} = sourceValidation();
    function step(key, next) {
        clearTimeout(timer);
        view.hidden = false;
        actions.hidden = instructions.hidden = true;
        heading.textContent = t('title');
        prompt.textContent = t(key) || '';
        prompt.hidden = !key;
        result.hidden = true;
        result.replaceChildren();
        for (const [button, name] of [[project,'project'],[csv,'document'],[packet,'packet']]) {
            button.textContent = t(name);
            button.hidden = button !== next;
            button.className = 'primary';
        }
        back.textContent = t(port ? 'back' : 'close');
        (next || prompt).focus();
    }

    function erase() {
        clearTimeout(timer);
        help.clear();
        current?.engine?.dispose();
        current = null;
        result.replaceChildren();
        port?.close();
        port = null;
    }
    function fail(reason, key = reason) {
        const stage = current?.stage || 'link';
        if (!['invalid','denied','wrongProject','revision','wrongDocument','wrongPacket',
            'missing','unavailable','unsupported','size'].includes(key)) key = 'unavailable';
        if (port && !current?.selected) port.postMessage({selected:false, reason});
        erase();
        step(key);
        help.show(view, stage, lang => words[lang][key]);
    }
    function leave() {
        if (view.hidden) return;
        if (port) {
            port.postMessage(current?.selected ? {back:true} : {selected:false,reason:'unavailable'});
            if (opener && !opener.closed) opener.focus();
        }
        erase();
        view.hidden = true;
        actions.hidden = instructions.hidden = false;
        open.focus();
    }
    back.onclick = leave;
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape' && !view.hidden) {
            e.preventDefault();
            leave();
        }
    });
    window.addEventListener('pagehide', leave);

    function display(data, link) {
        const a = link.anchor;
        step('');
        const info = element('dl');
        const source = element('dl');
        function pair(list, key, value) {
            if (value) list.append(element('dt','',t(key)), element('dd','',value));
        }
        pair(info,'heading',data.project + ' · ' + data.revision);
        pair(info,'published',new Date(data.published).toLocaleString(language()));
        pair(info,'stage',data.stage);
        pair(info,'rule',data.subject + ' · ' + data.attribute);
        pair(info,'owner',data.owner);
        pair(info,'state',t(data.state));
        if (data.evidencePolicy) {
            pair(info,'evidence',t(data.evidencePolicy.evidence));
            pair(info,'criticality',t(data.evidencePolicy.criticality));
        }
        pair(info,'low',data.low && [data.low,data.unit].join(' '));
        pair(info,'high',data.high && [data.high,data.unit].join(' '));
        pair(info,'source',data.source);
        pair(source,'asset',a.site + ' · ' + a.position);
        pair(source,'instance',a.instance);
        pair(source,'documentId',a.document);
        pair(source,'revisionLabel',a.revision);
        pair(source,'row',link.tag + ' · ' + a.tag);
        pair(source,'cell',a.cell);
        pair(source,'value',[data.value,data.valueUnit].join(' '));
        result.append(info,element('h3','',t('audit')),source,element('p','',t('note')));
        result.hidden = false;
        result.focus();
    }

    async function check(state) {
        if (current !== state) return;
        try {
            if (port && opener.closed) return fail('unavailable');
            const db = await readStableSource(state);
            if (current !== state) return;
            if (state.selected && state.database.lastModified === db.lastModified && state.database.size === db.size) {
                // Read the old file tokens as well. A replaced on-disk file invalidates
                // the browser snapshot, even if the replacement has the same length.
                await state.database.slice(0,1).arrayBuffer();
                await state.csv.slice(0,1).arrayBuffer();
            } else if (state.dbDigest !== await portableDigest(await db.arrayBuffer())) {
                if (current === state) fail('revision');
                return;
            } else if (state.link.anchor.source !== await portableDigest(await state.csv.arrayBuffer())) {
                if (current === state) fail('document','wrongDocument');
                return;
            }
            if (current !== state) return;
            if (!state.selected) {
                display(state.data, state.link);
                state.selected = true;
                state.stage = 'monitor';
                port?.postMessage({selected:true});
            }
            timer = setTimeout(() => check(state), 3000);
        } catch (e) {
            if (current === state) fail(e.name === 'NotAllowedError' ? 'denied' : 'revision');
        }
    }

    project.onclick = async () => {
        const state = current;
        if (!state?.verified || state.folder || project.hidden) return;
        state.stage = 'project';
        if (!window.showDirectoryPicker || location.protocol !== 'file:') return fail('unavailable','unsupported');
        try {
            const folder = await window.showDirectoryPicker({mode:'read',id:'standard-publication'});
            if (current !== state) return;
            state.folder = folder;
            const db = await readStableSource(state);
            if (current !== state) return;
            if (db.size > 128 * 1024 * 1024) return fail('unavailable','size');
            state.database = db;
            state.dbDigest = await portableDigest(await db.arrayBuffer());
            if (current === state) step('csv',csv);
        } catch (e) {
            if (current !== state || e.name === 'AbortError') return;
            if (e.name === 'NotFoundError') return fail('project','wrongProject');
            fail(e.name === 'NotAllowedError' ? 'denied' : 'revision');
        }
    };
    picker('sourceDocument','.csv',csv,async file => {
        const state = current;
        if (!state?.verified || !state.dbDigest || state.csv || csv.hidden) return;
        state.stage = 'document';
        if (file.size > 32 * 1024 * 1024) return fail('document','size');
        if (!/\.csv$/i.test(file.name)) return fail('document','wrongDocument');
        step('loading');
        try {
            state.csv = file;
            const raw = await file.arrayBuffer();
            if (current !== state) return;
            if (await portableDigest(raw) !== state.link.anchor.source) {
                if (current === state) fail('document','wrongDocument');
                return;
            }
            state.stage = 'lookup';
            const db = await readStableSource(state);
            const bytes = await db.arrayBuffer();
            if (await portableDigest(bytes) !== state.dbDigest) {
                if (current === state) fail('revision');
                return;
            }
            if (current !== state) return;
            state.engine = createPortableEngine();
            const answer = await state.engine({command:'readSource',language:language(),link:state.link,
                name:state.name,database:portableEncode(new Uint8Array(bytes)),filename:file.name,
                csv:portableEncode(new Uint8Array(raw))});
            if (current !== state) return;
            state.engine.dispose();
            state.engine = null;
            if (answer.status !== 200) return fail('revision');
            if (answer.body.reason === 'project') return fail('project','wrongProject');
            if (answer.body.reason === 'document') return fail('document','wrongDocument');
            if (answer.body.reason) return fail(answer.body.reason);
            state.data = answer.body;
            await check(state);
        } catch (e) {
            if (current === state) fail(e.name === 'NotAllowedError' ? 'denied' : 'revision');
        }
    });
    picker('sourcePacket','.json',packet,async file => {
        const state = current;
        if (!state?.link || port || state.folder || packet.hidden) return;
        state.stage = 'review';
        if (file.size > 128 * 1024 * 1024) return fail('document','size');
        try {
            step('loading');
            const match = await auditMatches(file, state.link);
            if (current !== state) return;
            if (!match) return fail('document','wrongPacket');
            state.verified = true;
            step('ready',project);
        } catch { if (current === state) fail('document','wrongPacket'); }
    });

    function receive(link) {
        if (!valid(link)) return fail('missing','invalid');
        if (!/^[a-f0-9]{32}$/.test(link.anchor.project)) return fail('project','wrongProject');
        current.link = link;
        current.name = link.anchor.project + '.soma.sqlite';
        current.verified = !!port;
        if (port) step('ready',project);
        else step('file',packet);
    }
    picker('sourceFile','.json',open,async file => {
        if (!idle() || current || !view.hidden) return;
        begin();
        const state = current = {};
        step('loading');
        if (file.size > 65536) return fail('missing','invalid');
        try {
            const link = JSON.parse(await file.text());
            if (current === state) receive(link);
        } catch { if (current === state) fail('missing','invalid'); }
    });
    function connect() {
        const nonce = /^#edwall-source=([0-9a-f]{32})$/.exec(location.hash)?.[1];
        if (!nonce || !opener || opener.closed || window.top !== window || location.protocol !== 'file:') return;
        const state = current = {};
        const {port1,port2} = new MessageChannel();
        port = port1;
        step('waiting');
        timer = setTimeout(() => fail('unavailable'),30000);
        port.onmessageerror = () => fail('unavailable');
        port.onmessage = ({data}) => {
            if (state !== current) return;
            if (data?.revoked === true) return fail('denied');
            if (state.link) return fail('unavailable');
            receive(data);
        };
        opener.postMessage({type:'edwall.source.ready.v1',nonce,receiver:'Standard'},'*',[port2]);
    }
    connect();
    return () => { open.textContent = t('open'); open.disabled = !idle(); };
}
