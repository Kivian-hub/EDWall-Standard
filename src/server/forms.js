'use strict';
const input = (name,text,value='',required=false,type='text') => '<label>'+esc(text)+'<input name="'+name+'" type="'+type+'" value="'+esc(value)+'"'+(required?' required':'')+'></label>';
const area = (name,text,value='',rows=3) => '<label>'+esc(text)+'<textarea rows="'+rows+'" name="'+name+'">'+esc(value)+'</textarea></label>';
const select = (name,text,values,value='',required=false) => '<label>'+esc(text)+'<select name="'+name+'"'+(required?' required':'')+'>'+options(values,value)+'</select></label>';
const pair = (...items) => '<div class="pair">'+items.join('')+'</div>';
function rowEditor(container,values,targets) {
    const host=el(container);
    const rows=document.createElement('div');
    const mapping=!!targets;
    host.append(rows);
    function append(id='',name='') {
        const row=document.createElement('div');
        row.className='line entry';
        row.innerHTML=(mapping?'<span>'+esc(targets[id])+'</span>':'<input aria-label="Код" placeholder="Код">')+
            '<textarea aria-label="Значение" rows="1" placeholder="'+(mapping?'Внешнее имя':'Название')+'"></textarea>'+
            (editable()?'<button type="button" aria-label="Удалить строку">×</button>':'');
        row.dataset.key=id;
        if(!mapping)row.querySelector('input').value=id;
        row.querySelector('textarea').value=name;
        if(editable())row.querySelector('button').onclick=()=>{row.remove();invalidate();};
        else row.querySelectorAll('input,textarea').forEach(f=>f.readOnly=true);
        rows.append(row);
        return row;
    }
    entries(values).forEach(([id,name])=>append(id,name));
    if(editable()) {
        const addRow=document.createElement('button');
        addRow.type='button';
        addRow.textContent=mapping?'＋ Добавить сопоставление':'＋ Добавить значение';
        addRow.onclick=()=>{
            const key=mapping?el('mapTarget').value:'';
            if(mapping&&!key)return;
            append(key).querySelector('input,textarea').focus();invalidate();
        };
        host.append(addRow);
    }
    host.addEventListener('input',invalidate);
    transaction=data=>{
        if(!mapping&&data.kind!=='list')return;
        data[container+'Rows']=JSON.stringify([...rows.children].map(row=>[
            mapping?row.dataset.key:row.querySelector('input').value,row.querySelector('textarea').value]));
    };
}
const F=el('editForm'), control=name=>F.elements.namedItem(name);
let draft, savedRequest, afterOpen, transaction;
function invalidate() {
    savedRequest=null;
    el('again').hidden=true;
    el('plan').hidden=true;
    el('problem').textContent='';
    el('submit').textContent=draft?.op==='create'?'Создать модель':'Проверить изменения';
}
F.oninput=e=>{if(e.target.name)invalidate();};
el('close').onclick=el('cancel').onclick=()=>el('dialog').close();
function popup(title,body,readOnly=false) {
    el('dialogTitle').textContent=title;
    el('controls').innerHTML=body;
    el('why').hidden=readOnly || draft.op==='create';
    control('reason').disabled=el('why').hidden;
    control('reason').value='';
    el('submit').hidden=readOnly;
    el('submit').disabled=false;
    if(readOnly) el('controls').querySelectorAll('input[name],textarea[name],select[name]').forEach(f=>f.disabled=true);
    invalidate();
    if (!el('dialog').open) el('dialog').showModal();
    el('dialog').scrollTop=0;
    afterOpen?.();
}
function installPicker(key) {
    const classes=new Map(catalogData?.items.map(c=>[c.uid,c]));
    const children=new Map();
    for(const c of classes.values()){
        if(!children.has(c.parent))children.set(c.parent,[]);
        children.get(c.parent).push(c.uid);
    }
    const chosen=new Set(key&&!['?','*'].includes(key)?[key]:[]);
    const out=el('matches'), target=control('target');
    function summary(){
        const nodes=new Set(), fields=new Set();
        for(const uid of chosen){
            if(uid.startsWith('@'))fields.add(uid.slice(1));
            else for(let c=classes.get(uid);c&&!nodes.has(c.uid);c=classes.get(c.parent)){
                nodes.add(c.uid);
                c.fields.forEach(a=>fields.add(a));
            }
        }
        el('chosen').textContent='Выбрано · '+chosen.size+'   /   С родителями и свойствами · классов '+nodes.size+', атрибутов '+fields.size;
    }
    function update() {
        const role=el('chooseRole').value, attr=role==='attribute';
        const rows=(attr?catalogData.attributes:catalogData.items).filter(c=>(attr||!role||role===c.role)&&
            (!el('pickedOnly').checked||chosen.has((attr?'@':'')+c.uid))&&matches(c,el('libSearch').value));
        out.innerHTML=rows.slice(0,150).map(c=>{
            const id=(attr?'@':'')+c.uid;
            const note=attr?'Атрибут':roleNames[c.role]+' · '+c.count+' св.';
            return '<div class="pickRow"><label><input type="checkbox" value="'+esc(id)+'"'+(chosen.has(id)?' checked':'')+'>'+
                '<span>'+esc(c.ru||c.name)+'<small>'+esc(c.code+' · '+note)+'</small></span></label>'+
                (!attr&&children.has(id)?'<button type="button" class="link" data-branch="'+esc(id)+'">＋ Ветвь</button>':'')+'</div>';
        }).join('')+(rows.length>150?hint('Показаны первые 150. Уточните запрос.'):rows.length?'':hint('Нет совпадений'));
        summary();
    }
    out.onchange=e=>{if(e.target.checked)chosen.add(e.target.value);else chosen.delete(e.target.value);invalidate();summary();};
    out.onclick=e=>{
        const root=e.target.dataset.branch;
        if(!root)return;
        function visit(id){chosen.add(id);for(const child of children.get(id)||[])visit(child);}
        visit(root);invalidate();update();
    };
    el('clearPicks').onclick=()=>{chosen.clear();el('pickedOnly').checked=false;invalidate();update();};
    el('pickedOnly').onchange=()=>{if(el('pickedOnly').checked)el('libSearch').value='';update();};
    el('libSearch').oninput=el('chooseRole').onchange=update;
    function toggle(){
        const mode=control('mode').value, existing=!!target?.value;
        if(el('projectFields')){
            el('projectFields').hidden=existing;
            el('projectFields').disabled=existing;
            el('why').hidden=!existing;
            control('reason').disabled=!existing;
        }
        draft.op=existing||draft.action==='inherit'?'plan':'create';
        invalidate();
        el('selection').hidden=mode!=='some';
        el('full').hidden=mode!=='all';
        el('method').hidden=mode!=='some';
        el('methodNote').textContent=control('method').value==='copy'?
            'Собственные записи с новыми ID и суффиксом -LOCAL. Можно менять коды, родителей и свойства. Связи с обновлениями основы нет.':
            'Исходные коды и иерархия закреплены. Переопределения свойств можно снять. Версия основы фиксируется в проекте.';
        if(mode==='some')update();
        if(control('edition')) {
            control('edition').disabled=mode!=='published';
            control('edition').parentElement.hidden=mode!=='published';
        }
    }
    if(target)target.onchange=toggle;
    control('mode').onchange=control('method').onchange=toggle;
    toggle();
    transaction=d=>{
        if(d.mode==='some'&&!chosen.size)throw Error('Отметьте классы или атрибуты.');
        const selected=d.mode==='some'?[...chosen]:[];
        d.selection=d.mode==='all'?'*':selected.filter(id=>!id.startsWith('@')).join(',');
        d.attributes=selected.filter(id=>id.startsWith('@')).map(id=>id.slice(1)).join(',');
        if(d.mode!=='some')d.method='inherit';
        if(d.target){
            const project=availableProjects.find(p=>p.id===d.target);
            d.project=project.id;d.generation=project.generation;d.action='inherit';
        }
        delete d.target;delete d.mode;
    };
}
async function modelForm(action,key) {
    const create=action==='create', fromSource=create&&!!key;
    let info, warning='';
    try {info=await library();} catch(e) {if(!create||fromSource)throw e;warning=hint(e.message);}
    const editions=current?.role==='editor'?current.events.filter(e=>e.state==='published').map(e=>e.revision):[];
    const choices={...(create&&!fromSource?{empty:'С нуля'}:{}),...(info?{some:'Часть CFIHOS · классы и атрибуты',all:'Вся действующая CFIHOS 2.0.0'}:{}),
        ...(create&&!fromSource&&editions.length?{published:'Опубликованная редакция · '+current.name}:{})};
    const attr=key.startsWith('@');
    const item=attr?info?.attributes.find(c=>c.uid===key.slice(1)):info?.items.find(c=>c.uid===key);
    const targets=Object.fromEntries(availableProjects.filter(p=>p.actions.includes('edit')).map(p=>[p.id,p.name+' · '+p.revision+' · '+p.id.slice(0,6)]));
    const fields=create?'<fieldset id="projectFields">'+pair(input('name','Название модели','',true),input('code','Код проекта'))+
        (fromSource?'':area('description','Описание','',2))+'</fieldset>':'';
    afterOpen=()=>installPicker(key);
    popup(fromSource?'CFIHOS → проект':create?'Новая модель':'Добавить из CFIHOS',
        (fromSource?select('target','Куда добавить',{'':'Новый проект',...targets}):'')+
        fields+warning+select('mode','Состав',choices,key==='*'?'all':create&&!key?'empty':'some')+
        (choices.published?select('edition','Снимок основы',Object.fromEntries(editions.map(v=>[v,v])),editions.at(-1)):'')+
        '<div id="method">'+select('method','Способ добавления',{inherit:'Наследовать от CFIHOS',copy:'Перенести независимую копию'})+
        '<p id="methodNote" class="hint"></p></div>'+
        '<div id="selection"><div class="line"><input type="search" id="libSearch" placeholder="Код или название" aria-label="Найти в CFIHOS" value="'+esc(item?.code)+'">'+
        pick('chooseRole','Тип элемента',{'':'Все классы',...roleNames,attribute:'Атрибуты'},attr?'attribute':'')+'</div>'+
        '<div class="line"><b id="chosen"></b><label class="check"><input type="checkbox" id="pickedOnly">Выбранные</label>'+
        '<button type="button" class="link" id="clearPicks">Снять выбор</button></div><div id="matches"></div></div>'+
        '<div id="full">'+hint('Наследование всей действующей модели · '+(info?.items.length||0)+' классов и '+(info?.properties||0)+' атрибутов. Стадии и обязательность задаются в проекте. Справочники без точной ссылки требуют проверки.')+'</div>');
}
async function card(key) {
    const data=await api({op:'card',uid:key});
    const c=data.item;
    const rows=items=>items.map(r=>[r.target?link(r.cells[0],'card',r.target):esc(r.cells[0]),
        esc(r.cells.slice(1).join(' · ')),esc(r.detail),esc(r.source)]);
    popup(c.ru||c.name,code(c.code)+hint(roleNames[c.role]+' · '+c.name)+hint(c.definition)+editBtn('Добавить в модель','inherit',key)+
        (current.reference&&canCreate?btn('В проект…','create',key,'primary'):'')+
        ['properties','relations','documents'].map((group,i)=>'<details'+(!i?' open':'')+'><summary>'+
            ['Свойства','Связи','Документы и условия'][i]+' · '+data[group].length+'</summary>'+
            tableView(['Название','Параметры','Описание','Источник'],rows(data[group]))+'</details>').join(''),true);
}
function attributeForm(key) {
    const a=M.attributes[key] || {}, chain=M.layers[key];
    const layerNames={base:'Основа',customer:'Заказчик',project:'Проект'};
    const layers=chain?tableView(['Уровень','Название','Основание',''],entries(chain).map(([level,x])=>[
        esc(layerNames[level]),esc(x.value.ru),esc(x.reason),level==='base'?'':editBtn('Снять','restore',key+'/'+level)]))+
        (chain.base.datatype?hint([chain.base.datatype,chain.base.width,chain.base.dimension,chain.base.picklist].filter(Boolean).join(' · ')):'')+
        (chain.base.unresolved?hint('Нет точной ссылки на список. Укажите проверенные значения в проекте.'):'')+
        select('layer','Уровень изменения',{project:'Проект',customer:'Заказчик'}):'';
    const uses=entries(M.rules).filter(([,r])=>r.order.some(b=>M.blocks[b].attribute===key));
    afterOpen=()=>{
        if(chain)control('code').readOnly=true;
        rowEditor('values',a.values);
        const kind=control('kind');
        function toggle() {
            for (const [id,types] of entries({bounds:['decimal'],digits:['asciiDigits','text'],codes:['list']})) {
                const wrap=el(id);
                wrap.hidden=!types.includes(kind.value);
                wrap.querySelectorAll('input,textarea').forEach(f=>f.disabled=wrap.hidden || !editable());
            }
        }
        kind.onchange=toggle;toggle();
        control('quantity').oninput=()=>{
            el('unitList').innerHTML=(current.units[control('quantity').value]||[]).map(u=>'<option>'+esc(u)+'</option>').join('');
        };
        control('quantity').oninput();
    };
    const source=M.basis.copies?.[key];
    return (source?hint(originName(key)+' · '+source.uid):'')+layers+pair(input('code','Код',a.code,true),select('kind','Тип данных',current.kinds,a.kind))+
        pair(input('ru','Название',a.ru,true),input('en','Название EN',a.en))+
        area('definition','Определение',a.definition)+area('english','Определение EN',a.english,2)+
        '<div id="bounds">'+pair(input('quantity','Величина',a.quantity,true).replace('<input','<input list="quantities"'),
        input('unit','Единица',a.unit).replace('<input','<input list="unitList"'))+
        '<datalist id="quantities">'+Object.keys(current.units).map(q=>'<option>'+esc(q)+'</option>').join('')+
        '</datalist><datalist id="unitList"></datalist>'+hint('Для своей величины используйте «Проект · Мощность» и укажите единицу.')+
        pair(input('low','Минимум',a.low),input('high','Максимум',a.high))+'</div>'+
        '<div id="digits">'+input('length','Точная длина',a.length)+'</div>'+
        '<div id="codes"><h3>Значения справочника</h3><div id="values"></div></div>'+
        input('example','Пример',a.example)+(uses.length?'<h3>Использование в масках</h3>'+uses.map(([k,r])=>link(r.name,'rule',k)).join(' '):'')+
        (key&&!chain?editBtn('Удалить атрибут','removeAttribute',key,'danger'):'');
}
function orderEditor(rule) {
    const blocks=rule.order?.slice()||[];
    const obj=el('testClass');
    const host=el('sequence');
    let start;
    const inspect=tester(el('sample'),()=>{
        if(!blocks.length)throw Error('Добавьте блок маски.');
        return {obj:obj.value,order:blocks.join(',')};
    });
    obj.onchange=inspect;
    function move(from,to) {
        if(to<0||to>=blocks.length)return;
        blocks.splice(to,0,blocks.splice(from,1)[0]);update();
    }
    function update() {
        control('order').value=blocks.join(',');
        host.innerHTML=blocks.map((id,i)=>'<div class="line step" draggable="'+editable()+'" data-index="'+i+'"><b>'+(i+1)+
            '</b><span>'+esc(M.blocks[id].name)+'</span>'+code(M.blocks[id].regex||M.attributes[M.blocks[id].attribute].code)+
            (editable()?['↑','↓','Копия','×'].map((s,n)=>'<button type="button" data-move="'+n+'">'+s+'</button>').join(''):'')+'</div>').join('');
        invalidate();inspect();
    }
    host.onclick=e=>{
        if(!e.target.hasAttribute('data-move'))return;
        const i=Number(e.target.closest('.step').dataset.index),mode=Number(e.target.dataset.move);
        if(mode<2)move(i,i+mode*2-1);
        else {if(mode===2)blocks.splice(i+1,0,blocks[i]);else blocks.splice(i,1);update();}
    };
    host.ondragstart=e=>{start=e.target.closest('.step').dataset.index;};
    host.ondragover=e=>e.preventDefault();
    host.ondrop=e=>{e.preventDefault();if(start!==undefined&&editable()&&e.target.closest('.step'))move(+start,+e.target.closest('.step').dataset.index);start=undefined;};
    if(editable())el('append').onclick=()=>{if(el('blockPick').value){blocks.push(el('blockPick').value);update();}};
    update();
}
function buildForm(action,key) {
    const c=C[key]||{}, sourceKey=key.split('/'), [obj,attr,s]=sourceKey;
    const objOpts=classOptions();
    const stages=Object.fromEntries(entries(M.stages).filter(([id])=>id!==M.basis.stage));
    const opt=(name,title,list,value)=>select(name,title,{'':'Выберите…',...list},value,true);
    const del=(group)=>key?editBtn('Удалить запись','delete',group+':'+key,'danger'):'';
    switch(action) {
        case 'metadata':return pair(input('name','Название',current.name,true),input('code','Код',current.code))+area('description','Описание',current.description)+hint('Идентификатор · '+current.id);
        case 'class':case 'child':{
            const child=action==='child', existing=key&&!child, own=!existing||c.origin.source==='PROJECT';
            const parent=child?key:existing?parents[key]:'';
            draft.action='class';if(child)draft.key='';
            afterOpen=()=>{
                control('role').disabled=!!existing || !editable();
                control('code').readOnly=!own;
                control('role').onchange=()=>{
                    const choices=classOptions(control('role').value);
                    if(existing)delete choices[key];
                    control('parent').innerHTML=options({'':'Нет родителя',...choices},parent);
                };
                control('role').onchange();
                control('parent').disabled=!own || !editable();
            };
            return pair(select('role','Роль',roleNames,c.role),input('code','Код',existing?c.code:'',true))+
                input('name','Название',existing?titleOf(key):'',true)+select('parent','Родитель',{})+
                (existing&&own?editBtn('Вывести класс','retire',key,'danger'):'')+
                (!own?hint('Имя меняется на уровне проекта. Код и иерархия исходной библиотеки закреплены.'):'');
        }
        case 'attribute':return attributeForm(key);
        case 'term':draft.group=dictionary;return input('name',groups[dictionary],M[dictionary][key],true)+
            (key?editBtn('Удалить','removeTerm',key,'danger'):'');
        case 'removeTerm':draft.group=dictionary;return hint(M[dictionary][key]);
        case 'restore':draft.key=obj;draft.layer=attr;return hint('Убрать переопределение и пересчитать действующее значение.');
        case 'delete':{
            const pos=key.indexOf(':');draft.group=key.slice(0,pos);draft.key=key.slice(pos+1);
            return hint('Раздел «'+groupNames[draft.group]+'». Перед удалением сервер проверит зависимости.');
        }
        case 'connect':return opt('tag','Функциональная позиция',classOptions('tag'),selected)+opt('equipment','Физическое оборудование',classOptions('equipment'),selected);
        case 'document':{
            const old=M.documents[key]||{};
            return opt('obj','Класс объекта',{...classOptions('tag'),...classOptions('equipment')},obj||selected)+
                opt('document','Класс документа',classOptions('document'),attr||selected)+pair(opt('stage','Стадия',stages,s||stage),
                opt('discipline','Дисциплина',M.disciplines,old.discipline))+select('state','Обязательность',current.states,old.state||'required')+del('documents');
        }
        case 'assignment':case 'requirement':{
            const req=action==='requirement', old=M.requirements[key];
            const aid=req?attr||el('attribute').value:obj, sid=req?s||stage:attr;
            afterOpen=()=>{
                const assign=()=>{
                    const row=M.assignments[control('attr').value+'/'+control('stage').value];
                    for(const k of ['discipline','source'])control(k).value=row?.[k]||'';
                };
                control('attr').onchange=control('stage').onchange=assign;assign();
            };
            const multi=req && key==='bulk';
            const inherited=req && key && !multi && !old && effective('requirements',obj).get(attr+'/'+s);
            if(multi)transaction=data=>{data.obj=Array.from(control('obj').selectedOptions,o=>o.value).join(',');};
            return (multi?'<label>Классы · Ctrl или Shift для выбора нескольких<select name="obj" multiple required size="6">'+options(objOpts,selected)+'</select></label>'+
                select('replace','Локальные исключения',{no:'Сохранить',yes:'Заменить'}) :
                req?opt('obj','Класс',objOpts,obj||selected):'')+opt('attr','Атрибут',attrOptions(),aid)+
                pair(opt('stage','Стадия',stages,sid),req?select('state','Требование',current.states,old?.state||inherited?.value?.state||'required'):'')+
                (inherited?hint('От класса «'+titleOf(inherited.owner)+'». Сохранение создаст локальное исключение.'):'')+
                hint('Ответственность общая для атрибута на выбранной стадии. Списки настраиваются в «Справочниках».')+
                pair(select('discipline','Дисциплина',{'':'Не задана',...M.disciplines}),select('source','Источник',{'':'Не задан',...M.sources}))+
                (old?del('requirements'):!req?del('assignments'):'');
        }
        case 'bind':{
            const item=M.bindings[key]||{};
            return opt('obj','Класс',objOpts,obj||selected)+opt('attr','Атрибут',attrOptions(),attr||el('attribute').value)+
                select('enabled','Применимость',{yes:'Доступен',no:'Недоступен'},item.enabled===false?'no':'yes')+
                area('codes','Коды по одному на строке. Пусто для формата атрибута',(item.codes||[]).join('\n'))+del('bindings');
        }
        case 'nominate':return opt('obj','Класс',objOpts,selected)+select('rule','Маска',{'':'Снять назначение и наследовать',
            ...Object.fromEntries(entries(M.rules).map(([k,r])=>[k,r.name]))},M.nominations[selected]?.rule);
        case 'block':{
            const block=M.blocks[key]||{};
            return input('name','Название блока',block.name,true)+hint('Выберите один источник блока.')+
                select('attr','Атрибут',{'':'Регулярное выражение',...attrOptions()},block.attribute)+input('regex','Фрагмент Regex',block.regex)+
                entries(M.rules).filter(([,r])=>r.order.includes(key)).map(([k,r])=>link(r.name,'rule',k)).join(' ')+del('blocks');
        }
        case 'rule':case 'copyRule':{
            const rule=M.rules[key]||{}, copy=action==='copyRule';
            if(copy){draft.action='rule';draft.key='';}
            afterOpen=()=>orderEditor(rule);
            return input('name','Название маски',copy?rule.name+' · копия':rule.name,true)+
                '<input type="hidden" name="order"><div id="sequence"></div>'+
                (editable()?'<div class="line">'+pick('blockPick','Блок',Object.fromEntries(entries(M.blocks).map(([k,b])=>[k,b.name])))+
                '<button type="button" id="append">＋ Вставить блок</button></div>':'')+
                hint('Пример и проверка по классу')+pick('testClass','Испытание маски',objOpts,selected)+'<div id="sample"></div>'+
                (M.rule_history[key]||[]).map((row,i)=>btn('Сравнить с версией '+row.generation,'compare',key+'/'+i)).join(' ')+
                (copy?'':del('rules'));
        }
        case 'profile':{
            draft.destination=key;
            const old=M.profiles[key]||{};
            afterOpen=()=>rowEditor('mappings',old.mappings,current.targets);
            return pair(select('dialect','Диалект',{'Soma-1':'Soma-1','Soma-1 без альтернатив':'Soma-1 без альтернатив',...(key==='Synapse'?{ECMAScript:'ECMAScript'}:{})},old.dialect),
                input('limit','Предел знаков',old.limit||2048,true,'number'))+
                '<label>Элемент модели'+pick('mapTarget','Объект',current.targets)+'</label><div id="mappings"></div>'+(old.dialect?del('profiles'):'');
        }
        case 'retire':return hint('Вывести из действующих классов · '+cls(key));
        case 'removeAttribute':return hint('Удалить · '+attrTitle(key));
        case 'disconnect':return hint('Снять связь позиции с оборудованием.');
        default:throw Error('Неизвестная команда.');
    }
}
async function resolveLists() {
    const request=draft;
    const {items}=await api({op:'suggest',project:request.project});
    if(request!==draft || current?.id!==request.project)return;
    if(!count(items))return popup('Сверка с CFIHOS',hint('Нет однозначных совпадений без правок. Проверьте каждый атрибут вручную.'),true);
    const rows=entries(items).sort(([a],[b])=>M.attributes[a].code.localeCompare(M.attributes[b].code));
    popup('Сверка справочников · CFIHOS 2.0.0',
        hint('Название отличается только регистром. Отметьте проверенные пары во всей модели. В проекте текст станет закрытым списком. Библиотека останется без изменений.')+
        '<div class="line"><label class="check"><input id="everyPair" type="checkbox">Выбрать все</label><b id="totalPairs"></b></div>'+
        '<div id="proposals">'+rows.map(([id,r])=>'<section><label class="check"><input type="checkbox" value="'+esc(id+':'+r.code)+'">'+
            '<span>'+code(M.attributes[id].code)+' '+esc(attrTitle(id))+'</span></label>'+
            '<div>'+esc(r.source)+' → <b>'+esc(r.name)+'</b></div>'+
            '<details><summary>'+esc(r.code)+' · значений '+count(r.values)+'</summary>'+
            tableView(['Код','Значение'],entries(r.values).map(([k,v])=>[esc(k),esc(v)]))+'</details></section>').join('')+'</div>');
    const boxes=[...el('proposals').querySelectorAll('input')], all=el('everyPair');
    const chosen=()=>boxes.filter(b=>b.checked);
    function sync(){
        invalidate();
        const n=chosen().length;
        all.checked=n===boxes.length;
        all.indeterminate=n>0&&!all.checked;
        el('totalPairs').textContent='Выбрано '+n+' из '+boxes.length;
        el('submit').disabled=!n;
    }
    all.onchange=()=>{boxes.forEach(b=>b.checked=all.checked);sync();};
    el('proposals').onchange=sync;
    transaction=data=>{data.selection=chosen().map(b=>b.value).join(',');};
    sync();
}
async function openForm(action,key='') {
    afterOpen=transaction=null;
    if(action==='compare'){
        const [rule,index]=key.split('/');
        const result=await api({op:'compare',project:current.id,rule,index});
        el('problem').textContent=result.changes.join('\n')||'Совпадает с сохранённой маской';return;
    }
    draft={op:action==='create'?'create':'plan',project:current?.id,generation:current?.generation,action,key};
    if(action==='create'||action==='inherit')return modelForm(action,key);
    if(action==='card')return card(key);
    if(action==='resolve')return resolveLists();
    const titles={metadata:'Параметры модели',class:'Класс',child:'Дочерний класс',attribute:'Атрибут',term:'Справочник',connect:'Связь',
        document:'Требование к документу',assignment:'Ответственность',requirement:'Требование к атрибуту',bind:'Формат для класса',
        nominate:'Назначить маску',rule:'Конструктор маски',copyRule:'Копия маски',block:'Блок маски',profile:'Профиль '+key,
        restore:'Вернуться к наследованию'};
    popup(titles[action]||'Подтвердите изменение',buildForm(action,key),!editable()||action==='profile'&&!current.profile);
    const immutable={requirement:['obj','attr','stage'],assignment:['attr','stage'],
        document:['obj','document','stage'],bind:['obj','attr']};
    if(key && key!=='bulk')for(const name of immutable[action]||[]){
        const field=control(name);
        for(const option of field.options)option.disabled=!option.selected;
    }
}
F.onsubmit=async e=>{
    e.preventDefault();
    if(el('submit').disabled||el('submit').hidden)return;
    el('problem').textContent='';
    el('again').disabled=el('submit').disabled=true;
    try {
        const data={...draft,...Object.fromEntries(new FormData(F))};
        transaction?.(data);
        const confirm=JSON.stringify(data)===savedRequest;
        if(confirm)data.op='apply';
        el('submit').textContent='Обработка…';
        const result=await api(data);
        if(data.op==='plan'){
            savedRequest=JSON.stringify(data);
            el('plan').hidden=false;
            el('plan').textContent=entries(result.counts).map(([k,v])=>(groupNames[k]||k)+' · '+v).join('\n')+'\n'+
                (result.cells||[]).join('\n')+result.impact;
            const repeat=!data.key&&['class','attribute','term','rule','block'].includes(data.action);
            el('again').hidden=!repeat;
            el('submit').textContent=repeat?'Добавить и закрыть':'Сохранить';
            el('submit').scrollIntoView({block:'nearest'});
            return;
        }
        const repeat=e.submitter===el('again');
        el('dialog').close();
        if(data.op==='create'||current.id!==data.project)resetStudio();
        if(['class','inherit'].includes(data.action)) {selected=result.key;page=selected?'classes':'attributes';tab='properties';filter='';}
        if(data.attributes&&!data.selection)page='attributes';
        await refresh(result.id||data.project);
        if(data.action==='attribute'&&result.key){el('attribute').value=result.key;showAttribute();}
        if(repeat&&current?.id===data.project){
            await openForm(data.action==='class'&&data.parent?'child':data.action,data.parent||'');
            if(data.action==='class'){
                control('role').value=data.role;
                control('role').onchange();
            }
            control('reason').value=data.reason;
            (control('code')||control('name'))?.focus();
        }
        notify(data.op==='create'?'Модель создана':'Изменения сохранены');
    } catch(err) {
        el('problem').textContent=err.message;
        el('submit').textContent=savedRequest?'Сохранить':draft.op==='create'?'Создать модель':'Проверить изменения';
    } finally {el('again').disabled=el('submit').disabled=false;}
};
