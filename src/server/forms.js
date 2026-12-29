'use strict';
const input = (name,text,value='',required=false,type='text') => '<label>'+esc(text)+'<input name="'+name+'" type="'+type+'" value="'+esc(value)+'"'+(required?' required':'')+'></label>';
const area = (name,text,value='',rows=3) => '<label>'+esc(text)+'<textarea rows="'+rows+'" name="'+name+'">'+esc(value)+'</textarea></label>';
const select = (name,text,values,value='',required=false) => '<label>'+esc(text)+'<select name="'+name+'"'+(required?' required':'')+'>'+options(values,value)+'</select></label>';
const pair = (...items) => '<div class="pair">'+items.join('')+'</div>';
function rowEditor(container,values,targets,canEdit=editable()) {
    const host=el(container);
    const rows=document.createElement('div');
    const mapping=!!targets;
    host.append(rows);
    function append(id='',name='') {
        const row=document.createElement('div');
        row.className='line entry';
        row.innerHTML=(mapping?'<span>'+esc(targets[id])+'</span>':'<input aria-label="[[t:Code]]" placeholder="[[t:Code]]">')+
            '<textarea aria-label="[[t:Value]]" rows="1" placeholder="'+(mapping?'[[t:External name]]':'[[t:Name]]')+'"></textarea>'+
            (canEdit?'<button type="button" aria-label="[[t:Delete row]]">×</button>':'');
        row.dataset.key=id;
        if(!mapping)row.querySelector('input').value=id;
        row.querySelector('textarea').value=name;
        if(canEdit)row.querySelector('button').onclick=()=>{row.remove();invalidate();};
        else row.querySelectorAll('input,textarea').forEach(f=>f.readOnly=true);
        rows.append(row);
        return row;
    }
    entries(values).forEach(([id,name])=>append(id,name));
    if(canEdit) {
        const addRow=document.createElement('button');
        addRow.type='button';
        addRow.textContent=mapping?'＋ [[t:Add mapping]]':'＋ [[t:Add value]]';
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
    if(el('dialog').dataset.conflict) return;
    savedRequest=null;
    el('again').hidden=true;
    el('plan').hidden=true;
    el('problem').textContent='';
    el('submit').textContent=draft?.op==='create'?'[[t:Create model]]':'[[t:Check changes]]';
}
F.addEventListener('invalid',e=>{
    if(e.target.validity.valueMissing){
        e.target.setCustomValidity('[[t:Complete this required field.]]');
    }
},true);
F.addEventListener('input',e=>e.target.setCustomValidity?.(''));
F.oninput=e=>{if(e.target.name)invalidate();};
el('close').onclick=el('cancel').onclick=()=>el('dialog').close();
function popup(title,body,readOnly=false) {
    delete el('dialog').dataset.conflict;
    el('dialogTitle').textContent=title;
    el('controls').innerHTML=body;
    el('why').hidden=readOnly || draft.op==='create';
    control('reason').disabled=el('why').hidden;
    control('reason').value='';
    el('submit').hidden=readOnly;
    el('submit').disabled=false;
    if(readOnly) el('controls').querySelectorAll('input[name],textarea[name],select').forEach(f=>f.disabled=true);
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
        el('chosen').textContent='[[t:Selected]] · '+chosen.size+'   /   [[t:Including parents and properties · classes]] '+nodes.size+', [[t:attributes]] '+fields.size;
    }
    function update() {
        const role=el('chooseRole').value, attr=role==='attribute';
        const rows=(attr?catalogData.attributes:catalogData.items).filter(c=>(attr||!role||role===c.role)&&
            (!el('pickedOnly').checked||chosen.has((attr?'@':'')+c.uid))&&matches(c,el('libSearch').value));
        out.innerHTML=rows.slice(0,150).map(c=>{
            const id=(attr?'@':'')+c.uid;
            const note=attr?'[[t:Attribute]]':roleNames[c.role]+' · '+c.count+' [[t:props]].';
            return '<div class="pickRow"><label><input type="checkbox" value="'+esc(id)+'"'+(chosen.has(id)?' checked':'')+'>'+
                '<span>'+esc(c.ru||c.name)+'<small>'+esc(c.code+' · '+note)+'</small></span></label>'+
                (!attr&&children.has(id)?'<button type="button" class="link" data-branch="'+esc(id)+'">＋ [[t:Branch]]</button>':'')+'</div>';
        }).join('')+(rows.length>150?hint('[[t:Showing first]] 150. [[t:Refine your search]].'):rows.length?'':hint('[[t:No matches]]'));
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
            '[[t:Independent records with new]] ID [[t:and suffix]] -LOCAL. [[t:Codes, parents and properties are editable. The copy receives no base updates]].':
            '[[t:Source codes and hierarchy are fixed. You can remove property overrides. The project pins the base version]].';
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
        if(d.mode==='some'&&!chosen.size)throw Error('[[t:Select classes or attributes]].');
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
    const choices={...(create&&!fromSource?{empty:'[[t:From scratch]]'}:{}),...(info?{some:'[[t:Subset of]] CFIHOS · [[t:classes and attributes]]',all:'[[t:Entire active]] CFIHOS 2.0.0'}:{}),
        ...(create&&!fromSource&&editions.length?{published:'[[t:Published revision]] · '+current.name}:{})};
    const attr=key.startsWith('@');
    const item=attr?info?.attributes.find(c=>c.uid===key.slice(1)):info?.items.find(c=>c.uid===key);
    const targets=Object.fromEntries(availableProjects.filter(p=>p.actions.includes('edit')).map(p=>[p.id,p.name+' · '+p.revision+' · '+p.id.slice(0,6)]));
    const fields=create?'<fieldset id="projectFields">'+pair(input('name','[[t:Model name]]','',true),input('code','[[t:Project code]]'))+
        (fromSource?'':area('description','[[t:Description]]','',2))+'</fieldset>':'';
    afterOpen=()=>installPicker(key);
    popup(fromSource?'CFIHOS → [[t:project]]':create?'[[t:New model]]':'[[t:Add from]] CFIHOS',
        (fromSource?select('target','[[t:Add to]]',{'':'[[t:New project]]',...targets}):'')+
        fields+warning+select('mode','[[t:Contents]]',choices,key==='*'?'all':create&&!key?'empty':'some')+
        (choices.published?select('edition','[[t:Base snapshot]]',Object.fromEntries(editions.map(v=>[v,v])),editions.at(-1)):'')+
        '<div id="method">'+select('method','[[t:Method]]',{inherit:'[[t:Inherit from]] CFIHOS',copy:'[[t:Transfer independent copy]]'})+
        '<p id="methodNote" class="hint"></p></div>'+
        '<div id="selection"><div class="line"><input type="search" id="libSearch" placeholder="[[t:Code or name]]" aria-label="[[t:Search in]] CFIHOS" value="'+esc(item?.code)+'">'+
        pick('chooseRole','[[t:Item type]]',{'':'[[t:All classes]]',...roleNames,attribute:'[[t:Attributes]]'},attr?'attribute':'')+'</div>'+
        '<div class="line"><b id="chosen"></b><label class="check"><input type="checkbox" id="pickedOnly">[[t:Selected items]]</label>'+
        '<button type="button" class="link" id="clearPicks">[[t:Clear selection]]</button></div><div id="matches"></div></div>'+
        '<div id="full">'+hint('[[t:Inherit the entire active model]] · '+(info?.items.length||0)+' [[t:classes and]] '+(info?.properties||0)+' [[t:attributes. Define stages and obligations in the project. Check lists without exact references]].')+'</div>');
}
async function card(key) {
    const data=await api({op:'card',uid:key});
    const c=data.item;
    const rows=items=>items.map(r=>[r.target?link(r.cells[0],'card',r.target):esc(r.cells[0]),
        esc(r.cells.slice(1).join(' · ')),esc(r.detail),esc(r.source)]);
    popup(c.ru||c.name,code(c.code)+hint(roleNames[c.role]+' · '+c.name)+hint(c.definition)+editBtn('[[t:Add to model]]','inherit',key)+
        (current.reference&&canCreate?btn('[[t:To project]]…','create',key,'primary'):'')+
        ['properties','relations','documents'].map((group,i)=>'<details'+(!i?' open':'')+'><summary>'+
            ['[[t:Properties]]','[[t:Relationships]]','[[t:Documents and conditions]]'][i]+' · '+data[group].length+'</summary>'+
            tableView(['[[t:Name]]','[[t:Parameters]]','[[t:Description]]','[[t:Source]]'],rows(data[group]))+'</details>').join(''),true);
}
function attributeForm(key) {
    const a=M.attributes[key] || {}, chain=M.layers[key];
    const layerNames={base:'[[t:Base]]',corporate:'[[t:Corporate]]',customer:'[[t:Customer]]',project:'[[t:Project]]'};
    const layers=chain?tableView(['[[t:Layer]]','[[t:Name]]','[[t:Reason]]',''],entries(chain).map(([level,x])=>[
        esc(layerNames[level]),esc(x.value.ru),esc(x.reason),level==='base'?'':editBtn('[[t:Revert]]','restore',key+'/'+level)]))+
        (chain.base.datatype?hint([chain.base.datatype,chain.base.width,chain.base.dimension,chain.base.picklist].filter(Boolean).join(' · ')):'')+
        (chain.base.unresolved?hint('[[t:No exact list reference. Enter verified values in the project]].'):'')+
        select('layer','[[t:Change layer]]',{project:'[[t:Project]]',customer:'[[t:Customer]]',corporate:'[[t:Corporate]]'}):'';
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
    return (source?hint(originName(key)+' · '+source.uid):'')+layers+pair(input('code','[[t:Code]]',a.code,true),select('kind','[[t:Data type]]',current.kinds,a.kind))+
        pair(input('ru','[[t:Name]] RU',a.ru,true),input('en','[[t:Name]] EN',a.en))+
        area('definition','[[t:Definition]] RU',a.definition)+area('english','[[t:Definition]] EN',a.english,2)+
        '<div id="bounds">'+pair(input('quantity','[[t:Quantity]]',a.quantity,true).replace('<input','<input list="quantities"'),
        input('unit','[[t:Unit]]',a.unit).replace('<input','<input list="unitList"'))+
        '<datalist id="quantities">'+Object.keys(current.units).map(q=>'<option>'+esc(q)+'</option>').join('')+
        '</datalist><datalist id="unitList"></datalist>'+hint('[[t:For custom quantities, use the Project · Power format and specify a unit]].')+
        pair(input('low','[[t:Minimum]]',a.low),input('high','[[t:Maximum]]',a.high))+'</div>'+
        '<div id="digits">'+input('length','[[t:Exact length]]',a.length)+'</div>'+
        '<div id="codes"><h3>[[t:List values]]</h3><div id="values"></div></div>'+
        input('example','[[t:Example]]',a.example)+(uses.length?'<h3>[[t:Mask usage]]</h3>'+uses.map(([k,r])=>link(r.name,'rule',k)).join(' '):'')+
        (key&&!chain?editBtn('[[t:Delete attribute]]','removeAttribute',key,'danger'):'');
}
function orderEditor(rule) {
    const blocks=rule.order?.slice()||[];
    const obj=el('testClass');
    const host=el('sequence');
    let start;
    const inspect=tester(el('sample'),()=>{
        if(!blocks.length)throw Error('[[t:Add a mask block]].');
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
            (editable()?['↑','↓','[[t:Copy]]','×'].map((s,n)=>'<button type="button" data-move="'+n+'">'+s+'</button>').join(''):'')+'</div>').join('');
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
function orderTemplate(template) {
    const steps=templateRows(template), host=el('templateSteps');
    let dragged;
    transaction=data=>{data.positions=JSON.stringify(steps.map(([id])=>id));};
    function draw(){
        const button=(delta,label,disabled)=>'<button type="button" data-shift="'+delta+'" aria-label="'+label+
            '" '+(disabled?'disabled':'')+'>'+(delta<0?'↑':'↓')+'</button>';
        host.innerHTML=steps.map(([key,row],i)=>'<div class="step line" draggable="true" data-index="'+i+'">'+
            '<b>'+(i+1)+'</b><span>'+esc(registerTitle(key))+' · '+esc(registerTitle(row.Element))+
            ' · '+code(templateSource(row))+'</span>'+button(-1,'[[t:Move up]]',!i)+
            button(1,'[[t:Move down]]',i===steps.length-1)+'</div>').join('');
    }
    function move(from,to){
        if(!Number.isInteger(from)||!Number.isInteger(to)||from===to||to<0||to>=steps.length)return;
        steps.splice(to,0,steps.splice(from,1)[0]);
        invalidate();draw();
        const row=host.children[to];
        (row.querySelector('[data-shift="'+Math.sign(to-from)+'"]:enabled')||row.querySelector('button:enabled'))?.focus();
    }
    host.onclick=e=>{
        const target=e.target.closest('[data-shift]');
        if(!target)return;
        const i=Number(target.closest('.step').dataset.index);
        move(i,i+Number(target.dataset.shift));
    };
    host.ondragstart=e=>{dragged=Number(e.target.closest('.step').dataset.index);};
    host.ondragend=()=>{dragged=undefined;};
    host.ondragover=e=>e.preventDefault();
    host.ondrop=e=>{
        e.preventDefault();
        move(dragged,Number(e.target.closest('.step')?.dataset.index));
        dragged=undefined;
    };
    draw();
}
function buildForm(action,key) {
    const c=C[key]||{}, sourceKey=key.split('/'), [obj,attr,s]=sourceKey;
    const objOpts=classOptions();
    const stages=Object.fromEntries(entries(M.stages).filter(([id])=>id!==M.basis.stage));
    const opt=(name,title,list,value)=>select(name,title,{'':'[[t:Select]]…',...list},value,true);
    const del=(group)=>key?editBtn('[[t:Delete record]]','delete',group+':'+key,'danger'):'';
    switch(action) {
        case 'range':{
            const many=(name,title,keys,label)=>'<label>'+title+'<select required multiple size="7" name="'+name+'">'+
                keys.map(id=>'<option selected value="'+esc(id)+'">'+esc(label(id))+'</option>').join('')+'</select></label>';
            draft.stage=stage;
            afterOpen=()=>{transaction=data=>{
                for(const name of ['objects','columns'])data[name]=Array.from(control(name).selectedOptions,o=>o.value).join(',');
            };};
            return hint(M.stages[stage]+' · [[t:Local exceptions are protected.]]')+
                pair(many('objects','[[t:Classes]]',matrixSlice.rows,cls),many('columns','[[t:Attributes]]',matrixSlice.cols,attrTitle))+
                select('state','[[t:Requirement]]',current.states,'required',true);
        }
        case 'policy':{
            const checks={translation:'[[t:Translation]]',pending:'[[t:Unresolved requirements]]',units:'[[t:Units]]',
                numbering:'[[t:Naming templates]]',configuration:'[[t:Configurations]]'};
            const levels={error:'[[t:Error]]',warning:'[[t:Warning]]',suggestion:'[[t:Suggestion]]',hint:'[[t:Hint]]',off:'[[t:Disabled]]'};
            return entries(current.policy).map(([k,value])=>select(k,checks[k]||k,levels,value)).join('')+
                select('reset','[[t:Restore defaults]]',{no:'[[t:No]]',yes:'[[t:Yes]]'});
        }
        case 'designSchema':
            afterOpen=()=>designSchema(key);
            return hint(registerTitle(key))+'<div id="designer"></div><h3>[[t:Preview]]</h3><div id="sampleForm"></div>';
        case 'activateSchema':{
            const section=registerSection;
            registerSection='instance';
            try{
                draft.action='register';
                draft.key='';
                afterOpen=()=>{control('Schema').value=key;};
                return registerForm('');
            }finally{registerSection=section;}
        }
        case 'migrateSchema':{
            const schema=rec(key).Schema;
            const choices=registerRows('schema').filter(([k,r])=>k!==schema&&r.Namespace===rec(schema).Namespace);
            return hint(registerTitle(key)+' · '+schema+' · '+(rec(schema).Version||''))+
                select('schema','[[t:Configuration schema]]',{'':'—',...Object.fromEntries(
                    choices.map(([k,r])=>[k,registerTitle(k)+' · '+(r.Version||'')]))},'',true)+
                hint('[[t:Values follow matching group and field names. Undo restores the previous schema before check-in.]]');
        }
        case 'configuration':return configurationForm(key);
        case 'orderTemplate':
            afterOpen=()=>orderTemplate(key);
            return hint(registerTitle(key)+' · [[t:Changes affect every class using this template.]]')+
                '<div id="templateSteps" aria-live="polite"></div>';
        case 'register':return registerForm(key);
        case 'metadata':return pair(input('name','[[t:Name]]',current.name,true),input('code','[[t:Code]]',current.code))+area('description','[[t:Description]]',current.description)+hint('[[t:Identifier]] · '+current.id);
        case 'class':case 'child':{
            const child=action==='child', existing=key&&!child, own=!existing||c.origin.source==='PROJECT';
            const meta=existing?M.definitions?.['class/'+key]||{}:{};
            const parent=child?key:existing?parents[key]:'';
            draft.action='class';if(child)draft.key='';
            afterOpen=()=>{
                control('role').disabled=!!existing || !editable();
                control('code').readOnly=!own;
                control('role').onchange=()=>{
                    const role=control('role').value;
                    el('classField').innerHTML=aspectField('classification',role==='document'?'[[t:Document type]]':'[[t:Discipline]]',
                        classAspects[role],meta.classification);
                    el('classCycle').innerHTML=select('cycle','[[t:Life cycle]]',{'':'—',
                        ...registerOptions('cycle',(_,r)=>r.Role===role)},meta.cycle);
                    if(!editable())for(const field of ['classification','cycle'])control(field).disabled=true;
                    const choices=classOptions(control('role').value);
                    if(existing)delete choices[key];
                    control('parent').innerHTML=options({'':'[[t:No parent]]',...choices},parent);
                };
                control('role').onchange();
                control('parent').disabled=!own || !editable();
            };
            return pair(select('role','[[t:Role]]',roleNames,c.role),input('code','[[t:Code]]',existing?c.code:'',true))+
                input('name','[[t:Name]]',existing?titleOf(key):'',true)+select('parent','[[t:Parent]]',{})+
                pair(select('abstract','[[t:Abstract]]',{'no':'[[t:No]]','yes':'[[t:Yes]]'},meta.abstract?'yes':'no'),
                     select('obsolete','[[t:Obsolete]]',{'no':'[[t:No]]','yes':'[[t:Yes]]'},meta.obsolete?'yes':'no'))+
                 '<div id="classCycle"></div>'+pair('<div id="classField"></div>',
                     input('sortOrder','[[t:Sort order]]',String(meta.sortOrder??'')))+
                (existing&&own?editBtn('[[t:Retire class]]','retire',key,'danger'):'')+
                (!own?hint('[[t:The project controls the name. Source codes and hierarchy are fixed]].'):'');
        }
        case 'permissible':case 'constraints':return constraintsForm(action,key);
        case 'attribute':return attributeForm(key);
        case 'term':draft.group=dictionary;return input('name',groups[dictionary],M[dictionary][key],true)+
            (key?editBtn('[[t:Delete]]','removeTerm',key,'danger'):'');
        case 'removeTerm':draft.group=dictionary;return hint(M[dictionary][key]);
        case 'restore':draft.key=obj;draft.layer=attr;return hint('[[t:Remove override and recalculate effective value]].');
        case 'delete':{
            const pos=key.indexOf(':');draft.group=key.slice(0,pos);draft.key=key.slice(pos+1);
            return hint('[[t:Section]] "'+groupNames[draft.group]+'". [[t:The server checks dependencies before deletion]].');
        }
        case 'connect':return opt('tag','[[t:Functional position]]',classOptions('tag'),selected)+opt('equipment','[[t:Physical equipment]]',classOptions('equipment'),selected);
        case 'document':{
            const old=M.documents[key]||{};
            return opt('obj','[[t:Object class]]',{...classOptions('tag'),...classOptions('equipment')},obj||selected)+
                opt('document','[[t:Document class]]',classOptions('document'),attr||selected)+pair(opt('stage','[[t:Stage]]',stages,s||stage),
                opt('discipline','[[t:Discipline]]',M.disciplines,old.discipline))+select('state','[[t:Obligation]]',current.states,old.state||'required')+del('documents');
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
                if(req&&!multi){
                    const update=()=>{
                        const cell=effective('requirements',control('obj').value).get(control('attr').value+'/'+control('stage').value);
                        const policy=cell?.value.evidencePolicy;
                        control('evidence').value=policy?.evidence||'';
                        control('criticality').value=policy?.criticality||'';
                    };
                    for(const field of ['obj','attr','stage'])control(field).addEventListener('change',update);
                    update();
                    control('evidence').onchange=()=>{if(!control('evidence').value)control('criticality').value='';};
                }
            };
            const multi=req && key==='bulk';
            const inherited=req && key && !multi && !old && effective('requirements',obj).get(attr+'/'+s);
            if(multi)transaction=data=>{data.obj=Array.from(control('obj').selectedOptions,o=>o.value).join(',');};
            return (multi?'<label>[[t:Classes]] · Ctrl [[t:or]] Shift [[t:to select multiple items]]<select name="obj" multiple required size="6">'+options(objOpts,selected)+'</select></label>'+
                select('replace','[[t:Local exceptions]]',{no:'[[t:Save]]',yes:'[[t:Replace]]'}) :
                req?opt('obj','[[t:Class]]',objOpts,obj||selected):'')+opt('attr','[[t:Attribute]]',attrOptions(),aid)+
                pair(opt('stage','[[t:Stage]]',stages,sid),req?select('state','[[t:Requirement]]',current.states,old?.state||inherited?.value?.state||'required'):'')+
                (inherited?hint('[[t:From class]] "'+titleOf(inherited.owner)+'". [[t:Saving creates a local exception]].'):'')+
                (req&&!multi?pair(select('evidence','[[t:Evidence type]]',{'':'[[t:Not specified]]',...evidenceTypes}),
                    select('criticality','[[t:Criticality]]',{'':'[[t:By obligation]]',...criticalityNames}))+
                    hint('[[t:The basic format omits evidence requirements. Choose EDWall-3D to include them.]]'):'')+
                hint('[[t:Responsibility is shared for this attribute at the selected stage. Configure lists in]] "[[t:Dictionaries]]".')+
                pair(select('discipline','[[t:Discipline]]',{'':'[[t:Unset]]',...M.disciplines}),select('source','[[t:Source]]',{'':'[[t:Unassigned]]',...M.sources}))+
                (old?del('requirements'):!req?del('assignments'):'');
        }
        case 'bind':{
            const item=M.bindings[key]||{};
            return opt('obj','[[t:Class]]',objOpts,obj||selected)+opt('attr','[[t:Attribute]]',attrOptions(),attr||el('attribute').value)+
                select('enabled','[[t:Applicability]]',{yes:'[[t:Available]]',no:'[[t:Unavailable]]'},item.enabled===false?'no':'yes')+
                area('codes','[[t:One code per line. Leave blank for attribute format]]',(item.codes||[]).join('\n'))+del('bindings');
        }
        case 'nominate':return opt('obj','[[t:Class]]',objOpts,selected)+select('rule','[[t:Mask]]',{'':'[[t:Remove assignment and inherit]]',
            ...Object.fromEntries(entries(M.rules).map(([k,r])=>[k,r.name]))},localMasks(selected)[0]?.rule);
        case 'attachMask':{
            if(key){
                draft.rule=key;
                return hint(M.rules[key].name)+opt('obj','[[t:Class]]',
                    Object.fromEntries(entries(objOpts).filter(([obj])=>!localMasks(obj).some(row=>row.rule===key))),selected);
            }
            draft.obj=selected;
            const available=Object.fromEntries(entries(M.rules).filter(([rule])=>
                !localMasks(selected).some(row=>row.rule===rule)).map(([rule,row])=>[rule,row.name]));
            const inherits=!localMasks(selected).length&&lineage(selected).slice(1).some(obj=>localMasks(obj).length);
            if(!count(available))afterOpen=()=>{el('why').hidden=el('submit').hidden=true;};
            return hint(cls(selected))+(inherits?hint('[[t:The first local mask replaces inherited masks.]]'):'')+
                (count(available)?opt('rule','[[t:Mask]]',available):hint('[[t:No other masks are available.]]'))+
                editBtn('＋ [[t:Create mask]]','rule');
        }
        case 'detachMask':{
            draft.obj=selected;
            draft.rule=key;
            const inherits=localMasks(selected).length===1&&lineage(selected).slice(1).some(obj=>localMasks(obj).length);
            return hint(M.rules[key].name+' · '+cls(selected))+
                (inherits?hint('[[t:Removing the last local mask restores inherited masks.]]'):'');
        }
        case 'block':{
            const block=M.blocks[key]||{};
            return input('name','[[t:Block name]]',block.name,true)+hint('[[t:Select one block source]].')+
                select('attr','[[t:Attribute]]',{'':'[[t:Regular expression]]',...attrOptions()},block.attribute)+input('regex','[[t:Fragment]] Regex',block.regex)+
                entries(M.rules).filter(([,r])=>r.order.includes(key)).map(([k,r])=>link(r.name,'rule',k)).join(' ')+del('blocks');
        }
        case 'rule':case 'copyRule':{
            const rule=M.rules[key]||{}, copy=action==='copyRule';
            if(copy){draft.action='rule';draft.key='';}
            afterOpen=()=>orderEditor(rule);
            return input('name','[[t:Mask name]]',copy?rule.name+' · [[t:copy]]':rule.name,true)+
                '<input type="hidden" name="order"><div id="sequence"></div>'+
                (editable()?'<div class="line">'+pick('blockPick','[[t:Block]]',Object.fromEntries(entries(M.blocks).map(([k,b])=>[k,b.name])))+
                '<button type="button" id="append">＋ [[t:Insert block]]</button></div>':'')+
                hint('[[t:Example and class validation]]')+pick('testClass','[[t:Test mask]]',objOpts,selected)+'<div id="sample"></div>'+
                (key&&!copy?editBtn('[[t:Link to class]]','attachMask',key):'')+
                (M.rule_history[key]||[]).map((row,i)=>btn('[[t:Compare with version]] '+row.generation,'compare',key+'/'+i)).join(' ')+
                (copy?'':del('rules'));
        }
        case 'profile':{
            draft.destination=key;
            const old=M.profiles[key]||{};
            const canEdit=editable()&&current.profile;
            afterOpen=()=>rowEditor('mappings',old.mappings,current.targets,canEdit);
            return pair(select('dialect','[[t:Dialect]]',{'Soma-1':'Soma-1','Soma-1 без альтернатив':'Soma-1 [[t:without alternatives]]',...(key==='Synapse'?{ECMAScript:'ECMAScript'}:{})},old.dialect||(key==='Synapse'?'ECMAScript':'Soma-1')),
                input('limit','[[t:Character limit]]',old.limit||2048,true,'number'))+
                (canEdit?'<label>[[t:Model item]]'+pick('mapTarget','[[t:Object]]',current.targets)+'</label>':'')+
                '<div id="mappings"></div>'+(canEdit&&old.dialect?del('profiles'):'');
        }
        case 'retire':return hint('[[t:Retire from active classes]] · '+cls(key));
        case 'removeAttribute':return hint('[[t:Delete]] · '+attrTitle(key));
        case 'disconnect':return hint('[[t:Unlink functional position and equipment]].');
        default:throw Error('[[t:Unknown command]].');
    }
}
async function resolveLists() {
    const request=draft;
    const {items}=await api({op:'suggest',project:request.project});
    if(request!==draft || current?.id!==request.project)return;
    if(!count(items))return popup('[[t:Reconcile with]] CFIHOS',hint('[[t:No unambiguous matches without edits. Check each attribute manually]].'),true);
    const rows=entries(items).sort(([a],[b])=>M.attributes[a].code.localeCompare(M.attributes[b].code));
    popup('[[t:Check lists]] · CFIHOS 2.0.0',
        hint('[[t:Only letter case differs. Select verified pairs across the model. Project text becomes a closed list. The library stays unchanged]].')+
        '<div class="line"><label class="check"><input id="everyPair" type="checkbox">[[t:Select all]]</label><b id="totalPairs"></b></div>'+
        '<div id="proposals">'+rows.map(([id,r])=>'<section><label class="check"><input type="checkbox" value="'+esc(id+':'+r.code)+'">'+
            '<span>'+code(M.attributes[id].code)+' '+esc(attrTitle(id))+'</span></label>'+
            '<div>'+esc(r.source)+' → <b>'+esc(r.name)+'</b></div>'+
            '<details><summary>'+esc(r.code)+' · [[t:values]] '+count(r.values)+'</summary>'+
            tableView(['[[t:Code]]','[[t:Value]]'],entries(r.values).map(([k,v])=>[esc(k),esc(v)]))+'</details></section>').join('')+'</div>');
    const boxes=[...el('proposals').querySelectorAll('input')], all=el('everyPair');
    const chosen=()=>boxes.filter(b=>b.checked);
    function sync(){
        invalidate();
        const n=chosen().length;
        all.checked=n===boxes.length;
        all.indeterminate=n>0&&!all.checked;
        el('totalPairs').textContent='[[t:Selected]] '+n+' [[t:of]] '+boxes.length;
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
        el('problem').textContent=result.changes.join('\n')||'[[t:Matches saved mask]]';return;
    }
    draft={op:action==='create'?'create':'plan',project:current?.id,generation:current?.generation,action,key};
    if(action==='create'||action==='inherit')return modelForm(action,key);
    if(action==='card')return card(key);
    if(action==='resolve')return resolveLists();
    const titles={designSchema:'[[t:Design form]]',activateSchema:'[[t:Activate configuration]]',migrateSchema:'[[t:Change schema]]',orderTemplate:'[[t:Reorder elements]]',policy:'[[t:Validation policy]]',configuration:action==='configuration'?registerTitle(key):'',range:'[[t:Edit range]]',register:registerNames[key?sectionOf(key):registerSection],permissible:'[[t:Permissible attribute]]',constraints:'[[t:Attribute constraints]]',metadata:'[[t:Model settings]]',class:'[[t:Class]]',child:'[[t:Child class]]',attribute:'[[t:Attribute]]',term:'[[t:Dictionary]]',connect:'[[t:Relationship]]',
        document:'[[t:Document requirement]]',assignment:'[[t:Responsibility]]',requirement:'[[t:Attribute requirement]]',bind:'[[t:Class format]]',
        nominate:'[[t:Assign mask]]',attachMask:'[[t:Link mask]]',detachMask:'[[t:Unlink mask]]',
        rule:'[[t:Mask designer]]',copyRule:'[[t:Copy mask]]',block:'[[t:Mask block]]',profile:'[[t:Profile]] '+profileLabel(key),
        restore:'[[t:Restore inheritance]]'};
    popup(titles[action]||'[[t:Confirm change]]',buildForm(action,key),!editable()||action==='profile'&&!current.profile);
    const immutable={requirement:['obj','attr','stage'],assignment:['attr','stage'],
        document:['obj','document','stage'],bind:['obj','attr']};
    if(key && key!=='bulk')for(const name of immutable[action]||[]){
        const field=control(name);
        for(const option of field.options)option.disabled=!option.selected;
    }
}
function revealFormMessage(message){
    // Sticky controls remain visible while the form scrolls underneath them.
    const top=F.querySelector(':scope > .line').getBoundingClientRect().bottom+8;
    const bottom=F.querySelector('footer').getBoundingClientRect().top-8;
    const bounds=message.getBoundingClientRect();
    if(bounds.top<top||bounds.bottom>bottom){
        const offset=bounds.height>bottom-top||bounds.top<top?bounds.top-top:bounds.bottom-bottom;
        el('dialog').scrollTop+=offset;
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
        el('submit').textContent='[[t:Processing]]…';
        const result=await api(data);
        if(data.op==='plan'){
            savedRequest=JSON.stringify(data);
            el('plan').hidden=false;
            el('plan').textContent=entries(result.counts).map(([k,v])=>(groupNames[k]||k)+' · '+v).join('\n')+'\n'+
                (result.cells||[]).join('\n')+result.impact;
            const repeat=!data.key&&['class','attribute','term','rule','block'].includes(data.action);
            el('again').hidden=!repeat;
            el('submit').textContent=repeat?'[[t:Add and close]]':'[[t:Save]]';
            revealFormMessage(el('plan'));
            return;
        }
        const repeat=e.submitter===el('again');
        el('dialog').close();
        if(data.op==='create'||current.id!==data.project)resetStudio();
        if(['class','inherit'].includes(data.action)) {selected=result.key;page=selected?'classes':'attributes';tab='properties';filter='';}
        if(data.action==='register'){
            registerSelection=result.key;
            if(result.key&&data.section==='instance'){page='registers';registerSection='instance';}
        }
        if(data.attributes&&!data.selection)page='attributes';
        await refresh(result.id||data.project);
        if(['attachMask','detachMask'].includes(data.action)){
            el('canvas').querySelector('[data-act="attachMask"]')?.focus();
        }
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
        notify(data.op==='create'?'[[t:Model created]]':'[[t:Changes saved]]');
    } catch(err) {
        if(!el('dialog').dataset.conflict){
            el('problem').textContent=err.message;
            el('submit').textContent=savedRequest?'[[t:Save]]':draft.op==='create'?'[[t:Create model]]':'[[t:Check changes]]';
            revealFormMessage(el('problem'));
        }
    } finally {el('again').disabled=el('submit').disabled=!!el('dialog').dataset.conflict;}
};

function constraintsForm(action,key){
    const local=action==='permissible', lib=M.definitions?.['attribute/'+key];
    const inherited=local&&lineage(selected).slice(1).map(id=>M.definitions?.['property/'+id+'/'+key]).find(Boolean);
    const record=M.definitions?.[local?'property/'+selected+'/'+key:'attribute/'+key];
    const row=record||inherited||lib||{};
    const many=(name,title,items,ids)=>'<label>'+title+'<select multiple size="5" name="'+name+'">'+
        entries(items).map(([k,v])=>'<option value="'+esc(k)+'"'+(ids.includes(k)?' selected':'')+'>'+esc(v)+'</option>').join('')+'</select></label>';
    const types={String:'[[t:String]]',Integer:'[[t:Integer]]',Decimal:'[[t:Decimal]]',Boolean:'[[t:Boolean]]'};
    const checks={'':'[[t:No validation]]',ValueRangeInclusive:'[[t:Inclusive range]]',RegularExpression:'Regex',
                  Enumeration:'[[t:Enumeration]]',Association:'[[t:Association]]'};
    if(local)draft.owner=selected;
    afterOpen=()=>{
        const mode=control('validation');
        mode.onchange=()=>{
            el('associationFields').hidden=mode.value!=='Association';
            el('enumerationField').hidden=mode.value!=='Enumeration';
            el('constraintField').hidden=!mode.value||mode.value==='Association'||(mode.value==='Enumeration'&&control('enumeration').value);
        };
        control('enumeration').onchange=mode.onchange;
        const measure=control('measure');
        measure.onchange=()=>{
            const possible=registerRows('allowed').filter(([,r])=>r.Measure===measure.value&&
                (r.Obsolete??rec(r.Unit).Obsolete)!=='true').map(([,r])=>r.Unit);
            control('unit').innerHTML=options({'':'—',...registerOptions('unit',k=>possible.includes(k))},row.unit);
            if(measure.value){control('UomRequired').value='true';control('dataType').value='Decimal';}
        };
        measure.onchange();
        mode.onchange();
        if(local&&key)control('attr').disabled=true;
        if(local&&!key)control('attr').onchange=()=>openForm(action,control('attr').value);
        if(local&&lib)control('dataType').disabled=true;
        transaction=data=>{
            data.attr=key||control('attr').value;
            data.dataType=control('dataType').value;
            for(const id of ['roles','targets','alsoAssign'])if(control(id))
                data[id]=Array.from(control(id).selectedOptions,o=>o.value).join(',');
        };
    };
    const attrs=Object.fromEntries(entries(attrOptions()).filter(([id])=>
        !local||!M.definitions?.['attribute/'+id]||M.definitions['attribute/'+id].roles.includes(C[selected].role)));
    return (local?select('attr','[[t:Attribute]]',{'':'[[t:Select]]…',...attrs},key,true)+
        input('label','[[t:Local label]]',row.label):hint(attrOptions()[key])+aspectField('folder','[[t:Group]]','AttributeGroups',row.group)+
        many('roles','[[t:Applicable roles]]',roleNames,row.roles||Object.keys(roleNames)))+
        input('Aspect','[[t:Aspect]]',row.Aspect)+
        pair(select('dataType','[[t:Data type]]',types,row.type||(M.attributes[key]?.kind==='decimal'?'Decimal':'String')),
            input('size','[[t:Maximum size]]',row.size))+
        pair(input('minimum','[[t:Min occurs]]',row.minimum??'0',true),input('maximum','[[t:Max occurs]] (unbounded)',row.maximum??'1',true))+
        pair(referenceSelect('measure','[[t:Measure class]]','measure',row.measure),select('unit','[[t:Unit]]',{}))+
        select('UomRequired','[[t:Unit required]]',{false:'[[t:No]]',true:'[[t:Yes]]'},row.UomRequired)+
        pair(select('Presence','[[t:Presence]]',presenceNames,row.Presence),
            aspectField('Discipline','[[t:Discipline]]','Disciplines',row.Discipline))+
        select('validation','[[t:Validation]]',checks,row.validation)+
        '<div id="enumerationField">'+referenceSelect('enumeration','[[t:Enumeration]]','enumeration',row.enumeration)+'</div>'+
        '<div id="constraintField">'+area('constraint','[[t:Bounds (min,max), regex or codes (one per line)]]',row.constraint)+'</div>'+
        '<div id="associationFields">'+aspectField('relation','[[t:Association type]]','AssociationTypes',row.relation)+
        many('targets','[[t:Target classes]]',classOptions(),row.targets||[])+'</div>'+
        area('examples','[[t:Test values (one per line, not saved)]]','',2)+
        (local&&key?many('alsoAssign','[[t:Also assign to classes without a direct assignment]]',
            Object.fromEntries(entries(classOptions()).filter(([id])=>id!==selected&&
                (!lib||lib.roles.includes(C[id].role))&&!M.definitions?.['property/'+id+'/'+key])),[]):
            !local&&record?select('followLibrary','[[t:Update matching constraints and keep local overrides]]',
                {no:'[[t:No]]',yes:'[[t:Yes]]'}):'')+
        (record?select('remove','[[t:Remove assignment]]',{no:'[[t:No]]',yes:'[[t:Yes]]'}):'');
}
