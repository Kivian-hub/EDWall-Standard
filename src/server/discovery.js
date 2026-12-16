'use strict';
const discovery=(()=>{
    const panel=el('discovery'), strip=el('opened'), catalogue=el('catalogue');
    const names={standard:'Стандарт',classes:'Классы',attributes:'Атрибуты',rules:'Маски',blocks:'Блоки',
        profiles:'Профили',...groups};
    const status={derived:'Унаследовано',modified:'Изменено',added:'Добавлено',deleted:'Удалено'};
    const severity={error:'Ошибка',warning:'Предупреждение',suggestion:'Предложение',hint:'Подсказка'};
    const tools={catalogue:'Каталог',browse:'Обзор',find:'Поиск',issues:'Проверка',stars:'Избранное',help:'Справка'};
    const icons={catalogue:'M3 6h7l2 2h9v12H3Z M3 10h18',browse:'M3 4h7v5H3Z M14 15h7v5h-7Z M6 9v8h8',
        find:'M16 16l5 5 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
        issues:'M4 4h16v16H4Z M8 12l3 3 5-6',stars:'M12 3l3 6 6 1-4.5 4.5 1 6-5.5-3-5.5 3 1-6L3 10l6-1Z',
        help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 5 2l-2 2v1 M12 17v.1'};
    const action=(label,op,k='',style='')=>'<button type="button" class="'+style+'" data-do="'+op+'" data-id="'+esc(k)+'">'+esc(label)+'</button>';
    el('rail').innerHTML=entries(tools).map(([id,label])=>'<button data-do="tool" data-id="'+id+'" aria-label="'+label+'" title="'+label+'"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[id]+'"/></svg><span>'+label+'</span></button>').join('');
    let graph,mode='',active='',list='',favs,worker,deadline,results=[],issueRows=null,origin='',lastProject;
    let starsOnly=false,pinned=false;
    let lastMode='',lastPage=0,query={},issueLevel='',tabs=new Map(),dirty=new Map(),panelPage=0;
    const currentSet=()=>favs?.lists[list]||[];
    function clear(){
        stop();
        remember();
        graph=null;
        for(const element of [panel,strip,catalogue]){element.replaceChildren();element.hidden=true;}
        el('favTop').hidden=true;
        issueRows=null;favs=null;results=[];mode=active=origin='';panelPage=0;
        dirty.clear();
    }
    function init(){
        const snapshot=current;
        if(lastProject!==current.id){
            starsOnly=false;tabs.clear();query={};list='';issueLevel='';lastProject=current.id;
        }
        graph=dependencies(current);
        if(pinned)catalogueView();
        show('');
        for(const key of tabs.keys())if(!graph.nodes.has(key))tabs.delete(key);
        sync();
        api({op:'favourites',project:current.id}).then(value=>{
            if(snapshot!==current)return;
            favs=value;
            if(!Object.hasOwn(favs.lists,list))list=Object.keys(favs.lists)[0];
            updateCount();
            if(mode==='stars')show(mode,true);
            if(starsOnly&&el('nodes')){drawTree();mark();}
        }).catch(e=>{if(snapshot===current)warn(e.message);});
    }
    function updateCount(){
        el('favTop').hidden=false;
        el('favTop').textContent='★ '+list+' ('+currentSet().length+')';
        drawTabs();
    }
    function remember(){
        if(!graph||!active||!current)return;
        const prev=tabs.get(active);
        if(prev)Object.assign(prev,{filter,search,tab,scroll:el('canvas').scrollTop,tree:el('nodes')?.scrollTop||0,attr:el('attribute').value});
    }
    function sync(){
        if(!graph)return;
        active=page==='classes'&&selected?'classes/'+selected:page==='attributes'&&el('attribute').value?'attributes/'+el('attribute').value:'';
        if(active&&!tabs.has(active))tabs.set(active,{filter,search,tab,attr:el('attribute').value});
        drawTabs();
        mark();
        attribute();
        el('tree').hidden=!!mode||!['classes','matrix','tags','documents','relations'].includes(page);
        if(page==='classes'&&selected){
            const row=el('canvas').querySelector('.line');
            if(row&&!row.querySelector('[data-do=uses]'))row.insertAdjacentHTML('beforeend',action('Связи и применения','uses',active,'link'));
        }
    }
    function drawTabs(){
        strip.hidden=!tabs.size;
        strip.innerHTML=Array.from(tabs.keys(),k=>{
            const n=graph.nodes.get(k);
            return '<div class="docTab '+(k===active?'picked':'')+'">'+action((({tag:'Позиция',equipment:'Оборудование',document:'Документ'})[n.role]||'Атрибут')+' · '+n.title,'tab',k)+
                '<button data-do="close" data-id="'+esc(k)+'" aria-label="Закрыть '+esc(n.title)+'">×</button></div>';
        }).join('')+(active?star(active):'');
        const picked=strip.querySelector('.picked');
        if(picked&&picked.offsetLeft+picked.offsetWidth>strip.scrollLeft+strip.clientWidth)
            strip.scrollLeft=picked.offsetLeft;
    }
    function attribute(){
        if(!graph||!current)return;
        const key=el('attribute').value,n=graph.nodes.get('attributes/'+key);
        el('fields').dataset.state=n?.status||'';
        el('origin').title=status[n?.status]||'';
        if(n&&dirty.has(key))for(const [field,value] of entries(dirty.get(key)))el(field).value=value;
        if(page==='attributes'&&n&&active!==n.uid){active=n.uid;tabs.set(active,{search,filter,tab,attr:key});drawTabs();}
        decorate(el('origin'),n);
    }
    el('fields').addEventListener('input',()=>{
        const k=el('attribute').value;
        if(k)dirty.set(k,Object.fromEntries(['name','definition','length','example'].map(id=>[id,el(id).value])));
    });
    function decorate(element,n){
        const rows=n?[...n.issues,...n.below]:[];
        element.classList.toggle('noted',!!rows.length);
        if(rows.length){
            element.dataset.note=(n.issues.length?'Прямые · '+n.issues.length+' ':'')+(n.below.length?'Дочерние · '+n.below.length:'');
            element.title=element.dataset.note+'\n'+rows.slice(0,3).map(r=>severity[r.severity]+' · '+r.message).join('\n');
            element.dataset.severity=rows.some(r=>r.severity==='error')?'error':rows[0].severity;
        }else if(element.dataset.severity){
            delete element.dataset.note;delete element.dataset.severity;element.removeAttribute('title');
        }
    }
    function mark(){
        if(!graph)return;
        for(const th of document.querySelectorAll('.grid thead th')){
            if(!th.closest('.byClass')&&th.closest('thead').rows.length===1){
                th.draggable=true;
                th.tabIndex=0;
                th.title='Сортировка · перетащите для перестановки · правой кнопкой выберите столбцы';
            }
        }
        for(const b of document.querySelectorAll('#nodes [data-act=pickClass],#canvas [data-act=focus],#opened [data-do=tab]')){
            const n=graph.nodes.get(b.dataset.id||(b.dataset.act==='focus'?'attributes/':'classes/')+b.dataset.key);
            decorate(b,n);
            if(n?.status)b.dataset.state=n.status;
            if(n?.ancestor)b.dataset.ancestor='yes';
            if(n&&b.dataset.act==='pickClass'&&currentSet().includes(n.uid))b.dataset.star='yes';
        }
    }
    function star(k){
        return favs?action(currentSet().includes(k)?'★':'☆','star',k,'star') :'';
    }
    function token(n,extra=''){
        if(!n)return '';
        return '<div class="result" data-state="'+esc(n.status)+'"><div class="line">'+
            action(n.title,'jump',n.uid,'link')+star(n.uid)+'</div><small>'+
            esc([n.code,roleNames[n.role]||names[n.group],status[n.status],extra].filter(Boolean).join(' · '))+
            '</small>'+(n.ancestor?action('Изменён предок · '+graph.nodes.get(n.ancestor).title,'jump',n.ancestor,'link'):'')+action('Где используется · '+n.links.length,'uses',n.uid,'link')+'</div>';
    }
    function sliced(items,row){
        const start=panelPage*40;
        return items.length?'<div class="line"><strong>Найдено · '+items.length+'</strong>'+
            (start?action('←','prev'):'')+(start+40<items.length?action('→','next'):'')+'</div>'+
            items.slice(start,start+40).map(row).join(''):empty('Нет записей');
    }
    function resultsView(){
        const box=el('hits');
        if(box)box.innerHTML=sliced(results,k=>token(graph.nodes.get(k)));
    }
    function stop(){
        clearTimeout(deadline);
        worker?.terminate();worker=null;
    }
    function searchNow(){
        stop();panelPage=0;
        const f=el('searchAll');
        query=Object.fromEntries(new FormData(f));
        const rows=[];
        for(const [uid,n] of graph.nodes){
            if(query.kind&&query.kind!==n.group&&query.kind!==n.role)continue;
            if(query.change&&query.change!==n.status&&!n[query.change])continue;
            if(query.direct&&!n.issues.length)continue;
            if(query.below&&!n.below.length)continue;
            if(query.star&&!currentSet().includes(uid))continue;
            if(query.severity&&!n.issues.some(i=>i.severity===query.severity)&&
                !(query.children&&n.below.some(i=>i.severity===query.severity)))continue;
            const parts={id:[n.key,n.code],title:[n.title],detail:[n.detail],source:[n.source],
                links:n.links.map(l=>graph.nodes.get(l.target).title)};
            rows.push([uid,(parts[query.field]||Object.values(parts).flat()).join(' ')]);
        }
        const keys=new Set(rows.map(r=>r[0]));
        el('hits').textContent='Поиск…';
        worker=new Worker('/search.js');
        const failure=msg=>{stop();if(el('hits'))el('hits').textContent=msg;};
        worker.onerror=()=>failure('Не удалось выполнить поиск.');
        worker.onmessage=({data})=>{
            if(data.error)return failure(data.error);
            stop();
            const matches=new Set(data.result);
            results=Array.from(graph.nodes.keys()).filter(k=>keys.has(k)&&(query.invert?!matches.has(k):matches.has(k)));
            resultsView();
        };
        deadline=setTimeout(()=>failure('Превышено время поиска. Упростите выражение.'),1200);
        worker.postMessage({rows,needle:query.q,regex:query.regex,sensitive:query.sensitive});
    }
    function form(){
        const check=(k,label)=>'<label><input type="checkbox" name="'+k+'" '+(query[k]?'checked':'')+'>'+label+'</label>';
        const select=(k,all,items)=>'<select aria-label="'+all+'" name="'+k+'">'+options({'':all,...items},query[k])+'</select>';
        return '<form id="searchAll"><div class="line"><input type="search" name="q" maxlength="256" placeholder="Название, код или текст" aria-label="Искать в модели" value="'+esc(query.q)+'"><button class="primary">Найти</button></div>'+
            select('kind','Все типы',{...names,...roleNames})+'<details '+(query.field||query.regex||query.severity?'open':'')+
            '><summary>Условия поиска</summary>'+select('field','Все поля',{id:'Код и ID',title:'Название',detail:'Определение и перевод',source:'Источник',links:'Связи'})+
            select('change','Любое изменение',{...status,ancestor:'Изменён предок',descendant:'Изменён потомок'})+
            (issueRows?select('severity','Все замечания',severity)+check('children','Включить дочерние')+check('direct','Есть прямые замечания')+check('below','Есть дочерние замечания'):hint('Фильтр замечаний доступен после проверки.'))+
            check('star','В активном избранном')+check('sensitive','Учитывать регистр')+check('regex','Регулярное выражение')+check('invert','Инвертировать выборку')+'</details></form><div id="hits"></div>';
    }
    function uses(){
        const n=graph.nodes.get(origin);
        if(!n)return '';
        return action('← Назад','return')+heading(n.title)+hint([n.code,n.source,current.revision].filter(Boolean).join(' · '))+
            sliced(n.links,l=>token(graph.nodes.get(l.target),[l.reason,M.stages[l.stage],l.owner&&'Источник · '+titleOf(l.owner)].filter(Boolean).join(' · ')));
    }
    function issues(){
        const rows=issueRows||[];
        return (current.reference?hint('Эталон доступен только для чтения. Проверяйте требования в проекте.'):
            action(issueRows?'Проверить снова':'Запустить проверку','check','','primary'))+
            (issueRows?action('Сбросить','clear')+pick('level','Уровень замечания',{'':'Все уровни',...severity},issueLevel)+
            sliced(rows.filter(i=>!issueLevel||i.severity===issueLevel),i=>{
                const n=graph.nodes.get(i.group+'/'+i.key);
                return '<div class="result" data-severity="'+i.severity+'"><strong>'+severity[i.severity]+'</strong><p>'+esc(i.message)+'</p>'+
                    (i.obj?action(titleOf(i.obj),'jump','classes/'+i.obj,'link'):'')+
                    (n?action('Открыть · '+n.title,'jump',n.uid,'link'):'')+
                    (i.field==='values'&&editable()?action('Сверить с CFIHOS','resolve','','link'):'')+'</div>';
            }):'');
    }
    async function check(){
        const snapshot=current;
        const data=await api({op:'diagnose',project:snapshot.id,generation:snapshot.generation});
        if(snapshot!==current)return;
        issueRows=data.issues;issueLevel='';panelPage=0;
        graph.annotate(issueRows);mark();attribute();
        const errors=issueRows.filter(i=>i.severity==='error');
        warn(errors.length?'Ошибок · '+errors.length+' — '+errors[0].message:'');
        if(!errors.length)notify('Ссылки, маски и профили проверены');
        show('issues');
    }
    function stars(){
        if(!favs)return hint('Загрузка…');
        return pick('favList','Текущий список',Object.fromEntries(Object.keys(favs.lists).map(k=>[k,k])),list)+
            '<div class="line">'+['Создать','Копия','Имя','Очистить','Удалить'].map((v,i)=>action(v,'list',String(i))).join('')+'</div>'+
            (selected?action('Добавить ветвь','branch')+action('Исключить ветвь','unbranch'):'')+
            action(starsOnly?'Показать всё дерево':'Только избранное в дереве','starsTree')+
            [...new Set(currentSet().map(k=>k.split('/')[0]))].map(g=>action('Убрать группу · '+(names[g]||g),'ungroup',g)).join('')+
            sliced(currentSet(),k=>token(graph.nodes.get(k))||action('Убрать недоступную запись','star',k));
    }
    async function modify(op,key){
        if(!favs)return;
        const snapshot=current,lists=structuredClone(favs.lists),items=new Set(lists[list]);
        let next=list;
        if(op==='list'){
            if(+key<3){
                next=prompt('Название списка',key==='2'?list:'')?.trim();
                if(!next||next===list)return;
                if(Object.hasOwn(lists,next)||['__proto__','constructor','prototype'].includes(next))
                    throw Error('Выберите другое название.');
                lists[next]=key==='0'?[]:lists[list];
                if(key==='2')delete lists[list];
            }else{
                if(!confirm(key==='3'?'Очистить текущий список?':'Удалить текущий список?'))return;
                if(key==='3')lists[list]=[];
                else{delete lists[list];next=Object.keys(lists)[0];}
            }
        }else{
            if(op==='ungroup'){
                for(const item of items)if(item.startsWith(key+'/'))items.delete(item);
            }else if(op==='star'){if(items.has(key))items.delete(key);else items.add(key);}
            else{
                const visit=k=>{
                    const uid='classes/'+k;
                    if(op==='branch')items.add(uid);else items.delete(uid);
                    for(const child of graph.children.get(k)||[])visit(child);
                };
                visit(selected);
            }
            lists[list]=Array.from(items);
        }
        const data=await api({op:'favourites',project:snapshot.id,version:favs.version,lists:JSON.stringify(lists)});
        if(current!==snapshot)return;
        favs=data;list=next;updateCount();if(el('nodes')){drawTree();mark();}
        if(mode)show(mode,true);
    }
    function show(next,keep=false){
        stop();mode=next;if(!keep)panelPage=0;
        el('tree').hidden=!!mode||!['classes','matrix','tags','documents','relations'].includes(page);
        for(const b of el('rail').children)b.setAttribute('aria-pressed',String(b.dataset.id===(mode||'browse')));
        panel.hidden=!mode;
        if(!mode)return;
        const title=tools[mode]||'Где используется';
        const scroll=keep?panel.scrollTop:0;
        panel.innerHTML='<div class="line"><h2>'+title+'</h2>'+action('×','hide')+'</div>'+
            ({find:form,issues,stars,uses,help:()=>heading('Soma')+hint('Выберите класс в дереве. Звезда сохраняет ссылку в личном списке. «Связи и применения» показывает источник, стадию и соседние объекты.')+
                entries(status).map(([k,v])=>'<p class="result" data-state="'+k+'">'+v+'</p>').join('')+
                hint('Пунктир — только чтение. Волнистая линия — замечание к объекту или его связям. Нажмите «Проверка», чтобы увидеть причины.')+
                hint('Щелчок по заголовку таблицы меняет сортировку. Правой кнопкой выберите колонки.')})[mode]();
        if(mode==='find'){el('searchAll').onsubmit=e=>{e.preventDefault();searchNow();};resultsView();if(!keep)el('searchAll').elements.q.focus();}
        if(el('favList'))el('favList').onchange=e=>{list=e.target.value;updateCount();if(el('nodes')){drawTree();mark();}show(mode);};
        if(el('level'))el('level').onchange=e=>{issueLevel=e.target.value;show(mode);};
        panel.scrollTop=scroll;
    }
    function catalogueView(){
        catalogue.hidden=!catalogue.hidden;
        if(catalogue.hidden)return;
        catalogue.innerHTML='<div class="line"><h2>Каталог</h2>'+action('×','tool','catalogue')+'</div>'+action(pinned?'Открепить':'Закрепить','pin');
        run(()=>management.catalogue(catalogue))();
    }
    async function jump(k,restore=false){
        const n=graph.nodes.get(k);
        if(!n)return;
        if(n.status==='deleted'){page='revision';render();return;}
        remember();
        const saved=restore?tabs.get(k):null;
        filter=saved?.filter||'';tab=saved?.tab||'properties';search=saved?.search||'';
        onlyIssues=false;visible=120;propertyTrail=[];pathBack=[];limits={};offset=0;
        if(n.group==='classes'){
            page='classes';selected=n.key;
            if(saved?.attr)el('attribute').value=saved.attr;
        }else if(n.group==='attributes'){
            page='attributes';search=saved?.search??n.code;
            el('attribute').value=n.key;showAttribute();
        }else if(n.group==='standard')page=current.reference?'classes':'profiles';
        else if(n.group in groups){
            if(current.reference)return notify(n.title);
            page='terms';dictionary=n.group;
        }else{
            const op={rules:'rule',blocks:'block',profiles:'profile'}[n.group];
            if(op)return openForm(op,n.key);
            return;
        }
        render();
        el('canvas').scrollTop=saved?.scroll||0;
        if(saved&&el('nodes'))el('nodes').scrollTop=saved.tree||0;
        if(innerWidth<1100)el('canvas').scrollIntoView({block:'start'});
    }
    async function dispatch(b){
        const {do:op,id:k}=b.dataset;
        if(op==='tool'){
            if(k==='catalogue')catalogueView();
            else show(k==='browse'||mode===k?'':k);
        }
        if(op==='project'){el('projects').value=k;resetStudio();await refresh();}
        if(op==='hide')show('');
        if(op==='jump'||op==='tab')await jump(k,op==='tab');
        if(op==='close'){
            if(active===k&&tabs.size===1){
                tabs.clear();active='';drawTabs();
                for(const id of ['canvas','inspector','historyPanel','exchange'])el(id).hidden=true;
                show('find');return;
            }
            tabs.delete(k);
            if(active===k)await jump(Array.from(tabs.keys()).at(-1),true);
            drawTabs();
        }
        if(op==='uses'){
            if(mode!=='uses'){lastMode=mode;lastPage=panelPage;}
            origin=k;show('uses');
        }
        if(op==='return'){panelPage=lastPage;show(lastMode,true);}
        if(op==='next'||op==='prev'){panelPage+=op==='next'?1:-1;show(mode,true);panel.scrollTop=0;}
        if(op==='check')await check();
        if(op==='clear'){issueRows=null;graph.annotate([]);mark();attribute();warn('');show('issues');}
        if(op==='resolve')await openForm('resolve');
        if(op==='pin'){pinned=!pinned;b.textContent=pinned?'Открепить':'Закрепить';}
        if(op==='starsTree'){starsOnly=!starsOnly;page='classes';show('');render();}
        if(['list','ungroup','branch','unbranch','star'].includes(op))await modify(op,k);
    }
    document.addEventListener('click',e=>{
        const b=e.target.closest('[data-do]');
        if(b&&graph)run(()=>dispatch(b))();
    });
    el('favTop').onclick=()=>show('stars');
    el('uses').onclick=()=>dispatch({dataset:{do:'uses',id:'attributes/'+el('attribute').value}});
    return {treeFilter:()=>starsOnly?new Set(currentSet()):null,init,clear,sync,remember,mark,attribute,check,browse:()=>show('')};
})();

// Common grid operations. Existing matrix headers are structural and keep their own ordering.
const originalRows=new WeakMap();
function plainHeader(e){
    const th=e.target.closest('th');
    return th&&!th.closest('.byClass')&&th.closest('thead')?.rows.length===1?th:null;
}
document.addEventListener('click',e=>{
    const th=plainHeader(e);
    if(!th)return;
    const table=th.closest('table'),body=table.tBodies[0];
    if(!body)return;
    if(!originalRows.has(body))originalRows.set(body,[...body.rows]);
    const order=({ascending:'descending',descending:''})[th.ariaSort]??'ascending';
    for(const h of th.parentNode.cells)h.removeAttribute('aria-sort');
    const rows=[...originalRows.get(body)];
    if(order){
        th.ariaSort=order;
        const collator=new Intl.Collator('ru',{numeric:true});
        rows.sort((a,b)=>collator.compare(a.cells[th.cellIndex].textContent,b.cells[th.cellIndex].textContent)*
            (order==='ascending'?1:-1));
    }
    body.append(...rows);
});
let movingColumn;
document.addEventListener('dragstart',e=>{
    movingColumn=plainHeader(e);
    if(movingColumn)e.dataTransfer.setData('text/plain',movingColumn.textContent);
});
document.addEventListener('dragover',e=>{
    const target=plainHeader(e);
    if(target&&movingColumn?.parentNode===target.parentNode)e.preventDefault();
});
document.addEventListener('drop',e=>{
    const target=plainHeader(e);
    if(!target||movingColumn?.parentNode!==target.parentNode)return;
    e.preventDefault();
    const from=movingColumn.cellIndex,to=target.cellIndex;
    if(from!==to)for(const row of target.closest('table').rows){
        const cell=row.cells[from],anchor=row.cells[to];
        if(cell&&anchor)from<to?anchor.after(cell):anchor.before(cell);
    }
});
document.addEventListener('dragend',()=>{movingColumn=null;});
document.addEventListener('keydown',e=>{
    const h=plainHeader(e);
    if(!h)return;
    if(e.key==='Enter'||e.key===' '){e.preventDefault();h.click();}
    if(e.shiftKey&&e.key==='F10'){
        e.preventDefault();h.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true}));
    }
});
document.addEventListener('contextmenu',e=>{
    const th=plainHeader(e);
    if(!th)return;
    e.preventDefault();
    const table=th.closest('table');
    const box=document.createElement('dialog');
    box.innerHTML='<h2>Столбцы</h2>';
    document.body.append(box);
    for(const h of [...th.parentNode.cells]){
        const label=document.createElement('label'),input=document.createElement('input');
        input.type='checkbox';input.checked=!h.hidden;
        label.append(input,h.textContent||'Действия');box.append(label);
        input.onchange=()=>{
            if(!box.querySelector('input:checked')){input.checked=true;return;}
            for(const row of table.rows)row.cells[h.cellIndex].hidden=!input.checked;
        };
    }
    const ok=document.createElement('button');ok.textContent='Готово';ok.onclick=()=>box.close();
    box.append(ok);box.onclose=()=>box.remove();box.showModal();
});

// View a local exchange package without creating a server-side project.
el('viewFile').onclick=()=>{
    const dialog=el('viewer');
    dialog.innerHTML='<div class="line"><h1 id="viewerTitle">Просмотр стандарта</h1><button id="closeViewer">Закрыть</button></div>'+
        '<button id="ismWizard">Очередь ISM · Excel и CSV</button>'+
        hint('Одна книга Excel (.xlsx) или все 22 файла CSV комплекта Soma 1.0.0. До сохранения копии данные не попадают в каталог.')+
        '<input type="file" id="fileInput" multiple accept=".xlsx,.csv"><p id="fileError" role="alert"></p><section id="filePreview"></section>';
    dialog.showModal();
    el('ismWizard').onclick=()=>ismWizard(dialog);
    const input=el('fileInput'),area=el('filePreview'),error=el('fileError');
    el('closeViewer').onclick=()=>dialog.close();
    const encode=file=>new Promise((resolve,reject)=>{
        const reader=new FileReader();
        reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});
        reader.onerror=()=>reject(Error('Не удалось прочитать файл.'));
        reader.readAsDataURL(file);
    });
    dialog.onclose=()=>{input.onchange=null;dialog.replaceChildren();};
    input.onchange=async()=>{
        const selection=[...input.files];
        area.replaceChildren();error.textContent='';
        if(!selection.length)return;
        input.disabled=true;
        try{
            if(selection.reduce((n,f)=>n+f.size,0)>47*1024*1024)throw Error('Выберите комплект до 47 МиБ.');
            error.textContent='Проверка описи и связей…';
            const files=JSON.stringify(await Promise.all(selection.map(encode)));
            const {tables,refs,fingerprint}=await api({op:'viewFile',files},'/files');
            if(!dialog.open||!input.isConnected)return;
            error.textContent='';
            const head=tables.Manifest[0],history=[];
            area.innerHTML=heading(head.profile+' · '+head.revision)+
                '<div class="line"><button id="prevTable">← Назад</button>'+
                pick('fileTable','Таблица пакета',Object.fromEntries(entries(tables).map(([k,v])=>[k,(groupNames[k.toLowerCase()]||k)+' · '+v.length])),'Classes')+
                '<input type="search" id="fileQuery" placeholder="Код, имя или значение"></div>'+
                '<div id="fileRows"></div>'+(canCreate?'<details id="saveCopy"><summary>Создать проект из действующих требований</summary>'+
                    hint('Новый черновик получит действующие значения, связи, маски и выбранный профиль. История согласований, уровни основы и права исходного проекта останутся в исходной системе. Унаследованные ячейки станут явными.')+
                    '<div class="line"><input id="copyTitle" placeholder="Название нового проекта"><button class="primary" id="copyFile">Сохранить копию</button></div></details>':'');
            const table=el('fileTable'),q=el('fileQuery'),box=el('fileRows');
            let offset=0,target=null;
            function draw(){
                const name=table.value;
                const rows=tables[name].filter(row=>target?row[target.field]===target.value:
                    Object.values(row).some(v=>String(v??'').toLowerCase().includes(q.value.toLowerCase())));
                const fields=Object.keys(rows[0]||{}).filter(f=>f!=='package_id');
                el('prevTable').disabled=!history.length;
                const refsForRow=[];
                const body=rows.slice(offset,offset+40).map(row=>fields.map(f=>{
                    const val=row[f];
                    const to=refs[name][f]||(f==='target_id'&&row.target_table?row.target_table+'.id':null);
                    if(to&&val!=null){
                        const [table,field]=to.split('.');
                        const index=refsForRow.push({table,field,value:val})-1;
                        return '<button class="link" data-ref="'+index+'">'+esc(val)+'</button>';
                    }
                    return val===null?'—':esc(val);
                }));
                box.innerHTML='<div class="line"><button id="filePrev">←</button><span>'+
                    (rows.length?offset+1:0)+'–'+Math.min(offset+40,rows.length)+' из '+rows.length+
                    '</span><button id="fileNext">→</button></div>'+tableView(fields,body);
                el('filePrev').disabled=!offset;el('fileNext').disabled=offset+40>=rows.length;
                el('filePrev').onclick=()=>{offset-=40;draw();};el('fileNext').onclick=()=>{offset+=40;draw();};
                box.querySelectorAll('[data-ref]').forEach(b=>b.onclick=()=>{
                    history.push({table:table.value,q:q.value,offset,target});
                    target=refsForRow[b.dataset.ref];table.value=target.table;q.value='';offset=0;draw();
                });
            }
            el('prevTable').onclick=()=>{
                const state=history.pop();target=state.target;table.value=state.table;q.value=state.q;offset=state.offset;draw();
            };
            table.onchange=()=>{q.value='';target=null;offset=0;draw();};
            q.oninput=()=>{target=null;offset=0;draw();};
            draw();
            if(canCreate)el('copyFile').onclick=async event=>{
                const button=event.target;
                button.disabled=true;input.disabled=true;
                try{
                    const name=el('copyTitle').value.trim();
                    if(!name)throw Error('Введите название проекта.');
                    const result=await api({op:'copyFile',files,fingerprint,name,code:''},'/files');
                    dialog.close();resetStudio();await refresh(result.id);
                }catch(e){error.textContent=e.message;}
                finally{button.disabled=false;input.disabled=false;}
            };
        }catch(e){error.textContent=e.message;}
        finally{input.disabled=false;}
    };
};

function ismWizard(dialog){
    const p=current, queue=[];
    const modes={new:'Новый стандарт'};
    if(p&&!p.reference&&p.role!=='reviewer'){
        if(canCreate)modes.copy='В копию текущего проекта';
        if(p.lock&&editable())modes.active='В мой набор правок';
    }
    dialog.innerHTML='<div class="line"><h1>Импорт определений ISM</h1><button id="dismiss">Закрыть</button></div>'+
        hint('Добавляйте источники по порядку. Поздние значения заменяют ранние. Для изменения текущего стандарта сначала возьмите его в работу.')+
        hint('Предварительная поддержка. Данные сохраняются в разделе «Определения ISM». Они пока не заменяют требования карточек Soma. Выгрузка 1.0.0 не поддерживает этот раздел.')+
        '<input id="queueInput" type="file" multiple accept=".csv,.xlsx"><div id="queue"></div>'+
        pair(pick('applyTo','Назначение',modes,'new'),'<label id="importName">Название проекта<input id="newTitle" value="Импорт ISM"></label>')+
        '<div class="line"><button id="previewQueue" class="primary">Проверить очередь</button><button id="applyQueue" hidden>Применить всю очередь</button></div>'+
        '<p id="queueError" role="alert"></p><div id="queueReport"></div>';
    el('dismiss').onclick=()=>dialog.close();
    let request,version=0;
    const input=el('queueInput'), apply=el('applyQueue'), preview=el('previewQueue'), report=el('queueReport'),
        error=el('queueError'), target=el('applyTo');
    function renderQueue(){
        version++;request=null;apply.hidden=true;report.replaceChildren();error.textContent='';
        el('importName').hidden=target.value==='active'||!canCreate;
        preview.disabled=!queue.length;
        el('queue').innerHTML=queue.map((f,i)=>'<div class="line"><strong>'+esc((i+1)+' · '+f.name)+'</strong>'+
            (i?'<button data-up="'+i+'">↑ Выше</button>':'')+'<button data-remove="'+i+'">Убрать</button></div>').join('');
    }
    renderQueue();
    input.onchange=()=>{queue.push(...input.files);input.value='';renderQueue();};
    target.onchange=renderQueue;
    el('queue').onclick=e=>{
        const {up,remove}=e.target.dataset;
        if(up)queue.splice(up-1,0,...queue.splice(+up,1));
        if(remove)queue.splice(+remove,1);
        renderQueue();
    };
    const encode=file=>new Promise((resolve,reject)=>{
        const reader=new FileReader();
        reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});
        reader.onerror=()=>reject(Error('Не удалось прочитать '+file.name));
        reader.readAsDataURL(file);
    });
    preview.onclick=async()=>{
        renderQueue();
        const v=version;
        try{
            if(queue.reduce((n,f)=>n+f.size,0)>47*1024*1024)throw Error('Выберите до 47 МиБ.');
            error.textContent='Проверка…';
            const data={mode:target.value,files:JSON.stringify(await Promise.all(queue.map(encode))),
                        project:p?.id,generation:p?.generation,started:p?.lock?.started};
            const result=await api({...data,op:'ismPreview'},'/files');
            if(v!==version||!report.isConnected)return;
            error.textContent=result.errors.join(' · ');
            const kinds={add:'Добавить',update:'Изменить',delete:'Удалить',skip:'Пропустить',clear:'Очистить'};
            report.innerHTML=heading('Записей · '+result.total)+hint(entries(result.counts).map(([k,n])=>kinds[k]+' · '+n).join(' / '))+
                result.warnings.map(hint).join('')+(result.total>result.rows.length?hint('Показаны первые 2000 обработанных записей.'):'')+
                tableView(['Источник · лист · запись','Ключ','Действие','Поле','Было','Будет'],
                result.rows.flatMap(r=>Object.keys(r.kind==='delete'?r.before:r.columns).map(k=>
                    [r.source+' · '+r.sheet+' · '+r.row,r.key.join(' / '),kinds[r.kind],k,r.before[k],r.after[k]].map(esc))));
            request={...data,fingerprint:result.fingerprint};
            apply.hidden=!!result.errors.length||(!canCreate&&data.mode!=='active');
        }catch(e){if(v===version)error.textContent=e.message;}
    };
    apply.onclick=async()=>{
        if(!request||apply.disabled)return;
        apply.disabled=true;
        try{
            const result=await api({...request,op:'ismApply',name:el('newTitle').value},'/files');
            dialog.close();resetStudio();page='definitions';await refresh(result.id);
        }catch(e){error.textContent=e.message;}finally{apply.disabled=false;}
    };
}
