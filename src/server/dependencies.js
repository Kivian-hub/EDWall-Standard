'use strict';
// One graph per authorised, immutable browser snapshot. Edges retain repeated block positions.
function dependencies(snapshot) {
    const model=snapshot.model, catalog=snapshot.catalog;
    const nodes=new Map(), parents=new Map(catalog.parents), children=new Map();
    const id=(group,key)=>group+'/'+key;
    function node(group,key,title,code='',detail='',source='',role='',status=''){
        const uid=id(group,key);
        nodes.set(uid,{uid,group,key,title,code,detail,source,role,status,links:[],issues:[],below:[]});
    }
    const connect=(a,b,rel,back,owner='',stage='')=>{
        if(!nodes.has(a)||!nodes.has(b))return;
        nodes.get(a).links.push({target:b,reason:rel,owner,stage});
        nodes.get(b).links.push({target:a,reason:back,owner,stage});
    };
    node('standard','',snapshot.name,snapshot.code,snapshot.description,snapshot.revision);
    for(const c of catalog.classes){
        node('classes',c.id,c.change?.name||c.original_name,c.code,c.original_name,
            c.origin.source+' '+c.origin.version,c.role,c.change?'modified':c.origin.source==='CFIHOS'?'derived':'');
    }
    for(const [child,parent] of parents) {
        connect(id('classes',child),id('classes',parent),'[[t:Parent]]','[[t:Subclass]]');
        if(!children.has(parent))children.set(parent,[]);
        children.get(parent).push(child);
    }
    for(const pair of catalog.installations)
        connect(id('classes',pair.tag_id),id('classes',pair.equipment_id),'[[t:Equipment]]','[[t:Position]]');
    for(const [k,a] of Object.entries(model.attributes)){
        const levels=model.layers[k];
        node('attributes',k,a.ru,a.code,[a.en,a.definition,a.english,a.unit,...Object.values(a.values||{})].join(' '),
            levels?.project?'[[t:Project]]':levels?.customer?'[[t:Customer]]':levels?model.basis.name:'[[t:Project]]','',
            levels?.project||levels?.customer?'modified':levels?'derived':'');
    }
    for(const group of ['stages','disciplines','sources','blocks','rules','profiles'])
        for(const [k,v] of Object.entries(model[group]||{}))
            node(group,k,typeof v==='string'?v:v.name||k,'',v.regex||v.dialect||'');
    const byOwner=new Map();
    for(const group of ['requirements','bindings','documents','nominations']){
        for(const [k,value] of Object.entries(model[group]||{})){
            const [owner,item,stage]=k.split('/');
            if(!byOwner.has(owner))byOwner.set(owner,new Map());
            byOwner.get(owner).set([group,item,stage].join('/'),{group,owner,item,stage,value});
        }
    }
    for(const c of catalog.classes){
        const seen=new Set(), done=new Set(), source=id('classes',c.id);
        for(let k=c.id;k&&!seen.has(k);k=parents.get(k)){
            seen.add(k);
            for(const [cell,{group,owner,item,stage,value}] of byOwner.get(k)||[]){
                if(done.has(cell)||k!==c.id&&!model.basis.propagate&&['requirements','documents'].includes(group))continue;
                done.add(cell);
                const via=owner===c.id?'':' · [[t:inherited]]';
                if(group==='nominations')connect(source,id('rules',value.rule),'[[t:Mask]]'+via,'[[t:Assignment]]'+via,owner);
                if(group==='bindings')connect(source,id('attributes',item),value.enabled?'[[t:Tag]]'+via:'[[t:Excluded from tag]]','[[t:Binding]]'+via,owner);
                if(group==='documents')connect(source,id('classes',item),'[[t:Document]]'+via,'[[t:Required for]]'+via,owner,stage);
                if(group==='requirements'){
                    const label=snapshot.states[value.state]||value.state;
                    connect(source,id('attributes',item),label+via,label+via,owner,stage);
                    connect(source,id('stages',stage),'[[t:Stage]]',nodes.get(id('attributes',item))?.title,owner,stage);
                }
            }
        }
    }
    for(const [k,value] of Object.entries(model.assignments)){
        const [a,s]=k.split('/');
        for(const field of ['discipline','source'])connect(id('attributes',a),id(field+'s',value[field]),
            field==='discipline'?'[[t:Owner]]':'[[t:Source]]','[[t:Attribute]]','',s);
    }
    for(const [k,b] of Object.entries(model.blocks||{}))
        if(b.attribute)connect(id('blocks',k),id('attributes',b.attribute),'[[t:Block attribute]]','[[t:Block]]');
    for(const [k,r] of Object.entries(model.rules||{})){
        r.order.forEach((b,i)=>{
            const label='[[t:Block]] '+(i+1);
            connect(id('rules',k),id('blocks',b),label,label);
            const a=model.blocks[b]?.attribute;
            if(a)connect(id('rules',k),id('attributes',a),label,label);
        });
    }
    for(const [k,p] of Object.entries(model.profiles||{}))
        for(const [path,name] of Object.entries(p.mappings)){
            const [group,key]=path.split('/');
            const g=({Classes:'classes',Attributes:'attributes',Lists:'attributes',ListValues:'attributes'})[group];
            if(g)connect(id('profiles',k),id(g,key.split(':')[0]),name,'[[t:Mapping]] · '+name);
        }
    for(const event of snapshot.events||[]){
        if(event.revision!==snapshot.revision)continue;
        const changes=event.changes;
        const attr=nodes.get(id('attributes',changes?.attribute));
        if(attr)attr.status='modified';
        for(const [group,items] of Object.entries(changes?.diff||{}))for(const [key,change] of Object.entries(items)){
            if(change.after==null && !nodes.has(id(group,key)) && ['classes','attributes','rules','blocks'].includes(group)){
                const v=change.before;
                node(group,key,v.ru||v.original_name||v.name||key,v.code,'','',v.role,'deleted');
            }
            const n=nodes.get(id(group,key));
            if(n&&(change.after==null||n.status!=='added'))n.status=change.after==null?'deleted':change.before==null?'added':'modified';
        }
    }
    function ancestors(k,visit){
        const seen=new Set();
        while((k=parents.get(k))&&!seen.has(k)){seen.add(k);visit(nodes.get(id('classes',k)));}
    }
    for(const n of nodes.values())if(n.group==='classes')
        ancestors(n.key,parent=>{
            if(parent?.status==='modified'&&!n.ancestor)n.ancestor=parent.uid;
            if(n.status==='modified'&&parent)parent.descendant=true;
        });
    function annotate(rows){
        for(const n of nodes.values()){n.issues=[];n.below=[];}
        for(const issue of rows){
            const n=nodes.get(id(issue.group,issue.key))||nodes.get('standard/');
            n.issues.push(issue);
            if(n.group!=='standard')nodes.get('standard/').below.push(issue);
            const targets=new Set(issue.obj?[issue.obj]:n.links.map(x=>nodes.get(x.target))
                .filter(x=>x.group==='classes').map(x=>x.key));
            for(const obj of targets){
                const c=nodes.get(id('classes',obj));
                if(c&&c!==n)c.below.push(issue);
                ancestors(obj,p=>{if(p&&!p.below.includes(issue))p.below.push(issue);});
            }
        }
    }
    return {nodes,children,annotate};
}
