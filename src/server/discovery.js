'use strict';
const discovery=(()=>{
    const panel=el('discovery'), strip=el('opened'), catalogue=el('catalogue');
    const names={...registerNames,standard:'[[t:Standard]]',classes:'[[t:Classes]]',attributes:'[[t:Attributes]]',rules:'[[t:Masks]]',blocks:'[[t:Blocks]]',
        profiles:'[[t:Profiles]]',...groups};
    const status={derived:'[[t:Inherited]]',modified:'[[t:Modified]]',added:'[[t:Added]]',deleted:'[[t:Deleted]]'};
    const severity={error:'[[t:Error]]',warning:'[[t:Warning]]',suggestion:'[[t:Suggestion]]',hint:'[[t:Hint]]'};
    const tools={catalogue:'[[t:Catalogue]]',browse:'[[t:Explorer]]',find:'[[t:Search]]',issues:'[[t:Validation]]',stars:'[[t:Favourites]]',help:'[[t:Help]]'};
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
    const panels=el('panels'), narrowPanes=el('narrowPanes'), workspace=el('workspace');
    const narrowScreen=matchMedia('(max-width:900px)');
    const narrowAtlas=()=>narrowScreen.matches&&document.documentElement.dataset.appearance==='atlas';
    let panelTrigger=null;
    const inspectorToggle=el('studioInspector');
    function setInspector(open) {
        article.classList.toggle('studioFolded',!open);
        inspectorToggle.setAttribute('aria-expanded',String(open));
    }
    inspectorToggle.onclick=()=>setInspector(article.classList.contains('studioFolded'));
    el('inspector').addEventListener('keydown',event=>{
        if(event.key!=='Escape'||event.defaultPrevented||event.isComposing||narrowAtlas()||
            document.documentElement.dataset.interface!=='studio'||document.querySelector('dialog[open]')||
            event.target.closest('textarea,input,select,[contenteditable=true]'))return;
        event.preventDefault();
        setInspector(false);
        inspectorToggle.focus();
    });

    // A browser may focus a partially visible field beneath either fixed bar.
    el('inspector').addEventListener('focusin',({target})=>{
        if(!narrowAtlas())return;
        requestAnimationFrame(()=>{
            if(target!==document.activeElement || !target.matches(':focus-visible'))return;
            const tabs=narrowPanes.getBoundingClientRect();
            if(!tabs.height)return;
            const work=el('work').getBoundingClientRect();
            const top=work.top<=0 ? Math.max(0,work.bottom)+8 : 8;
            const bottom=tabs.top-8;
            const rect=target.getBoundingClientRect();
            if(rect.height>bottom-top)return;
            const shift=rect.top<top ? rect.top-top : Math.max(0,rect.bottom-bottom);
            if(shift)scrollBy(0,shift);
        });
    });

    function revealPane(next, trigger=null) {
        if(next==='properties')setInspector(true);
        if(!narrowAtlas())return false;
        if(trigger&&next!=='model')panelTrigger=trigger;
        workspace.dataset.atlasPane=next;
        for(const button of narrowPanes.children)button.setAttribute('aria-pressed',String(button.dataset.pane===next));
        return true;
    }

    narrowPanes.onclick=event=>{
        const trigger=event.target.closest('[data-pane]');
        if(!trigger||!narrowAtlas())return;
        const next=trigger.dataset.pane;
        if(next!=='model')setPanels(false);
        if(next==='browse'){
            catalogue.hidden=true;
            show('');
            if(el('tree').hidden)catalogueView(true);
        }
        const prior=workspace.dataset.atlasPane;
        revealPane(next,trigger);
        if(next==='model'&&prior==='properties'&&panelTrigger?.matches('[data-act=focus]')&&panelTrigger.isConnected){
            panelTrigger.focus({preventScroll:true});
            panelTrigger.scrollIntoView({block:'center',inline:'nearest'});
            return;
        }
        // Keep the selected pane clear of sticky editing commands and bottom tabs.
        const top = article.getBoundingClientRect().top + scrollY - el('work').offsetHeight;
        scrollTo({top: Math.max(0, top)});
    };

    document.addEventListener('keydown',event=>{
        if(event.key!=='Escape'||!narrowAtlas()||!['browse','properties'].includes(workspace.dataset.atlasPane)||
           document.querySelector('dialog[open]'))return;
        event.preventDefault();
        revealPane('model');
        const fallback=narrowPanes.querySelector('[data-pane=model]');
        const target=panelTrigger?.getClientRects().length?panelTrigger:fallback;
        target.focus({preventScroll:true});
        target.scrollIntoView({block:'nearest'});
    });
    function setPanels(hidden){
        article.classList.toggle('hidePanels',hidden);
        if(hidden)revealPane('model');
        else if(article.classList.contains('studioFolded')&&panels.getAttribute('aria-expanded')==='false')setInspector(true);
        panels.textContent=hidden?'[[t:Show panels]]':'[[t:Hide panels]]';
        panels.setAttribute('aria-expanded',String(!hidden));
    }
    panels.onclick=()=>setPanels(!article.classList.contains('hidePanels'));
    document.addEventListener('keydown',event=>{
        if(event.key==='F8'&&current&&!event.repeat&&!document.querySelector('dialog[open]')){
            event.preventDefault();
            if(event.shiftKey||current.reference||article.classList.contains('hidePanels'))panels.click();
            else if(issueRows)show('issues',true);
            else run(check)();
        }
    });
    function clear(keepDrafts=false){
        stop();
        remember();
        graph=null;
        for(const element of [panel,strip,catalogue]){element.replaceChildren();element.hidden=true;}
        el('favTop').hidden=true;
        issueRows=null;favs=null;results=[];mode=active=origin='';panelPage=0;
        if(!keepDrafts){
            dirty.clear();
            setInspector(true);
        }
        revealPane('model');
        setPanels(false);
        for(const id of ['fieldIssues','attribute','origin','format'])el(id).replaceChildren();
        for(const id of ['name','definition','length','example'])el(id).value='';
        el('fields').disabled=true;
        el('inspector').scrollTop=0;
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
        if(prev)Object.assign(prev,{filter,search,tab,visible,offset,onlyIssues,roleFilter,
            scroll:el('canvas').scrollTop,tree:el('tree').hidden?prev.tree||0:el('nodes')?.scrollTop||0,attr:el('attribute').value,
            inspector:el('inspector').scrollTop,grids:Array.from(el('canvas').querySelectorAll('.grid'),g=>[g.scrollLeft,g.scrollTop])});
    }
    function sync(){
        if(!graph)return;
        const properties = narrowPanes.querySelector('[data-pane=properties]');
        properties.disabled = el('inspector').hidden;
        if(properties.disabled && workspace.dataset.atlasPane === 'properties')revealPane('model');
        active=page==='classes'&&selected?'classes/'+selected:page==='attributes'&&el('attribute').value?'attributes/'+el('attribute').value:'';
        if(active&&!tabs.has(active))tabs.set(active,{filter,search,tab,attr:el('attribute').value});
        drawTabs();
        mark();
        attribute();
        el('tree').hidden=!!mode||!['classes','matrix','tags','documents','relations'].includes(page);
        if(page==='classes'&&selected){
            const row=el('canvas').querySelector('.line');
            if(row&&!row.querySelector('[data-do=uses]'))row.insertAdjacentHTML('beforeend',action('[[t:Relationships and usage]]','uses',active,'link'));
        }
    }
    function drawTabs(){
        strip.hidden=!tabs.size;
        strip.innerHTML=Array.from(tabs.keys(),k=>{
            const n=graph.nodes.get(k);
            return '<div class="docTab '+(k===active?'picked':'')+'">'+action((({tag:'[[t:Position]]',equipment:'[[t:Equipment]]',document:'[[t:Document]]',general:'[[t:General]]'})[n.role]||'[[t:Attribute]]')+' · '+n.title,'tab',k)+
                '<button data-do="close" data-id="'+esc(k)+'" aria-label="[[t:Close]] '+esc(n.title)+'">×</button></div>';
        }).join('')+(active?star(active):'');
        for(const b of strip.querySelectorAll('[data-do=tab]'))decorate(b,graph.nodes.get(b.dataset.id));
        const picked=strip.querySelector('.picked');
        if(picked&&picked.offsetLeft+picked.offsetWidth>strip.scrollLeft+strip.clientWidth)
            strip.scrollLeft=picked.offsetLeft;
    }
    function changeLabel(n){
        return [status[n?.status],n?.ancestor&&'[[t:Ancestor changed]]',n?.descendant&&'[[t:Descendant changed]]'].filter(Boolean).join(' · ');
    }
    function attribute(){
        if(!graph||!current)return;
        const key=el('attribute').value,n=graph.nodes.get('attributes/'+key);
        el('fields').dataset.state=n?.status||'';
        const messages=el('fieldIssues');
        messages.replaceChildren();
        for(const issue of n?.issues||[]){
            const line=document.createElement('div');
            line.dataset.severity=issue.severity;
            line.textContent=severity[issue.severity]+' · '+issue.message;
            messages.append(line);
        }
        for(const field of ['name','definition','length','example','format']){
            const rows=n?.issues.filter(i=>i.field===field||(field==='format'&&['unit','values'].includes(i.field)))||[];
            const control=el(field);
            control.classList.toggle('noted',!!rows.length);
            if(rows.length)control.setAttribute('aria-describedby','fieldIssues');
            else control.removeAttribute('aria-describedby');
        }
        if(dirty.has(key))for(const [field,value] of entries(dirty.get(key)))el(field).value=value;
        if(page==='attributes'&&n&&active!==n.uid){active=n.uid;tabs.set(active,{search,filter,tab,attr:key});drawTabs();}
        decorate(el('origin'),n);
    }
    // The fields belong to an attribute, not to whichever form is visible after refresh.
    function rememberInput(){
        const key=el('attribute').value, a=current?.attributes[key];
        if(!a||!current.actions.includes('edit'))return;
        const fields=['name','definition','length','example','reason'];
        const values=Object.fromEntries(fields.map(id=>[id,el(id).value]));
        const original={...a,name:a.ru,reason:''};
        if(fields.some(id=>values[id]!==String(original[id]||'')))dirty.set(key,values);
        else dirty.delete(key);
        markPending(el('attribute').selectedOptions[0]);
    }
    function markPending(option){
        if(!option)return;
        const a=current.attributes[option.value];
        if(a)option.textContent=(dirty.has(option.value)?'• ':'')+a.code+' · '+a.ru;
    }
    function saved(data){
        const form=dirty.get(data.attribute);
        // Input typed while the request was in flight still belongs to the user.
        if(form && Object.keys(form).every(id=>form[id]===data[id]))dirty.delete(data.attribute);
    }
    function focusPending(){
        const picker=el('attribute');
        const key=dirty.has(picker.value)?picker.value:dirty.keys().next().value;
        if(!key||!current.attributes[key])return;
        if(article.classList.contains('hidePanels'))panels.click();
        page='attributes';
        picker.value=key;
        showAttribute();
        render();
        sync();
        revealPane('properties');
        el('name').focus();
    }
    el('fields').addEventListener('input',rememberInput);
    el('reason').addEventListener('input',rememberInput);
    function decorate(element,n){
        const label=changeLabel(n);
        if(label)element.dataset.changeLabel=label;
        else delete element.dataset.changeLabel;
        const rows=n?[...n.issues,...n.below]:[];
        element.classList.toggle('noted',!!rows.length);
        if(rows.length){
            element.dataset.note=(n.issues.length?'[[t:Direct]] · '+n.issues.length+' ':'')+(n.below.length?'[[t:Children]] · '+n.below.length:'');
            element.title=element.dataset.note+'\n'+rows.slice(0,3).map(r=>severity[r.severity]+' · '+r.message).join('\n');
            element.dataset.severity=rows.some(r=>r.severity==='error')?'error':rows[0].severity;
        }else if(element.dataset.severity){
            delete element.dataset.note;delete element.dataset.severity;element.removeAttribute('title');
        }
        if(element.dataset.do==='tab')
            element.title=element.textContent+(rows.length?'\n'+element.title:'');
    }
    function mark(){
        if(!graph)return;
        for(const th of document.querySelectorAll('.grid thead th')){
            if(!th.closest('.byClass')&&th.closest('thead').rows.length===1){
                th.draggable=true;
                th.tabIndex=0;
                th.title='[[t:Sort · drag to reorder · right-click to select columns]]';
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
        if(!favs)return '';
        const pressed=currentSet().includes(k);
        const title=graph.nodes.get(k)?.title||k;
        return '<button type="button" class="star" data-do="star" data-id="'+esc(k)+
            '" aria-label="[[t:Favourites]] · '+esc(title)+'" aria-pressed="'+pressed+'">'+
            (pressed?'★':'☆')+'</button>';
    }
    function token(n,extra=''){
        if(!n)return '';
        return '<div class="result" data-state="'+esc(n.status)+'"><div class="line">'+
            action(n.title,'jump',n.uid,'link')+star(n.uid)+'</div><small>'+
            esc([n.code,roleNames[n.role]||names[n.group],changeLabel(n),extra].filter(Boolean).join(' · '))+
            '</small>'+(n.ancestor?action('[[t:Ancestor changed]] · '+graph.nodes.get(n.ancestor).title,'jump',n.ancestor,'link'):'')+action('[[t:Where used]] · '+n.links.length,'uses',n.uid,'link')+'</div>';
    }
    function sliced(items,row){
        const start=panelPage*40;
        return items.length?'<div class="line"><strong>[[t:Found]] · '+items.length+'</strong>'+
            (start?action('←','prev'):'')+(start+40<items.length?action('→','next'):'')+'</div>'+
            items.slice(start,start+40).map(row).join(''):empty('[[t:No records]]');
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
            const parts={id:[n.key,n.code],title:[n.title],detail:[n.detail],source:[n.source],aspect:[n.aspect],extension:[n.extension],
                links:n.links.map(l=>graph.nodes.get(l.target).title)};
            rows.push([uid,(parts[query.field]||Object.values(parts).flat()).join(' ')]);
        }
        const keys=new Set(rows.map(r=>r[0]));
        el('hits').textContent='[[t:Search]]…';
        worker=globalThis.standardPortable ? createPortableSearchWorker() : new Worker('/search.js');
        const failure=msg=>{stop();if(el('hits'))el('hits').textContent=msg;};
        worker.onerror=()=>failure('[[t:Search failed]].');
        worker.onmessage=({data})=>{
            if(data.error)return failure(data.error);
            stop();
            const matches=new Set(data.result);
            results=Array.from(graph.nodes.keys()).filter(k=>keys.has(k)&&(query.invert?!matches.has(k):matches.has(k)));
            resultsView();
        };
        deadline=setTimeout(()=>failure('[[t:Search timed out. Simplify the expression]].'),1200);
        worker.postMessage({rows,needle:query.q,regex:query.regex,sensitive:query.sensitive});
    }
    function form(){
        const check=(k,label)=>'<label><input type="checkbox" name="'+k+'" '+(query[k]?'checked':'')+'>'+label+'</label>';
        const select=(k,all,items)=>'<select aria-label="'+all+'" name="'+k+'">'+options({'':all,...items},query[k])+'</select>';
        return '<form id="searchAll"><div class="line"><input type="search" name="q" maxlength="256" placeholder="[[t:Name, code or text]]" aria-label="[[t:Search model]]" value="'+esc(query.q)+'"><button class="primary">[[t:Find]]</button></div>'+
            select('kind','[[t:All types]]',{...names,...roleNames})+'<details '+(query.field||query.regex||query.severity?'open':'')+
            '><summary>[[t:Search criteria]]</summary>'+select('field','[[t:All fields]]',{id:'[[t:Code and]] ID',title:'[[t:Name]]',detail:'[[t:Definition and translation]]',aspect:'[[t:Aspect]]',extension:'[[t:Configuration values]]',source:'[[t:Source]]',links:'[[t:Relationships]]'})+
            select('change','[[t:Any change]]',{...status,ancestor:'[[t:Ancestor changed]]',descendant:'[[t:Descendant changed]]'})+
            (issueRows?select('severity','[[t:All issues]]',severity)+check('children','[[t:Include children]]')+check('direct','[[t:Has direct issues]]')+check('below','[[t:Has child issues]]'):hint('[[t:Validate first to filter by issues]].'))+
            check('star','[[t:In active favourites]]')+check('sensitive','[[t:Match case]]')+check('regex','[[t:Regular expression]]')+check('invert','[[t:Invert selection]]')+'</details></form><div id="hits"></div>';
    }
    function uses(){
        const n=graph.nodes.get(origin);
        if(!n)return '';
        return action('← [[t:Back]]','return')+heading(n.title)+hint([n.code,n.source,current.revision].filter(Boolean).join(' · '))+
            sliced(n.links,l=>token(graph.nodes.get(l.target),[l.reason,M.stages[l.stage],l.owner&&'[[t:Source]] · '+titleOf(l.owner)].filter(Boolean).join(' · ')));
    }
    const moduleNames={core:'[[t:Model integrity]]',translation:'[[t:Translation]]',pending:'[[t:Unresolved requirements]]',
        units:'[[t:Units]]',numbering:'[[t:Naming templates]]',configuration:'[[t:Configurations]]'};
    let moduleFilter='';
    function ruleTree(rows){
        const rules={core:'error',...current.policy};
        const groups=[['[[t:Standard]]',['core','translation','pending','units']],
            ['[[t:Validators]]',Object.keys(rules).filter(k=>!['core','translation','pending','units'].includes(k))]];
        return '<details id="ruleTree" '+(moduleFilter?'open':'')+'><summary>[[t:Validation rules]] · '+rows.length+'</summary>'+
            action('[[t:All rules]]','ruleFilter')+groups.map(([name,keys])=>'<details open><summary>'+name+'</summary>'+
                keys.map(k=>'<div class="line">'+action((moduleNames[k]||k)+' · '+rows.filter(i=>i.module===k).length,
                    'ruleFilter',k,k===moduleFilter?'chosen':'link')+hint(severity[rules[k]]||'[[t:Disabled]]')+'</div>').join('')+
                '</details>').join('')+'</details>';
    }
    function validationHistory(){
        const history=current.validationHistory||[];
        if(!history.length)return '';
        const levels={...severity,off:'[[t:Disabled]]'};
        return '<details id="validationHistory"><summary>[[t:Validation history]] · '+history.length+'</summary>'+
            hint('[[t:Last 50 checks. Approval is recorded separately.]]')+
            history.map(row=>'<details class="result"><summary>'+esc(row.time)+' · '+esc(actorLabel(row.author))+
                ' · [[t:version]] '+row.generation+(row.private?' · [[t:Private check]]':'')+'</summary>'+
                hint(entries(severity).map(([k,v])=>v+' '+(row.counts[k]||0)).join(' · '))+
                tableView(['[[t:Validation policy]]','[[t:Severity]]'],entries(row.policy).map(([k,v])=>
                    [esc(moduleNames[k]||k),esc(levels[v]||v)]))+'</details>').join('')+'</details>';
    }
    function issues(){
        const rows=issueRows||[];
        const stamp=current.validation;
        const validation=stamp?hint('[[t:Validation passed]] · '+stamp.generation+' · '+actorLabel(stamp.author)+' · '+stamp.time):'';
        return (current.reference?hint('[[t:The reference is read-only. Check requirements in a project]].'):
            action(issueRows?'[[t:Check again]]':'[[t:Run validation]]','check','','primary'))+
            (editable()?action('[[t:Validation policy]]','policy'):'')+validation+validationHistory()+
            (issueRows?ruleTree(rows)+action('[[t:Reset]]','clear')+pick('level','[[t:Severity]]',{'':'[[t:All levels]]',...severity},issueLevel)+
            sliced(rows.filter(i=>(!issueLevel||i.severity===issueLevel)&&(!moduleFilter||i.module===moduleFilter)),i=>{
                const n=graph.nodes.get(i.group+'/'+i.key);
                return '<div class="result" data-severity="'+i.severity+'"><strong>'+severity[i.severity]+'</strong><p>'+esc(i.message)+'</p>'+
                    (i.obj?action(titleOf(i.obj),'jump','classes/'+i.obj,'link'):'')+
                    (n?action('[[t:Open]] · '+n.title,'jump',n.uid,'link'):'')+
                    (i.group==='attributes'&&M.attributes[i.key]?action('[[t:Go to field]]','field',String(rows.indexOf(i))):'')+
                    (i.field==='values'&&editable()?action('[[t:Check against]] CFIHOS','resolve','','link'):'')+'</div>';
            }):'');
    }
    async function check(){
        const snapshot=current;
        const data=await api({op:'diagnose',project:snapshot.id,generation:snapshot.generation});
        if(snapshot!==current)return;
        current.validation=data.stamp;
        current.validationHistory=data.validationHistory;
        issueRows=data.issues;issueLevel=moduleFilter='';panelPage=0;
        graph.annotate(issueRows);mark();attribute();
        const errors=issueRows.filter(i=>i.severity==='error');
        warn(errors.length?'[[t:Errors]] · '+errors.length+' — '+errors[0].message:'');
        if(!errors.length)notify('[[t:References, masks and profiles checked]]');
        show('issues');
    }
    function stars(){
        if(!favs)return hint('[[t:Loading]]…');
        const editions=Array.from(el('edition').options,o=>o.value);
        const report=currentSet().length&&editions.length&&current.role!=='reviewer'&&!current.versions?.retired?
            '<details id="selectionReport"><summary>[[t:Selection report]] · '+currentSet().length+'</summary>'+
            hint('[[t:Lists published records in saved order. Missing entries are marked. For all records, choose Full standard.]]')+
            '<div class="line">'+pick('reportEdition','[[t:Publication]]',Object.fromEntries(editions.map(r=>[r,r])),editions[0])+
            action('Excel','report','XLSX')+action('CSV','report','CSV')+'</div></details>':'';
        return pick('favList','[[t:Current list]]',Object.fromEntries(Object.keys(favs.lists).map(k=>[k,k])),list)+
            '<div class="line">'+['[[t:Create]]','[[t:Copy]]','[[t:Rename]]','[[t:Clear]]','[[t:Delete]]'].map((v,i)=>action(v,'list',String(i))).join('')+'</div>'+
            (selected?action('[[t:Add branch]]','branch')+action('[[t:Exclude branch]]','unbranch'):'')+
            action(starsOnly?'[[t:Show full tree]]':'[[t:Only favourites in tree]]','starsTree')+
            [...new Set(currentSet().map(k=>k.split('/')[0]))].map(g=>action('[[t:Remove group]] · '+(names[g]||g),'ungroup',g)).join('')+
            report+sliced(currentSet(),k=>token(graph.nodes.get(k))||action('[[t:Remove unavailable entry]]','star',k));
    }
    async function modify(op,key,trigger){
        if(!favs)return;
        const snapshot=current,lists=structuredClone(favs.lists),items=new Set(lists[list]);
        let next=list;
        if(op==='list'){
            if(+key<3){
                next=prompt('[[t:List name]]',key==='2'?list:'')?.trim();
                if(!next||next===list)return;
                if(Object.hasOwn(lists,next)||['__proto__','constructor','prototype'].includes(next))
                    throw Error('[[t:Choose a different name]].');
                lists[next]=key==='0'?[]:lists[list];
                if(key==='2')delete lists[list];
            }else{
                if(!confirm(key==='3'?'[[t:Clear current list]]?':'[[t:Delete current list]]?'))return;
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
        // The request can finish after the user has moved to a different control.
        const restore=trigger&&document.activeElement===trigger;
        const region=restore&&trigger.closest('#opened,#discovery');
        favs=data;list=next;updateCount();if(el('nodes')){drawTree();mark();}
        if(mode)show(mode,true);
        if(region){
            const replacement=Array.from(region.querySelectorAll('[data-do=star]'))
                .find(button=>button.dataset.id===key);
            (replacement||region.querySelector('[data-do=star]')||el('favTop')).focus();
        }
    }
    function show(next,keep=false){
        if(next)setPanels(false);
        if(next)revealPane('browse');
        stop();mode=next;if(!keep)panelPage=0;
        el('tree').hidden=!!mode||!['classes','matrix','tags','documents','relations'].includes(page);
        for(const b of el('rail').children)b.setAttribute('aria-pressed',String(b.dataset.id===(mode||'browse')));
        panel.hidden=!mode;
        if(!mode)return;
        const title=tools[mode]||'[[t:Where used]]';
        const scroll=keep?panel.scrollTop:0;
        panel.innerHTML='<div class="line"><h2>'+title+'</h2>'+action('×','hide')+'</div>'+
            ({find:form,issues,stars,uses,help:()=>'<h2>EDWall-Standard</h2>'+hint('[[t:Select a class in the tree. The star saves a personal shortcut. Relationships and usage shows the source, stage and related objects]].')+
                entries(status).map(([k,v])=>'<p class="result" data-state="'+k+'">'+v+'</p>').join('')+
                hint('[[t:A dashed line means read-only. A wavy line indicates an issue with an object or its relationships. Open Validation for details]].')+
                hint('[[t:Click a table heading to sort. Right-click to select columns]].')})[mode]();
        if(mode==='find'){el('searchAll').onsubmit=e=>{e.preventDefault();searchNow();};resultsView();if(!keep)el('searchAll').elements.q.focus();}
        if(el('favList'))el('favList').onchange=e=>{list=e.target.value;updateCount();if(el('nodes')){drawTree();mark();}show(mode);};
        if(el('level'))el('level').onchange=e=>{issueLevel=e.target.value;panelPage=0;show(mode);};
        panel.scrollTop=scroll;
    }
    function catalogueView(forceOpen=false){
        setPanels(false);
        catalogue.hidden=!forceOpen&&!catalogue.hidden;
        if(catalogue.hidden){revealPane('model');return;}
        revealPane('browse');
        catalogue.innerHTML='<div class="line"><h2>[[t:Catalogue]]</h2>'+action('×','tool','catalogue')+'</div>'+action(pinned?'[[t:Unpin]]':'[[t:Pin]]','pin');
        run(()=>management.catalogue(catalogue))();
    }
    async function jump(k,restore=false){
        const n=graph.nodes.get(k);
        if(!n)return;
        if(n.status==='deleted'){page='revision';render();return;}
        remember();
        const saved=restore?tabs.get(k):null;
        filter=saved?.filter||'';tab=saved?.tab||'properties';search=saved?.search||'';
        onlyIssues=!!saved?.onlyIssues;visible=saved?.visible||120;roleFilter=saved?.roleFilter||'';
        propertyTrail=[];pathBack=[];limits={};offset=saved?.offset||0;
        if(n.group==='classes'){
            page='classes';selected=n.key;
            if(saved?.attr&&M.attributes[saved.attr]){
                el('attribute').value=saved.attr;
                showAttribute();
            }
        }else if(n.group==='attributes'){
            page='attributes';search=saved?.search??n.code;
            el('attribute').value=n.key;showAttribute();
        }else if(Object.hasOwn(registerNames,n.group)){
            page='registers';registerSection=n.group;registerSelection=k;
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
        el('inspector').scrollTop=saved?.inspector||0;
        el('canvas').querySelectorAll('.grid').forEach((g,i)=>{
            if(saved?.grids?.[i])g.scrollTo(...saved.grids[i]);
        });
        if(saved&&el('nodes'))el('nodes').scrollTop=saved.tree||0;
        const compact=revealPane('model');
        if(compact)focusCanvas();
        else if(innerWidth<1100)el('canvas').scrollIntoView({block:'start'});
    }
    async function dispatch(b){
        const {do:op,id:k}=b.dataset;
        if(op==='tool'){
            if(k==='catalogue')catalogueView();
            else {
                show(k==='browse'||mode===k?'':k);
                if(k==='browse'){
                    if(narrowAtlas())catalogue.hidden=true;
                    revealPane('browse',b);
                }
                else if(mode)revealPane('browse',b);
                else revealPane('model');
            }
        }
        if(op==='field'){
            const i=issueRows[Number(k)];
            if(!i)return;
            if(i.field==='state')await openForm('requirement',[i.obj,i.key,i.stage].join('/'));
            else await openForm('attribute',i.key);
            const field=control(i.field)||el(i.field==='values'?'codes':'dialogTitle');
            if(field.disabled||!field.matches('select,input,textarea')){
                const label=field.closest('label')||field;
                label.tabIndex=-1;label.focus();
            }else field.focus();
        }
        if(op==='project') await switchModel(k);
        if(op==='hide'){show('');revealPane('model');}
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
        if(op==='policy')await openForm('policy');
        if(op==='ruleFilter'){moduleFilter=k;panelPage=0;show('issues');}
        if(op==='check')await check();
        if(op==='clear'){issueRows=null;graph.annotate([]);mark();attribute();warn('');show('issues');}
        if(op==='resolve')await openForm('resolve');
        if(op==='pin'){pinned=!pinned;b.textContent=pinned?'[[t:Unpin]]':'[[t:Pin]]';}
        if(op==='report'){
            const revision=el('reportEdition').value;
            await downloadFile('/api',{op:'selectionReport',project:current.id,list,version:favs.version,
                revision,format:k},'Favourites-'+revision.replace(/[^a-zA-Z0-9_.-]/g,'_'));
        }
        if(op==='starsTree'){starsOnly=!starsOnly;page='classes';show('');render();}
        if(['list','ungroup','branch','unbranch','star'].includes(op))await modify(op,k,op==='star'?b:null);
    }
    document.addEventListener('click',e=>{
        const b=e.target.closest('[data-do]');
        if(b&&graph)run(()=>dispatch(b))();
    });
    el('favTop').onclick=()=>show('stars');
    el('uses').onclick=()=>dispatch({dataset:{do:'uses',id:'attributes/'+el('attribute').value}});
    function network(key){
        exploreNetwork(key,graph.nodes,currentSet,()=>results,jump,k=>modify('star',k),check);
    }
    document.addEventListener('click',e=>{
        const b=e.target.closest('[data-act=pickClass],[data-act=focus]');
        if(b&&graph&&e.ctrlKey){
            e.stopPropagation();e.preventDefault();
            network((b.dataset.act==='focus'?'attributes/':'classes/')+b.dataset.key);
        }
    },true);
    return {network,revealPane,dirty:()=>dirty.size>0,pendingCount:()=>dirty.size,isPending:key=>dirty.has(key),markPending,saved,focusPending,treeFilter:()=>starsOnly?new Set(currentSet()):null,init,clear,sync,remember,mark,attribute,check,browse:()=>show('')};
})();

// Native horizontal scrolling remains available. Offer both ends when the table is wider than its container.
(()=>{
    const resize=new ResizeObserver(changes=>{
        for(const {target} of changes){
            const grid=target.closest('.grid');
            if(!grid || !grid.isConnected)continue;
            grid.toggleAttribute('data-overflow',grid.scrollWidth>grid.clientWidth+1);
        }
    });
    const observe=el=>{
        if(el.nodeType!==Node.ELEMENT_NODE)return;
        const tables=el.matches('.grid table')?[el]:el.querySelectorAll('.grid table');
        for(const table of tables){
            resize.observe(table);
            resize.observe(table.closest('.grid'));
        }
    };
    new MutationObserver(changes=>{
        for(const change of changes)change.addedNodes.forEach(observe);
    }).observe(document.body,{childList:true,subtree:true});
    observe(document.body);
    document.addEventListener('click',event=>{
        const button=event.target.closest('[data-column-edge]');
        if(!button)return;
        const grid=button.closest('.grid');
        grid.scrollLeft=button.dataset.columnEdge==='first'?0:grid.scrollWidth;
    });
})();

// Common grid operations. Existing matrix headers are structural and keep their own ordering.
const originalRows=new WeakMap();
function plainHeader(e){
    const th=e.target.closest('th');
    return th&&!th.closest('.byClass')&&th.closest('thead')?.rows.length===1?th:null;
}
document.addEventListener('click',e=>{
    const trigger=e.target.closest('.columnTrigger');
    if(trigger){
        const head=trigger.closest('.grid')?.querySelector('table')?.tHead?.rows[0]?.cells[0];
        if(head)head.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true}));
        return;
    }
    const th=plainHeader(e);
    if(!th||!th.textContent.trim())return;
    const table=th.closest('table'),body=table.tBodies[0];
    if(!body)return;
    if(!originalRows.has(body))originalRows.set(body,[...body.rows]);
    const order=({ascending:'descending',descending:''})[th.ariaSort]??'ascending';
    for(const h of th.parentNode.cells)h.removeAttribute('aria-sort');
    const rows=[...originalRows.get(body)];
    if(order){
        th.ariaSort=order;
        const collator=new Intl.Collator(document.documentElement.lang||'en',{numeric:true});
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
    box.className='columnDialog';
    box.setAttribute('aria-labelledby','columnDialogTitle');
    box.innerHTML='<h2 id="columnDialogTitle">[[t:Columns]]</h2>';
    document.body.append(box);
    for(const h of [...th.parentNode.cells]){
        const label=document.createElement('label'),input=document.createElement('input');
        input.type='checkbox';input.checked=!h.hidden;
        label.append(input,h.textContent||'[[t:Actions]]');box.append(label);
        input.onchange=()=>{
            if(!box.querySelector('input[type=checkbox]:checked')){input.checked=true;return;}
            for(const row of table.rows)if(row.cells[h.cellIndex])row.cells[h.cellIndex].hidden=!input.checked;
        };
    }
    const filters=document.createElement('fieldset');
    filters.innerHTML='<legend>[[t:Filter columns]]</legend>';
    const summary=document.createElement('output');
    const controls=[];
    function applyFilters(){
        const rows=Array.from(table.tBodies[0]?.rows||[]);
        for(const row of rows)row.hidden=controls.some(([h,input])=>input.value&&
            !(row.cells[h.cellIndex]?.textContent||'').toLocaleLowerCase().includes(input.value.toLocaleLowerCase()));
        for(const [h,input] of controls){
            if(input.value)h.dataset.filterBy=input.value;
            else delete h.dataset.filterBy;
        }
        summary.textContent=rows.filter(r=>!r.hidden).length+' / '+rows.length;
    }
    for(const h of th.parentNode.cells){
        const label=document.createElement('label'),input=document.createElement('input');
        input.type='search';input.value=h.dataset.filterBy||'';
        label.append(h.textContent||'[[t:Actions]]',input);filters.append(label);
        controls.push([h,input]);
        input.oninput=applyFilters;
    }
    const reset=document.createElement('button');
    reset.type='button';reset.textContent='[[t:Reset filters]]';
    reset.onclick=()=>{for(const [,input] of controls)input.value='';applyFilters();};
    box.append(filters,summary,reset);
    const ok=document.createElement('button');ok.textContent='[[t:Done]]';ok.onclick=()=>box.close();
    box.append(ok);box.onclose=()=>box.remove();box.showModal();
});

// View a local exchange package without creating a server-side project.
el('viewFile').onclick=()=>{
    if(!canLeaveForm())return;
    const dialog=el('viewer');
    dialog.innerHTML='<div class="line"><h1 id="viewerTitle">[[t:View standard]]</h1><button id="closeViewer">[[t:Close]]</button></div>'+
        (Object.keys(ismModes(current)).length?'<button id="ismWizard">[[t:Import definitions]]</button>':'')+
        packageInstructions()+hint('[[t:Data stays outside the catalogue until you save a copy]].')+
        packageInput('fileInput','[[t:Choose files]]')+
        '<p id="fileError" role="alert"></p><section id="filePreview"></section>';
    if(canCreate)dialog.insertAdjacentHTML('afterbegin','<button id="projectRules">[[t:Check RDL, PBS and number ranges]]</button>');
    if(el('projectRules'))el('projectRules').onclick=()=>checkProjectRules(dialog);
    dialog.showModal();
    if(el('ismWizard'))el('ismWizard').onclick=()=>ismWizard(dialog);
    const input=bindPackageInput('fileInput'),choose=el('fileInputChoose'),area=el('filePreview'),error=el('fileError');
    el('closeViewer').onclick=()=>dialog.close();
    const encode=file=>new Promise((resolve,reject)=>{
        const reader=new FileReader();
        reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});
        reader.onerror=()=>reject(Error('[[t:Cannot read file]].'));
        reader.readAsDataURL(file);
    });
    // A queued close event can arrive after the viewer has already reopened.
    dialog.onclose=()=>{if(!dialog.open)dialog.replaceChildren();};
    input.onchange=async()=>{
        const selection=[...input.files];
        area.replaceChildren();error.textContent='';
        if(!selection.length)return;
        input.disabled=true;
        choose.setAttribute('aria-disabled','true');
        try{
            if(selection.reduce((n,f)=>n+f.size,0)>47*1024*1024)throw Error('[[t:Select a package up to]] 47 [[t:MiB]].');
            error.textContent='[[t:Checking inventory and references]]…';
            const files=JSON.stringify(await Promise.all(selection.map(encode)));
            const {tables,refs,fingerprint,labels,policies,columns,display,transferNotes}=await api({op:'viewFile',files},'/files');
            if(!dialog.open||!input.isConnected)return;
            error.textContent='';
            const head=tables.Manifest[0],history=[],edwall=head.profile==='EDWall-3D';
            const canCopy=canCreate&&!edwall;
            area.innerHTML=heading(profileLabel(head.profile)+' · '+head.schema_version+' · '+head.revision)+
                transferNotes.map(hint).join('')+
                '<div class="line"><button id="prevTable">← [[t:Back]]</button>'+
                pick('fileTable','[[t:Package table]]',Object.fromEntries(entries(tables).map(([k,v])=>
                    [k,labels[k]+(k==='StandardSnapshot'?'':' · '+v.length)])),'Classes')+
                '<input type="search" id="fileQuery" placeholder="[[t:Code, name or value]]"></div>'+
                '<div id="fileRows"></div>'+(canCopy?'<details id="saveCopy"><summary>[[t:Create project from effective requirements]]</summary>'+
                    hint('[[t:The new draft includes effective values, relationships, masks and the selected profile. Approval history, base layers and permissions stay in the source system. Inherited cells become explicit]].')+
                    '<div class="line"><input id="copyTitle" placeholder="[[t:New project name]]"><button class="primary" id="copyFile">[[t:Save copy]]</button></div></details>':'');
            if(edwall||head.profile==='Synapse'&&['1.0.0/1','2.0.0/2'].includes(head.schema_version+'/'+head.profile_version)){
                const bar=document.createElement('div');
                bar.className='line';
                bar.innerHTML=hint('[[t:Save the complete standard without changing the revision.]]');
                for(const format of ['CSV','XLSX']){
                    const button=document.createElement('button');
                    button.id='convert'+format;
                    button.textContent=format==='CSV'?'CSV (.zip)':'Excel (.xlsx)';
                    button.onclick=async()=>{
                        button.disabled=true;
                        try{
                            await downloadFile('/files',{op:'convertFile',files,fingerprint,format},
                                standardFileName(head.profile,head.revision,head.schema_version));
                        }catch(e){error.textContent=e.message;}
                        finally{button.disabled=false;}
                    };
                    bar.append(button);
                }
                area.querySelector('.line').after(bar);
            }
            const table=el('fileTable'),q=el('fileQuery'),box=el('fileRows');
            let offset=0,target=null,card=null;
            const rememberFile=()=>history.push({table:table.value,q:q.value,offset,target,card,
                scroll:dialog.scrollTop,left:box.querySelector('.grid')?.scrollLeft||0});
            function draw(){
                const name=table.value;
                el('prevTable').disabled=!history.length;
                if(name==='StandardSnapshot'){
                    box.innerHTML=heading(labels[name]+' · '+head.revision)+hint('[[t:Complete publication snapshot included.]]')+
                        (policies.length?hint('[[t:EDWall-3D stores these evidence requirements in the publication. Review the records separately.]]')+
                        tableView(['[[t:Requirements]]','[[t:Supporting records]]'],policies
                            .filter(r=>(r.title+' '+r.value).toLowerCase().includes(q.value.toLowerCase()))
                            .map(r=>[esc(r.title),esc(r.value)])):'');
                    return;
                }
                const shown=new Map(tables[name].map((row,i)=>[row,display[name][i]]));
                const rows=tables[name].filter(row=>target?row[target.field]===target.value:
                    [...Object.values(row),...Object.values(shown.get(row))]
                    .some(v=>String(v??'').toLowerCase().includes(q.value.toLowerCase())));
                const fields=Object.keys(rows[0]||{}).filter(f=>f!=='package_id');
                const refsForRow=[];
                function cell(row,f){
                    const val=row[f];
                    const label=shown.get(row)[f]??val;
                    const to=refs[name][f]||(f==='target_id'&&row.target_table?row.target_table+'.id':null);
                    if(to&&val!=null){
                        const [table,field]=to.split('.');
                        const index=refsForRow.push({table,field,value:val})-1;
                        return '<button class="link" data-ref="'+index+'">'+esc(label)+'</button>';
                    }
                    return val===null?'—':esc(label);
                }
                if(card!==null&&rows[card]){
                    const row=rows[card];
                    box.innerHTML='<section id="fileCard">'+heading([labels[name],shown.get(row).id||row.name||row.code||row.id].filter(Boolean).join(' · '))+
                        tableView(['[[t:Field]]','[[t:Value]]'],fields.map(f=>[esc(columns[f]),cell(row,f)]))+'</section>';
                }else{
                    card=null;
                    const body=rows.slice(offset,offset+40).map((row,i)=>[
                        '<button data-record="'+(offset+i)+'">[[t:Details]]</button>',...fields.map(f=>cell(row,f))]);
                    box.innerHTML='<div class="line"><button id="filePrev">←</button><span>'+
                        (rows.length?offset+1:0)+'–'+Math.min(offset+40,rows.length)+' [[t:of]] '+rows.length+
                        '</span><button id="fileNext">→</button></div>'+tableView(['[[t:Record]]',...fields.map(f=>columns[f])],body);
                    el('filePrev').disabled=!offset;el('fileNext').disabled=offset+40>=rows.length;
                    el('filePrev').onclick=()=>{offset-=40;draw();};el('fileNext').onclick=()=>{offset+=40;draw();};
                    box.querySelectorAll('[data-record]').forEach(b=>b.onclick=()=>{
                        rememberFile();card=Number(b.dataset.record);draw();dialog.scrollTop=0;
                    });
                }
                box.querySelectorAll('[data-ref]').forEach(b=>b.onclick=()=>{
                    rememberFile();card=0;dialog.scrollTop=0;
                    target=refsForRow[b.dataset.ref];table.value=target.table;q.value='';offset=0;draw();
                });
            }
            el('prevTable').onclick=()=>{
                const state=history.pop();target=state.target;table.value=state.table;q.value=state.q;offset=state.offset;card=state.card;draw();
                box.querySelector('.grid')?.scrollTo(state.left,0);
                dialog.scrollTop=state.scroll;
            };
            table.onchange=()=>{q.value='';target=null;card=null;offset=0;draw();};
            q.oninput=()=>{target=null;card=null;offset=0;draw();};
            draw();
            if(canCopy)el('copyFile').onclick=async event=>{
                const button=event.target;
                button.disabled=choose.disabled=input.disabled=true;
                try{
                    const name=el('copyTitle').value.trim();
                    if(!name)throw Error('[[t:Enter a project name]].');
                    const result=await api({op:'copyFile',files,fingerprint,name,code:''},'/files');
                    dialog.close();resetStudio();await refresh(result.id);
                }catch(e){error.textContent=e.message;}
                finally{button.disabled=choose.disabled=input.disabled=false;}
            };
        }catch(e){error.textContent=e.message;}
        finally{choose.removeAttribute('aria-disabled');input.disabled=false;}
    };
};

el('importDefinitions').onclick=()=>{
    if(!canLeaveForm())return;
    const dialog=el('viewer');
    dialog.onclose=()=>{if(!dialog.open)dialog.replaceChildren();};
    ismWizard(dialog);
    dialog.showModal();
    el('queueInput').focus();
};
function ismModes(p){
    const modes=canCreate?{new:'[[t:New standard]]'}:{};
    if(p&&!p.reference&&p.role!=='reviewer'){
        if(canCreate)modes.copy='[[t:Into a copy of this project]]';
        if(p.lock&&editable())modes.active='[[t:Into my change set]]';
    }
    return modes;
}
function ismWizard(dialog){
    const p=current, queue=[], modes=ismModes(p);
    let decisions={};
    dialog.innerHTML='<div class="line"><h1 id="viewerTitle">[[t:Import definitions]]</h1><button id="dismiss">[[t:Close]]</button></div>'+
        hint('[[t:Add sources in order. Resolve competing values before applying. Check out the current standard before changing it]].')+
        hint('[[t:Classes and permissible attributes appear on cards. Original sheets remain under Definitions]]. [[t:Export version]] 1.0.0 [[t:does not support this section]].')+
        '<input id="queueInput" aria-label="[[t:Import definitions]]" type="file" multiple accept=".csv,.xlsx"><div id="queue"></div>'+
        pair(pick('applyTo','[[t:Assignment]]',modes,Object.keys(modes)[0]),'<label id="importName">[[t:Project name]]<input id="newTitle" value="[[t:Import]]"></label>')+
        '<div class="line"><button id="previewQueue" class="primary">[[t:Validate queue]]</button><button id="applyQueue" hidden>[[t:Apply entire queue]]</button></div>'+
        '<p id="queueError" role="alert"></p><div id="queueReport"></div>';
    el('dismiss').onclick=()=>dialog.close();
    let request,version=0;
    const input=el('queueInput'), apply=el('applyQueue'), preview=el('previewQueue'), report=el('queueReport'),
        error=el('queueError'), target=el('applyTo');
    function renderQueue(preserve=false){
        if(preserve!==true)decisions={};
        version++;request=null;apply.hidden=true;report.replaceChildren();error.textContent='';
        report.onclick=null;report.onchange=null;
        el('importName').hidden=target.value==='active'||!canCreate;
        preview.disabled=!queue.length;
        el('queue').innerHTML=queue.map((f,i)=>'<div class="line"><strong>'+esc((i+1)+' · '+f.name)+'</strong>'+
            (i?'<button data-up="'+i+'">↑ [[t:Move up]]</button>':'')+'<button data-remove="'+i+'">[[t:Remove]]</button></div>').join('');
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
        reader.onerror=()=>reject(Error('[[t:Cannot read]] '+file.name));
        reader.readAsDataURL(file);
    });
    preview.onclick=async()=>{
        renderQueue(true);
        const v=version;
        try{
            if(queue.reduce((n,f)=>n+f.size,0)>47*1024*1024)throw Error('[[t:Select up to]] 47 [[t:MiB]].');
            error.textContent='[[t:Validation]]…';
            const data={mode:target.value,decisions:JSON.stringify(decisions),files:JSON.stringify(await Promise.all(queue.map(encode))),
                        project:p?.id,generation:p?.generation,started:p?.lock?.started};
            const result=await api({...data,op:'ismPreview'},'/files');
            if(v!==version||!report.isConnected)return;
            error.textContent=result.errors.join(' · ');
            const kinds={add:'[[t:Add]]',update:'[[t:Edit]]',delete:'[[t:Delete]]',skip:'[[t:Skip]]',clear:'[[t:Clear]]'};
            if(result.expired)decisions={};
            const conflictTable=result.conflicts.length?heading('[[t:Source conflicts]] · '+result.conflictCount)+
                tableView(['[[t:Key]]','[[t:Field]]','[[t:Earlier value]]','[[t:Incoming value]]','[[t:Decision]]'],
                    result.conflicts.map(c=>[esc(c.sheet+' · '+c.key.join(' / ')),esc(c.field),
                        esc(c.earlier)+hint(c.previous),esc(c.incoming)+hint(c.source),
                        '<select aria-label="[[t:Decision]]" data-conflict="'+esc(c.token)+'">'+
                        options({'':'—',earlier:'[[t:Keep earlier]]',incoming:'[[t:Use incoming]]'},result.expired?'':c.choice)+'</select>'])):'';
            report.innerHTML=conflictTable+heading('[[t:Records]] · '+result.total)+hint(entries(result.counts).map(([k,n])=>kinds[k]+' · '+n).join(' / '))+
                result.warnings.map(hint).join('')+(result.total>result.rows.length?hint('[[t:Showing first]] 2000 [[t:processed records]].'):'')+
                '<section id="queueCard" hidden></section><div id="queueCells">'+
                tableView(['[[t:Source · sheet · record]]','[[t:Key]]','[[t:Action]]','[[t:Field]]','[[t:Before]]','[[t:New value]]'],
                result.rows.flatMap((r,i)=>Object.keys(r.kind==='delete'?r.before:r.columns).map((k,j)=>[
                    (j?'':'<button data-details="'+i+'">[[t:Details]]</button> ')+esc(r.source+' · '+r.sheet+' · '+r.row),
                    ...[r.key.join(' / '),kinds[r.kind],k,r.before[k],r.after[k]].map(esc)])))+'</div>';
            const card=el('queueCard'),cells=el('queueCells');
            let origin,scroll;
            report.onclick=e=>{
                if(e.target.id==='queueBack'){
                    card.hidden=true;card.replaceChildren();cells.hidden=false;
                    origin.focus({preventScroll:true});dialog.scrollTop=scroll;
                    return;
                }
                const i=Number(e.target.dataset.details),r=result.rows[i];
                if(!r)return;
                if(!cells.hidden){origin=e.target;scroll=dialog.scrollTop;}
                const fields=new Set([...Object.keys(r.before),...Object.keys(r.after),...Object.keys(r.columns)]);
                card.innerHTML='<div class="line"><button id="queueBack">← [[t:Back]]</button>'+
                    '<button aria-label="[[t:Previous]]" data-details="'+(i-1)+'" '+(i?'':'disabled')+'>←</button>'+
                    '<span>'+(i+1)+' / '+result.rows.length+'</span>'+
                    '<button aria-label="[[t:Next]]" data-details="'+(i+1)+'" '+(i+1<result.rows.length?'':'disabled')+'>→</button></div>'+
                    heading([r.sheet,r.key.join(' / '),kinds[r.kind]].join(' · '))+hint(r.source+' · '+r.row)+
                    tableView(['[[t:Field]]','[[t:Before]]','[[t:New value]]'],
                        [...fields].map(k=>[k,r.before[k],r.after[k]].map(esc)));
                cells.hidden=true;card.hidden=false;
                el('queueBack').focus();card.scrollIntoView({block:'nearest'});
            };
            report.onchange=e=>{
                const token=e.target.dataset.conflict;
                if(!token)return;
                if(e.target.value)decisions[token]=e.target.value;
                else delete decisions[token];
                request=null;
                apply.hidden=true;
                error.textContent='[[t:Resolve competing source values and validate again.]]';
            };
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

function checkProjectRules(dialog){
    dialog.innerHTML='<div class="line"><h2 id="viewerTitle">[[t:Check RDL, PBS and number ranges]]</h2>'+
        '<button id="rulesClose">[[t:Close]]</button></div><p>EDWall-RDL-*.xlsx · PBS.xlsx · Control.xlsx · Tags.csv</p>'+
        '<form id="rulesForm"><div class="line"><label>[[t:Project]] <input id="ruleProject" required></label>'+
        '<label>[[t:Rules revision]] <input id="rulesRevision" required></label></div>'+
        '<label>[[t:Choose files]] <input id="rulesBooks" type="file" multiple required accept=".xlsx,.csv"></label>'+
        '<button class="primary">[[t:Check rules]]</button></form>'+
        '<p id="ruleMessage" role="status"></p><div id="ruleOutput"></div>';
    const output=el('ruleOutput'),message=el('ruleMessage'),form=el('rulesForm');
    el('rulesClose').onclick=()=>dialog.close();
    el('ruleProject').focus();
    form.oninput=()=>{output.replaceChildren();message.textContent='';};
    form.onsubmit=async event=>{
        event.preventDefault();
        output.replaceChildren();message.textContent='[[t:Checking inventory and references]]…';
        for(const input of form.elements)input.disabled=true;
        try{
            const selected=Array.from(el('rulesBooks').files);
            if(selected.length!==4||selected.reduce((n,f)=>n+f.size,0)>32*1024*1024)throw Error('[[t:Select the four original files from one project.]]');
            const files=await Promise.all(selected.map(file=>new Promise((resolve,reject)=>{
                const reader=new FileReader();
                reader.onerror=()=>reject(Error('[[t:Cannot read file]].'));
                reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});
                reader.readAsDataURL(file);
            })));
            const project=el('ruleProject').value.trim(),revision=el('rulesRevision').value.trim();
            const {data,excel,print,labels}=await api({op:'projectRules',project,revision,files:JSON.stringify(files)},'/files');
            if(!form.isConnected)return;
            message.textContent=[project,data.E02.versions.map(v=>v.revision).join(' / '),'[[t:Tags]] '+data.mapping.tags,
                '[[t:Overlaps]] '+data.collisions.reduce((s,c)=>s+c.count,0),
                '[[t:Requires review]] '+data.results.filter(r=>r.errors.length).length].join(' · ');
            function download(label,ext,raw){
                const button=document.createElement('button');button.textContent=label;
                button.onclick=()=>{
                    const link=document.createElement('a');
                    link.href=URL.createObjectURL(new Blob([raw]));link.download=project+'-'+revision+ext;
                    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
                };
                output.append(button);
            }
            const bytes=b64=>Uint8Array.from(atob(b64),v=>v.charCodeAt(0));
            download('Excel','.xlsx',bytes(excel));
            download('[[t:Printable report]]','.html',bytes(print));
            download('[[t:Preview]] · E02','-E02.json',JSON.stringify(data.E02,null,2));
            download('[[t:All results]]','.json',JSON.stringify(data,null,2));
            const detail=document.createElement('pre');
            detail.tabIndex=0;
            const lead=data.leading;
            detail.textContent=['[[t:Preflight only. Audit decides whether evidence is accepted.]]',
                ...(lead?[['[[t:Leading aggregate card]]',lead.tag].join(' · '),
                    ['[[t:Code]]',lead.code,'[[t:Number in tag]]',lead.number+(lead.suffix?' · '+lead.suffix:''),'[[t:Class]]',lead.name,lead.classId].join(' · '),
                    ['PBS',lead.pbs.prefix,lead.pbs.area+' / '+lead.pbs.unit+' / '+lead.pbs.system,lead.pbs.territory,'[[t:Plant]]',lead.pbs.plant].join(' · '),
                    ['[[t:Matches RDL]]','[[t:Code]] '+(lead.checks.code?'[[t:Yes]]':'[[t:No]]'),'[[t:Number in tag]] '+(lead.checks.number?'[[t:Yes]]':'[[t:No]]'),'[[t:Class]] '+(lead.checks.class?'[[t:Yes]]':'[[t:No]]'),'[[t:Site belongs to the project]] '+(lead.checks.project?'[[t:Yes]]':'[[t:No]]')].join(' · ')]:[]),
                ...Array.from(new Set(data.impact.map(r=>r.change))).map(id=>
                    [id,'[[t:Affected records]]',data.impact.filter(r=>r.change===id).length].join(' · ')),
                ...data.collisions.map(c=>[c.left,c.right,c.start+'–'+c.end,c.count].join(' · ')),
                ...data.results.filter(r=>r.errors.length).map(r=>[r.documentRevision,r.line,r.tag,r.errors.map(e=>labels[e]||e).join(', ')].join(' · ')),
                ...data.mapping.tables.map(t=>[t.file,t.sheet,t.target,t.rows].join(' · '))].join('\n');
            output.append(detail);output.querySelector('button').focus();
        }catch(e){message.textContent=e.message;}
        finally{for(const input of form.elements)input.disabled=false;}
    };
}
