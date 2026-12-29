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
            c.origin.source==='PROJECT'?'[[t:Project class]]':c.origin.source+' '+c.origin.version,
            c.role,c.change?'modified':c.origin.source==='CFIHOS'?'derived':'');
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
            levels?.project?'[[t:Project]]':levels?.customer?'[[t:Customer]]':levels?.corporate?'[[t:Corporate]]':levels?model.basis.name:'[[t:Project]]','',
            levels?.project||levels?.customer||levels?.corporate?'modified':levels?'derived':'');
    }
    for(const group of ['stages','disciplines','sources','blocks','rules','profiles'])
        for(const [k,v] of Object.entries(model[group]||{}))
            node(group,k,group==='profiles'?profileLabel(k):typeof v==='string'?v:v.name||k,'',v.regex||v.dialect||'');
    for(const [key,row] of Object.entries(model.definitions||{})){
        const [group,owner,attr]=key.split('/');
        if(Object.hasOwn(registerNames,group)){
            node(group,owner,row.Name||row.Id,row.Id,[row.Description,row.Code,row.Source,row.Uri,row.Symbol].filter(Boolean).join(' '));
            nodes.get(key).aspect=row.Aspect||'';
        }
        if(group==='attribute' || group==='property'){
            const n=nodes.get('attributes/'+(attr||owner));
            if(n&&row.Aspect)n.aspect=[n.aspect,row.Aspect].filter(Boolean).join(' ');
        }
        if(group==='formdata'){
            const obj=nodes.get('classes/'+row.Target.slice(6));
            if(obj){
                const values=Object.values(row.Cells).flatMap(rows=>rows.flatMap(v=>Object.values(v)));
                obj.extension=[obj.extension,...values].filter(Boolean).join(' ');
            }
        }
        if(group==='property'){
            connect(id('classes',owner),id('attributes',attr),'[[t:Permissible attribute]]','[[t:Applicable]]');
            for(const target of row.targets||[])connect(id('classes',owner),id('classes',target),row.relation,row.relation);
        }
    }
    for(const [key,row] of Object.entries(model.definitions||{})){
        if(key.startsWith('node/'))connect(key,row.Parent,'[[t:Parent]]','[[t:Node]]');
        if(key.startsWith('membership/'))connect(row.Node,'classes/'+row.Target.slice(6),'[[t:Class]]','[[t:Taxonomies]]');
        if(key.startsWith('default/'))connect(row.Node,'attributes/'+row.Target.slice(10),'[[t:Attribute defaults]]','[[t:Node]]');
    }
    const reference=k=>{
        const [type,uid]=k.split('/');
        const group=({class:'classes',attribute:'attributes',rule:'rules'})[type];
        return group?id(group,uid):null;
    };
    for(const [target,refs] of Object.entries(snapshot.registers?.back||{})){
        const incoming=nodes.get(target)||nodes.get(reference(target));
        if(!incoming)continue;
        for(const key of refs){
            const outgoing=nodes.get(key)||nodes.get(reference(key));
            if(!outgoing||outgoing===incoming||incoming.links.some(link=>link.target===outgoing.uid))continue;
            if(!Object.hasOwn(registerNames,incoming.group)&&!Object.hasOwn(registerNames,outgoing.group))continue;
            connect(outgoing.uid,incoming.uid,namesFor(incoming),'[[t:Referenced by]] · '+namesFor(outgoing));
        }
    }
    function namesFor(n){return registerNames[n.group]||n.title;}
    for(const [obj,items] of Object.entries(snapshot.naming||{})){
        for(const entry of items){
            const source='classes/'+obj;
            if(entry.owner!==obj)connect(source,entry.key,'[[t:inherited]]','[[t:Class]]',entry.owner);
            entry.parts.forEach((part,i)=>{
                if(part.attr)connect(part.key,'attributes/'+part.attr,part.row.Source,
                    '[[t:Block]] '+(i+1)+' · '+nodes.get(source).code,obj);
            });
        }
    }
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
                if(group==='nominations')for(const row of localMasks(owner,model))
                    connect(source,id('rules',row.rule),'[[t:Mask]]'+via,'[[t:Assignment]]'+via,owner);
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
    function modified(uid){
        const n=nodes.get(uid);
        if(n&&!['added','deleted'].includes(n.status))n.status='modified';
    }
    for(const event of snapshot.events||[]){
        if(event.revision!==snapshot.revision)continue;
        const changes=event.changes;
        if(changes?.attribute)modified(id('attributes',changes.attribute));
        for(const [group,items] of Object.entries(changes?.diff||{}))for(const [key,change] of Object.entries(items)){
            if(change.after==null && !nodes.has(id(group,key)) && ['classes','attributes','rules','blocks'].includes(group)){
                const v=change.before;
                node(group,key,v.ru||v.original_name||v.name||key,v.code,'','',v.role,'deleted');
            }
            if(group==='definitions'){
                const [type,owner,attr]=key.split('/');
                const row=change.after??change.before;
                if(type==='class'||type==='attribute')modified(reference(key));
                if(type==='property'){
                    modified(id('classes',owner));modified(id('attributes',attr));
                }
                if(type==='formdata')modified(reference(row.Target));
                if(change.after==null&&!nodes.has(key)&&Object.hasOwn(registerNames,type))
                    node(type,owner,row.Name||row.Id,row.Id,'','','','deleted');
            }
            if(['requirements','documents','parents','bindings','nominations'].includes(group))
                modified(id('classes',key.split('/')[0]));
            const n=nodes.get(group==='definitions'?key:id(group,key));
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

// The dialog owns view state only. Every redraw derives both node and edge sets.
function exploreNetwork(root,nodes,favourites,results,jump,toggle,check){
    if(!nodes.has(root))return;
    const dialog=document.createElement('dialog'), stack=[];
    dialog.id='networkDialog';
    dialog.setAttribute('aria-labelledby','netTitle');
    dialog.innerHTML='<div class="line"><button id="netBack">← [[t:Back]]</button><h2 id="netTitle"></h2>'+
        '<button id="netClose">[[t:Close]]</button></div><div class="line" id="netFilters">'+
        '<input id="netQuery" type="search" aria-label="[[t:Find node]]" placeholder="[[t:Code or name]]">'+
        pick('netFilter','[[t:Filter]]',{'':'[[t:All]]',stars:'[[t:Favourites]]',results:'[[t:Search results]]'})+
        '<label id="netDepthControl"><span>[[t:Depth]]</span>'+pick('netDepth','[[t:Depth]]',{1:1,2:2,3:3,4:4},'2')+'</label>'+
        '<button id="netMode"></button><span id="netCount"></span></div>'+
        '<div class="line" id="netZoom" role="group" aria-label="[[t:Graph zoom]]">'+
        '<button type="button" id="netZoomOut" aria-label="[[t:Zoom out]]" title="[[t:Zoom out]]">−</button>'+
        '<output id="netScale" aria-live="polite"></output>'+
        '<button type="button" id="netZoomIn" aria-label="[[t:Zoom in]]" title="[[t:Zoom in]]">+</button></div>'+
        '<div id="netView"></div><div class="line" id="netActions"></div>'+
        '<div class="line"><button id="netUndo">[[t:Revert view]]</button>'+
        '<button id="netLayout">[[t:Improve layout]]</button><button id="netFit">[[t:Zoom to fit]]</button>'+
        '<button id="netReset">[[t:Reset]]</button><button id="netRefresh">[[t:Refresh]]</button>'+
        '<button id="netFull">[[t:Full screen]]</button></div>';
    document.body.append(dialog);
    dialog.onclose=()=>dialog.remove();
    dialog.showModal();
    const fresh=id=>({id,focus:id,depth:2,hidden:new Set(),query:'',filter:'',list:false,fit:true,zoom:100,sort:false});
    let state=fresh(root), prior;
    const view=el('netView'), zoomOut=el('netZoomOut'), zoomIn=el('netZoomIn');
    const zoomLevels=[50,60,70,80,90,100,110,125,150,200,250,300,400,500,650,800];
    function sizeGraph(svg){
        const scale=state.zoom/100, size=svg.viewBox.baseVal;
        svg.style.width=state.fit?state.zoom+'%':size.width*scale+'px';
        svg.style.height=state.fit?state.zoom+'%':size.height*scale+'px';
        el('netScale').textContent=state.zoom+'%';
        zoomOut.disabled=state.zoom===zoomLevels[0];
        zoomIn.disabled=state.zoom===zoomLevels.at(-1);
    }
    function zoom(direction,clientX,clientY){
        const next=zoomLevels[zoomLevels.indexOf(state.zoom)+direction];
        const svg=view.querySelector('svg'), transform=svg?.getScreenCTM();
        if(!transform||next===undefined)return false;
        const box=view.getBoundingClientRect();
        const x=clientX??box.left+view.clientWidth/2;
        const y=clientY??box.top+view.clientHeight/2;
        const anchor=new DOMPoint(x,y).matrixTransform(transform.inverse());
        state.zoom=next;
        sizeGraph(svg);
        const point=anchor.matrixTransform(svg.getScreenCTM());
        view.scrollBy(point.x-x,point.y-y);
        return true;
    }
    zoomOut.onclick=()=>zoom(-1);
    zoomIn.onclick=()=>zoom(1);
    view.addEventListener('wheel',event=>{
        if(event.ctrlKey||event.metaKey||event.shiftKey||!event.deltaY||
           Math.abs(event.deltaX)>Math.abs(event.deltaY))return;
        if(zoom(-Math.sign(event.deltaY),event.clientX,event.clientY))event.preventDefault();
    },{passive:false});
    function choose(id){
        state.focus=id;
        const n=nodes.get(id);
        for(const row of view.querySelectorAll('[data-node]'))row.classList.toggle('picked',row.dataset.node===id);
        el('netActions').innerHTML='<strong>'+esc(n.title)+'</strong>'+
            '<button id="netStar" aria-label="[[t:Favourites]]" aria-pressed="'+favourites().includes(id)+'">'+(favourites().includes(id)?'★':'☆')+' [[t:Favourites]]</button>'+
            '<button id="netOpen">[[t:Details]]</button><button id="netExpand">[[t:Network]]</button>'+
            '<button id="netHide">[[t:Hide node]]</button><button id="netSiblings">[[t:Hide siblings]]</button>'+
            '<button id="netIssues">[[t:Validation]] · '+n.issues.length+'</button>';
        el('netHide').disabled=el('netSiblings').disabled=id===state.id;
        el('netExpand').disabled=id===state.id;
        el('netExpand').onclick=()=>{stack.push([state,prior]);state=fresh(id);prior=null;draw();};
        el('netOpen').onclick=()=>{dialog.close();run(()=>jump(id))();};
        el('netIssues').onclick=()=>{dialog.close();run(check)();};
        el('netStar').onclick=run(async()=>{
            await toggle(id);
            if(!dialog.open)return;
            const restore=document.activeElement===el('netStar');
            draw();
            if(restore)el('netStar')?.focus();
        });
        el('netHide').onclick=()=>{prior=structuredClone(state);state.hidden.add(id);draw();};
        el('netSiblings').onclick=()=>{
            prior=structuredClone(state);
            for(const [k,p] of tree)if(p.parent===tree.get(id).parent&&k!==id)state.hidden.add(k);
            draw();
        };
    }
    let tree;
    function draw(){
        el('netLayout').disabled=true;
        const fav=new Set(favourites()), matches=new Set(results());
        const q=state.query.toLowerCase();
        tree=new Map([[state.id,{depth:0}]]);
        for(const [id,{depth}] of tree){
            if(depth>=state.depth)continue;
            const links=nodes.get(id).links.slice();
            if(state.sort)links.sort((a,b)=>a.reason.localeCompare(b.reason)||nodes.get(a.target).title.localeCompare(nodes.get(b.target).title));
            for(const {target,reason} of links){
                if(!tree.has(target)&&!state.hidden.has(target))tree.set(target,{depth:depth+1,parent:id,reason});
            }
        }
        const keep=new Set([state.id]);
        for(const id of tree.keys()){
            const n=nodes.get(id);
            if(state.filter==='stars'&&!fav.has(id)||state.filter==='results'&&!matches.has(id)||
                ![n.title,n.code,n.detail].join(' ').toLowerCase().includes(q))continue;
            for(let key=id;key&&!keep.has(key);key=tree.get(key).parent)keep.add(key);
        }
        const ids=[...tree.keys()].filter(id=>keep.has(id));
        const shown=new Set(ids.slice(0,state.list?1000:100));
        const edges=[];
        for(const id of shown)for(const link of nodes.get(id).links){
            if(shown.has(link.target)&&id<link.target)edges.push([id,link.target,link.reason]);
        }
        el('netTitle').textContent=nodes.get(state.id).title;
        el('netCount').textContent=shown.size+' / '+ids.length+' · [[t:Links]] '+edges.length;
        el('netMode').textContent=state.list?'[[t:Network]]':'[[t:List view]]';
        el('netDepth').value=state.depth;el('netFilter').value=state.filter;el('netQuery').value=state.query;
        el('netBack').disabled=!stack.length;el('netUndo').disabled=!prior;
        el('netZoom').hidden=state.list;
        el('netFit').disabled=state.list;
        if(state.list){
            view.innerHTML=tableView(['[[t:Depth]]','[[t:Name]]','[[t:Code]]','[[t:Relationships]]'],[...shown].map(id=>{
                const n=nodes.get(id);
                return [tree.get(id).depth,'<button data-node="'+esc(id)+'">'+esc(n.title)+'</button>',esc(n.code),
                    n.links.filter(l=>shown.has(l.target)).map(l=>esc(l.reason+' · '+nodes.get(l.target).title)).join('<br>')];
            }));
        }else{
            const levels=Array.from({length:state.depth+1},()=>[]);
            for(const id of shown)levels[tree.get(id).depth].push(id);
            const points=new Map([[state.id,[0,0]]]);
            let radius=0;
            levels.slice(1).forEach((level,i)=>{
                if(!level.length)return;
                radius=Math.max(radius+222,level.length*225/(2*Math.PI));
                level.forEach((id,j)=>{
                    const angle=2*Math.PI*j/level.length+i*0.22;
                    points.set(id,[Math.cos(angle)*radius,Math.sin(angle)*radius*0.61]);
                });
            });
            const w=2*radius+230,h=2*radius*0.61+105;
            const paths=edges.map(([a,b,label])=>{
                const [x,y]=points.get(a),[u,v]=points.get(b);
                return '<line x1="'+x+'" y1="'+y+'" x2="'+u+'" y2="'+v+'"><title>'+esc(label)+'</title></line>';
            });
            const cards=[...points].map(([id,[x,y]])=>{
                const n=nodes.get(id),info=tree.get(id);
                const cut=t=>esc(t.length>23?t.slice(0,22)+'…':t);
                return '<g tabindex="0" role="button" aria-label="'+esc([n.title,n.code,info.reason].filter(Boolean).join(' · '))+'" data-node="'+esc(id)+'" data-graph-root="'+String(id===state.id)+'" transform="translate('+x+','+y+')">'+
                    '<title>'+esc([n.title,n.code,info.reason].filter(Boolean).join(' · '))+'</title>'+
                    '<rect x="-97" y="-35" width="194" height="70" rx="12"/><text y="-12">'+cut(n.title)+
                    '</text><text y="6">'+cut(n.code)+'</text><text y="24">'+cut(info.reason||'[[t:Network]]')+'</text></g>';
            });
            view.innerHTML='<svg viewBox="'+[-w/2,-h/2,w,h].join(' ')+'">'+paths.join('')+cards.join('')+'</svg>';
            sizeGraph(view.firstElementChild);
        }
        choose(shown.has(state.focus)?state.focus:state.id);
        el('netLayout').disabled=state.list;
    }
    view.onclick=view.oncontextmenu=view.ondblclick=view.onkeydown=e=>{
        const node=e.target.closest('[data-node]');
        if(!node||e.type==='keydown'&&e.key!=='Enter'&&e.key!==' ')return;
        e.preventDefault();choose(node.dataset.node);
        if(e.type==='dblclick'||e.type==='keydown')el(e.ctrlKey?'netExpand':'netOpen').click();
    };
    el('netClose').onclick=()=>dialog.close();
    el('netBack').onclick=()=>{[state,prior]=stack.pop();draw();};
    el('netUndo').onclick=()=>{state=prior;prior=null;draw();};
    el('netReset').onclick=()=>{prior=state;state=fresh(state.id);draw();};
    el('netRefresh').onclick=draw;
    el('netDepth').onchange=e=>{state.depth=Number(e.target.value);draw();};
    el('netQuery').oninput=e=>{state.query=e.target.value;draw();};
    el('netFilter').onchange=e=>{state.filter=e.target.value;draw();};
    el('netMode').onclick=()=>{state.list=!state.list;draw();};
    el('netLayout').onclick=()=>{state.sort=!state.sort;draw();};
    el('netFit').onclick=()=>{
        state.fit=state.zoom===100?!state.fit:true;
        state.zoom=100;
        draw();
        view.scrollTo(0,0);
    };
    el('netFull').onclick=()=>dialog.classList.toggle('expanded');
    draw();
}
