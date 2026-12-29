'use strict';
function packageInstructions() {
    return hint('[[t:Select one Excel workbook (.xlsx) or all CSV files for your format.]]')+
        '<ul class="packageFormats">'+
        '<li>1.0.0 · [[t:22 CSV files]]</li><li>1.1.0 · [[t:23 CSV files]]</li>'+
        '<li>2.0.0 · [[t:27 CSV files]]</li></ul>';
}
function packageInput(id, label) {
    return '<div class="packageInput" id="'+id+'Picker">'+
        '<input type="file" hidden multiple accept=".xlsx,.csv" id="'+id+'" aria-label="'+esc(label)+'">'+
        '<button type="button" id="'+id+'Choose" aria-describedby="'+id+'Count">'+esc(label)+'</button>'+
        '<output id="'+id+'Count" for="'+id+'" aria-live="polite">[[t:Files selected]] · 0</output></div>';
}
function bindPackageInput(id) {
    const field=el(id), button=el(id+'Choose'), count=el(id+'Count');
    button.onclick=()=>{if(!field.disabled)field.click();};
    field.addEventListener('change',()=>{count.textContent='[[t:Files selected]] · '+field.files.length;});
    return field;
}
const pages = {classes:'[[t:Classes]]',attributes:'[[t:Attributes]]',matrix:'[[t:Matrix]]',relations:'[[t:Relationships]]',
    documents:'[[t:Documents]]',tags:'[[t:Tagging]]',terms:'[[t:Dictionaries]]',registers:'[[t:Reference data]]',profiles:'[[t:Profiles]]',definitions:'[[t:Definitions]]',library:'CFIHOS'};
const roleNames = {tag:'[[t:Functional positions]]',equipment:'[[t:Equipment]]',document:'[[t:Documents]]',general:'[[t:General]]'};
const evidenceTypes = {dataSheet:'[[t:Data sheet]]',certificate:'[[t:Certificate]]',register:'[[t:Register entry]]'};
const criticalityNames = {blocking:'[[t:Blocking]]',advisory:'[[t:Advisory]]'};
function policyLabel(policy) {
    return policy ? evidenceTypes[policy.evidence]+' · '+criticalityNames[policy.criticality] : '';
}
const groups = {stages:'[[t:Stages]]',disciplines:'[[t:Disciplines]]',sources:'[[t:Data sources]]'};
const sections = {properties:'[[t:Properties]]',network:'[[t:Schema]]',relations:'[[t:Relationships]]',documents:'[[t:Documents]]',tags:'[[t:Mask]]',source:'[[t:Origin]]'};
const groupNames = {...groups,attributes:'[[t:Attributes]]',classes:'[[t:Classes]]',parents:'[[t:Parents]]',relations:'[[t:Relationships]]',
    requirements:'[[t:Requirements]]',assignments:'[[t:Owners]]',bindings:'[[t:Class values]]',nominations:'[[t:Assignments]]',
    rules:'[[t:Masks]]',blocks:'[[t:Blocks]]',profiles:'[[t:Profiles]]',documents:'[[t:Documents]]',basis:'[[t:Base]]',layers:'[[t:Inheritance]]',
    definitions:'[[t:Definitions]]',metadata:'[[t:Model]]'};
const esc = v => String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const entries = obj => Object.entries(obj || {});
const count = obj => entries(obj).length;
const btn = (label, action, key='', style='') => '<button type="button" class="'+style+'" data-act="'+action+'" data-key="'+esc(key)+'">'+esc(label)+'</button>';
const editBtn = (...args) => editable() ? btn(...args) : '';
const link = (label,action,key) => btn(label,action,key,'link');
const add = (label,action,key='') => editBtn('＋ '+label,action,key,'primary');
const code = text => '<code>'+esc(text)+'</code>';
const options = (all, chosen='') => entries(all).map(([key,label]) => '<option value="'+esc(key)+'"'+(key===chosen?' selected':'')+'>'+esc(label)+'</option>').join('');
const pick = (id,title,values,chosen) => '<select id="'+id+'" aria-label="'+esc(title)+'">'+options(values,chosen)+'</select>';
const heading = (name, actions='') => '<div class="line ledgerHeading"><h1>'+esc(name)+'</h1>'+actions+'</div>';
const empty = text => '<p class="empty">'+esc(text)+'</p>';
const hint = text => '<p class="hint">'+esc(text)+'</p>';
const tableView = (head,rows,none='[[t:No records yet]]') => rows.length ?
    '<div class="grid"><div class="gridTools">'+
    '<button type="button" data-column-edge="first">← [[t:First column]]</button>'+
    '<button type="button" data-column-edge="last">[[t:Last column]] →</button>'+
    '<button type="button" class="columnTrigger" aria-label="[[t:Filter columns]]">[[t:Columns]]</button></div><table><thead><tr>'+head.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+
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
function compositionSource(group,key) {
    const part=current.model.definitions?.composition;
    const id=part?.owners[group]?.[key];
    const pin=part?.pins.find(r=>r.id===id);
    return pin?pin.name+' · '+pin.revision+' · '+pin.required:'';
}
function originName(k) {
    const source=current.model.basis.copies?.[k];
    if(source)return '[[t:Copy]] CFIHOS '+source.version+' · '+source.code;
    const chain = current.model.layers[k];
    if (!chain) return '[[t:Project]]';
    return chain.project ? '[[t:Changed in project]]' : chain.customer ? '[[t:Customer]]' : chain.corporate ? '[[t:Corporate]]' : compositionSource('attributes',k)||current.model.basis.name;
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
    relationships.reset();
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
const openBranches=new Map();
const filteredBranches=new Map();
let treeProject='';
let treeQuery='';
document.addEventListener('click',event=>{
    if(event.target.closest('button'))return;
    const branch=event.target.closest('#nodes summary')?.parentElement;
    if(branch?.dataset.branch&&!filter&&!discovery.treeFilter())openBranches.set(branch.dataset.branch,!branch.open);
});
function drawTree() {
    if(treeProject!==current.id){openBranches.clear();filteredBranches.clear();treeProject=current.id;}
    const query=filter.toLocaleLowerCase().trim(), stars=discovery.treeFilter();
    const queryKey=JSON.stringify([query,stars?[...stars]:null]);
    if(treeQuery!==queryKey){filteredBranches.clear();treeQuery=queryKey;}
    const branches=stars||query?filteredBranches:openBranches;
    const children={};
    const shown=new Set(), hits=new Set();
    for (const [k,c] of entries(C)) {
        (children[parents[k] || c.role] ||= []).push(k);
        if ((stars||query) && (!stars||stars.has('classes/'+k)) && (cls(k)+' '+c.original_name).toLocaleLowerCase().includes(query)){
            hits.add(k);
            lineage(k).forEach(id=>shown.add(id));
        }
    }
    const order=id=>M.definitions?.['class/'+id]?.sortOrder??Infinity;
    for(const ids of Object.values(children))ids.sort((a,b)=>order(a)-order(b));
    // Remember the path so selecting an already expanded ancestor never closes it.
    for(const id of lineage(selected).slice(1))branches.set(id,true);
    const defaultOpen=Boolean(stars||query||count(C)<40);
    let branchIndex=0;
    const nodes = k => (children[k] || []).filter(id=>(!stars&&!query)||shown.has(id)).map(id=>{
        const descendants=nodes(id);
        const name=titleOf(id)+(M.definitions?.['class/'+id]?.obsolete?' · [[t:Obsolete]]':'');
        const row='<button type="button" data-act="pickClass" data-key="'+esc(id)+'"'+
            (!stars&&!query||hits.has(id)?' data-match':'')+
            (selected===id?' class="chosen" aria-current="true"':'')+'>'+esc(name)+'</button>';
        if (!descendants) return '<div class="leaf">'+row+'</div>';
        const open=branches.get(id)??defaultOpen;
        const group='classBranch'+(++branchIndex);
        return '<div class="classBranch"><div class="classRow">'+
            '<button type="button" class="toggleClass" data-key="'+esc(id)+'" aria-controls="'+group+
            '" aria-expanded="'+open+'" aria-label="[[t:Toggle child classes]] · '+esc(cls(id))+'"></button>'+row+
            '</div><div id="'+group+'"'+(open?'':' hidden')+'>'+descendants+'</div></div>';
    }).join('');
    el('nodes').innerHTML=entries(roleNames).map(([k,name])=>{
        const rows=nodes(k);
        const key='role/'+k, open=stars||query||C[selected]?.role===k||(openBranches.get(key)??true);
        return rows?'<details data-branch="'+key+'"'+(open?' open':'')+'><summary class="branch">'+name+' <small>'+Object.values(C).filter(c=>c.role===k).length+'</small></summary>'+rows+'</details>':'';
    }).join('') || empty(query?'[[t:Nothing found]]':'[[t:Add the first class]]');
    el('nodes').onclick=event=>{
        const toggle=event.target.closest('.toggleClass');
        if(!toggle)return;
        const open=toggle.getAttribute('aria-expanded')!=='true';
        toggle.setAttribute('aria-expanded',String(open));
        el(toggle.getAttribute('aria-controls')).hidden=!open;
        branches.set(toggle.dataset.key,open);
    };
}
function render() {
    if(!current)return;
    renderContent();
    updateRequirementCard();
    discovery.sync();
    relationships.mount();
}
function renderContent() {
    if (!current) return;
    const views=current.reference?{classes:'[[t:Classes]]',attributes:'[[t:Attributes]]',matrix:'[[t:Matrix]]',relations:'[[t:Relationships]]',library:'[[t:Source cards]]'}:pages;
    const nav=el('navigation'), focusSection=nav.contains(document.activeElement);
    const picker=el('sectionPicker');
    nav.innerHTML=entries(views).filter(([k])=>(k!=='library'||current.role!=='reviewer')&&(k!=='definitions'||M.definitions?.ism))
        .map(([k,name])=>'<button data-page="'+k+'"'+(page===k?' class="active" aria-current="page"':'')+'>'+name+'</button>').join('');
    const routes=[...nav.querySelectorAll('[data-page]'),...el('bar').querySelectorAll('[data-page]:not([hidden])')];
    picker.replaceChildren(...routes.map(b=>new Option(b.textContent,b.dataset.page)));
    picker.value=page;
    picker.onchange=()=>routes.find(b=>b.dataset.page===picker.value)?.click();
    if(focusSection)(nav.querySelector('[aria-current="page"]')||nav.querySelector('button'))?.focus({preventScroll:true});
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
        el('tree').innerHTML='<div class="line"><h2>[[t:Hierarchy]]</h2>'+editBtn('＋ [[t:Class]]','class')+'</div>'+
            '<input type="search" id="findClass" aria-label="[[t:Find class]]" placeholder="[[t:Code or name]]" value="'+esc(filter)+'"><div id="nodes"></div>'+
            '<div class="treeBottom">'+editBtn('[[t:From]] CFIHOS','inherit')+editBtn('[[t:Model]]','metadata')+'</div>';
        drawTree();
        el('findClass').oninput=e=>{filter=e.target.value;drawTree();discovery.mark();};
        el('findClass').onkeydown=e=>{
            if(e.key!=='Enter'||e.isComposing)return;
            e.preventDefault();
            // Ancestors give context but are not search results.
            const matches=[...el('nodes').querySelectorAll('[data-act=pickClass][data-match]')];
            const exact=matches.filter(b=>C[b.dataset.key].code.toLowerCase()===filter.trim().toLowerCase());
            const choice=exact.length===1?exact[0]:matches.length===1?matches[0]:null;
            if(choice)choice.click();
            else (exact[0]||matches[0])?.focus();
        };
        el('nodes').querySelector('.chosen')?.scrollIntoView({block:'nearest'});
    }
    if (page==='revision') return;
    if (page==='export') {
        el('inventory').textContent=el('inventory').disabled?'[[t:No publications available]]':'[[t:Check inventory]]';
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
            canvas.innerHTML=heading('[[t:New model]]')+hint('[[t:Create a class manually or choose a library base]] CFIHOS.')+
                '<div class="line">'+add('[[t:Create class]]','class')+editBtn('[[t:Inherit from]] CFIHOS','inherit')+'</div>';
            return;
        }
        const configTabs=registerRows('instance').filter(([k])=>current.configurations?.[selected]?.includes(k));
        if(tab.startsWith('instance/')&&!configTabs.some(([k])=>k===tab))tab='properties';
        const meta=M.definitions?.['class/'+selected];
        const crumbs=lineage(selected).slice(1).reverse().map(k=>link(titleOf(k),'pickClass',k));
        const copy=M.basis.copies?.[selected];
        const source=copy?'[[t:Copy]] CFIHOS '+copy.version+' · '+copy.code:c.origin.source==='PROJECT'?'[[t:Project class]]':c.origin.source+' '+c.origin.version;
        const use=current.reference&&canCreate?btn('[[t:To project]]…','create',c.origin.record_id):'';
        canvas.innerHTML='<div class="crumbs">'+[roleNames[c.role],...crumbs].join(' / ')+'</div>'+
            heading(titleOf(selected),(current.reference?'':btn('[[t:Relationships]]','graphRoot',selected)+btn('[[t:View source]]','classSource',selected))+btn('[[t:Network]]','network','classes/'+selected)+use+editBtn('[[t:Edit class]]','class',selected)+editBtn('＋ [[t:Child]]','child',selected))+
            '<div class="line">'+code(c.code)+hint(compositionSource('classes',selected)||source)+(current.reference?link('[[t:Card]] CFIHOS','card',c.origin.record_id):'')+'</div>'+
            (meta?.cycle?registerLink(meta.cycle):'')+(meta?hint([meta.abstract&&'[[t:Abstract]]',meta.obsolete&&'[[t:Obsolete]]',meta.classification,
                meta.sortOrder!=null&&'[[t:Sort order]] '+meta.sortOrder].filter(Boolean).join(' · ')):'')+
            '<div class="tabs classSections">'+[...entries(sections),...configTabs.map(([k,v])=>[k,v.Name||v.Id])].filter(([k])=>!current.reference||!['tags','documents'].includes(k)).map(([k,v])=>btn(v,'tab',k,k===tab?'active':'')).join('')+'</div><div id="sub"></div>';
        const sub=el('sub');
        if(tab.startsWith('instance/')){
            const row=rec(tab);
            sub.innerHTML=heading(row.Name||row.Id,editBtn('[[t:Edit]]','configuration',tab))+
                registerLink(row.Schema)+' · '+registerLink(row.Target)+configurationBody(row.Schema,configurationCells(tab,selected),false,tab);
        }
        if(tab==='properties'){
            properties(sub,data);
            if(!current.reference)classReferences(sub,meta);
        }
        if(tab==='network') network(sub,data.ids);
        if(tab==='relations') sub.innerHTML=relations();
        if(tab==='documents') sub.innerHTML=documents();
        if(tab==='tags') tagCard(sub);
        if(tab==='source') {
            const local=c.origin.source==='PROJECT', business=local||c.origin.source==='CFIHOS';
            sub.innerHTML=tableView(['[[t:Field]]','[[t:Value]]'],[['[[t:Composition]]',esc(compositionSource('classes',selected)||'—')],['[[t:Source]]',esc(local?'[[t:Project]]':c.origin.source)],['[[t:Revision]]',esc(local&&c.origin.version==='DRAFT'?'[[t:Draft]]':c.origin.version)],
                [business?'[[t:Code]]':'[[t:Identifier]]',code(business?c.code:c.origin.record_id)],['[[t:Original name]]',esc(c.original_name)],['[[t:Reason]]',esc(c.change?.reason || '—')]])+
                (copy?hint('[[t:Transferred from]] CFIHOS '+copy.version+' · '+copy.code)+btn('[[t:Card]] CFIHOS','card',copy.uid):'')+
                (c.origin.source==='CFIHOS'?btn('[[t:Card]] CFIHOS','card',c.origin.record_id):editBtn('[[t:Retire class]]','retire',selected,'danger'));
        }
    } else if(page==='attributes') attributes(canvas);
    else if(page==='matrix') matrix(canvas);
    else if(page==='relations') canvas.innerHTML=heading('[[t:Class relationships]]')+
        '<section id="classLinks"'+(current.reference?'':' hidden')+'>'+relations()+'</section>';
    else if(page==='documents') canvas.innerHTML=heading('[[t:Document requirements]]')+documents();
    else if(page==='terms') terms(canvas);
    else if(page==='profiles') profiles(canvas);
    else if(page==='registers') registerView(canvas);
    else if(page==='definitions'){
        const tables=M.definitions?.ism||{};
        canvas.innerHTML=heading('[[t:Definitions]]')+hint('[[t:Classes and permissible attributes appear on cards. Original sheets remain under Definitions]].')+
            pick('ismSheet','[[t:Section]]',Object.fromEntries(entries(tables).map(([k,v])=>[k,k+' · '+v.length])))+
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
function updateRequirementCard() {
    const host=el('requirementCard');
    if(document.documentElement.dataset.appearance!=='atlas'||!current||M!==current.model){
        host.hidden=true;
        return;
    }
    const id=el('attribute').value, attribute=M.attributes[id];
    host.hidden=!attribute;
    if(!attribute){host.replaceChildren();return;}
    const present=value=>value===undefined||value===null||value===''?'[[t:Not specified]]':value;
    const property=(label,value)=>'<div><dt>'+esc(label)+'</dt><dd>'+esc(present(value))+'</dd></div>';
    const rows=selected?[...effective('requirements',selected).values()].filter(row=>row.id.split('/')[1]===id):[];
    const matchingBinding=selected&&effective('bindings',selected).has(id);
    const classContext=!!(C[selected]&&(rows.length||matchingBinding));
    const maskOwner=classContext?lineage(selected).find(key=>localMasks(key).length):null;
    const masks=localMasks(maskOwner).map(({rule})=>M.rules[rule]?.name).filter(Boolean);
    const states=rows.map(({id:key,value,owner})=>'<li data-rule-state="'+esc(value.state)+'">'+
        '<span>'+esc(M.stages[key.split('/').at(-1)])+'</span><strong>'+esc(current.states[value.state])+'</strong>'+
        '<small>'+esc([owner===selected?'[[t:Direct]]':'[[t:Inherited]] · '+cls(owner),policyLabel(value.evidencePolicy)].filter(Boolean).join(' · '))+'</small></li>');
    const chain=M.layers[id]||{}, levels=['base','corporate','customer','project'].filter(key=>chain[key]);
    const previous=chain[levels.at(-2)]?.value;
    const comparison=[
        ['ru','[[t:Name]]'],['definition','[[t:Definition]]'],['kind','[[t:Type]]'],['unit','[[t:Unit]]'],
        ['low','[[t:Minimum]]'],['high','[[t:Maximum]]'],['length','[[t:Length]]'],['example','[[t:Example]]'],
    ].filter(([key])=>previous&&previous[key]!==attribute[key]).map(([key,label])=>{
        const display=value=>esc(present(key==='kind'?current.kinds[value]||value:value));
        return [esc(label),display(previous[key]),display(attribute[key])];
    });
    host.innerHTML='<h3>[[t:Requirement card]]</h3><p class="requirementIdentity"><strong>'+esc(attribute.ru||attribute.en)+'</strong> '+code(attribute.code)+'</p>'+
        (classContext?'<p class="hint">'+esc(cls(selected))+'</p>':'')+
        '<dl class="requirementValues">'+property('[[t:Type]]',current.kinds[attribute.kind])+
        (attribute.kind==='decimal'?property('[[t:Unit]]',attribute.unit)+property('[[t:Minimum]]',attribute.low)+property('[[t:Maximum]]',attribute.high):'')+
        property('[[t:Source]]',originName(id))+property('[[t:Revision]]',current.revision)+
        (maskOwner?property('[[t:Mask]]',masks.join(' · '))+property('[[t:Mask source]]',cls(maskOwner)):'')+'</dl>'+
        (states.length?'<ul class="requirementStages" aria-label="[[t:Requirements by stage]]">'+states.join('')+'</ul>':'')+
        (comparison.length?'<details class="requirementChanges"><summary>[[t:Previous and effective values]]</summary>'+
            tableView(['[[t:Field]]','[[t:Previous]]','[[t:Effective]]'],comparison)+'</details>':'');
}
function classProperties(obj) {
    const cells=effective('requirements',obj), bindings=effective('bindings',obj);
    const ids=new Set([...Array.from(cells.keys(),k=>k.split('/')[0]),...bindings.keys()]);
    const owners=new Set(lineage(obj));
    for(const key of Object.keys(M.definitions||{})){
        const [kind,owner,attr]=key.split('/');
        if(kind==='property'&&owners.has(owner))ids.add(attr);
    }
    const sorted=[...ids].sort((a,b)=>attrTitle(a).localeCompare(attrTitle(b),'ru'));
    return {cells,bindings,ids,sorted};
}
function relatedClasses(obj) {
    return current.catalog.installations.filter(i=>i.tag_id===obj||i.equipment_id===obj)
        .map(i=>[i.tag_id===obj?i.equipment_id:i.tag_id,i.origin.source==='PROJECT'?'[[t:Project]]':i.origin.source]);
}
function noProperties() {
    const role=C[selected].role;
    const message=current.reference?'[[t:In]] CFIHOS '+current.revision+' [[t:this class has no direct or inherited attributes]].':
        '[[t:This class has no direct or inherited attributes in this model]].';
    const related=relatedClasses(selected).map(([id])=>({id,total:classProperties(id).ids.size}))
        .sort((a,b)=>b.total-a.total||cls(a.id).localeCompare(cls(b.id),'ru'));
    const intro=hint(message);
    if(role==='document'||role==='general')return intro;
    if(!related.length)return intro+hint(role==='equipment'?'[[t:No linked functional positions in this model]].':'[[t:No linked equipment in this model]].');
    const label=role==='equipment'?'[[t:Functional position]]':'[[t:Equipment]]';
    return intro+'<section class="related"><h3>[[t:Related classes]] · '+related.length+'</h3>'+
        related.map(({id,total})=>'<div class="relatedRow"><div><small>'+label+'</small><strong>'+esc(titleOf(id))+
            '</strong> '+code(C[id].code)+'</div><b>[[t:Attribute count]] · '+total+'</b>'+
            btn(total?'[[t:Open properties]] →':'[[t:Open class]] →','relatedProperties',id,total?'primary':'')+'</div>').join('')+'</section>';
}
function properties(sub,{cells,bindings,ids,sorted}) {
    const prev=propertyTrail.at(-1);
    const back=C[prev?.id]?btn('← [[t:Back]] · '+titleOf(prev.id)+' · '+roleNames[C[prev.id].role],'previousProperties','','link'):'';
    sub.innerHTML=back+'<div class="line"><h2>[[t:Class properties]] · '+ids.size+'</h2>'+add('[[t:Requirement]]','requirement')+
        editBtn('[[t:Link attribute]]','bind')+add('[[t:Permissible attribute]]','permissible')+'</div>'+permissibleTable();
    if(!ids.size){
        sub.insertAdjacentHTML('beforeend',noProperties());
        return;
    }
    if(!cells.size&&!bindings.size){markSelection();return;}
    const stages=entries(M.stages).filter(([k])=>[...cells.keys()].some(key=>key.endsWith('/'+k)));
    sub.insertAdjacentHTML('beforeend',
        (ids.size>10?'<input type="search" placeholder="[[t:Find class property]]" id="propFilter" aria-label="[[t:Find class property]]">':'')+
        tableView(['[[t:Attribute]]','[[t:Type / unit]]',...stages.map(([,v])=>v),'[[t:Tag]]','[[t:Source]]'],sorted.filter(k=>bindings.has(k)||[...cells.keys()].some(id=>id.startsWith(k+'/'))).map(k=>{
            const a=M.attributes[k], bind=bindings.get(k);
            const inherited=[...cells].find(([id])=>id.startsWith(k+'/'))?.[1] || bind;
            const units=[...cells].find(([id,v])=>id.startsWith(k+'/') && (v.value.rdl||v.value.copied)?.si)?.[1].value;
            const unit=(units?.rdl||units?.copied)?.si;
            return [link(a.ru,'focus',k)+'<small>'+esc(a.code)+'</small>',esc(a.unit || unit || current.kinds[a.kind]),
                ...stages.map(([s])=>cellButton(k,s,cells.get(k+'/'+s))),
                bind?link(bind.value.codes.join(', ') || (bind.value.enabled?'[[t:Available]]':'[[t:No]]'),'bind',bind.id):'—',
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
    const label=current.states[state] || (page==='matrix'?'＋ [[t:Undefined]]':'＋');
    const owner=cell && cell.owner!==obj ? '<small>[[t:from]] '+esc(titleOf(cell.owner))+'</small>':'';
    const policy=cell?.value.evidencePolicy;
    const source=(policy?'<small>'+esc(policyLabel(policy))+'</small>':'')+
        (page==='matrix'?'<small>'+link('[[t:View source]]','cellSource',[obj,k,s].join('/'))+'</small>':'');
    if (!editable() || s===M.basis.stage) {
        const mark='<span class="cellState" data-rule-state="'+esc(state||'undetermined')+'">'+esc(state?label:'[[t:Undefined]]')+'</span>';
        return mark+owner+source;
    }
    return btn(label,'requirement',[obj,k,s].join('/'),'cell '+(state||''))+owner+source;
}
function searchBox() {
    return '<input id="search" type="search" aria-label="[[t:Search]]" placeholder="[[t:Code or name]]" value="'+esc(search)+'">';
}
function filtering(update) {
    el('search').oninput=e=>{search=e.target.value;visible=120;update();};
    update();
}
function sliceRows(rows,head) {
    el('rows').innerHTML=hint('[[t:Found]] · '+rows.length)+tableView(head,rows.slice(0,visible))+
        (rows.length>visible?btn('[[t:Show more]]','next'):'');
}
function attributes(canvas) {
    const issue=(k,a)=>(M.layers[k]?.base.unresolved||M.basis.copies?.[k]?.unresolved)&&a.kind!=='list';
    const pending=entries(M.attributes).filter(([k,a])=>issue(k,a)).length;
    canvas.innerHTML=heading('[[t:Model attributes]]',add('[[t:Attribute]]','attribute'))+
        '<div class="line">'+searchBox()+btn(onlyIssues?'[[t:All attributes]]':'[[t:Resolve lists]] · '+pending,'issues')+
        (pending?editBtn('[[t:Check against]] CFIHOS','resolve','','primary'):'')+'</div>'+
        (onlyIssues&&!pending?hint('[[t:All lists are defined. You can validate the model]].'):'')+'<div id="rows"></div>';
    filtering(()=>{
        const rows=entries(M.attributes).filter(([k,a])=>(a.code+' '+a.ru+' '+a.en).toLowerCase().includes(search.toLowerCase()) &&
            (!onlyIssues || issue(k,a))).map(([k,a])=>[
                code(a.code),'<div class="line">'+link(a.ru,'focus',k)+link('[[t:Network]]','network','attributes/'+k)+'</div>'+
                '<small>'+esc(M.definitions?.['attribute/'+k]?.group)+'</small>',
                esc(M.definitions?.['attribute/'+k]?.type||current.kinds[a.kind]),esc(a.unit || a.length || '—'),
                esc(originName(k)),btn(editable()?'[[t:Edit]]':'[[t:Open]]','attribute',k)+
                (current.reference?'':btn('[[t:Constraints]]','constraints',k))+(current.reference&&canCreate?link('[[t:To project]]','create','@'+k):'')]);
        sliceRows(rows,['[[t:Code]]','[[t:Name]]','[[t:Type]]','[[t:Unit / length]]','[[t:Source]]','[[t:Parameters]]']);
        markSelection();
    });
}
let matrixSlice;
function classGrid(){
    const grouped=k=>M.assignments[k+'/'+stage]?.discipline||'-';
    const groups={'':'[[t:All disciplines]]',...M.disciplines,'-':'[[t:No discipline]]'};
    if(!Object.hasOwn(groups,gridGroup))gridGroup='';
    el('rows').insertAdjacentHTML('beforebegin','<div class="line">'+
        pick('gridGroup','[[t:Discipline]]',groups,gridGroup)+
        btn(gridBranch?'[[t:All classes]]':'[[t:Selected branch only]]','branchOnly')+'</div>');
    el('gridGroup').onchange=e=>{gridOffset=0;gridGroup=e.target.value;render();};
    el('search').placeholder='[[t:Attribute or code]]';
    const keys=Object.keys(C).filter(k=>!gridBranch||lineage(k).includes(selected))
        .sort((a,b)=>Number(b===selected)-Number(a===selected)||titleOf(a).localeCompare(titleOf(b),'ru'));
    const active=new Set(Object.keys(M.requirements).filter(k=>k.endsWith('/'+stage)).map(k=>k.split('/')[1]));
    function draw(){
        const attrs=entries(M.attributes).filter(([k,a])=>(!gridGroup||gridGroup===grouped(k))&&
            (a.code+' '+a.ru+' '+a.en).toLowerCase().includes(search.toLowerCase().trim()))
            .map(([k])=>k).sort((a,b)=>Number(grouped(a)==='-')-Number(grouped(b)==='-')||
                groups[grouped(a)].localeCompare(groups[grouped(b)],'ru')||
                Number(active.has(b))-Number(active.has(a))||attrTitle(a).localeCompare(attrTitle(b),'ru'));
        if(!attrs.length||!keys.length){el('rows').innerHTML=empty('[[t:No matching classes or attributes]].');return;}
        const size=8;
        if(gridOffset>=attrs.length)gridOffset=0;
        const columns=attrs.slice(gridOffset,gridOffset+size);
        matrixSlice={rows:keys.slice(0,visible),cols:columns};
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
                    const source=M.sources[M.assignments[k+'/'+stage]?.source];
                    return '<td>'+cellButton(k,stage,cell,obj)+'<small>'+esc(source)+
                        (owner===obj&&cell.value.local?' · [[t:Protected]]':'')+'</small></td>';
                }).join('')+'</tr>';
        });
        el('rows').innerHTML='<div class="line">'+hint('[[t:Class count]] · '+keys.length+'   /   [[t:Attributes]] '+(gridOffset+1)+'–'+
            (gridOffset+columns.length)+' [[t:of]] '+attrs.length)+(gridOffset?btn('← [[t:Back]]','gridPrev'):'')+
            (gridOffset+size<attrs.length?btn('[[t:Next]] →','gridNext'):'')+
            (stage!==M.basis.stage?editBtn('[[t:Edit range]]','range'):'')+
            (current.role!=='reviewer'&&!current.reference?
                '<button id="matrixReport">[[t:Report]] · CSV</button><button id="matrixExcel">[[t:Report]] · Excel</button>':'')+'</div>'+
            '<div class="grid byClass"><table><thead><tr><th rowspan="2">[[t:Class]]</th>'+
            chunks.map(g=>'<th colspan="'+g.size+'">'+esc(groups[g.id])+'</th>').join('')+
            '</tr><tr>'+columns.map(k=>'<th>'+link(attrTitle(k),'attribute',k)+'<small>'+esc(M.attributes[k].code)+'</small></th>').join('')+
            '</tr></thead><tbody>'+body.join('')+'</tbody></table></div>'+
            (keys.length>visible?btn('[[t:Show more]]','next'):'');
        if(el('matrixReport')){
            const request={op:'matrixReport',project:current.id,generation:current.generation,stage,
                started:ownsCheckout(current.lock)&&current.role==='editor'?current.lock.started:'',
                objects:JSON.stringify(keys),attributes:JSON.stringify(attrs)};
            el('matrixReport').onclick=run(()=>downloadFile('/files',{...request,format:'CSV'},'Matrix'));
            el('matrixExcel').onclick=run(()=>downloadFile('/files',{...request,format:'XLSX'},'Matrix'));
        }
    }
    el('search').oninput=e=>{search=e.target.value;gridOffset=0;draw();};
    draw();
}
function matrixLegend(){
    return '<ul class="matrixLegend" aria-label="[[t:Requirement states]]">'+
        entries(current.states).map(([state,label])=>'<li data-rule-state="'+esc(state)+'">'+esc(label)+'</li>').join('')+'</ul>';
}
function requirementPreview() {
    if(current.reference||current.retired||current.role==='reviewer'||stage===M.basis.stage||!count(M.attributes))return;
    const statuses={
        checked:'[[t:Value checked]]',missing:'[[t:Missing value]]',optionalEmpty:'[[t:Optional value absent]]',
        excluded:'[[t:Excluded]]',unknown:'[[t:Applicability unknown]]',invalid:'[[t:Invalid sample value]]',
        error:'[[t:Evaluation error]]'
    };
    const chosen=[...effective('requirements',selected)].find(([suffix])=>suffix.endsWith('/'+stage));
    const pane=document.createElement('details');
    pane.id='requirementPreview';
    pane.innerHTML='<summary>[[t:Preview applicability]] · '+esc(M.stages[stage])+'</summary>'+
        '<label>[[t:Attribute]]'+pick('sampleAttribute','[[t:Attribute]]',attrOptions(),chosen?.[0].split('/')[0])+'</label>'+
        '<label>[[t:Paste up to 200 tab-separated rows from a spreadsheet. Repeat an object for each occurrence.]]'+
        '<textarea rows="4" id="sampleValues" spellcheck="false" aria-describedby="sampleColumns"></textarea></label>'+
        '<p class="hint" id="sampleColumns">[[t:Object]] · [[t:Class code]] · [[t:Value]] · [[t:Unit]]</p>'+
        '<div class="line"><button type="button" id="sampleCheck">[[t:Preview]]</button>'+
        '<button type="button" id="sampleKeep" disabled>[[t:Keep for comparison]]</button>'+
        '<button type="button" id="sampleForget" hidden>[[t:Clear comparison]]</button></div>'+
        '<p role="status"></p><div id="sampleResults"></div>';
    el('rows').before(pane);
    const field=el('sampleAttribute'), sample=el('sampleValues'), button=el('sampleCheck');
    const status=pane.querySelector('[role=status]'), results=el('sampleResults');
    if(C[selected])sample.placeholder='P-001\t'+C[selected].code;
    let serial=0, baseline=null, latest=null;
    const keep=el('sampleKeep'), forget=el('sampleForget');
    const rowKey=row=>JSON.stringify([row.id,row.code]);
    const reset=()=>{
        serial++;
        latest=null;
        keep.disabled=true;
        status.textContent=baseline?'[[t:Ready to compare. Edit the sample and preview again.]]':'';
        results.replaceChildren();
    };
    keep.onclick=()=>{
        baseline=new Map(latest.map(row=>[rowKey(row),row]));
        forget.hidden=false;
        reset();
        sample.focus();
    };
    field.onchange=forget.onclick=()=>{
        baseline=null;
        forget.hidden=true;
        reset();
    };
    sample.oninput=reset;
    button.onclick=async()=>{
        const request=++serial;
        keep.disabled=button.disabled=true;
        results.replaceChildren();
        status.textContent='[[t:Processing]]…';
        try {
            // Preserve every pasted row. HTML maxlength silently cuts values at UTF-16 boundaries.
            const text=sample.value;
            if(text.length>65536 || (text.length>32768 && Array.from(text).length>32768)) {
                status.textContent='[[t:Use at most 200 rows and 32768 characters.]]';
                return;
            }
            const report=await api({op:'requirementPreview',project:current.id,generation:current.generation,
                started:ownsCheckout(current.lock)&&current.role==='editor'?current.lock.started:'',
                stage,attr:field.value,sample:text});
            if(request!==serial||!pane.isConnected)return;
            status.textContent=report.rows.length?'[[t:Applicable]] · '+report.applicable.length+' / '+report.rows.length:
                '[[t:No sample objects]]';
            latest=report.rows;
            keep.disabled=!latest.length;
            const previous=new Map(baseline);
            const rows=latest.map(row=>{
                const before=previous.get(rowKey(row));
                previous.delete(rowKey(row));
                return [esc(row.id),esc(row.code),esc(statuses[row.status]),
                    ...(baseline?[esc(before?statuses[before.status]:'[[t:New object]]')]:[]),
                    row.minimum==null?'—':esc(row.count+' / '+row.minimum+'…'+(row.maximum==='unbounded'?'∞':row.maximum)),
                    esc(criticalityNames[row.criticality]||'—'),
                    esc(row.evidence===''?'[[t:Not specified]]':evidenceTypes[row.evidence]||'—'),
                    esc(row.owner?cls(row.owner):'—'),
                    esc([row.detail,row.reason].filter(Boolean).join(' · '))];
            });
            for(const row of previous.values())rows.push([esc(row.id),esc(row.code),'[[t:Absent from sample]]',
                esc(statuses[row.status]),'—','—','—','—','—']);
            results.innerHTML=hint('[[t:Source]] · '+(report.source||'—')+' / [[t:Type]] · '+current.kinds[report.valueKind]+
                ' / [[t:Allowed units]] · '+(report.units.join(', ')||'—'))+
                hint('[[t:This preview checks values only. Review the supporting records separately.]]')+
                tableView(['[[t:Object]]','[[t:Class]]','[[t:Status]]',...(baseline?['[[t:Previous result]]']:[]),
                    '[[t:Occurrence count]]','[[t:Criticality]]','[[t:Evidence type]]','[[t:From class]]','[[t:Reason]]'],rows,'[[t:No sample objects]]');
        } catch(error) {
            if(request===serial&&pane.isConnected)status.textContent=error.message;
        } finally {
            button.disabled=false;
        }
    };
}
function matrix(canvas) {
    canvas.innerHTML=heading('[[t:Requirements matrix]]',(!current.reference&&selected?btn('[[t:Relationships]]','graphRoot',selected):'')+editBtn('[[t:For a group of classes]]','requirement','bulk')+add('[[t:Requirement]]','requirement'))+
        '<div class="line">'+searchBox()+pick('stage','[[t:Stage]]',M.stages,stage)+
        (!gridMode?btn(across?'[[t:One class]]':'[[t:Compare classes]]','across'):'')+
        btn(gridMode?'[[t:Attributes as rows]]':'[[t:Classes as rows]]','transpose')+'</div><div id="rows"></div>';
    if (!stage) {canvas.innerHTML+=hint('[[t:Create a stage in]] "[[t:Dictionaries]]".');return;}
    el('rows').insertAdjacentHTML('beforebegin',matrixLegend());
    requirementPreview();
    if(stage===M.basis.stage)el('rows').insertAdjacentHTML('beforebegin',hint('[[t:Base properties have no project obligation. Select a project stage or create one in]] "[[t:Dictionaries]]".'));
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
            sliceRows(rows,['[[t:Attribute]]',...columns.map(k=>cls(k)+' · '+roleNames[C[k].role])]);
            el('rows').insertAdjacentHTML('afterbegin','<div class="line">'+
                (offset?btn('← [[t:Previous]]','backColumns'):'')+
                (all.length>offset+5?btn('[[t:Next classes]] →','moreColumns'):'')+'</div>');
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
        sliceRows(rows,[cls(selected),M.stages[stage],'[[t:Discipline]]','[[t:Source]]','[[t:Reason]]']);
    });
}
function localMasks(obj, model=M) {
    const entry=model.nominations?.[obj];
    return Array.isArray(entry) ? entry : entry ? [entry] : [];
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
            !isDoc&&owner!==selected?'[[t:from]] '+titleOf(owner):''].filter(Boolean).join(' · ')];
    });
    const owner=lineage(selected).find(k=>localMasks(k).length);
    const masks=localMasks(owner);
    function group(id,label,rows){
        if(!rows.length)return '';
        const n=limits[id]||4;
        rows.sort(([a],[b])=>titleOf(a).localeCompare(titleOf(b),'ru'));
        return '<section class="branchBox '+id+'"><h3>'+label+' · '+rows.length+'</h3>'+
            rows.slice(0,n).map(([key,note])=>'<button data-act="neighbor" data-key="'+esc(key)+'">'+
                esc(titleOf(key))+'<small>'+esc([C[key].code,note].filter(Boolean).join(' · '))+'</small></button>').join('')+
            (rows.length>n?btn('[[t:More]] · '+(rows.length-n),'expandNet',id,'link'):'')+'</section>';
    }
    const left=group('parent','[[t:Parent]]',parents[selected]?[[parents[selected]]] : [])+
        group('installed',obj.role==='tag'?'[[t:Equipment]]':'[[t:Positions]]',linked);
    const right=group('children','[[t:Child classes]]',children)+group('docs',isDoc?'[[t:Required for]]':'[[t:Documents]]',requirements);
    const last=pathBack.at(-1);
    sub.innerHTML='<div class="line"><h2>[[t:Relationships for class]]</h2>'+
        (C[last]?btn('← [[t:Back]] · '+titleOf(last),'backNet'):'')+
        (!isDoc?editBtn('＋ [[t:Relationship]]','connect'):'')+editBtn('＋ [[t:Document]]','document')+'</div>'+
        '<div class="network"><div class="wing left">'+left+'</div><section class="hub">'+
        '<small>'+roleNames[obj.role]+'</small><h2>'+esc(titleOf(selected))+'</h2>'+
        '<code>'+esc(obj.code)+'</code>'+btn('[[t:Properties]] · '+attrs.size,'tab','properties')+
        (obj.role==='tag'&&!current.reference?btn(masks.length?'[[t:Masks]] · '+masks.length:'[[t:No mask assigned]]','tab','tags'):'')+
        '</section><div class="wing right">'+right+'</div></div>'+
        hint(left||right?'[[t:Select a related class to open it]].':'[[t:This class has no links to other classes yet]].');
}
function relations() {
    const rows=current.catalog.installations.filter(i=>[i.tag_id,i.equipment_id].includes(selected));
    return heading('[[t:Position and equipment]]',add('[[t:Relationship]]','connect'))+tableView(['[[t:Tag]]','[[t:Equipment]]','[[t:Source]]',''],
        rows.map(i=>[link(cls(i.tag_id),'pickClass',i.tag_id),link(cls(i.equipment_id),'pickClass',i.equipment_id),
            esc(i.origin.source==='PROJECT'?'[[t:Project]]':i.origin.source),i.origin.source==='PROJECT'?editBtn('[[t:Revert]]','disconnect',i.id):'']));
}
function documents() {
    const docs=C[selected]?.role==='document'?entries(M.documents).filter(([k])=>k.split('/')[1]===selected)
        .map(([id,value])=>({id,value,owner:id.split('/')[0]})):[...effective('documents',selected).values()];
    return heading('[[t:Class documents]]',add('[[t:Document]]','document'))+tableView(['[[t:Object]]','[[t:Document]]','[[t:Stage]]','[[t:Discipline]]','[[t:Status]]',''],
        docs.map(({id,value,owner})=>{const [,doc,s]=id.split('/');return [link(titleOf(owner),'pickClass',owner),
            link(titleOf(doc),'pickClass',doc),esc(M.stages[s]),esc(M.disciplines[value.discipline]),esc(current.states[value.state]),
            editBtn('[[t:Edit]]','document',id)];}));
}
function terms(canvas) {
    const group=M[dictionary];
    canvas.innerHTML=heading('[[t:Dictionaries]]',add('[[t:Record]]','term'))+
        '<div class="tabs">'+entries(groups).map(([k,name])=>btn(name,'group',k,k===dictionary?'active':'')).join('')+'</div>'+
        tableView([groups[dictionary],''],entries(group).map(([k,v])=>[esc(v),k===M.basis.stage?'CFIHOS':editBtn('[[t:Edit]]','term',k)]))+
        heading('[[t:Attribute responsibility]]',add('[[t:Assignment]]','assignment'))+
        tableView(['[[t:Attribute]]','[[t:Stage]]','[[t:Discipline]]','[[t:Source]]',''],entries(M.assignments).map(([k,v])=>{
            const [a,s]=k.split('/');return [esc(attrTitle(a)),esc(M.stages[s]),esc(M.disciplines[v.discipline]),
                esc(M.sources[v.source]),editBtn('[[t:Edit]]','assignment',k)];
        }));
}
function profiles(canvas) {
    const schemas=Object.fromEntries([...el('schemaVersion').options].filter(option=>option.value!=='1.1.0')
        .map(option=>[option.value,option.textContent]));
    canvas.innerHTML=heading('[[t:Export profiles]]')+hint('[[t:Basic format]] 1.0.0 / 2.0.0 · ECMAScript · 2048')+
        '<label>[[t:Exchange schema]]<select id="draftSchema">'+options(schemas)+'</select></label>'+
        '<button id="checkDraft">[[t:Check draft for basic format]]</button><pre id="draftStatus" aria-live="polite"></pre>'+tableView(['[[t:System]]','[[t:Dialect]]','[[t:Limit]]','[[t:Mappings]]',''],
        ['Synapse'].map(dest=>{const p=M.profiles[dest];return [esc(profileLabel(dest)),esc(p?.dialect||'—'),esc(p?.limit),
            count(p?.mappings),btn(p?'[[t:Open]]':'[[t:Configure]]','profile',dest)];}));
    el('draftSchema').onchange=()=>{el('draftStatus').textContent='';};
    el('checkDraft').onclick=run(async()=>{
        const host=el('draftStatus');
        const schemaVersion=el('draftSchema').value;
        const response=await api({op:'preflight',project:current.id,generation:current.generation,schemaVersion});
        if(el('draftSchema')?.value!==schemaVersion)return;
        host.textContent=response.issues.join('\n')||'[[t:No known schema conflicts. Check the publication before export.]]';
    });
}
function tagCard(sub) {
    const owner=lineage(selected).find(k=>localMasks(k).length);
    const rows=localMasks(owner);
    const direct=owner===selected;
    const masks=Object.fromEntries(rows.map(({rule})=>[rule,M.rules[rule].name]));
    sub.innerHTML=heading('[[t:Linked masks]]',add('[[t:Link mask]]','attachMask'))+
        (rows.length?tableView(['[[t:Mask]]','[[t:Source]]',''],rows.map(({rule,reason})=>[
            link(masks[rule],'rule',rule),
            (direct?'[[t:Project]]':link(cls(owner),'pickClass',owner))+'<br><small>'+esc(reason)+'</small>',
            direct?editBtn('[[t:Unlink mask]]','detachMask',rule):'']))+
            (rows.length>1?'<label>[[t:Mask to test]]'+pick('maskTestChoice','[[t:Mask to test]]',masks)+'</label>':'')+
            '<div id="verdict"></div>':empty('[[t:No mask assigned]]'))+
        heading('[[t:Codes and formats]]',add('[[t:Binding]]','bind'))+
        tableView(['[[t:Attribute]]','[[t:Allowed codes]]','[[t:Class]]',''],[...effective('bindings',selected).values()].map(({id,value,owner})=>[
            esc(attrTitle(id.split('/')[1])),esc(value.codes.join(', ') || (value.enabled?'[[t:Attribute format]]':'[[t:Unavailable]]')),
            esc(titleOf(owner)),editBtn('[[t:Edit]]','bind',id)]));
    namingCard(sub);
    if (rows.length){
        const choice=el('maskTestChoice');
        const inspect=tester(el('verdict'),()=>({obj:selected,rule:choice?.value||rows[0].rule}));
        if(choice)choice.onchange=inspect;
    }
}
function tester(host, extra) {
    host.classList.add('tagTest');
    host.innerHTML='<pre aria-label="[[t:Expression and example]]"></pre><label>[[t:Check tag]]<input placeholder="[[t:Enter a tag]]"></label><p role="status"></p>';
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
    canvas.innerHTML=heading('[[t:Tagging]]',add('[[t:Block]]','block')+add('[[t:Mask]]','rule'))+
        '<div class="tabs">'+entries({rules:'[[t:Masks]]',blocks:'[[t:Shared blocks]]',assignment:'[[t:Assignments]]'}).map(([k,v])=>btn(v,'tags',k,tagPage===k?'active':'')).join('')+'</div><div id="sub"></div>';
    if(tagPage==='assignment') return tagCard(el('sub'));
    if(tagPage==='rules') el('sub').innerHTML=tableView(['[[t:Mask]]','[[t:Block sequence]]','[[t:Assigned]]',''],entries(M.rules).map(([k,r])=>[
        link(r.name,'rule',k),'<div class="maskSegments" role="list" aria-label="[[t:Block sequence]]">'+
            r.order.map(b=>'<span role="listitem">'+btn(M.blocks[b].name,'block',b,'piece')+'</span>').join(' ')+'</div>',
        entries(M.nominations).filter(([obj])=>localMasks(obj).some(row=>row.rule===k)).map(([obj])=>link(titleOf(obj),'pickClass',obj)).join(' '),
        editBtn('[[t:Duplicate]]','copyRule',k)+editBtn('[[t:Link to class]]','attachMask',k)]));
    else el('sub').innerHTML=tableView(['[[t:Block]]','[[t:Source]]','[[t:Used in masks]]'],entries(M.blocks).map(([k,b])=>[
        link(b.name,'block',k),b.regex?code(b.regex):link(attrTitle(b.attribute),'attribute',b.attribute),
        entries(M.rules).filter(([,r])=>r.order.includes(k)).map(([id,r])=>link(r.name,'rule',id)).join(' ')]));
    const proposals=new Map();
    for(const e of current.linkSources?.Audit?.data?.events||[]){
        if(e.parent||!e.id.startsWith("review-pdf:"))continue;
        for(const line of e.note.split("\n")){
            if(!line.startsWith("Audit \xb7 ^")||!line.endsWith("$")||line.length>249)continue;
            const regex=line.slice(9,-1);
            if(!regex||Object.values(M.blocks).some(b=>b.regex===regex))continue;
            proposals.set(regex,e);
        }
    }
    if(proposals.size){
        const box=document.createElement("details"),title=document.createElement("summary");
        const ru=document.documentElement.lang==="ru";
        title.textContent=(ru?"\u041f\u0440\u0435\u0434\u043b\u043e\u0436\u0435\u043d\u0438\u044f \u0438\u0437 Audit":"Suggestions from Audit")+" \xb7 "+proposals.size;
        box.append(title);
        for(const [expression,event] of proposals){
            const row=document.createElement("p");
            row.textContent=[event.tag,event.document,event.revision,expression].filter(Boolean).join(" \xb7 ");
            if(editable()){
                const approve=document.createElement("button");
                approve.type="button";approve.textContent=ru?"\u041f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u0438 \u0434\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0431\u043b\u043e\u043a":"Review and add block";
                approve.onclick=run(async()=>{
                    await openForm("block");
                    control("regex").value=expression;
                    control("name").value="Audit \xb7 "+event.tag;
                });
                row.append(" ",approve);
            }
            box.append(row);
        }
        canvas.append(box);
    }
}
async function library() {
    if(!catalogData) catalogData=await api({op:'library'});
    return catalogData;
}
async function libraryView(canvas) {
    canvas.innerHTML=hint('[[t:Opening local library]]…');
    const loading=canvas.firstElementChild;
    const active=()=>page==='library' && canvas.firstElementChild===loading;
    const title='CFIHOS Extended · 2.0.0';
    let data;
    try {
        data=await library();
    } catch(error) {
        if(!active())return;
        canvas.innerHTML=heading(title);
        if(error.status===422){
            const guidance=globalThis.standardPortable
                ? '[[t:Portable can edit models without this library. To use a licensed copy, ask your administrator to set it up in Server.]]'
                : '[[t:Ask your administrator to install the licensed library and restart Standard.]]';
            canvas.innerHTML+=hint(guidance);
        }
        warn(error.message);
        return;
    }
    if(!active())return;
    canvas.innerHTML=heading(title,editBtn('[[t:Add classes]]','inherit'))+
        '<div class="line">'+searchBox()+pick('roleFilter','[[t:Role]]',{'':'[[t:All roles]]',...roleNames},roleFilter)+'</div><div id="rows"></div>';
    el('roleFilter').onchange=e=>{roleFilter=e.target.value;render();};
    filtering(()=>sliceRows(data.items.filter(c=>matches(c,search)&&(!roleFilter||roleFilter===c.role)).map(c=>[
        code(c.code),link(c.ru||c.name,'card',c.uid),esc(c.name),esc(roleNames[c.role]),c.count,editBtn('[[t:Add]]','inherit',c.uid)
    ]),['[[t:Code]]','[[t:Class]]','EN','[[t:Role]]','[[t:Properties]]','']));
}
const fieldTitles={ru:'[[t:Name]]',en:'[[t:Name]] EN',definition:'[[t:Definition]]',english:'[[t:Definition]] EN',name:'[[t:Name]]',
    evidencePolicy:'[[t:Supporting records]]',evidence:'[[t:Evidence type]]',criticality:'[[t:Criticality]]',
    code:'[[t:Code]]',kind:'[[t:Type]]',quantity:'[[t:Quantity]]',unit:'[[t:Unit]]',example:'[[t:Example]]',low:'[[t:Minimum]]',high:'[[t:Maximum]]',
    length:'[[t:Length]]',state:'[[t:Obligation]]',discipline:'[[t:Discipline]]',source:'[[t:Source]]',values:'[[t:Values]]',value:'[[t:Value]]',
    original_name:'[[t:Original name]]',role:'[[t:Role]]',change:'[[t:Renamed]]',changed_at:'[[t:Date of change]]',origin:'[[t:Origin]]',reason:'[[t:Reason]]',author:'[[t:Author]]',
    base:'[[t:Base]]',corporate:'[[t:Corporate]]',customer:'[[t:Customer]]',project:'[[t:Project]]',version:'[[t:Version]]',attribute:'[[t:Attribute]]',rule:'[[t:Mask]]',
    order:'[[t:Block order]]',regex:'[[t:Expression]]',codes:'[[t:Codes]]',enabled:'[[t:Applicability]]',dialect:'[[t:Dialect]]',limit:'[[t:Limit]]',
    mappings:'[[t:Mappings]]',equipment_id:'[[t:Equipment]]',tag_id:'[[t:Position]]',local:'[[t:Local exception]]',
    successors:'[[t:Successors]]',propagate:'[[t:Inheritance]]',stage:'[[t:Stage]]',checksum:'[[t:Checksum]]'};
function initComparison(editions){
    const root=el('comparison'), model=current;
    if(!editions.length){root.innerHTML=hint('[[t:Comparison is available after the first publication]].');return;}
    const choices=Object.fromEntries(editions.map(r=>[r,r]));
    const latest='[[t:Current]] · '+model.revision;
    const base=model.revision===editions[0]&&editions.length>1?editions[1]:editions[0];
    root.innerHTML='<div class="line">'+pick('revA','[[t:Original revision]]',choices,base)+' → '+
        pick('revB','[[t:Compare to]]',{'':latest,...choices},'')+
        '<button class="primary" id="compareRev">[[t:Compare]]</button></div>'+
        hint('[[t:Compare saved items by identity. Name changes are shown separately for each revision.]]')+
        '<div id="changes"></div>';
    const out=el('changes'), a=el('revA'), b=el('revB');
    a.onchange=b.onchange=()=>out.replaceChildren();
    el('compareRev').onclick=run(async()=>{
        const edition=a.value, against=b.value;
        out.replaceChildren();
        const {rows,titles,renames=[]}=await api({op:'editions',project:model.id,generation:model.generation,edition,against});
        if(current!==model||edition!==a.value||against!==b.value)return;
        const section=g=>groupNames[g]||fieldTitles[g]||g;
        const trail=renames.length?'<details id="nameHistory"><summary>[[t:Name history]] · '+renames.length+'</summary>'+
            tableView(['[[t:Revision]]','[[t:Section and item]]','[[t:Field]]','[[t:Before]]','[[t:After]]'],
                renames.map(r=>[
                    esc(r.origin+' → '+(r.target||latest)),esc(section(r.group)+' · '+r.title),
                    esc(r.field.startsWith('values/')?fieldTitles.values+' · '+r.field.slice(7):
                        r.field==='ru'?fieldTitles.ru+' RU':fieldTitles[r.field]),
                    esc(r.before),esc(r.after)
                ]))+'</details>':'';
        if(!rows.length){out.innerHTML=trail+hint('[[t:No model differences]].');return;}
        const types={added:'[[t:Added]]',changed:'[[t:Modified]]',removed:'[[t:Deleted]]'};
        const byGroup=Object.fromEntries([...new Set(rows.map(r=>r.group))].map(g=>[g,section(g)]));
        out.innerHTML=trail+'<div class="line">'+pick('revGroup','[[t:Section]]',{'':'[[t:All sections]]',...byGroup})+
            pick('revKind','[[t:Changes]]',{'':'[[t:All changes]]',...types})+
            '<input type="search" id="revQuery" aria-label="[[t:Search changes]]" placeholder="[[t:Code, field or value]]"></div>'+
            '<div id="delta"></div>';
        function value(v,key){
            if(v===null)return '—';
            if(Array.isArray(v))return v.map(x=>value(x,key)).join(' → ')||'[]';
            if(typeof v==='boolean')return v?'[[t:Yes]]':'[[t:No]]';
            if(typeof v==='object')return JSON.stringify(v);
            if(key==='kind'&&Object.hasOwn(current.kinds,v))return current.kinds[v];
            if(key==='state'&&Object.hasOwn(current.states,v))return current.states[v];
            if(key==='evidence'&&Object.hasOwn(evidenceTypes,v))return evidenceTypes[v];
            if(key==='criticality'&&Object.hasOwn(criticalityNames,v))return criticalityNames[v];
            if(key==='role'&&Object.hasOwn(roleNames,v))return roleNames[v];
            if(Object.hasOwn(titles,v))return titles[v];
            return v===''?'[[t:Empty]]':String(v);
        }
        const items=rows.flatMap(r=>r.fields.map(f=>{
            const path=f.path.map((k,i)=>i&&['values','mappings'].includes(f.path[i-1])?k:
                Object.hasOwn(fieldTitles,k)?fieldTitles[k]:k);
            const cells=[path.join(' / ')||'[[t:Value]]',value(f.before,f.path.at(-1)),value(f.after,f.path.at(-1))];
            return {r,cells,terms:[r.title,r.key,...cells].join(' ').toLowerCase()};
        }));
        function show(max=80){
            const group=el('revGroup').value, kind=el('revKind').value, q=el('revQuery').value.toLowerCase().trim();
            const filtered=items.filter(({r,terms})=>(!group||r.group===group)&&(!kind||r.kind===kind)&&terms.includes(q));
            el('delta').innerHTML=hint('[[t:Records]] · '+new Set(filtered.map(i=>i.r)).size+'   /   [[t:Fields]] · '+filtered.length)+
                tableView(['[[t:Section and item]]','[[t:Field]]',edition,against||latest],filtered.slice(0,max).map(({r,cells})=>[
                    '<small class="'+r.kind+'">'+esc(section(r.group))+' · '+types[r.kind]+'</small>'+esc(r.title),...cells.map(esc)
                ]),'[[t:No matching changes]]')+(filtered.length>max?'<button id="moreDiff">[[t:Show more]]</button>':'');
            if(el('moreDiff'))el('moreDiff').onclick=()=>show(max+80);
        }
        el('revQuery').oninput=el('revGroup').onchange=el('revKind').onchange=()=>show();
        show();
    });
}
function matches(c,q){return (c.code+' '+c.name+' '+c.ru).toLowerCase().includes(q.trim().toLowerCase());}
document.addEventListener('click',runButton);
function focusCanvas(){
    const heading=el('canvas').querySelector('h1')||el('canvas');
    heading.tabIndex=-1;
    heading.focus({preventScroll:true});
    heading.scrollIntoView({block:'nearest'});
}
function runButton(e) {
    const b=e.target.closest('button');
    if(!b || !current) return;
    const {page:dest,act,key}=b.dataset;
    if(dest||act)discovery.remember();
    if(dest||['pickClass','neighbor','backNet'].includes(act))propertyTrail=[];
    if(act==='graphRoot'||act==='classSource'){
        relationships.visit(act==='graphRoot'?'root':'source',{kind:'class',key,id:'class/'+encodeURIComponent(key)});
        return;
    }
    if(act==='cellSource'){
        const [obj,attr,s]=key.split('/');
        const cell=effective('requirements',obj).get(attr+'/'+s);
        const assignment=M.assignments[attr+'/'+s];
        afterOpen=transaction=null;
        popup('[[t:View source]]',heading(cls(obj))+tableView(['[[t:Field]]','[[t:Value]]'],[
            ['[[t:Attribute]]',esc(attrTitle(attr))+' '+code(M.attributes[attr].code)],
            ['[[t:Stage]]',esc(M.stages[s])],['[[t:Revision]]',esc(current.revision)],
            ['[[t:Requirement]]',esc(current.states[cell?.value.state]||'[[t:Undefined]]')],
            ['[[t:Evidence type]]',esc(evidenceTypes[cell?.value.evidencePolicy?.evidence]||'—')],
            ['[[t:Criticality]]',esc(criticalityNames[cell?.value.evidencePolicy?.criticality]||'—')],
            ['[[t:From class]]',esc(cell?cls(cell.owner):'—')],
            ['[[t:Discipline]]',esc(M.disciplines[assignment?.discipline]||'—')],
            ['[[t:Source]]',esc(M.sources[assignment?.source]||'—')],
            ['[[t:Reason]]',esc(cell?.value.reason||'—')]]),true);
        return;
    }
    if(dest){discovery.revealPane('model');discovery.browse();if(dest==='relations'&&page!=='relations')relationships.reset();page=dest;search='';visible=120;warn('');}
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
    else if(act==='network')return discovery.network(key);
    else if(act==='gridProperty'){
        const [obj,attr]=key.split('/');
        selected=obj;
        run(()=>openForm('permissible',attr))();return;
    }
    else if(act==='nameGroup'){page='registers';registerSection=key;registerSelection='';}
    else if(act==='registerLink'){page='registers';registerSection=sectionOf(key);registerSelection=key;}
    else if(act==='association'){selected=key;page='classes';tab='properties';filter='';}
    else if(act==='pickClass'){relationships.reset();pathBack=[];limits={};selected=key;offset=0;if(!['matrix','tags','documents','relations'].includes(page)) page='classes';}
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
        if(article.classList.contains('hidePanels'))el('panels').click();
        discovery.revealPane('properties',b);
        el('attribute').value=focusAttr=key;showAttribute();
        const field=el('fields').disabled?el('attribute'):el('name');
        field.focus({preventScroll:true});
        field.scrollIntoView({block:'center'});
        return;
    } else if(act){run(()=>openForm(act,key))();return;}
    else return;
    render();
    if(dest==='classes' && innerWidth<=900 && document.activeElement===el('sectionPicker')){
        const row=el('sub')?.querySelector('.selectedRow [data-act=focus]');
        if(row && focusAttr && row.dataset.key===focusAttr){
            row.focus({preventScroll:true});
            row.scrollIntoView({block:'center',inline:'nearest'});
        }else focusCanvas();
    }
    if(dest==='export'&&innerWidth<=900){
        const heading=el('exchange').querySelector('h1');
        heading.tabIndex=-1;
        heading.focus({preventScroll:true});
        heading.scrollIntoView({block:'start'});
    }
    if(act==='pickClass'){
        if(discovery.revealPane('model'))focusCanvas();
        else if(b.closest('#nodes'))el('nodes').querySelector('.chosen')?.focus({preventScroll:true});
    }
}
el('newProject').onclick=run(()=>{ if (confirmLeaveModel()) return openForm('create'); });
el('useAll').onclick=run(()=>openForm('create','*'));
el('usePart').onclick=run(()=>openForm('create','?'));
el('more').onclick=run(()=>openForm('attribute',el('attribute').value));
el('validate').onclick=run(()=>discovery.check());

function permissibleTable(){
    const fields=new Map(), back=[];
    const definitions=entries(M.definitions).filter(([key])=>key.startsWith('property/'));
    for(const owner of lineage(selected))for(const [key,row] of definitions){
        const [,obj,attr]=key.split('/');
        if(obj===owner&&!fields.has(attr))fields.set(attr,{owner,row});
    }
    const sources=lineage(selected);
    for(const [key,row] of definitions){
        if(!row.targets?.some(id=>sources.includes(id)))continue;
        const [,obj,attr]=key.split('/');
        back.push([link(cls(obj),'association',obj),esc(row.relation),link(row.label||attrTitle(attr),'focus',attr)]);
    }
    const rows=[...fields].map(([attr,{owner,row}])=>{
        const targets=row.targets?entries(C).filter(([id])=>lineage(id).some(k=>row.targets.includes(k))):[];
        const links=targets.length?'<details><summary>'+esc(row.relation)+' · '+targets.length+'</summary>'+
            targets.map(([id])=>link(cls(id),'association',id)).join(' ')+'</details>':row.enumeration?registerLink(row.enumeration):esc(row.constraint);
        return [link(row.label||attrTitle(attr),'focus',attr),esc(row.type+' '+row.size)+' '+[row.measure,row.unit].filter(Boolean).map(registerLink).join(' '),
                esc(row.minimum+'…'+row.maximum),links,link(cls(owner),'association',owner),
                btn('[[t:Constraints]]','permissible',attr)];
    });
    return (rows.length?tableView(['[[t:Attribute]]','[[t:Type]]','[[t:Occurrences]]','[[t:Validation]]','[[t:Source]]',''],rows):'')+
        (back.length?tableView(['[[t:Referenced by]]','[[t:Association type]]','[[t:Attribute]]'],back):'');
}
