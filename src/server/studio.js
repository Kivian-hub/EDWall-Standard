'use strict';
const pages = {classes:'Классы',attributes:'Атрибуты',matrix:'Матрица',relations:'Связи',
    documents:'Документы',tags:'Тегирование',terms:'Справочники',profiles:'Профили',definitions:'Определения ISM',library:'CFIHOS'};
const roleNames = {tag:'Функциональные позиции',equipment:'Оборудование',document:'Документы'};
const groups = {stages:'Стадии',disciplines:'Дисциплины',sources:'Источники данных'};
const sections = {properties:'Свойства',network:'Схема',relations:'Связи',documents:'Документы',tags:'Маска',source:'Происхождение'};
const groupNames = {...groups,attributes:'Атрибуты',classes:'Классы',parents:'Родители',relations:'Связи',
    requirements:'Требования',assignments:'Ответственные',bindings:'Значения класса',nominations:'Назначения',
    rules:'Маски',blocks:'Блоки',profiles:'Профили',documents:'Документы',basis:'Основа',layers:'Наследование',
    metadata:'Модель'};
const esc = v => String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const entries = obj => Object.entries(obj || {});
const count = obj => entries(obj).length;
const btn = (label, action, key='', style='') => '<button type="button" class="'+style+'" data-act="'+action+'" data-key="'+esc(key)+'">'+esc(label)+'</button>';
const editBtn = (...args) => editable() ? btn(...args) : '';
const link = (label,action,key) => btn(label,action,key,'link');
const add = (label,action,key='') => editBtn('＋ '+label,action,key,'primary');
const code = text => '<code>'+esc(text)+'</code>';
const options = (all, chosen='') => entries(all).map(([key,label]) => '<option value="'+esc(key)+'"'+(key===chosen?' selected':'')+'>'+esc(label)+'</option>').join('');
const pick = (id,title,values,chosen) => '<select id="'+id+'" aria-label="'+title+'">'+options(values,chosen)+'</select>';
const heading = (name, actions='') => '<div class="line"><h1>'+esc(name)+'</h1>'+actions+'</div>';
const empty = text => '<p class="empty">'+esc(text)+'</p>';
const hint = text => '<p class="hint">'+esc(text)+'</p>';
const tableView = (head,rows,none='Записей пока нет') => rows.length ?
    '<div class="grid"><table><thead><tr>'+head.map(h=>'<th>'+esc(h)+'</th>').join('')+
    '</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+
    '</tbody></table></div>' : empty(none);
let M, C, parents, selected, page='classes', tab='properties', filter='', stage='', dictionary='stages',
    tagPage='rules', search='', onlyIssues=false, catalogData, timer, focusAttr='', roleFilter='', visible=120;
const editable = () => current?.actions.includes('edit');
let across=true, offset=0;
let pathBack=[], limits={};
let propertyTrail=[];
let gridMode=false,gridOffset=0,gridGroup='',gridBranch=false;
const titleOf = k => C[k]?.change?.name || C[k]?.original_name || '';
const cls = k => C[k] ? titleOf(k)+' · '+C[k].code : '—';
const attrTitle = k => M.attributes[k]?.ru || '—';
const classOptions = role => Object.fromEntries(entries(C).filter(([,c])=>!role || c.role===role).map(([k,c])=>[k,cls(k)+' · '+roleNames[c.role]]));
const attrOptions = () => Object.fromEntries(entries(M.attributes).map(([k,a])=>[k,a.code+' · '+a.ru]));
function originName(k) {
    const source=current.model.basis.copies?.[k];
    if(source)return 'Копия CFIHOS '+source.version+' · '+source.code;
    const chain = current.model.layers[k];
    if (!chain) return 'Проект';
    return chain.project ? 'Изменено в проекте' : chain.customer ? 'Заказчик' : current.model.basis.name;
}
function lineage(k) {
    const list=[];
    while (k && !list.includes(k)) { list.push(k); k=parents[k]; }
    return list;
}
function effective(group,obj) {
    const result = new Map();
    const chain = M.basis.propagate || group==='bindings' ? lineage(obj) : [obj];
    const rows = entries(M[group]);
    for (const owner of chain) for (const [id,value] of rows) {
        const [who,...rest] = id.split('/');
        if (who===owner && !result.has(rest.join('/'))) result.set(rest.join('/'),{id,value,owner});
    }
    return result;
}
function notify(text) {
    clearTimeout(timer);
    el('toast').hidden=false;
    el('toast').textContent=text;
    timer=setTimeout(()=>el('toast').hidden=true,3500);
}
function resetStudio() {
    propertyTrail=[];
    pathBack=[];limits={};
    gridMode=gridBranch=false;gridGroup='';gridOffset=0;
    selected=stage=filter=search=focusAttr=roleFilter='';
    tab='properties'; page='classes'; onlyIssues=false;offset=0;
}
function initStudio() {
    M=current.model;
    for (const k of ['blocks','rules','nominations','bindings','profiles','rule_history']) M[k] ||= {};
    C=Object.fromEntries(current.catalog.classes.map(c=>[c.id,c]));
    parents=Object.fromEntries(current.catalog.parents);
    if (!C[selected]) selected=Object.values(C).find(c=>c.code===(current.reference?'CFIHOS-30000521':'PUMP')&&c.role==='tag')?.id || Object.keys(C)[0] || '';
    if (!M.stages[stage]) stage=Object.keys(M.stages).find(k=>k!==M.basis.stage) || M.basis.stage || '';
    render();
}
function drawTree() {
    const query=filter.toLocaleLowerCase().trim(), stars=discovery.treeFilter();
    const children={};
    const shown=new Set();
    for (const [k,c] of entries(C)) {
        (children[parents[k] || c.role] ||= []).push(k);
        if ((stars||query) && (!stars||stars.has('classes/'+k)) && (cls(k)+' '+c.original_name).toLowerCase().includes(query)) lineage(k).forEach(id=>shown.add(id));
    }
    const nodes = k => (children[k] || []).filter(id=>(!stars&&!query)||shown.has(id)).map(id=>{
        const descendants=nodes(id);
        const row=btn(titleOf(id),'pickClass',id,selected===id?'chosen':'');
        if (!descendants) return '<div class="leaf">'+row+'</div>';
        return '<details'+(stars || query || lineage(selected).includes(id) || count(C)<40?' open':'')+'><summary>'+row+'</summary>'+descendants+'</details>';
    }).join('');
    el('nodes').innerHTML=entries(roleNames).map(([k,name])=>{
        const rows=nodes(k);
        return rows?'<details open><summary class="branch">'+name+' <small>'+Object.values(C).filter(c=>c.role===k).length+'</small></summary>'+rows+'</details>':'';
    }).join('') || empty(query?'Ничего не найдено':'Добавьте первый класс');
}
function render() {
    if(!current)return;
    renderContent();
    discovery.sync();
}
function renderContent() {
    if (!current) return;
    const views=current.reference?{classes:'Классы',attributes:'Атрибуты',matrix:'Матрица',relations:'Связи',library:'Исходные карточки'}:pages;
    el('navigation').innerHTML=entries(views).filter(([k])=>(k!=='library'||current.role!=='reviewer')&&(k!=='definitions'||M.definitions?.ism)).map(([k,name])=>'<button data-page="'+k+'" class="'+(page===k?'active':'')+'">'+name+'</button>').join('');
    article.dataset.page=page;
    el('tree').hidden=!['classes','matrix','tags','documents','relations'].includes(page);
    el('inspector').hidden=!['classes','attributes','revision'].includes(page) || (page==='classes' && tab==='network');
    el('propertyPanel').hidden=false;
    if(page!=='classes' && !el('attribute').value && el('attribute').options.length){
        el('attribute').selectedIndex=0;
        showAttribute();
    }
    el('historyPanel').hidden=page!=='revision';
    el('canvas').hidden=['revision','export'].includes(page);
    el('exchange').hidden=page!=='export';
    el('validate').hidden=!!current.reference;
    if (!el('tree').hidden) {
        el('tree').innerHTML='<div class="line"><h2>Иерархия</h2>'+editBtn('＋ Класс','class')+'</div>'+
            '<input type="search" id="findClass" aria-label="Поиск класса" placeholder="Код или название" value="'+esc(filter)+'"><div id="nodes"></div>'+
            '<div class="treeBottom">'+editBtn('Из CFIHOS','inherit')+editBtn('Модель','metadata')+'</div>';
        drawTree();
        el('findClass').oninput=e=>{filter=e.target.value;drawTree();discovery.mark();};
        el('nodes').querySelector('.chosen')?.scrollIntoView({block:'nearest'});
    }
    if (page==='revision') return;
    if (page==='export') {
        el('inventory').textContent=el('inventory').disabled?'Нет доступных публикаций':'Проверить состав';
        return;
    }
    const canvas=el('canvas');
    if (page==='classes') {
        const c=C[selected];
        const data=classProperties(selected);
        if(!data.ids.size){
            el('attribute').selectedIndex=-1;
            showAttribute();
            el('propertyPanel').hidden=true;
            if(current.reference || !current.actions.length)el('inspector').hidden=true;
        }else if(!data.ids.has(el('attribute').value)){
            el('attribute').value=data.sorted[0];
            showAttribute();
        }
        if (!c) {
            canvas.innerHTML=heading('Новая модель')+hint('Создайте класс вручную или выберите основу в библиотеке CFIHOS.')+
                '<div class="line">'+add('Создать класс','class')+editBtn('Наследовать от CFIHOS','inherit')+'</div>';
            return;
        }
        const crumbs=lineage(selected).slice(1).reverse().map(k=>link(titleOf(k),'pickClass',k));
        const copy=M.basis.copies?.[selected];
        const source=copy?'Копия CFIHOS '+copy.version+' · '+copy.code:c.origin.source==='PROJECT'?'Класс проекта':c.origin.source+' '+c.origin.version;
        const use=current.reference&&canCreate?btn('В проект…','create',c.origin.record_id):'';
        canvas.innerHTML='<div class="crumbs">'+[roleNames[c.role],...crumbs].join(' / ')+'</div>'+
            heading(titleOf(selected),use+editBtn('Изменить класс','class',selected)+editBtn('＋ Дочерний','child',selected))+
            '<div class="line">'+code(c.code)+hint(source)+(current.reference?link('Карточка CFIHOS','card',c.origin.record_id):'')+'</div>'+
            '<div class="tabs">'+entries(sections).filter(([k])=>!current.reference||!['tags','documents'].includes(k)).map(([k,v])=>btn(v,'tab',k,k===tab?'active':'')).join('')+'</div><div id="sub"></div>';
        const sub=el('sub');
        if(tab==='properties') properties(sub,data);
        if(tab==='network') network(sub,data.ids);
        if(tab==='relations') sub.innerHTML=relations();
        if(tab==='documents') sub.innerHTML=documents();
        if(tab==='tags') tagCard(sub);
        if(tab==='source') {
            sub.innerHTML=tableView(['Поле','Значение'],[['Источник',esc(c.origin.source)],['Редакция',esc(c.origin.version)],
                ['Идентификатор',code(c.origin.record_id)],['Исходное имя',esc(c.original_name)],['Основание',esc(c.change?.reason || '—')]])+
                (copy?hint('Перенесено из '+copy.code+' · '+copy.uid)+btn('Карточка CFIHOS','card',copy.uid):'')+
                (c.origin.source==='CFIHOS'?btn('Карточка CFIHOS','card',c.origin.record_id):editBtn('Вывести класс','retire',selected,'danger'));
        }
    } else if(page==='attributes') attributes(canvas);
    else if(page==='matrix') matrix(canvas);
    else if(page==='relations') canvas.innerHTML=heading('Связи классов')+relations();
    else if(page==='documents') canvas.innerHTML=heading('Требования к документам')+documents();
    else if(page==='terms') terms(canvas);
    else if(page==='profiles') profiles(canvas);
    else if(page==='definitions'){
        const tables=M.definitions?.ism||{};
        canvas.innerHTML=heading('Определения ISM')+hint('Импортированные поля. Действующие требования Soma ведутся отдельно.')+
            pick('ismSheet','Раздел',Object.fromEntries(entries(tables).map(([k,v])=>[k,k+' · '+v.length])))+
            '<div id="definitionRows"></div>';
        const show=()=>{
            const rows=tables[el('ismSheet').value]||[];
            const fields=[...new Set(rows.flatMap(Object.keys))];
            el('definitionRows').innerHTML=tableView(fields,rows.map(r=>fields.map(k=>esc(r[k]))));
        };
        el('ismSheet').onchange=show;show();
    }
    else if(page==='tags') tags(canvas);
    else if(page==='library') run(()=>libraryView(canvas))();
}
function classProperties(obj) {
    const cells=effective('requirements',obj), bindings=effective('bindings',obj);
    const ids=new Set([...Array.from(cells.keys(),k=>k.split('/')[0]),...bindings.keys()]);
    const sorted=[...ids].sort((a,b)=>attrTitle(a).localeCompare(attrTitle(b),'ru'));
    return {cells,bindings,ids,sorted};
}
function relatedClasses(obj) {
    return current.catalog.installations.filter(i=>i.tag_id===obj||i.equipment_id===obj)
        .map(i=>[i.tag_id===obj?i.equipment_id:i.tag_id,i.origin.source]);
}
function noProperties() {
    const role=C[selected].role;
    const message=current.reference?'В CFIHOS '+current.revision+' для этого класса нет собственных или унаследованных атрибутов.':
        'В этой модели у класса нет собственных или унаследованных атрибутов.';
    const related=relatedClasses(selected).map(([id])=>({id,total:classProperties(id).ids.size}))
        .sort((a,b)=>b.total-a.total||cls(a.id).localeCompare(cls(b.id),'ru'));
    const intro=hint(message);
    if(role==='document')return intro;
    if(!related.length)return intro+hint(role==='equipment'?'Связанных функциональных позиций в модели нет.':'Связанного оборудования в модели нет.');
    const label=role==='equipment'?'Функциональная позиция':'Оборудование';
    return intro+'<section class="related"><h3>Связанные классы · '+related.length+'</h3>'+
        related.map(({id,total})=>'<div class="relatedRow"><div><small>'+label+'</small><strong>'+esc(titleOf(id))+
            '</strong> '+code(C[id].code)+'</div><b>Атрибутов · '+total+'</b>'+
            btn(total?'Открыть свойства →':'Открыть класс →','relatedProperties',id,total?'primary':'')+'</div>').join('')+'</section>';
}
function properties(sub,{cells,bindings,ids,sorted}) {
    const prev=propertyTrail.at(-1);
    const back=C[prev?.id]?btn('← Назад · '+titleOf(prev.id)+' · '+roleNames[C[prev.id].role],'previousProperties','','link'):'';
    sub.innerHTML=back+'<div class="line"><h2>Свойства класса · '+ids.size+'</h2>'+add('Требование','requirement')+
        editBtn('Привязать атрибут','bind')+'</div>';
    if(!ids.size){
        sub.insertAdjacentHTML('beforeend',noProperties());
        return;
    }
    const stages=entries(M.stages).filter(([k])=>[...cells.keys()].some(key=>key.endsWith('/'+k)));
    sub.insertAdjacentHTML('beforeend',
        (ids.size>10?'<input type="search" placeholder="Найти свойство класса" id="propFilter" aria-label="Найти свойство класса">':'')+
        tableView(['Атрибут','Тип / ед.',...stages.map(([,v])=>v),'Тег','Источник'],sorted.map(k=>{
            const a=M.attributes[k], bind=bindings.get(k);
            const inherited=[...cells].find(([id])=>id.startsWith(k+'/'))?.[1] || bind;
            const units=[...cells].find(([id,v])=>id.startsWith(k+'/') && (v.value.rdl||v.value.copied)?.si)?.[1].value;
            const unit=(units?.rdl||units?.copied)?.si;
            return [link(a.ru,'focus',k)+'<small>'+esc(a.code)+'</small>',esc(a.unit || unit || current.kinds[a.kind]),
                ...stages.map(([s])=>cellButton(k,s,cells.get(k+'/'+s))),
                bind?link(bind.value.codes.join(', ') || (bind.value.enabled?'Доступен':'Нет'),'bind',bind.id):'—',
                esc(inherited?.owner!==selected?titleOf(inherited?.owner):originName(k))];
        })));
    if(el('propFilter'))el('propFilter').oninput=e=>{
        const term=e.target.value.toLowerCase();
        for(const row of sub.querySelectorAll('tbody tr'))row.hidden=!row.cells[0].textContent.toLowerCase().includes(term);
    };
    markSelection();
}
function markSelection() {
    for(const button of document.querySelectorAll('#canvas td [data-act=focus]')){
        button.closest('tr').classList.toggle('selectedRow',button.dataset.key===el('attribute').value);
    }
}
function cellButton(k,s,cell,obj=selected) {
    const state=cell?.value.state;
    const label=current.states[state] || '＋';
    const owner=cell && cell.owner!==obj ? '<small>от '+esc(titleOf(cell.owner))+'</small>':'';
    if (!editable() || s===M.basis.stage) return esc(state?label:'—')+owner;
    return btn(label,'requirement',[obj,k,s].join('/'),'cell '+(state||''))+owner;
}
function searchBox() {
    return '<input id="search" type="search" aria-label="Поиск" placeholder="Код или название" value="'+esc(search)+'">';
}
function filtering(update) {
    el('search').oninput=e=>{search=e.target.value;visible=120;update();};
    update();
}
function sliceRows(rows,head) {
    el('rows').innerHTML=hint('Найдено · '+rows.length)+tableView(head,rows.slice(0,visible))+
        (rows.length>visible?btn('Показать ещё','next'):'');
}
function attributes(canvas) {
    const issue=(k,a)=>(M.layers[k]?.base.unresolved||M.basis.copies?.[k]?.unresolved)&&a.kind!=='list';
    const pending=entries(M.attributes).filter(([k,a])=>issue(k,a)).length;
    canvas.innerHTML=heading('Атрибуты модели',add('Атрибут','attribute'))+
        '<div class="line">'+searchBox()+btn(onlyIssues?'Все атрибуты':'Уточнить справочники · '+pending,'issues')+
        (pending?editBtn('Сверить с CFIHOS','resolve','','primary'):'')+'</div>'+
        (onlyIssues&&!pending?hint('Все списки определены. Можно проверить модель.'):'')+'<div id="rows"></div>';
    filtering(()=>{
        const rows=entries(M.attributes).filter(([k,a])=>(a.code+' '+a.ru+' '+a.en).toLowerCase().includes(search.toLowerCase()) &&
            (!onlyIssues || issue(k,a))).map(([k,a])=>[
                code(a.code),link(a.ru,'focus',k),esc(current.kinds[a.kind]),esc(a.unit || a.length || '—'),
                esc(originName(k)),btn(editable()?'Изменить':'Открыть','attribute',k)+(current.reference&&canCreate?link('В проект','create','@'+k):'')]);
        sliceRows(rows,['Код','Название','Тип','Ед. / длина','Источник','Параметры']);
        markSelection();
    });
}
function classGrid(){
    const grouped=k=>M.assignments[k+'/'+stage]?.discipline||'-';
    const groups={'':'Все дисциплины',...M.disciplines,'-':'Без дисциплины'};
    if(!Object.hasOwn(groups,gridGroup))gridGroup='';
    el('rows').insertAdjacentHTML('beforebegin','<div class="line">'+
        pick('gridGroup','Дисциплина',groups,gridGroup)+
        btn(gridBranch?'Все классы':'Только выбранная ветвь','branchOnly')+'</div>');
    el('gridGroup').onchange=e=>{gridOffset=0;gridGroup=e.target.value;render();};
    el('search').placeholder='Атрибут или код';
    const keys=Object.keys(C).filter(k=>!gridBranch||lineage(k).includes(selected))
        .sort((a,b)=>Number(b===selected)-Number(a===selected)||titleOf(a).localeCompare(titleOf(b),'ru'));
    const active=new Set(Object.keys(M.requirements).filter(k=>k.endsWith('/'+stage)).map(k=>k.split('/')[1]));
    function draw(){
        const attrs=entries(M.attributes).filter(([k,a])=>(!gridGroup||gridGroup===grouped(k))&&
            (a.code+' '+a.ru+' '+a.en).toLowerCase().includes(search.toLowerCase().trim()))
            .map(([k])=>k).sort((a,b)=>Number(grouped(a)==='-')-Number(grouped(b)==='-')||
                groups[grouped(a)].localeCompare(groups[grouped(b)],'ru')||
                Number(active.has(b))-Number(active.has(a))||attrTitle(a).localeCompare(attrTitle(b),'ru'));
        if(!attrs.length||!keys.length){el('rows').innerHTML=empty('Нет подходящих классов или атрибутов.');return;}
        const size=8;
        if(gridOffset>=attrs.length)gridOffset=0;
        const columns=attrs.slice(gridOffset,gridOffset+size);
        const chunks=[];
        for(const k of columns){
            if(chunks.at(-1)?.id!==grouped(k))chunks.push({id:grouped(k),size:0});
            chunks.at(-1).size++;
        }
        const body=keys.slice(0,visible).map(obj=>{
            const owners=M.basis.propagate?lineage(obj):[obj];
            return '<tr'+(selected===obj?' class="selectedRow"':'')+'><td>'+link(titleOf(obj),'pickClass',obj)+
                '<small>'+esc(C[obj].code+' · '+roleNames[C[obj].role])+'</small></td>'+columns.map(k=>{
                    const suffix='/'+k+'/'+stage, owner=owners.find(x=>M.requirements[x+suffix]);
                    const cell=owner?{owner,value:M.requirements[owner+suffix]}:null;
                    return '<td>'+cellButton(k,stage,cell,obj)+'</td>';
                }).join('')+'</tr>';
        });
        el('rows').innerHTML='<div class="line">'+hint('Классов · '+keys.length+'   /   Атрибуты '+(gridOffset+1)+'–'+
            (gridOffset+columns.length)+' из '+attrs.length)+(gridOffset?btn('← Назад','gridPrev'):'')+
            (gridOffset+size<attrs.length?btn('Следующие →','gridNext'):'')+'</div>'+
            '<div class="grid byClass"><table><thead><tr><th rowspan="2">Класс</th>'+
            chunks.map(g=>'<th colspan="'+g.size+'">'+esc(groups[g.id])+'</th>').join('')+
            '</tr><tr>'+columns.map(k=>'<th>'+link(attrTitle(k),'attribute',k)+'<small>'+esc(M.attributes[k].code)+'</small></th>').join('')+
            '</tr></thead><tbody>'+body.join('')+'</tbody></table></div>'+
            (keys.length>visible?btn('Показать ещё','next'):'');
    }
    el('search').oninput=e=>{search=e.target.value;gridOffset=0;draw();};
    draw();
}
function matrix(canvas) {
    canvas.innerHTML=heading('Матрица требований',editBtn('Для группы классов','requirement','bulk')+add('Требование','requirement'))+
        '<div class="line">'+searchBox()+pick('stage','Стадия',M.stages,stage)+
        (!gridMode?btn(across?'Один класс':'Сравнить классы','across'):'')+
        btn(gridMode?'Атрибуты по строкам':'Классы по строкам','transpose')+'</div><div id="rows"></div>';
    if (!stage) {canvas.innerHTML+=hint('Создайте стадию в разделе «Справочники».');return;}
    if(stage===M.basis.stage)el('rows').insertAdjacentHTML('beforebegin',hint('Свойства основы показаны без проектной обязательности. Для изменения выберите свою стадию в списке или создайте её в «Справочниках».'));
    el('stage').onchange=e=>{stage=e.target.value;gridOffset=0;render();};
    if(gridMode)return classGrid();
    const cells=effective('requirements',selected);
    if(across){
        const all=Object.keys(C).filter(k=>k!==selected);
        const columns=[selected,...all.slice(offset,offset+5)].filter(Boolean);
        const maps=columns.map(k=>effective('requirements',k));
        filtering(()=>{
            const rows=entries(M.attributes).filter(([k,a])=>(a.ru+' '+a.code).toLowerCase().includes(search.toLowerCase()))
                .sort(([a],[b])=>Number(cells.has(b+'/'+stage))-Number(cells.has(a+'/'+stage)))
                .map(([k,a])=>[link(a.ru,'attribute',k)+'<small>'+esc(a.code)+'</small>',
                    ...maps.map((map,i)=>cellButton(k,stage,map.get(k+'/'+stage),columns[i]))]);
            sliceRows(rows,['Атрибут',...columns.map(k=>cls(k)+' · '+roleNames[C[k].role])]);
            el('rows').insertAdjacentHTML('afterbegin','<div class="line">'+
                (offset?btn('← Предыдущие','backColumns'):'')+
                (all.length>offset+5?btn('Следующие классы →','moreColumns'):'')+'</div>');
        });
        return;
    }
    filtering(()=>{
        const rows=entries(M.attributes).filter(([k,a])=>(a.ru+' '+a.code).toLowerCase().includes(search.toLowerCase()))
            .sort(([a],[b])=>Number(cells.has(b+'/'+stage))-Number(cells.has(a+'/'+stage))).map(([k,a])=>{
                const row=cells.get(k+'/'+stage), assignment=M.assignments[k+'/'+stage];
                return [link(a.ru,'attribute',k)+'<small>'+esc(a.code)+'</small>',cellButton(k,stage,row),
                    esc(M.disciplines[assignment?.discipline]||'—'),esc(M.sources[assignment?.source]||'—'),esc(row?.value.reason||'')];
            });
        sliceRows(rows,[cls(selected),M.stages[stage],'Дисциплина','Источник','Основание']);
    });
}
function network(sub,attrs) {
    const obj=C[selected], isDoc=obj.role==='document';
    const children=entries(parents).filter(([,p])=>p===selected).map(([id])=>[id]);
    const linked=relatedClasses(selected);
    const docs=isDoc?entries(M.documents).filter(([id])=>id.split('/')[1]===selected)
        .map(([id,value])=>({id,value,owner:id.split('/')[0]})):[...effective('documents',selected).values()];
    const requirements=docs.map(({id,value,owner})=>{
        const [,doc,s]=id.split('/');
        return [isDoc?owner:doc,[M.stages[s],current.states[value.state],
            !isDoc&&owner!==selected?'от '+titleOf(owner):''].filter(Boolean).join(' · ')];
    });
    const owner=lineage(selected).find(k=>M.nominations[k]);
    const rule=M.rules[M.nominations[owner]?.rule];
    function group(id,label,rows){
        if(!rows.length)return '';
        const n=limits[id]||4;
        rows.sort(([a],[b])=>titleOf(a).localeCompare(titleOf(b),'ru'));
        return '<section class="branchBox '+id+'"><h3>'+label+' · '+rows.length+'</h3>'+
            rows.slice(0,n).map(([key,note])=>'<button data-act="neighbor" data-key="'+esc(key)+'">'+
                esc(titleOf(key))+'<small>'+esc([C[key].code,note].filter(Boolean).join(' · '))+'</small></button>').join('')+
            (rows.length>n?btn('Ещё · '+(rows.length-n),'expandNet',id,'link'):'')+'</section>';
    }
    const left=group('parent','Родитель',parents[selected]?[[parents[selected]]] : [])+
        group('installed',obj.role==='tag'?'Оборудование':'Позиции',linked);
    const right=group('children','Дочерние классы',children)+group('docs',isDoc?'Требуется для':'Документы',requirements);
    const last=pathBack.at(-1);
    sub.innerHTML='<div class="line"><h2>Связи класса</h2>'+
        (C[last]?btn('← Назад · '+titleOf(last),'backNet'):'')+
        (!isDoc?editBtn('＋ Связь','connect'):'')+editBtn('＋ Документ','document')+'</div>'+
        '<div class="network"><div class="wing left">'+left+'</div><section class="hub">'+
        '<small>'+roleNames[obj.role]+'</small><h2>'+esc(titleOf(selected))+'</h2>'+
        '<code>'+esc(obj.code)+'</code>'+btn('Свойства · '+attrs.size,'tab','properties')+
        (obj.role==='tag'&&!current.reference?btn(rule?'Маска · '+rule.name:'Маска не назначена','tab','tags'):'')+
        '</section><div class="wing right">'+right+'</div></div>'+
        hint(left||right?'Выберите связанный класс, чтобы перейти к нему.':'У класса пока нет связей с другими классами.');
}
function relations() {
    const rows=current.catalog.installations.filter(i=>[i.tag_id,i.equipment_id].includes(selected));
    return heading('Позиция и оборудование',add('Связь','connect'))+tableView(['Тег','Оборудование','Источник',''],
        rows.map(i=>[link(cls(i.tag_id),'pickClass',i.tag_id),link(cls(i.equipment_id),'pickClass',i.equipment_id),
            esc(i.origin.source),i.origin.source==='PROJECT'?editBtn('Снять','disconnect',i.id):'']));
}
function documents() {
    const docs=C[selected]?.role==='document'?entries(M.documents).filter(([k])=>k.split('/')[1]===selected)
        .map(([id,value])=>({id,value,owner:id.split('/')[0]})):[...effective('documents',selected).values()];
    return heading('Документы класса',add('Документ','document'))+tableView(['Объект','Документ','Стадия','Дисциплина','Состояние',''],
        docs.map(({id,value,owner})=>{const [,doc,s]=id.split('/');return [link(titleOf(owner),'pickClass',owner),
            link(titleOf(doc),'pickClass',doc),esc(M.stages[s]),esc(M.disciplines[value.discipline]),esc(current.states[value.state]),
            editBtn('Изменить','document',id)];}));
}
function terms(canvas) {
    const group=M[dictionary];
    canvas.innerHTML=heading('Справочники',add('Запись','term'))+
        '<div class="tabs">'+entries(groups).map(([k,name])=>btn(name,'group',k,k===dictionary?'active':'')).join('')+'</div>'+
        tableView([groups[dictionary],''],entries(group).map(([k,v])=>[esc(v),k===M.basis.stage?'CFIHOS':editBtn('Изменить','term',k)]))+
        heading('Ответственность за атрибут',add('Назначение','assignment'))+
        tableView(['Атрибут','Стадия','Дисциплина','Источник',''],entries(M.assignments).map(([k,v])=>{
            const [a,s]=k.split('/');return [esc(attrTitle(a)),esc(M.stages[s]),esc(M.disciplines[v.discipline]),
                esc(M.sources[v.source]),editBtn('Изменить','assignment',k)];
        }));
}
function profiles(canvas) {
    canvas.innerHTML=heading('Профили выгрузки')+tableView(['Система','Диалект','Предел','Сопоставления',''],
        ['SQL','Synapse'].map(dest=>{const p=M.profiles[dest];return [esc(dest),esc(p?.dialect||'—'),esc(p?.limit),
            count(p?.mappings),btn(p?'Открыть':'Настроить','profile',dest)];}));
}
function tagCard(sub) {
    const owner=lineage(selected).find(k=>M.nominations[k]), key=M.nominations[owner]?.rule;
    sub.innerHTML=heading('Правило обозначения',editBtn('Назначение','nominate'))+
        (key?link(M.rules[key].name,'rule',key)+hint('Назначено · '+cls(owner))+'<div id="verdict"></div>':empty('Маска не назначена'))+
        heading('Коды и форматы',add('Привязка','bind'))+
        tableView(['Атрибут','Допустимые коды','Класс',''],[...effective('bindings',selected).values()].map(({id,value,owner})=>[
            esc(attrTitle(id.split('/')[1])),esc(value.codes.join(', ') || (value.enabled?'Формат атрибута':'Недоступен')),
            esc(titleOf(owner)),editBtn('Изменить','bind',id)]));
    if (key) tester(el('verdict'),()=>({obj:selected,rule:key}));
}
function tester(host, extra) {
    host.innerHTML='<pre></pre><label>Проверить обозначение<input placeholder="Введите тег"></label><p></p>';
    const field=host.querySelector('input');
    let seq=0;
    async function inspect() {
        const n=++seq;
        try {
            const v=await api({op:'inspect',project:current.id,...extra(),...(field.value?{sample:field.value}:{})});
            if (n!==seq) return;
            host.querySelector('pre').textContent=v.expression+'\n'+v.example;
            host.querySelector('p').textContent=v.verdict;
        } catch(e) {
            if(n===seq) {host.querySelector('pre').textContent=e.message;host.querySelector('p').textContent='';}
        }
    }
    field.oninput=inspect; inspect();return inspect;
}
function tags(canvas) {
    canvas.innerHTML=heading('Тегирование',add('Блок','block')+add('Маска','rule'))+
        '<div class="tabs">'+entries({rules:'Маски',blocks:'Общие блоки',assignment:'Назначения'}).map(([k,v])=>btn(v,'tags',k,tagPage===k?'active':'')).join('')+'</div><div id="sub"></div>';
    if(tagPage==='assignment') return tagCard(el('sub'));
    if(tagPage==='rules') el('sub').innerHTML=tableView(['Маска','Последовательность блоков','Назначено',''],entries(M.rules).map(([k,r])=>[
        link(r.name,'rule',k),r.order.map(b=>btn(M.blocks[b].name,'block',b,'piece')).join(' '),
        entries(M.nominations).filter(([,v])=>v.rule===k).map(([obj])=>link(titleOf(obj),'pickClass',obj)).join(' '),
        editBtn('Копировать','copyRule',k)]));
    else el('sub').innerHTML=tableView(['Блок','Источник','В масках'],entries(M.blocks).map(([k,b])=>[
        link(b.name,'block',k),b.regex?code(b.regex):link(attrTitle(b.attribute),'attribute',b.attribute),
        entries(M.rules).filter(([,r])=>r.order.includes(k)).map(([id,r])=>link(r.name,'rule',id)).join(' ')]));
}
async function library() {
    if(!catalogData) catalogData=await api({op:'library'});
    return catalogData;
}
async function libraryView(canvas) {
    canvas.innerHTML=hint('Открываем локальную библиотеку…');
    const data=await library();
    if(page!=='library') return;
    canvas.innerHTML=heading('CFIHOS Extended · 2.0.0',editBtn('Добавить классы','inherit'))+
        '<div class="line">'+searchBox()+pick('roleFilter','Роль',{'':'Все роли',...roleNames},roleFilter)+'</div><div id="rows"></div>';
    el('roleFilter').onchange=e=>{roleFilter=e.target.value;render();};
    filtering(()=>sliceRows(data.items.filter(c=>matches(c,search)&&(!roleFilter||roleFilter===c.role)).map(c=>[
        code(c.code),link(c.ru||c.name,'card',c.uid),esc(c.name),esc(roleNames[c.role]),c.count,editBtn('Добавить','inherit',c.uid)
    ]),['Код','Класс','EN','Роль','Свойства','']));
}
const fieldTitles={ru:'Название',en:'Название EN',definition:'Определение',english:'Определение EN',name:'Название',
    code:'Код',kind:'Тип',quantity:'Величина',unit:'Единица',example:'Пример',low:'Минимум',high:'Максимум',
    length:'Длина',state:'Обязательность',discipline:'Дисциплина',source:'Источник',values:'Значения',value:'Значение',
    original_name:'Исходное имя',role:'Роль',change:'Изменение',origin:'Происхождение',reason:'Основание',author:'Автор',
    base:'Основа',customer:'Заказчик',project:'Проект',version:'Версия',attribute:'Атрибут',rule:'Маска',
    order:'Порядок блоков',regex:'Выражение',codes:'Коды',enabled:'Применимость',dialect:'Диалект',limit:'Предел',
    mappings:'Сопоставления',equipment_id:'Оборудование',tag_id:'Позиция',local:'Локальное исключение',
    successors:'Преемники',propagate:'Наследование',stage:'Стадия',checksum:'Контрольная сумма'};
function initComparison(editions){
    const root=el('comparison'), model=current;
    if(!editions.length){root.innerHTML=hint('Сравнение будет доступно после первой публикации.');return;}
    const choices=Object.fromEntries(editions.map(r=>[r,r]));
    const latest='Текущая · '+model.revision;
    const base=model.revision===editions[0]&&editions.length>1?editions[1]:editions[0];
    root.innerHTML='<div class="line">'+pick('revA','Исходная редакция',choices,base)+' → '+
        pick('revB','С чем сравнить',{'':latest,...choices},'')+
        '<button class="primary" id="compareRev">Сравнить</button></div>'+
        hint('Сравниваются сохранённые элементы стандарта по идентификаторам. История и реквизиты проекта исключены.')+
        '<div id="changes"></div>';
    const out=el('changes'), a=el('revA'), b=el('revB');
    a.onchange=b.onchange=()=>out.replaceChildren();
    el('compareRev').onclick=run(async()=>{
        const edition=a.value, against=b.value;
        out.replaceChildren();
        const {rows,titles}=await api({op:'editions',project:model.id,generation:model.generation,edition,against});
        if(current!==model||edition!==a.value||against!==b.value)return;
        if(!rows.length){out.innerHTML=hint('Различий в модели нет.');return;}
        const types={added:'Добавлено',changed:'Изменено',removed:'Удалено'};
        const section=g=>groupNames[g]||fieldTitles[g]||g;
        const byGroup=Object.fromEntries([...new Set(rows.map(r=>r.group))].map(g=>[g,section(g)]));
        out.innerHTML='<div class="line">'+pick('revGroup','Раздел',{'':'Все разделы',...byGroup})+
            pick('revKind','Изменения',{'':'Все изменения',...types})+
            '<input type="search" id="revQuery" aria-label="Поиск изменений" placeholder="Код, поле или значение"></div>'+
            '<div id="delta"></div>';
        function value(v,key){
            if(v===null)return '—';
            if(Array.isArray(v))return v.map(x=>value(x,key)).join(' → ')||'[]';
            if(typeof v==='boolean')return v?'Да':'Нет';
            if(typeof v==='object')return JSON.stringify(v);
            if(key==='kind'&&Object.hasOwn(current.kinds,v))return current.kinds[v];
            if(key==='state'&&Object.hasOwn(current.states,v))return current.states[v];
            if(key==='role'&&Object.hasOwn(roleNames,v))return roleNames[v];
            if(Object.hasOwn(titles,v))return titles[v]+' ['+v.slice(0,8)+']';
            return v===''?'Пусто':String(v);
        }
        const items=rows.flatMap(r=>r.fields.map(f=>{
            const path=f.path.map((k,i)=>i&&['values','mappings'].includes(f.path[i-1])?k:
                Object.hasOwn(fieldTitles,k)?fieldTitles[k]:k);
            const cells=[path.join(' / ')||'Значение',value(f.before,f.path.at(-1)),value(f.after,f.path.at(-1))];
            return {r,cells,terms:[r.title,r.key,...cells].join(' ').toLowerCase()};
        }));
        function show(max=80){
            const group=el('revGroup').value, kind=el('revKind').value, q=el('revQuery').value.toLowerCase().trim();
            const filtered=items.filter(({r,terms})=>(!group||r.group===group)&&(!kind||r.kind===kind)&&terms.includes(q));
            el('delta').innerHTML=hint('Записей · '+new Set(filtered.map(i=>i.r)).size+'   /   Полей · '+filtered.length)+
                tableView(['Раздел и элемент','Поле',edition,against||latest],filtered.slice(0,max).map(({r,cells})=>[
                    '<small class="'+r.kind+'">'+esc(section(r.group))+' · '+types[r.kind]+'</small>'+esc(r.title),...cells.map(esc)
                ]),'Нет подходящих изменений')+(filtered.length>max?'<button id="moreDiff">Показать ещё</button>':'');
            if(el('moreDiff'))el('moreDiff').onclick=()=>show(max+80);
        }
        el('revQuery').oninput=el('revGroup').onchange=el('revKind').onchange=()=>show();
        show();
    });
}
function matches(c,q){return (c.code+' '+c.name+' '+c.ru).toLowerCase().includes(q.trim().toLowerCase());}
document.addEventListener('click',runButton);
function runButton(e) {
    const b=e.target.closest('button');
    if(!b || !current) return;
    const {page:dest,act,key}=b.dataset;
    if(dest||act)discovery.remember();
    if(dest||['pickClass','neighbor','backNet'].includes(act))propertyTrail=[];
    if(dest){discovery.browse();page=dest;search='';visible=120;warn('');}
    else if(act==='relatedProperties'||act==='previousProperties'){
        if(act==='previousProperties'){
            const prev=propertyTrail.pop();
            selected=prev.id;filter=prev.filter;
        }else{
            const index=propertyTrail.findIndex(row=>row.id===key);
            if(index>=0)filter=propertyTrail.splice(index)[0].filter;
            else {propertyTrail.push({id:selected,filter});filter='';}
            selected=key;
        }
        pathBack=[];limits={};offset=0;
        render();
        const heading=el('canvas').querySelector('h1');
        heading.tabIndex=-1;
        heading.focus({preventScroll:true});
        el('canvas').scrollTop=0;
        if(innerWidth<1100)heading.scrollIntoView({block:'start'});
        return;
    }
    else if(act==='pickClass'){pathBack=[];limits={};selected=key;offset=0;if(!['matrix','tags','documents','relations'].includes(page)) page='classes';}
    else if(act==='neighbor'||act==='backNet'){
        limits={};offset=0;filter='';
        if(act==='neighbor'){pathBack.push(selected);selected=key;}
        else selected=pathBack.pop();
    }
    else if(act==='expandNet')limits[key]=(limits[key]||4)+12;
    else if(act==='across')across=!across;
    else if(act==='transpose'){gridMode=!gridMode;gridOffset=0;}
    else if(act==='gridNext')gridOffset+=8;
    else if(act==='gridPrev')gridOffset=Math.max(0,gridOffset-8);
    else if(act==='branchOnly')gridBranch=!gridBranch;
    else if(act==='moreColumns')offset+=5;
    else if(act==='backColumns')offset=Math.max(0,offset-5);
    else if(act==='tab')tab=key;
    else if(act==='group')dictionary=key;
    else if(act==='tags')tagPage=key;
    else if(act==='issues')onlyIssues=!onlyIssues;
    else if(act==='next')visible+=120;
    else if(act==='focus'){
        el('attribute').value=focusAttr=key;showAttribute();
        el('inspector').scrollIntoView({block:'nearest'});el('name').focus();return;
    } else if(act){run(()=>openForm(act,key))();return;}
    else return;
    render();
}
el('newProject').onclick=run(()=>openForm('create'));
el('useAll').onclick=run(()=>openForm('create','*'));
el('usePart').onclick=run(()=>openForm('create','?'));
el('more').onclick=run(()=>openForm('attribute',el('attribute').value));
el('validate').onclick=run(()=>discovery.check());
