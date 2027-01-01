'use strict';

(() => {
    const text = {
        en: {
            title: 'EDWall-Standard', edition: 'Portable',
            open: 'Open or create a project folder', opening: 'Opening project folder…',
            close: 'Close project folder', language: 'Language', folder: 'Folder actions',
            family: 'Interface', theme: 'Theme', system: 'System', light: 'Light', dark: 'Dark',
            importHistory: 'Import Desktop history',
            importingHistory: 'Importing Desktop history…',
            historySaved: 'Desktop history imported.',
            historyError: 'Select the closed Desktop standard-editor folder containing access.sqlite.',
            historyEdits: 'Save or discard the current form edits before importing Desktop history.',
            licenses: 'Licenses and source code',
            noFolder: 'One person edits a folder at a time. Allow read and write access to save changes and lock the folder until you close it. If you decline, you can still explore a temporary sample. Its changes are lost when you close it.',
            sample: 'Try a sample without a folder', loadingSample: 'Preparing sample…',
            temporary: 'Temporary sample', closeSample: 'Close sample', sampleMenu: 'Sample actions',
            discardSample: 'Close the temporary sample and discard all changes?',
            sampleError: 'The temporary sample could not be opened.',
            sampleStopped: 'The sample stopped responding. Close it and start a new sample.',
            review: 'Review and approval in Portable are performed by the same local operator.',
            recovered: 'An interrupted save was recovered.',
            unsupported: 'Open this file directly in a current version of Microsoft Edge or Google Chrome to write to a local folder.',
            lock: 'This folder is already open for editing. Close the other Portable window and try again.',
            exclusive: 'This browser cannot lock the project folder for exclusive writing.',
            permission: 'Allow the browser to read and write to the selected project folder.',
            busy: 'Close the application using these SQLite files, then reopen the project folder.',
            discard: 'Close the project folder and discard unsaved form edits?',
            changed: 'Project files changed on disk. Close and reopen the folder to reload the current files.',
            journal: 'The folder contains an unfinished or damaged save. Keep the recovery file and reopen the folder.',
            save: 'The project could not be saved. Close and reopen the folder before working further.',
            error: 'The project folder could not be opened. Check the folder and try a trusted copy.',
            unreadable: 'The project could not be read. Close other editors and check a trusted backup.',
        },
        ru: {
            title: 'EDWall-Standard', edition: 'Portable',
            open: 'Открыть или создать папку проекта', opening: 'Открывается папка проекта…',
            close: 'Закрыть папку проекта', language: 'Язык', folder: 'Действия с папкой',
            family: 'Интерфейс', theme: 'Тема', system: 'Системная', light: 'Светлая', dark: 'Тёмная',
            importHistory: 'Перенести историю Desktop',
            importingHistory: 'Переносится история Desktop…',
            historySaved: 'История Desktop перенесена.',
            historyError: 'Закройте Desktop и выберите папку standard-editor с файлом access.sqlite.',
            historyEdits: 'Сохраните или отмените изменения в текущей форме перед переносом истории Desktop.',
            licenses: 'Лицензии и исходный код',
            noFolder: 'С папкой работает один редактор. Дайте доступ на чтение и запись для сохранения изменений. До закрытия папка будет заблокирована для других редакторов. При отказе можно открыть временный пример. Его изменения исчезнут при закрытии.',
            sample: 'Открыть пример без папки', loadingSample: 'Подготовка примера…',
            temporary: 'Временный пример', closeSample: 'Закрыть пример', sampleMenu: 'Действия с примером',
            discardSample: 'Закрыть временный пример и сбросить все изменения?',
            sampleError: 'Не удалось открыть временный пример.',
            sampleStopped: 'Пример не отвечает. Закройте его и откройте новый пример.',
            review: 'Проверку и утверждение в Portable выполняет тот же локальный пользователь.',
            recovered: 'Прерванное сохранение восстановлено.',
            unsupported: 'Откройте этот файл напрямую в актуальной версии Microsoft Edge или Google Chrome для записи в локальную папку.',
            lock: 'Папка уже открыта для редактирования. Закройте другое окно Portable и повторите.',
            exclusive: 'Этот браузер не поддерживает исключительную блокировку папки проекта.',
            permission: 'Разрешите браузеру чтение и запись в выбранной папке проекта.',
            busy: 'Закройте приложение, работающее с этими файлами SQLite, и снова откройте папку проекта.',
            discard: 'Закрыть папку проекта и сбросить несохранённые изменения в форме?',
            changed: 'Файлы проекта изменились на диске. Закройте и снова откройте папку, чтобы загрузить актуальные файлы.',
            journal: 'В папке есть незавершённое или повреждённое сохранение. Сохраните файл восстановления и снова откройте папку.',
            save: 'Не удалось сохранить проект. Закройте и снова откройте папку перед продолжением работы.',
            error: 'Не удалось открыть папку проекта. Проверьте папку и попробуйте открыть проверенную копию.',
            unreadable: 'Не удалось прочитать проект. Закройте другие редакторы и проверьте резервную копию.',
        },
    };
    // Hub options apply to this opening only. Ignore ambiguous or unknown values.
    const launch = new URLSearchParams(location.search);
    function initialPreference(name, choices, storageKey, fallback) {
        const values = launch.getAll(name);
        if (values.length === 1 && choices.includes(values[0])) return values[0];
        try { return localStorage.getItem(storageKey) || fallback; }
        catch { return fallback; }
    }
    let language = initialPreference('lang', ['en', 'ru'], 'tectum.portable.language', 'en');
    if (!Object.hasOwn(text, language)) language = 'en';
    let session = null;
    let opening = false;
    let importing = false;
    let status = '';
    let details = '';
    let activeRequest = Promise.resolve();
    let pending = 0;
    let frame;

    function enqueue(operation) {
        pending++;
        const next = activeRequest.then(operation).finally(() => { pending--; });
        activeRequest = next.catch(() => {});
        return next;
    }

    const themeKey = 'tectum.ui.theme';
    let theme = 'system';
    let pendingResume = null;
    function resolveTheme(pref) {
        if (pref === 'light' || pref === 'dark') return pref;
        try { return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'; } catch { return 'light'; }
    }
    function applyTheme(pref, remember = true) {
        const mode = (pref === 'light' || pref === 'dark' || pref === 'system') ? pref : 'system';
        theme = mode;
        document.documentElement.dataset.theme = resolveTheme(mode);
        document.documentElement.dataset.themePref = mode;
        if (remember) {
            try { localStorage.setItem(themeKey, mode); } catch { /* Optional preference only. */ }
        }
        if (frame?.contentWindow?.document?.documentElement) {
            frame.contentWindow.document.documentElement.dataset.theme = resolveTheme(mode);
        }
    }
    applyTheme(initialPreference('theme', ['light', 'dark', 'auto'], themeKey, 'system'), false);
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
        if (theme === 'system') applyTheme(theme, false);
    });
    const appearanceKey = 'edwall.interface.v1';
    function applyAppearance(value, remember = true) {
        const mode = ['eims','studio'].includes(value) ? value : 'atlas';
        document.documentElement.dataset.appearance = 'atlas'; // All families use the accessible workbench.
        document.documentElement.dataset.interface = mode;
        if (remember) {
            try { localStorage.setItem(appearanceKey, mode); } catch { /* Optional preference. */ }
        }
    }
    applyAppearance(initialPreference('ui', ['atlas', 'eims', 'studio'], appearanceKey, 'atlas'), false);
    const css = document.createElement('style');
    css.textContent = [
        ':root{color-scheme:light;font:14px "Inter","Segoe UI Variable","Segoe UI",system-ui,sans-serif;color:#142033;background:#f4f6fa;--p-surface:#fff;--p-bar:#f8fafc;--p-border:#dbe2ec;--p-muted:#55657d;--p-accent:#2563eb;--p-accent-hover:#1d4ed8;--p-warn-bg:#fff5ed;--p-warn-fg:#803011}',
        ':root[data-theme="dark"]{color-scheme:dark;color:#e5edf7;background:#0b1220;--p-surface:#111a2e;--p-bar:#0f172a;--p-border:#253349;--p-muted:#94a3b8;--p-accent:#3b82f6;--p-accent-hover:#2563eb;--p-warn-bg:#2a1d14;--p-warn-fg:#fdba74}',
        '*{box-sizing:border-box} body{margin:0;background:var(--p-surface);color:inherit}',
        '#portable{min-height:100vh;min-height:100dvh;display:grid;grid-template-columns:minmax(0,1fr);align-content:center;justify-items:center;padding:24px;background:var(--p-bar)}',
        '#portable.active{height:100dvh;min-height:0;display:grid;grid-template-rows:auto auto minmax(0,1fr);align-content:stretch;justify-items:stretch;padding:0}',
        '#portable-home{width:min(460px,100%);padding:36px;background:var(--p-surface);border:1px solid var(--p-border);border-radius:16px;box-shadow:0 16px 40px #0f172a18}',
        '#portable h1{display:flex;align-items:center;gap:12px;font-size:clamp(18px,4.8vw,24px);line-height:1.15;margin:.2rem 0 .75rem;letter-spacing:-.02em}',
        '#portable p{line-height:1.55;margin:.6rem 0 1.1rem;color:var(--p-muted)}',
        '#portable .controls{display:flex;flex-wrap:wrap;align-items:center;gap:12px}',
        '#portable button,#portable select{font:inherit;border:1px solid var(--p-border);border-radius:7px;padding:7px 12px;min-height:36px;background:var(--p-surface);color:inherit}',
        '#portable button{cursor:pointer}#portable button:hover{background:var(--p-bar)}#portable button.primary{background:var(--p-accent);color:white;border-color:var(--p-accent)}#portable button.primary:hover{background:var(--p-accent-hover);border-color:var(--p-accent-hover)}',
        ':root[data-theme="dark"] #portable button.primary{background:#1d4ed8;border-color:#3b82f6}',
        ':root[data-theme="dark"] #portable button.primary:hover{background:#2563eb;border-color:#60a5fa}',
        '#portable button:disabled{cursor:wait;opacity:.65}#portable :focus-visible{outline:2px solid var(--p-accent);outline-offset:2px}',
        '#portable label{display:flex;align-items:center;gap:8px}',
        '#portable-toolbar{display:flex;gap:8px 12px;align-items:center;flex-wrap:nowrap;justify-content:space-between;background:var(--p-bar);border-bottom:1px solid var(--p-border);padding:4px 14px;min-height:34px;font-size:12.5px}',
        '#portable-toolbar button{min-height:26px;padding:3px 10px;font-size:12px;white-space:nowrap;flex-shrink:0}',
        '#portable-toolbar strong{flex-shrink:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:220px}',
        '#portable-review{min-width:0;color:var(--p-muted);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-right:auto}',
        '@media(max-width:740px){#portable-toolbar{flex-wrap:wrap;justify-content:flex-start}#portable-review{flex:1 1 160px;white-space:normal}#portable-toolbar button{max-width:100%;white-space:normal}}',
        '#portable-status{margin:0;padding:8px 14px;color:var(--p-warn-fg);background:var(--p-warn-bg);overflow-wrap:anywhere;font-size:12.5px}',
        '#portable-home #portable-status{border-radius:8px;margin-top:14px}',
        '#portable-home h1 svg{flex:none}@media(max-width:440px){#portable-home{padding:20px}#portable{padding:12px}#portable-home h1{flex-wrap:wrap}}',
        '#portable-home details{margin-top:16px}#portable-home summary{cursor:pointer;color:var(--p-muted)}',
        '#portable-home pre{max-height:34vh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}',
        '#portable iframe{grid-row:3;border:0;width:100%;height:100%;min-height:0}',
        '#portable [hidden]{display:none!important}',
    ].join('\n');
    const atlas = document.createElement('style');
    atlas.textContent = portableAtlasCss;
    document.head.append(css, atlas);

    const wrapper = document.createElement('div');
    wrapper.id = 'portable';
    const home = document.createElement('main');
    home.id = 'portable-home';
    const title = document.createElement('h1');
    const instructions = document.createElement('p');
    const actions = document.createElement('div');
    actions.className = 'controls';
    const openButton = document.createElement('button');
    openButton.type = 'button';
    openButton.className = 'primary';
    const sampleButton = document.createElement('button');
    sampleButton.type = 'button';
    sampleButton.id = 'portable-sample';
    const languageLabel = document.createElement('label');
    const languageText = document.createElement('span');
    const languageSelect = document.createElement('select');
    languageSelect.add(new Option('English', 'en'));
    languageSelect.add(new Option('Русский', 'ru'));
    languageLabel.append(languageText, languageSelect);
    actions.append(openButton, sampleButton, languageLabel);
    function preference(id, change) {
        const label = document.createElement('label');
        const caption = document.createElement('span');
        const select = document.createElement('select');
        select.id = id;
        select.addEventListener('change', () => change(select.value));
        label.append(caption, select);
        actions.append(label);
        return (title, options, selected) => {
            caption.textContent = title;
            select.replaceChildren(...Object.entries(options).map(([key, name]) => new Option(name, key)));
            select.value = selected;
        };
    }
    const familyOption = preference('portableInterface', applyAppearance);
    const themeOption = preference('portableTheme', applyTheme);
    const notice = document.createElement('div');
    notice.id = 'portable-status';
    notice.setAttribute('role', 'status');
    const licenses = document.createElement('details');
    const licensesLabel = document.createElement('summary');
    const licensesText = document.createElement('pre');
    licensesText.textContent = document.getElementById('portable-licenses').content.textContent;
    licenses.append(licensesLabel, licensesText);
    home.append(title, instructions, actions, notice, licenses);
    const toolbar = document.createElement('div');
    toolbar.id = 'portable-toolbar';
    const folderName = document.createElement('strong');
    const review = document.createElement('span');
    review.id = 'portable-review';
    const closeButton = document.createElement('button');
    closeButton.type = 'button';
    const importButton = document.createElement('button');
    importButton.type = 'button';
    const folderToggle = document.createElement('button');
    const folderCommands = document.createElement('div');
    folderCommands.id = 'folderCommands';
    folderToggle.id = 'folderToggle';
    folderToggle.type = 'button';
    folderToggle.setAttribute('aria-controls', folderCommands.id);
    const compact = matchMedia('(max-width: 900px)');
    function folderMenu(expanded) {
        folderCommands.hidden = !expanded;
        folderToggle.setAttribute('aria-expanded', String(expanded));
    }
    folderToggle.addEventListener('click', () => folderMenu(folderCommands.hidden));
    compact.addEventListener('change', () => folderMenu(!compact.matches));
    folderMenu(!compact.matches);
    folderCommands.append(review, importButton, closeButton);
    toolbar.append(folderName, folderToggle, folderCommands);
    wrapper.append(home, toolbar);
    document.body.append(wrapper);
    const help = supportNote(() => language);
    function beginOpening() {
        help.clear();
        status = details = '';
        notice.textContent = '';
        notice.hidden = true;
    }
    function explainOpening(step, key) {
        help.show(home, step, lang => text[lang][key]);
        notice.tabIndex = -1;
        notice.focus();
    }
    const updateSource = publishedSource({home, actions, instructions, language: () => language,
        idle: () => !session && !opening, help, begin: beginOpening});

    function update() {
        updateSource();
        help.paint();
        const labels = text[language];
        document.documentElement.lang = language;
        document.title = labels.title + ' · ' + labels.edition;
        const logo = document.getElementById('product-mark').content.cloneNode(true);
        const atlasLogo = document.createElement('template');
        atlasLogo.innerHTML = '<svg class="atlasMark" viewBox="0 0 36 36" fill="currentColor" aria-hidden="true"><path d="M2 3h19v8H2zm0 11h9v8H2zm12 0h20v8H14zM2 25h19v8H2zm22 0h10v8H24z"/><path fill="var(--dim)" d="M24 3h5l5 5v3H24z"/></svg>';
        title.replaceChildren(logo, atlasLogo.content, document.createTextNode(document.title));
        instructions.textContent = labels.noFolder;
        languageText.textContent = labels.language;
        licensesLabel.textContent = labels.licenses;
        languageSelect.value = language;
        familyOption(labels.family, {atlas: 'Atlas', eims: 'EIMS', studio: 'Spatial Studio'}, document.documentElement.dataset.interface);
        themeOption(labels.theme, {system: labels.system, light: labels.light, dark: labels.dark}, theme);
        openButton.disabled = sampleButton.disabled = languageSelect.disabled = !!opening;
        openButton.textContent = opening === 'folder' ? labels.opening : labels.open;
        sampleButton.textContent = opening === 'sample' ? labels.loadingSample : labels.sample;
        toolbar.hidden = !session;
        home.hidden = !!session;
        wrapper.classList.toggle('active', !!session);
        closeButton.textContent = session?.temporary ? labels.closeSample : labels.close;
        importButton.hidden = !!session?.temporary;
        importButton.disabled = importing || !!session?.stopped;
        importButton.textContent = importing ? labels.importingHistory : labels.importHistory;
        review.textContent = labels.review;
        folderToggle.textContent = session?.temporary ? labels.sampleMenu : labels.folder;
        folderName.textContent = session?.temporary ? labels.temporary : session?.name || '';
        notice.textContent = [labels[status], details].filter(Boolean).join(' ');
        notice.hidden = !notice.textContent;
        if (session) toolbar.after(notice);
        else if (help.panel.parentNode === home) home.insertBefore(notice, help.panel);
        else home.append(notice);
    }

    function renderEditor() {
        if (frame) frame.remove();
        frame = null;
        if (session) {
            const editor = document.createElement('iframe');
            editor.title = text[language].title;
            frame = editor;
            wrapper.append(editor);
            editor.srcdoc = portableAssets[language];
        }
        update();
    }

    function changeLanguage(next, resumeState = null) {
        if (!Object.hasOwn(text, next) || language === next) return;
        language = next;
        pendingResume = resumeState || null;
        try {
            localStorage.setItem('tectum.portable.language', next);
        } catch { /* Optional preference only. */ }
        renderEditor();
    }

    function errorCode(error, fallback) {
        if (error.name === 'NotAllowedError') return 'permission';
        return ['lock', 'exclusive', 'journal', 'changed', 'busy'].includes(error.message) ? error.message : fallback;
    }

    async function choose(temporary) {
        if (opening || session) return;
        beginOpening();
        if (!temporary && (location.protocol !== 'file:' || !window.showDirectoryPicker || !window.isSecureContext)) {
            status = 'unsupported';
            update();
            explainOpening('folder', status);
            return;
        }
        opening = temporary ? 'sample' : 'folder';
        update();
        let folder;
        let engine;
        try {
            let directory;
            if (!temporary) {
                directory = await window.showDirectoryPicker({mode: 'readwrite', id: 'tectum-standard-project'});
                folder = await openPortableFolder(directory);
            }
            engine = await createPortableEngine();
            const result = await engine({command: 'open', files: folder?.files ?? [], language});
            if (result.status !== 200) {
                status = 'unreadable';
                throw Error('open');
            }
            let project = result.body?.project;
            if (temporary) {
                const demo = await engine({command: 'api', data: {op: 'demo'}, language});
                if (demo.status !== 200 || !demo.body?.id) throw Error('sampleError');
                project = demo.body.id;
            } else {
                await folder.commit(result.files);
                // The worker and the checksums retain the state, not the input snapshots.
                folder.files.length = 0;
                if (folder.recovered) status = 'recovered';
            }
            session = {name: directory?.name, folder, engine, project, temporary, showGuide: temporary, stopped: false};
        } catch (error) {
            if (engine) {
                await engine({command: 'close'}).catch(() => {});
                engine.dispose?.();
            }
            if (folder) await folder.close().catch(() => {});
            if (error.name !== 'AbortError') status = temporary ? 'sampleError' : errorCode(error, status || 'error');
        } finally {
            opening = false;
            renderEditor();
            if (status && !session) explainOpening(temporary ? 'sample' : 'folder', status);
        }
    }

    function reply(body, code) {
        return new Response(JSON.stringify(body), {status: code, headers: {'Content-Type': 'application/json'}});
    }

    async function chooseDesktopHistory() {
        const active = session;
        if (!active || active.temporary || active.stopped || importing) return;
        if (frame?.contentWindow?.hasPendingEdits?.()) {
            status = 'historyEdits';
            details = '';
            update();
            return;
        }
        status = details = '';
        importing = true;
        update();
        try {
            const directory = await window.showDirectoryPicker({mode: 'read', id: 'tectum-desktop-history'});
            if (session !== active) return;
            for await (const entry of directory.values()) {
                if (/^access\.sqlite-(journal|wal|shm)$/i.test(entry.name)) throw Error('historyError');
            }
            const file = await (await directory.getFileHandle('access.sqlite')).getFile();
            const database = portableEncode(new Uint8Array(await file.arrayBuffer()));
            const saved = await enqueue(async () => {
                if (session !== active || active.stopped) return false;
                if (frame?.contentWindow?.hasPendingEdits?.()) {
                    status = 'historyEdits';
                    return false;
                }
                const result = await active.engine({command: 'importDesktopHistory', database, language});
                if (result.status !== 200) {
                    details = result.body?.error || '';
                    if (!details) status = 'historyError';
                    return false;
                }
                try {
                    await active.folder.commit(result.files, true);
                } catch (error) {
                    status = errorCode(error, 'save');
                    active.stopped = true;
                    return false;
                }
                status = 'historySaved';
                return true;
            });
            if (saved && session === active && !frame?.contentWindow?.hasPendingEdits?.()) {
                const editor = frame.contentWindow;
                await editor.refresh(active.project).catch(error => editor.warn(error.message));
            }
        } catch (error) {
            if (error.name !== 'AbortError') status = errorCode(error, 'historyError');
        } finally {
            importing = false;
            update();
        }
    }

    function request(path, options) {
        return enqueue(async () => {
            if (!session || session.stopped) return reply({error: text[language][status || 'save']}, 409);
            if (options.method !== 'POST' || (path !== '/api' && path !== '/files')) {
                return reply({error: 'Unsupported request'}, 400);
            }
            const data = JSON.parse(options.body);
            const active = session;
            try {
                const result = await active.engine({command: 'api', data, language});
                if (!active.temporary) {
                    // These project operations update only the shared history file.
                    // Check that its associated model on disk still matches.
                    const verifyProjects = ['attach', 'detach', 'jobStart'].includes(data.op);
                    await active.folder.commit(result.files, verifyProjects);
                }
                if (result.status === 200 && data.op === 'open') active.project = result.body.id;
                if (result.binary) return new Response(portableDecode(result.body), {status: result.status});
                return reply(result.body, result.status);
            } catch (error) {
                status = active.temporary ? 'sampleStopped' : errorCode(error, 'save');
                active.stopped = true;
                update();
                return reply({error: text[language][status]}, 409);
            }
        });
    }

    function close() {
        return enqueue(async () => {
            if (!session) return;
            if (session.temporary ? !confirm(text[language].discardSample)
                : frame?.contentWindow?.hasPendingEdits?.() && !confirm(text[language].discard)) return;
            const active = session;
            session = null;
            await active.engine({command: 'close'}).catch(() => {});
            active.engine.dispose?.();
            if (active.folder) await active.folder.close().catch(() => {});
            status = details = '';
            renderEditor();
            (active.temporary ? sampleButton : openButton).focus();
        });
    }

    window.addEventListener('beforeunload', event => {
        if (pending || opening || importing || session?.temporary || frame?.contentWindow?.hasPendingEdits?.()) {
            event.preventDefault();
            event.returnValue = true;
        }
    });

    globalThis.standardPortable = {
        request, changeLanguage, close, setTheme: applyTheme, getTheme: () => theme,
        setAppearance: applyAppearance, getAppearance: () => document.documentElement.dataset.interface,
        send3D(editor, data, fresh, report) {
            const owner = session;
            const current = () => owner && session === owner && !owner.stopped &&
                frame?.contentWindow === editor && owner.project === data.project && fresh();
            return open3DTransfer(data, async () => {
                const response = await request('/api', {method: 'POST', body: JSON.stringify({
                    op: 'export', format: 'XLSX', project: data.project, revision: data.revision,
                    destination: 'EDWall-3D', schemaVersion: '1.1.0',
                })});
                if (!response.ok) throw Error('XLSX');
                return response.arrayBuffer();
            }, current, report);
        },
        attach(editor) {
            if (!session || frame?.contentWindow !== editor) return;
            editor.document.documentElement.dataset.theme = resolveTheme(theme);
            editor.document.documentElement.dataset.appearance = document.documentElement.dataset.appearance;
            editor.document.documentElement.dataset.interface = document.documentElement.dataset.interface;
            editor.document.getElementById('login').hidden = true;
            editor.document.getElementById('exit').style.display = 'none';
            const resume = pendingResume;
            pendingResume = null;
            const owner = session;
            editor.refresh(resume?.project || owner.project)
                .then(() => {
                    if (session !== owner || frame?.contentWindow !== editor) return;
                    if (resume?.view) editor.resumePortableView?.(resume);
                    else if (owner.showGuide) {
                        owner.showGuide = false;
                        editor.startSampleGuide();
                    }
                })
                .catch(error => editor.warn(error.message));
        },
    };
    openButton.addEventListener('click', () => choose(false));
    sampleButton.addEventListener('click', () => choose(true));
    importButton.addEventListener('click', chooseDesktopHistory);
    closeButton.addEventListener('click', close);
    languageSelect.addEventListener('change', () => changeLanguage(languageSelect.value));
    update();
})();
