'use strict';
const registerNames={
    measure:'[[t:Measure classes]]',unit:'[[t:Measure units]]',allowed:'[[t:Permissible units]]',
    enumeration:'[[t:Enumerations]]',item:'[[t:List items]]',convention:'[[t:Naming conventions]]',
    mapping:'[[t:Corresponding identifiers]]',culture:'[[t:Languages]]',translation:'[[t:Translations]]',
    level:'[[t:Maturity levels]]',cycle:'[[t:Life cycles]]',gate:'[[t:Level requirements]]'
};
const presenceNames={'':'[[t:Undefined]]','Not Applicable':'[[t:Not applicable]]',Optional:'[[t:Optional]]',
    Preferred:'[[t:Preferred]]',Required:'[[t:Required]]'};
const classAspects={tag:'FunctionalTypes',equipment:'PhysicalTypes',document:'DocumentTypes',general:'GeneralTypes'};
let registerSection='measure', registerSelection='';
const rec=k=>M.definitions?.[k]||{};
const sectionOf=k=>k.split('/')[0];
const registerRows=group=>entries(M.definitions).filter(([k])=>sectionOf(k)===group)
    .sort((a,b)=>(a[1].SortOrder??Infinity)-(b[1].SortOrder??Infinity)||a[0].localeCompare(b[0]));
function registerTitle(k){
    const [g,a,b,c]=k.split('/'),r=rec(k);
    if(g==='class')return cls(a);
    if(g==='rule')return M.rules[a].name;
    if(g==='attribute')return attrTitle(a);
    if(g==='property')return cls(a)+' / '+attrTitle(b);
    if(g==='document')return cls(a)+' / '+cls(b)+' / '+M.stages[c];
    if(g==='unit')return [r.Id,r.Name,r.Symbol||r.Name||r.Id,r.Obsolete==='true'?'[[t:Obsolete]]':'']
        .filter((v,i,a)=>v&&a.indexOf(v)===i).join(' · ');
    if(g==='allowed')return registerTitle(r.Measure)+' → '+registerTitle(r.Unit);
    if(g==='gate'||g==='translation'||g==='mapping')return registerTitle(r.Target)+' · '+
        registerTitle(r.Level||r.Culture||r.Convention)+(r.Code? (rec(r.Convention).Separator||':')+r.Code:'')+
        (r.Name?' · '+r.Name:'');
    return [r.Code||r.Id,r.Name,r.Symbol,r.Obsolete==='true'?'[[t:Obsolete]]':''].filter(Boolean).join(' · ');
}
function registerOptions(group,filter=()=>true){
    return Object.fromEntries(registerRows(group).filter(([k,r])=>filter(k,r)).map(([k])=>[k,registerTitle(k)]));
}
function registerLink(k){
    const [g,a]=k.split('/');
    if(g==='class'||g==='property')return link(registerTitle(k),'association',a);
    if(g==='attribute')return link(registerTitle(k),'constraints',a);
    if(g==='document')return link(registerTitle(k),'association',a);
    if(g==='rule')return link(registerTitle(k),'rule',a);
    return link(registerTitle(k),'registerLink',k);
}
function aspectField(name,title,aspect,value=''){
    const key=current.registers?.aspects[aspect];
    if(!key)return input(name,title,value);
    const values=current.registers.codes[key]||[];
    return select(name,title,{'':'—',...Object.fromEntries(values.map(v=>[v,v]))},value);
}
const referenceSelect=(field,title,group,v)=>select(field,title,{'':'—',...registerOptions(group)},v);
function registerForm(key){
    const g=key?sectionOf(key):registerSection, r=rec(key);
    draft.section=g;
    const ref=(field,title,type,required=true)=>select(field,title,{'':'—',...registerOptions(type,k=>k!==key)},r[field],required);
    const text=(field,title,required=false)=>input(field,title,r[field],required);
    const flags={'':'—',true:'[[t:Yes]]',false:'[[t:No]]'};
    let body=key?hint(r.Id):input('Id',g==='culture'?'[[t:Culture code]] (en-GB)':'[[t:Identifier]]','',true);
    if(['mapping','translation','gate'].includes(g)){
        const targets={};
        if(g!=='gate'){
            for(const k of Object.keys(C))targets['class/'+k]=cls(k);
            for(const type of ['unit','measure','item','enumeration','cycle','level','allowed'])
                Object.assign(targets,registerOptions(type));
        }else for(const k of Object.keys(M.documents)){
            targets['document/'+k]=registerTitle('document/'+k);
        }
        for(const k of Object.keys(M.attributes))targets['attribute/'+k]=attrTitle(k);
        Object.assign(targets,registerOptions('property'));
        body+=select('Target','[[t:Target]]',{'':'—',...targets},r.Target,true);
    }
    if(g==='mapping')body+=pair(ref('Convention','[[t:Naming convention]]','convention'),text('Code','[[t:External code]]',true));
    if(g==='translation')body+=ref('Culture','[[t:Culture code]]','culture');
    if(g==='gate')body+=ref('Level','[[t:Maturity level]]','level');
    if(g==='convention')body+=input('Separator','[[t:Separator]]',r.Separator||':');
    if(g==='allowed')body+=pair(ref('Measure','[[t:Measure class]]','measure'),ref('Unit','[[t:Unit]]','unit'));
    if(g==='measure')body+=ref('Parent','[[t:Parent]]','measure',false);
    if(g==='item')body+=pair(select('Parent','[[t:Parent]]',{'':'—',...registerOptions('enumeration'),
        ...registerOptions('item',k=>k!==key)},r.Parent,true),text('Code','[[t:Code]]',true));
    if(g==='unit')body+=pair(text('Symbol','[[t:Symbol]]'),text('Standard','[[t:Standard]]'))+
        select('System','[[t:System]]',{'':'—',Metric:'Metric',US:'US',Imperial:'Imperial'},r.System)+hint('[[t:No numerical conversion.]]');
    if(g==='measure'||g==='unit')body+=aspectField('GroupId','[[t:Group]]',g==='unit'?'UoMUnitGroups':'UoMClassGroups',r.GroupId);
    if(g==='level'||g==='gate')body+=pair(select('Presence','[[t:Presence]]',presenceNames,r.Presence),
        aspectField('Discipline','[[t:Discipline]]','Disciplines',r.Discipline));
    if(g==='cycle'){
        body+=select('Role','[[t:Role]]',roleNames,r.Role)+'<label>[[t:Maturity levels]]<select multiple size="6" name="Levels">'+
            registerRows('level').map(([k])=>'<option value="'+esc(k)+'"'+(r.Levels?.includes(k)?' selected':'')+'>'+
                esc(registerTitle(k))+'</option>').join('')+'</select></label>';
        afterOpen=()=>{transaction=data=>{data.Levels=Array.from(control('Levels').selectedOptions,o=>o.value).join(',');};};
    }
    if(g!=='allowed')body+=text('Name','[[t:Name]]')+area('Description','[[t:Description]]',r.Description);
    const aspects=current.registers.providers.map(a=>'Enumerations.'+a);
    body+=g==='enumeration'?text('Aspect','[[t:Aspect]]').replace('<input ','<input list="aspectNames" ')+
        '<datalist id="aspectNames">'+aspects.map(a=>'<option>'+a+'</option>').join('')+'</datalist>':text('Aspect','[[t:Aspect]]');
    return body+pair(text('SortOrder','[[t:Sort order]]'),select('Obsolete','[[t:Obsolete]]',flags,r.Obsolete))+
        (key?select('remove','[[t:Delete record]]',{no:'[[t:No]]',yes:'[[t:Yes]]'}):'');
}
function registerView(canvas){
    const group=registerSection;
    const rows=registerRows(group), focus=rows.find(([k])=>k===registerSelection)||rows[0];
    const key=focus?.[0], r=focus?.[1]||{};
    const tree=k=>{
        const labels=[];
        for(let parent=rec(k).Parent;parent;parent=rec(parent).Parent)labels.unshift(registerTitle(parent));
        return labels.join(' / ')||rec(k).GroupId||'';
    };
    const items=rows.map(([k,v])=>[tree(k),k,v]).sort(([a],[b])=>a.localeCompare(b));
    const links=key?(current.registers.back[key]||[]):[];
    const fields={Measure:'[[t:Measure class]]',Unit:'[[t:Unit]]',Parent:'[[t:Parent]]',Level:'[[t:Maturity level]]',
        Convention:'[[t:Naming convention]]',Culture:'[[t:Culture code]]',Target:'[[t:Target]]'};
    const details=entries(fields).filter(([f])=>r[f]).map(([f,t])=>esc(t)+' '+registerLink(r[f]));
    if(r.Levels)details.push(...r.Levels.map(registerLink));
    const effective=group==='allowed'&&key?{...rec(r.Unit),...r}:r;
    const other=[r.Description,r.Standard,r.System,effective.Aspect,r.Discipline,r.Presence&&presenceNames[r.Presence],
        r.Role&&roleNames[r.Role],r.Separator].filter(Boolean);
    canvas.innerHTML=heading('[[t:Reference data]]',pick('registerGroup','[[t:Section]]',registerNames,group)+
        add(registerNames[group],'register'))+
        '<input type="search" id="registerSearch" placeholder="[[t:Code or name]]"><div id="registerRows"></div>'+
        (key?'<div class="line"><h2>'+esc(registerTitle(key))+'</h2>'+btn('[[t:Details]]','register',key)+'</div>'+
            hint(other.join(' · '))+'<div class="line">'+details.join(' ')+'</div>'+
            (links.length?'<h3>[[t:Referenced by]]</h3><div class="line">'+links.map(registerLink).join(' ')+'</div>':''):'');
    if(group==='mapping'){
        canvas.insertAdjacentHTML('beforeend','<div class="line">'+pick('lookupSource','[[t:Naming convention]]',registerOptions('convention'))+
            '<input id="lookupCode" placeholder="[[t:External code]]"></div><div id="lookupResult"></div>');
        const lookup=()=>{
            const matches=rows.filter(([,v])=>v.Convention===el('lookupSource').value&&v.Code===el('lookupCode').value);
            el('lookupResult').innerHTML=(matches.length>1?hint('[[t:Select a matching record.]]'):'')+
                matches.map(([,v])=>registerLink(v.Target)).join(' ');
        };
        el('lookupCode').oninput=el('lookupSource').onchange=lookup;
    }
    const show=()=>{
        const q=el('registerSearch').value.toLowerCase();
        el('registerRows').innerHTML=tableView(['[[t:Group]]','[[t:Name]]','[[t:Sort order]]'],
            items.filter(([p,k])=>(p+' '+registerTitle(k)).toLowerCase().includes(q)).map(([p,k,v])=>
                [esc(p),btn(registerTitle(k),'registerLink',k,k===key?'chosen':'link'),esc(v.SortOrder)]));
    };
    el('registerGroup').onchange=e=>{registerSection=e.target.value;registerSelection='';render();};
    el('registerSearch').oninput=show;show();
}

function classReferences(host,meta){
    const target='class/'+selected;
    const refs=registerRows('mapping').filter(([,r])=>r.Target===target).sort((a,b)=>
        (rec(a[1].Convention).SortOrder??Infinity)-(rec(b[1].Convention).SortOrder??Infinity));
    if(refs.length)host.insertAdjacentHTML('beforeend','<h3>[[t:Corresponding identifiers]]</h3>'+
        refs.map(([k])=>registerLink(k)).join(' '));
    const cultures=registerRows('culture');
    if(cultures.length)host.insertAdjacentHTML('beforeend',tableView(['[[t:Culture code]]','[[t:Name]]','[[t:Description]]'],
        cultures.map(([id,r])=>{
            const row=registerRows('translation').find(([,t])=>t.Target===target&&t.Culture===id)?.[1];
            return [esc(r.Id),esc(row?.Name||titleOf(selected)+' · [[t:Original text]]'),esc(row?.Description)];
        })));
    if(!meta?.cycle)return;
    host.insertAdjacentHTML('beforeend','<div class="line"><label>[[t:Maturity level]]<input id="magnitude" type="number" min="0"></label>'+
        '<button id="evaluateLevel">[[t:Check maturity]]</button></div><div id="levelPreview"></div>');
    const out=el('levelPreview');
    el('evaluateLevel').onclick=run(async()=>{
        const rows=await api({op:'maturity',project:current.id,generation:current.generation,obj:selected,value:el('magnitude').value});
        out.innerHTML=tableView(['[[t:Target]]','[[t:Maturity level]]','[[t:Presence]]','[[t:Discipline]]'],
            entries(rows).map(([k,r])=>[esc(registerTitle(k)),r.Level?registerLink(r.Level):'—',
                esc(presenceNames[r.Presence||'']),esc(r.Discipline)]));
    });
}
