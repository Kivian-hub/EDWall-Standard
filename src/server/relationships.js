'use strict';
// Only navigation state crosses a language reload. Never persist a projection or edits.
const relationships = (() => {
    let query={}, trail=[], restoreFocus=null;
    const label=n=>[n.title,n.code!==n.title?n.code:'',n.role&&roleNames[n.role]].filter(Boolean).join(' · ');
    const control=(text,op,id='')=>'<button type="button" data-rel="'+op+'" data-node="'+esc(id)+'">'+esc(text)+'</button>';
    const point=()=>({page,tab,filter,search,stage,selected,offset,visible,across,gridMode,gridOffset,
        gridBranch,gridGroup,onlyIssues,roleFilter,attr:el('attribute').value,query:{...query},
        scroll:el('canvas').scrollTop,tree:el('nodes')?.scrollTop,y:scrollY,
        grids:Array.from(el('canvas').querySelectorAll('.grid'),g=>[g.scrollLeft,g.scrollTop]),
        focus:Array.from(el('canvas').querySelectorAll('button')).indexOf(document.activeElement)});
    function restore(p){
        ({page,tab,filter,search,stage,selected,offset,visible,across,gridMode,gridOffset,
            gridBranch,gridGroup,onlyIssues,roleFilter,query}=p);
        if(M.attributes[p.attr]){el('attribute').value=p.attr;showAttribute();}
        restoreFocus=p;
        render();
    }
    function focus(){
        if(!restoreFocus)return;
        const p=restoreFocus;
        restoreFocus=null;
        const canvas=el('canvas');
        canvas.querySelectorAll('button')[p.focus]?.focus({preventScroll:true});
        canvas.scrollTop=p.scroll;
        if(el('nodes'))el('nodes').scrollTop=p.tree||0;
        canvas.querySelectorAll('.grid').forEach((g,i)=>{if(p.grids[i])g.scrollTo(...p.grids[i]);});
        scrollTo(0,p.y);
    }
    function back(){
        if(!trail.length)return;
        restore(trail.pop());
    }
    function reset(){query={};trail=[];restoreFocus=null;}
    function visit(op,n){
        if(op==='card'&&!['class','attribute'].includes(n.kind)){
            afterOpen=transaction=null;
            popup(label(n),tableView(['[[t:Field]]','[[t:Value]]'],[
                ['[[t:Identifier]]',code(n.id)],['[[t:Code]]',esc(n.code)],
                ['[[t:Source]]',esc(n.source)],['[[t:Revision]]',esc(n.revision)],
                ['[[t:Layer]]',esc(n.layer)],['[[t:Status]]',esc(n.status)]]),true);
            return;
        }
        trail.push(point());
        if(op==='root'){
            page='relations';
            query={...query,root:n.id,target:'',find:'',offset:'0'};
            if(n.kind==='class')selected=n.key;
        }else if(op==='matrix'){
            page='matrix';
        }else if(n.kind==='class'){
            selected=n.key;page='classes';tab=op==='source'?'source':'properties';
        }else{
            page='attributes';search=n.code;
            el('attribute').value=n.key;showAttribute();
        }
        render();
        const h=el('canvas').querySelector('h1');
        h.tabIndex=-1;h.focus();
    }
    function card(n){
        const open=control('[[t:Open card]]','card',n.id);
        return '<div class="relNode"><strong>'+esc(label(n))+'</strong><small>'+esc(n.id)+'</small>'+
            '<div class="line">'+control('[[t:Explore]]','root',n.id)+open+'</div></div>';
    }
    function draw(box,data){
        const nodes=new Map([...data.choices,...data.nodes].map(n=>[n.id,n]));
        const root=nodes.get(data.root);
        el('classLinks').hidden=root.kind!=='class';
        const reasons={edge_limit:'[[t:Page limit]]',depth_limit:'[[t:Depth limit]]',
            no_path:'[[t:No path within 12 steps. Change the direction or filter.]]'};
        const start=Number(query.offset||0), end=start+data.edges.length;
        const directions={both:'[[t:Both directions]]',out:'[[t:Outgoing]]',in:'[[t:Incoming]]'};
        const rows=data.edges.map(edge=>{
            const ratio=k=>({one:'1',many:'N',optional:'0…1'})[k]||k;
            const meta=[edge.inherited?'[[t:Inherited]]':'[[t:Direct]]',edge.source,edge.revision,
                M.stages[edge.stage],edge.owner,edge.layer,edge.position!=null?'#'+edge.position:'',
                current.states[edge.value]||edge.value].filter(Boolean);
            return '<li data-edge="'+esc(edge.id)+'">'+card(nodes.get(edge.from))+
                '<div class="relRole"><span>'+esc(data.types[edge.type])+'</span> <b aria-hidden="true">→</b><small>'+
                esc(ratio(edge.cardinality.out)+' / '+ratio(edge.cardinality.in))+'</small></div>'+
                card(nodes.get(edge.to))+'<small>'+esc(meta.join(' · '))+'</small></li>';
        }).join('');
        box.innerHTML='<div class="line"><h2>'+esc(label(root))+'</h2>'+
            control('[[t:Open card]]','card',root.id)+(root.kind==='class'?control('[[t:Requirements matrix]]','matrix'):'')+
            '</div>'+hint([root.id,root.source,root.revision].filter(Boolean).join(' · '))+
            '<div class="relFilters"><label>[[t:Relationship type]]'+pick('relType','[[t:Relationship type]]',
                {'':'[[t:All types]]',...data.types},query.type)+'</label>'+
            '<label>[[t:Direction]]'+pick('relDirection','[[t:Direction]]',directions,query.direction)+'</label>'+
            '<label>[[t:Depth]]'+pick('relDepth','[[t:Depth]]',Object.fromEntries(Array.from({length:8},(_,i)=>[i+1,i+1])),query.depth)+'</label></div>'+
            '<form class="line" id="relSearch"><input type="search" aria-label="[[t:Find node]]" placeholder="[[t:Code or name]]" value="'+esc(query.find)+'">'+
            '<button>[[t:Find node]]</button></form>'+
            (query.find?hint('[[t:Found]] · '+data.choices.length+' / '+data.found)+data.choices.map(n=>
                '<div class="line">'+control(label(n)+' · '+n.id,'root',n.id)+control('[[t:Find path]]','path',n.id)+'</div>').join(''):'')+
            (query.target?'<div class="line">'+code(query.target)+control('[[t:Clear path]]','clear')+'</div>':'')+
            '<div class="line" role="status">'+hint('[[t:Nodes]] · '+data.reached+' / [[t:Relationships]] · '+
            (end?start+1:0)+'–'+end+' / '+data.total+' '+data.reasons.map(k=>reasons[k]).join(' · '))+
            (start?control('← [[t:Previous]]','prev'):'')+(end<data.total?control('[[t:Next]] →','next'):'')+'</div>'+
            (rows?'<ol class="relList">'+rows+'</ol>':empty('[[t:No relationships here. Try another node or filter.]]'));
        function change(values,id){
            query={...query,offset:'0',...values};
            load(box,id);
        }
        for(const [id,key] of Object.entries({relType:'type',relDirection:'direction',relDepth:'depth'})){
            el(id).onchange=e=>change({[key]:e.target.value},id);
        }
        el('relSearch').onsubmit=e=>{
            e.preventDefault();
            change({find:e.target.querySelector('input').value.trim(),target:''},'relSearch button');
        };
        box.onclick=e=>{
            const b=e.target.closest('[data-rel]');
            if(!b)return;
            const {rel:op,node}=b.dataset;
            if(op==='prev'||op==='next')change({offset:String(op==='next'?end:Math.max(0,start-24))},'relType');
            else if(op==='path'||op==='clear')change({target:op==='path'?node:'',find:''},'relType');
            else visit(op,nodes.get(node));
        };
        focus();
    }
    async function load(box,id){
        const snapshot=current, request=query;
        box.innerHTML=hint('[[t:Loading relationships…]]');
        const started=current.lock?.owner===el('identity').textContent&&current.role==='editor'?current.lock.started:'';
        try{
            const data=await api({...query,units:'stable',op:'relationships',project:current.id,revision:current.revision,
                generation:current.generation,started});
            if(!box.isConnected||snapshot!==current||query!==request)return;
            draw(box,data);
            if(id)box.querySelector('#'+id)?.focus();
        }catch(error){
            if(!box.isConnected||snapshot!==current||query!==request)return;
            box.innerHTML=empty(error.message)+control('[[t:Reset]]','reset');
            box.onclick=e=>{if(e.target.dataset.rel==='reset'){reset();render();}};
        }
    }
    function mount(){
        if(!current)return;
        const canvas=el('canvas');
        if(['revision','export'].includes(page)){trail=[];restoreFocus=null;return;}
        if(trail.length){
            canvas.insertAdjacentHTML('afterbegin',control('← [[t:Back]]','back'));
            canvas.firstElementChild.onclick=back;
        }
        if(page!=='relations'||current.reference){focus();return;}
        if(!query.root&&selected)query.root='class/'+encodeURIComponent(selected);
        canvas.querySelector('h1').parentElement.insertAdjacentHTML('afterend','<section id="relationGraph"></section>');
        load(el('relationGraph'));
    }
    document.addEventListener('keydown',e=>{
        if(e.key==='Escape'&&!e.defaultPrevented&&!document.querySelector('dialog[open]')&&trail.length)back();
    });
    const selectors=['revA','revB','edition','destination','schemaVersion'];
    function save(){
        const selections=Object.fromEntries(selectors.map(id=>[id,el(id)?.value]));
        return {point:point(),trail,selections,hidden:article.classList.contains('hidePanels')};
    }
    function resume(s){
        for(const id of selectors){
            if(el(id)&&s.selections[id]!==undefined)el(id).value=s.selections[id];
        }
        syncExchangeSchema();
        if(s.hidden)el('panels').click();
        trail=s.trail;
        restore(s.point);
    }
    return {reset,mount,visit,save,resume};
})();
