'use strict';
const registerNames={
    namespace:'[[t:Namespaces]]',schema:'[[t:Configuration schemas]]',layout:'[[t:Form groups]]',
    field:'[[t:Form fields]]',instance:'[[t:Configurations]]',
    element:'[[t:Naming elements]]',template:'[[t:Naming templates]]',occurrence:'[[t:Template elements]]',naming:'[[t:Template assignments]]',
    taxonomy:'[[t:Taxonomies]]',node:'[[t:Taxonomy nodes]]',membership:'[[t:Class membership]]',default:'[[t:Attribute defaults]]',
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
    if(r.Node)return [rec(r.Node).Id,registerTitle(r.Target),r.Value,r.Unit&&registerTitle(r.Unit)].filter(Boolean).join(' · ');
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
    if(g==='formdata')return link(registerTitle(k),'association',rec(k).Target.slice(6));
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
    const flag=(k,t)=>select(k,t,flags,r[k]||'false');
    if(g==='namespace')body+=text('Uri','URI',true);
    if(g==='schema')body+=ref('Namespace','[[t:Namespace]]','namespace')+text('Version','[[t:Version]]');
    if(g==='layout')body+=ref('Schema','[[t:Configuration schema]]','schema')+
        select('Parent','[[t:Parent]]',{'':'—',...registerOptions('layout',(k,v)=>k!==key&&!v.Parent&&v.Mode!=='table')},r.Parent)+
        select('Mode','[[t:Layout]]',{group:'[[t:Group]]',table:'[[t:Table]]'},r.Mode)+
        pair(text('Columns','[[t:Columns]]'),text('Rows','[[t:Maximum rows]]'));
    if(g==='field')body+=ref('Layout','[[t:Group]]','layout')+
        pair(select('DataType','[[t:Data type]]',{String:'[[t:String]]',Decimal:'[[t:Decimal]]',Integer:'[[t:Integer]]',Boolean:'[[t:Boolean]]'},r.DataType),
            text('Size','[[t:Maximum size]]'))+
        pair(text('Width','[[t:Width]]'),text('Height','[[t:Height]]'))+
        pair(text('Low','[[t:Minimum]]'),text('High','[[t:Maximum]]'))+
        pair(text('Pattern','[[t:Expression]]'),text('Initial','[[t:Default value]]'))+
        pair(flag('Required','[[t:Required]]'),flag('Unique','[[t:Unique value]]'))+
        pair(flag('Multiple','[[t:Multiple values]]'),text('Separator','[[t:Separator]]'))+
        ref('List','[[t:Enumeration]]','enumeration',false)+area('Choices','[[t:Choices, one per line]]',r.Choices);
    if(g==='instance')body+=ref('Schema','[[t:Configuration schema]]','schema')+
        select('Target','[[t:Class]]',{'':'—',...Object.fromEntries(entries(classOptions()).map(([k,v])=>['class/'+k,v]))},r.Target||'class/'+selected,true)+
        flag('Inherit','[[t:Include descendants]]');
    if(g==='occurrence')body+=pair(ref('Template','[[t:Naming template]]','template'),ref('Element','[[t:Naming element]]','element'))+
        hint('[[t:Blank fields inherit the element settings.]]')+text('SequenceScope','[[t:Scope element IDs, comma separated]]');
    if(g==='naming')body+=ref('Template','[[t:Naming template]]','template')+
        select('Target','[[t:Class]]',{'':'—',...Object.fromEntries(entries(classOptions()).map(([k,v])=>['class/'+k,v]))},r.Target||'class/'+selected,true);
    if(g==='template'||g==='naming')body+=select('ApplicableFor','[[t:Purpose]]',
        g==='template'?purposes:{'':'[[t:Inherit]]',...purposes},r.ApplicableFor);
    if(g==='template')body+=text('RegularExpression','[[t:Whole-name expression]]');
    if(g==='element'||g==='occurrence'){
        const attrs=Object.keys(M.attributes).flatMap(k=>[M.attributes[k].code,rec('attribute/'+k).Aspect&&'{'+rec('attribute/'+k).Aspect+'}']);
        body+=text('Source','[[t:Attribute ID or {aspect}]]').replace('<input ','<input list="nameSources" ')+
            '<datalist id="nameSources">'+[...new Set(attrs.filter(Boolean))].map(v=>'<option>'+esc(v)+'</option>').join('')+'</datalist>'+
            pair(text('FixedValue','[[t:Fixed value]]'),text('RegularExpression','[[t:Expression]]'))+
            pair(select('Mandatory','[[t:Mandatory]]',flags,r.Mandatory),select('HideOnEmptyValue','[[t:Hide when empty]]',flags,r.HideOnEmptyValue))+
            pair(text('Prefix','[[t:Prefix]]'),text('Suffix','[[t:Suffix]]'))+
            pair(text('MinNumberOfCharacters','[[t:Minimum length]]'),text('MaxNumberOfCharacters','[[t:Maximum length]]'))+
            pair(text('PaddingCharacter','[[t:Padding character]]'),text('TemporaryValue','[[t:Temporary value]]'));
        if(g==='element')body+=text('SequenceId','[[t:Sequence ID]]');
    }
    if(g==='taxonomy')body+=select('Role','[[t:Role]]',roleNames,r.Role,true);
    if(g==='node')body+=key?hint(registerTitle(r.Parent)):
        select('Parent','[[t:Parent]]',{'':'—',...registerOptions('taxonomy'),...registerOptions('node')},'',true);
    if(g==='node'&&key)draft.Parent=r.Parent;
    if(g==='default'||g==='membership'){
        const member=g==='membership';
        const disciplines=[...new Set(registerRows('attribute').map(([,v])=>v.Discipline).filter(Boolean))];
        body+=ref('Node','[[t:Node]]','node')+
            (member?'':select('filterBy','[[t:Discipline]]',{'':'[[t:All disciplines]]',...Object.fromEntries(disciplines.map(d=>[d,d]))}))+
            select('Target',member?'[[t:Class]]':'[[t:Attribute]]',{},'',true)+
            (member?'':pair(text('Value','[[t:Value]]'),ref('Unit','[[t:Unit]]','unit',false)));
        afterOpen=()=>{
            const target=control('Target'), node=control('Node');
            const units=()=>{
                const measure=rec(target.value).measure;
                const ids=registerRows('allowed').filter(([,v])=>v.Measure===measure&&v.Obsolete!=='true').map(([,v])=>v.Unit);
                control('Unit').innerHTML=options({'':'—',...registerOptions('unit',k=>ids.includes(k))},target.value===r.Target?r.Unit:'');
            };
            const refresh=()=>{
                let root=node.value;
                while(rec(root).Parent)root=rec(root).Parent;
                const role=rec(root).Role;
                const choices=member?entries(classOptions(role)):entries(attrOptions()).filter(([k])=>{
                    const attr=rec('attribute/'+k), d=control('filterBy').value;
                    return (!d||attr.Discipline===d)&&(!role||!attr.roles||attr.roles.includes(role));
                });
                target.innerHTML=options({'':'—',...Object.fromEntries(choices.map(([k,v])=>[(member?'class/':'attribute/')+k,v]))},r.Target);
                if(!member)units();
            };
            if(!member){control('filterBy').onchange=refresh;target.onchange=units;}
            node.onchange=refresh;
            refresh();
        };
    }
    if(['mapping','translation','gate'].includes(g)){
        const targets={};
        if(g!=='gate'){
            for(const k of Object.keys(C))targets['class/'+k]=cls(k);
            for(const type of ['unit','measure','item','enumeration','cycle','level','allowed','node','taxonomy','element','template','occurrence','naming'])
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
    const fields={Namespace:'[[t:Namespace]]',Schema:'[[t:Configuration schema]]',Layout:'[[t:Group]]',Template:'[[t:Naming template]]',Element:'[[t:Naming element]]',Node:'[[t:Node]]',Measure:'[[t:Measure class]]',Unit:'[[t:Unit]]',Parent:'[[t:Parent]]',Level:'[[t:Maturity level]]',
        Convention:'[[t:Naming convention]]',Culture:'[[t:Culture code]]',Target:'[[t:Target]]'};
    const details=entries(fields).filter(([f])=>r[f]).map(([f,t])=>esc(t)+' '+registerLink(r[f]));
    if(r.Levels)details.push(...r.Levels.map(registerLink));
    const effective=group==='allowed'&&key?{...rec(r.Unit),...r}:r;
    const other=[r.Description,r.Uri,r.Version,r.Source,r.FixedValue,r.RegularExpression,r.SequenceId,r.SequenceScope,purposes[r.ApplicableFor],r.Standard,r.System,effective.Aspect,r.Discipline,r.Presence&&presenceNames[r.Presence],
        r.Role&&roleNames[r.Role],r.Separator].filter(Boolean);
    canvas.innerHTML=heading('[[t:Reference data]]',pick('registerGroup','[[t:Section]]',registerNames,group)+
        add(registerNames[group],'register'))+
        '<input type="search" id="registerSearch" placeholder="[[t:Code or name]]"><div id="registerRows"></div>'+
        (key?'<div class="line"><h2>'+esc(registerTitle(key))+'</h2>'+btn('[[t:Details]]','register',key)+'</div>'+
            hint(other.join(' · '))+'<div class="line">'+details.join(' ')+'</div>'+
            (links.length?'<h3>[[t:Referenced by]]</h3><div class="line">'+links.map(registerLink).join(' ')+'</div>':''):'');
    if(key&&group==='template'&&!r.RegularExpression){
        const parts=templateRows(key);
        if(parts.length)canvas.insertAdjacentHTML('beforeend',
            heading('[[t:Template elements]]',parts.length>1?editBtn('[[t:Reorder elements]]','orderTemplate',key):'')+
            tableView(['#','[[t:Block]]','[[t:Naming element]]','[[t:Source]]','[[t:Scope]]'],
                parts.map(([id,row],i)=>[String(i+1),registerLink(id),registerLink(row.Element),
                    esc(templateSource(row)),esc(row.SequenceScope)])));
    }
    if(key&&group==='schema')configurationPreview(canvas,key);
    if(key&&['node','taxonomy'].includes(group))taxonomyGrid(canvas,key);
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
    const nodes=registerRows('membership').filter(([,r])=>r.Target===target);
    if(nodes.length)host.insertAdjacentHTML('beforeend','<h3>[[t:Taxonomies]]</h3>'+nodes.map(([,r])=>registerLink(r.Node)).join(' '));
    const defaults=entries(current.registers?.defaults?.[target]);
    if(defaults.length)host.insertAdjacentHTML('beforeend',tableView(['[[t:Attribute]]','[[t:Value]]','[[t:Unit]]','[[t:Source]]'],
        defaults.map(([k,v])=>[registerLink(k),esc(rec(v.Value).Value),v.Unit?registerLink(rec(v.Unit).Unit):'',
            [...new Set(Object.values(v))].map(id=>registerLink(rec(id).Node)).join(' ')])));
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

function taxonomyGrid(canvas,key){
    const prefix=rec(key).Id;
    const members=new Set(registerRows('membership').filter(([,r])=>{
        const path=rec(r.Node).Id;
        return path===prefix||path.startsWith(prefix+'|');
    }).map(([,r])=>r.Target.slice(6)));
    const disciplines=new Set(registerRows('attribute').map(([,v])=>v.Discipline).filter(Boolean));
    const host=document.createElement('section');
    canvas.append(host);
    host.innerHTML='<div class="line"><h2>[[t:Permissible grid]] · '+members.size+'</h2>'+
        pick('taxDiscipline','[[t:Discipline]]',{'':'[[t:All disciplines]]',...Object.fromEntries([...disciplines].map(d=>[d,d]))})+
        pick('taxStage','[[t:Stage]]',M.stages,stage)+'</div><div id="taxGrid"></div>';
    const draw=()=>{
        const d=el('taxDiscipline').value,s=el('taxStage').value;
        const attrs=Object.keys(M.attributes).filter(k=>!d||rec('attribute/'+k).Discipline===d);
        const groups=new Map();
        for(const attr of attrs){
            const group=rec('attribute/'+attr).group||'—';
            if(!groups.has(group))groups.set(group,[]);
            groups.get(group).push(attr);
        }
        const ordered=[...groups.values()].flat();
        const head=[...groups].map(([name,ids])=>'<th colspan="'+ids.length+'">'+esc(name)+'</th>').join('');
        const rows=[...members].map(obj=>{
            const chain=lineage(obj),cells=effective('requirements',obj);
            return '<tr><td>'+link(cls(obj),'association',obj)+'</td>'+ordered.map(attr=>{
                const owner=chain.find(k=>M.definitions['property/'+k+'/'+attr]);
                const row=rec('property/'+owner+'/'+attr), cell=cells.get(attr+'/'+s);
                const source=M.sources[M.assignments[attr+'/'+s]?.source];
                const valid=rec('attribute/'+attr).roles;
                const flag=owner?'☑ [[t:Applicable]]':'☐ [[t:No assignment]]';
                return '<td>'+(valid&&!valid.includes(C[obj].role)?'—':btn(flag,'gridProperty',obj+'/'+attr))+
                    '<small>'+esc([owner&&cls(owner),row.Presence&&presenceNames[row.Presence]].filter(Boolean).join(' · '))+
                    '</small><small>'+esc([current.states[cell?.value.state],source,cell&&cls(cell.owner)].filter(Boolean).join(' · '))+'</small></td>';
            }).join('')+'</tr>';
        });
        el('taxGrid').innerHTML='<div class="grid byClass"><table><thead><tr><th rowspan="2">[[t:Class]]</th>'+head+
            '</tr><tr>'+ordered.map(k=>'<th>'+esc(attrTitle(k))+'</th>').join('')+
            '</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>';
    };
    el('taxDiscipline').onchange=el('taxStage').onchange=draw;
    draw();
}

const purposes={None:'[[t:None]]',Validation:'[[t:Validation]]',Allocation:'[[t:Allocation]]',
    'Validation Allocation':'[[t:Validation and allocation]]'};
function templateRows(template){
    return registerRows('occurrence').filter(([,r])=>r.Template===template)
        .sort(([a,x],[b,y])=>(x.SortOrder??Infinity)-(y.SortOrder??Infinity)||(a<b?-1:a>b?1:0));
}
function templateSource(row){
    const value=r=>r.Source||r.FixedValue||r.RegularExpression;
    const base=rec(row.Element);
    return value(row)||value(base)||base.SequenceId||'';
}
function namingCard(host){
    const names=current.naming?.[selected]||[];
    host.insertAdjacentHTML('beforeend',heading('[[t:Naming templates]]',
        ['element','template','occurrence','naming'].map(g=>btn(registerNames[g],'nameGroup',g)).join(' ')));
    for(const item of names){
        const part=document.createElement('section');
        host.append(part);
        const inputs=[...new Set(item.parts.map(p=>p.attr).filter(Boolean))];
        part.innerHTML='<h3>'+registerLink(item.template)+' · '+esc(purposes[item.purpose])+'</h3>'+
            registerLink(item.key)+' · '+esc(cls(item.owner))+
            (item.parts.length>1?editBtn('[[t:Reorder elements]]','orderTemplate',item.template):'')+
            (item.restricted?hint('[[t:Expressions allow validation only.]]'):'')+
            (item.regex?code(item.regex):tableView(['[[t:Block]]','[[t:Source]]','[[t:Attribute]]','[[t:Sequence ID]]','[[t:Scope]]'],
                item.parts.map(({key,row,attr})=>[registerLink(key),code(row.Source||row.FixedValue||row.RegularExpression),
                    attr?registerLink('attribute/'+attr):'',esc(row.SequenceId),esc(row.SequenceScope)])));
        if(item.purpose==='None')continue;
        const fields=Object.fromEntries(inputs.map(k=>[k,M.attributes[k].code]));
        for(const {key,row,attr} of item.parts)
            if(!attr&&row.SequenceId&&!row.FixedValue&&!row.RegularExpression)fields[key]=row.SequenceId;
        part.innerHTML+='<div class="line">'+entries(fields).map(([k,label])=>input(esc(k),label)).join('')+
            (item.purpose.includes('Validation')?input('sample','[[t:Check tag]]'):'')+
            '<button type="button" class="testName">[[t:Preview]]</button></div><pre aria-live="polite"></pre>';
        const field=k=>part.querySelector('input[name="'+CSS.escape(k)+'"]')?.value;
        const result=part.querySelector('pre');
        part.querySelector('.testName').onclick=async()=>{
            try{
                const data=await api({op:'nameTest',project:current.id,generation:current.generation,obj:selected,key:item.key,
                    values:JSON.stringify(Object.fromEntries(Object.keys(fields).map(k=>[k,field(k)]))),sample:field('sample')||undefined});
                result.textContent=[data.example,data.expression,data.verdict].filter(Boolean).join('\n');
            }catch(e){result.textContent=e.message;}
        };
    }
}

function configurationCells(inst,obj){
    return registerRows('formdata').find(([,r])=>r.Instance===inst&&r.Target==='class/'+obj)?.[1].Cells;
}
function configurationBody(schema,cells,editing=false){
    const layouts=registerRows('layout').filter(([,r])=>r.Schema===schema);
    const group=([k,r])=>{
        const fields=registerRows('field').filter(([,f])=>f.Layout===k);
        const repeated=r.Mode==='table';
        const rows=(cells?.[k]||[{}]).map(data=>{
            const inputs=fields.map(([id,f])=>{
                const label=(f.Name||f.Id)+(f.Required==='true'?' *':'');
                const value=data[id]??f.Initial??'';
                const choices=f.List?current.registers.codes[f.List]:f.Choices?.split(/\r?\n/);
                const control=choices&&f.Multiple!=='true'?
                    select('entry',label,{'':'—',...Object.fromEntries(choices.map(c=>[c,c]))},value):
                    Number(f.Height)>1?area('entry',label,value,Number(f.Height)):input('entry',label,value);
                return '<div data-field="'+esc(id)+'" class="span'+Number(f.Width||1)+'">'+
                    (editing?control:'<small>'+esc(label)+'</small><div>'+esc(value||'—')+'</div>')+'</div>';
            }).join('');
            return '<div class="configRow" data-columns="'+Number(r.Columns||2)+'">'+
                inputs+(editing&&repeated?'<button type="button" class="dropRow">[[t:Delete row]]</button>':'')+'</div>';
        }).join('');
        return '<fieldset><legend>'+esc(r.Name||r.Id)+'</legend><div data-layout="'+esc(k)+'">'+rows+
            (editing&&repeated?'<button type="button" class="newRow">＋ [[t:Add row]]</button>':'')+'</div>'+
            layouts.filter(([,v])=>v.Parent===k).map(group).join('')+'</fieldset>';
    };
    return layouts.filter(([,r])=>!r.Parent).map(group).join('');
}
function configurationForm(inst){
    const cells=configurationCells(inst,selected);
    draft.owner=selected;
    afterOpen=()=>{
        const root=el('configurationFields');
        root.onclick=e=>{
            const button=e.target.closest('button');
            if(!button)return;
            const parent=button.closest('[data-layout]');
            if(button.classList.contains('newRow')){
                const row=parent.querySelector('.configRow').cloneNode(true);
                for(const box of row.querySelectorAll('[data-field]'))box.querySelector('[name=entry]').value=rec(box.dataset.field).Initial||'';
                button.before(row);
            }else if(parent.querySelectorAll('.configRow').length>1)button.closest('.configRow').remove();
            invalidate();
        };
        transaction=data=>{
            delete data.entry;
            const groups={};
            for(const group of root.querySelectorAll('[data-layout]')){
                groups[group.dataset.layout]=Array.from(group.querySelectorAll('.configRow'),row=>
                    Object.fromEntries(Array.from(row.querySelectorAll('[data-field]'),box=>
                        [box.dataset.field,box.querySelector('[name=entry]').value])));
            }
            data.cells=JSON.stringify(groups);
        };
    };
    return '<div id="configurationFields">'+configurationBody(rec(inst).Schema,cells,true)+'</div>'+
        (cells?select('reset','[[t:Reset values]]',{no:'[[t:No]]',yes:'[[t:Yes]]'}):'');
}
function configurationPreview(canvas,schema){
    const layouts=registerRows('layout').filter(([,v])=>v.Schema===schema);
    canvas.insertAdjacentHTML('beforeend',heading('[[t:Preview]]',
        ['layout','field','instance'].map(g=>btn(registerNames[g],'nameGroup',g)).join(' '))+
        layouts.map(([k])=>'<div>'+registerLink(k)+' '+registerRows('field').filter(([,v])=>v.Layout===k)
            .map(([id])=>registerLink(id)).join(' ')+'</div>').join('')+
        configurationBody(schema,{}));
}
