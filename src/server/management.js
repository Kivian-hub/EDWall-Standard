'use strict';
let capacity;
const management=(()=>{
    const cmd=(op,text)=>'<button type="button" data-command="'+op+'">'+esc(text)+'</button>';
    const operations={proposalSubmit:'[[t:Proposal received for review]]',tagRelease:'[[t:Tag release]]',retireStandard:'[[t:Retire standard]]',take:'[[t:Check out]]',saveWork:'[[t:Save now]]',accept:'[[t:Check in]]',
        discard:'[[t:Discard changes]]',recover:'[[t:Save and unlock]]',undo:'[[t:Undo last edit]]',redo:'[[t:Redo edit]]',
        edit:'[[t:Attribute change]]',apply:'[[t:Model edit]]',link:'[[t:Shortcut added]]',unlink:'[[t:Shortcut removed]]',move:'[[t:Shortcut moved]]',permission:'[[t:Access]]',placePermission:'[[t:Access to a location]]'};
    const captions={read:'[[t:Read]]',write:'[[t:Write]]',profile:'[[t:Destination settings]]'};
    const decisions={allow:'[[t:Allow]]',deny:'[[t:Deny]]',reset:'[[t:Remove rule]]'};
    const placeRights={browse:'[[t:See location]]',organise:'[[t:Organise location]]'};
    // Keep stored routing keys intact and resolve only locations visible in the current catalogue.
    function historyNote(event,tree){
        const note=event.reason||'';
        const folderName=id=>tree.folders[id]?.title||tree.system[id]||'[[t:Folder unavailable]]';
        if(['link','move','unlink'].includes(event.state))return folderName(note);
        const place=event.state==='placePermission';
        if(!place&&event.state!=='permission')return note;
        const fields=note.split(' ');
        const location=place?folderName(fields.shift()):'';
        const [subject,right,decision]=fields;
        const rights=place?placeRights:captions;
        if(fields.length!==3||!subject||!Object.hasOwn(rights,right)||!Object.hasOwn(decisions,decision))return '';
        const recipient=subject==='Everyone'?'[[t:Everyone]]':subject.startsWith('@')?'[[t:Group]]':actorLabel(subject);
        return [location,recipient,rights[right],decisions[decision]].filter(Boolean).join(' · ');
    }
    function work(p){
        const l=p.lock, mine=ownsCheckout(l);
        const next=!l&&p.actions.find(op=>['review','approved','published'].includes(op));
        el('work').hidden=p.reference||!p.take&&!l&&!next;
        el('workCommands').innerHTML=l?'<strong>'+esc('[[t:Checked out]] · '+actorLabel(l.owner))+'</strong>'+
            (mine&&p.take?'<small>[[t:Last saved change set]] · '+esc(l.saved.slice(11,19))+' UTC</small>'+
            cmd('saveWork',operations.saveWork)+
            (l.base===l.generation?'':cmd('accept',operations.accept))+
            '<button id="workMore" type="button" aria-controls="workSecondary" aria-expanded="false">[[t:More actions]]</button>'+
            '<div id="workSecondary" class="line">'+
            (l.undo?cmd('undo',operations.undo):'')+(l.redo?cmd('redo',operations.redo):'')+
            cmd('discard',l.base===l.generation?'[[t:Unlock]]':operations.discard)+'</div>':
            capacity==='Administrator'?cmd('recover',operations.recover):''):
            (p.take?cmd('take',operations.take):'')+(next?cmd('workflow',labels[next]):'');
    }
    async function execute(op){
        if(saving||!canLeaveForm())return;
        const p=current;
        let reason='';
        if(op==='recover'){
            reason=prompt('[[t:Change set name]]')?.trim();
            if(!reason)return;
        }
        if(op==='discard'&&p.lock.generation!==p.lock.base&&!confirm('[[t:Discard the entire change set]]?'))return;
        // Prevent edits from starting while a checkout is being accepted or released.
        const host=el('workspace');
        host.inert=true;
        try{
            await api({op,project:p.id,generation:p.lock?.generation??p.generation,reason});
            await refresh(p.id);
        }finally{
            host.inert=false;
        }
    }
    el('workCommands').onclick=e=>{
        if(e.target.id==='workMore'){
            const expanded=e.target.getAttribute('aria-expanded')==='true';
            e.target.setAttribute('aria-expanded',String(!expanded));
            return;
        }
        const op=e.target.dataset.command;
        if(op==='workflow'){
            document.querySelector('#bar [data-page="revision"]').click();
            if(article.classList.contains('hidePanels'))el('panels').click();
            discovery.revealPane('properties',e.target);
            el('reason').focus();
        }else if(op)run(()=>execute(op))();
    };
    async function catalogue(host){
        const p=current, tree=await api({op:'catalogue'});
        if(p!==current||host.hidden)return;
        const edit=canCreate&&!p.reference;
        const projects=new Map(availableProjects.map(v=>[v.id,v.name+' · '+v.revision]));
        const places={};
        for(const k of tree.writable){
            if(k)places[k]=tree.folders[k]?.title||tree.system[k];
        }
        function folder(k,title,child=false){
            const ids=k==='frequent'?tree.frequent:tree.links.filter(([id])=>id===k).map(([,v])=>v);
            const locked=tree.locked[k]||0;
            const rows=ids.map(id=>{
                const move=edit&&tree.movable.some(([f,v])=>f===k&&v===id);
                return '<div class="shortcut" draggable="'+(move||edit&&['loose','frequent'].includes(k))+'" data-project="'+esc(id)+'">'+
                    '<button class="'+(p.id===id?'chosen':'')+'" data-do="project" data-id="'+esc(id)+'">'+esc(projects.get(id))+'</button>'+
                    (move?cmd('destination','[[t:Move shortcut]]')+cmd('unlink','×'):'')+'</div>';
            }).join('');
            return '<details open data-folder="'+esc(k)+'"><summary>'+esc(title)+' · '+(ids.length+locked)+'</summary>'+rows+
                (locked?'<p>[[t:Restricted shortcut]] · '+locked+'</p>':'')+
                entries(tree.folders).filter(([,f])=>f.parent===k).map(([id,f])=>folder(id,f.title,true)).join('')+
                (edit&&places[k]?'<div class="line">'+cmd('link','＋ [[t:Shortcut]]')+(!child?cmd('folder','＋ [[t:Folder]]'):'')+
                    (tree.folders[k]?cmd('renameFolder','[[t:Rename folder]]')+cmd('removeFolder','[[t:Delete folder]]'):'')+'</div>':'')+'</details>';
        }
        host.insertAdjacentHTML('beforeend',(p.reference?'<p>CFIHOS Extended · [[t:reference]]</p>':'')+
            entries(tree.system).map(([k,t])=>folder(k,t)).join('')+
            entries(tree.folders).filter(([,f])=>!f.parent).map(([k,f])=>folder(k,f.title)).join('')+
            (edit?cmd('folder','＋ [[t:Root folder]]'):'')+
            '<h2>[[t:Change log]]</h2><div data-log></div>');
        function logs(page){
            const log=host.querySelector('[data-log]');
            log.querySelector('[data-more]')?.remove();
            log.insertAdjacentHTML('beforeend',page.history.map(e=>'<p>'+
                esc([e.revision,states[e.state]||operations[e.state]||'[[t:Change log]]',actorLabel(e.author)].filter(Boolean).join(' · '))+
                '<small>'+esc(utc(e.time))+'</small>'+esc(historyNote(e,tree))+'</p>').join(''));
            if(page.cursor){
                const more=document.createElement('button');
                more.dataset.more='';
                more.textContent='[[t:Older changes]]';
                more.onclick=run(async()=>{
                    more.disabled=true;
                    try{
                        const next=await api({op:'historyPage',project:p.id,generation:p.generation,...page.cursor});
                        if(current===p&&more.isConnected)logs(next);
                    }finally{more.disabled=false;}
                });
                log.append(more);
            }
        }
        if(p.versions)logs(p.versions);
        const update=async data=>{
            await api(data);
            if(current===p){const top=host.scrollTop;host.querySelectorAll(':scope > :nth-child(n+3)').forEach(n=>n.remove());
                await catalogue(host);host.scrollTop=top;}
        };
        host.onclick=e=>{
            const op=e.target.dataset.command;
            if(!op)return;
            const folder=e.target.closest('[data-folder]')?.dataset.folder||'';
            const project=e.target.closest('[data-project]')?.dataset.project||p.id;
            if(op==='destination'){
                const item=e.target.closest('[data-project]');
                if(item.querySelector('select'))return;
                const destinations=Object.fromEntries(entries(places).filter(([id])=>id!==folder));
                item.insertAdjacentHTML('beforeend',select('target','[[t:Move shortcut]]',{'':'—',...destinations}));
                const picker=item.querySelector('select');
                picker.focus();
                picker.onchange=()=>{if(picker.value)run(()=>update({op:'move',project,source:folder,folder:picker.value}))();};
                return;
            }
            const naming=op==='folder'||op==='renameFolder';
            const title=naming?prompt('[[t:Folder name]]',op==='renameFolder'?places[folder]:'')?.trim():'';
            if(naming&&!title)return;
            if(op==='removeFolder'&&!confirm('[[t:Delete empty folder]]?'))return;
            run(()=>update({op,project,folder,title}))();
        };
        let drag;
        host.ondragstart=e=>{
            const item=e.target.closest('[data-project]');
            if(item?.draggable)drag={project:item.dataset.project,source:item.closest('details').dataset.folder};
        };
        host.ondragend=()=>{drag=null;};
        host.ondragover=e=>{if(drag&&places[e.target.closest('details')?.dataset.folder])e.preventDefault();};
        host.ondrop=e=>{
            e.preventDefault();
            const folder=e.target.closest('details')?.dataset.folder;
            if(drag&&places[folder])run(()=>update({op:places[drag.source]?'move':'link',...drag,folder}))();
            drag=null;
        };
    }
    async function rights(message=''){
        const d=el('accessDialog'), a=await api({op:'access'});
        const users=Object.fromEntries(a.users.map(v=>[v,v]));
        const subjects={Everyone:'[[t:Everyone]]',...users,...Object.fromEntries(entries(a.teams).map(([id,t])=>['@'+id,'[[t:Group]] · '+t]))};
        const places=Object.fromEntries(entries(a.places).map(([id,f])=>[id,
            (f.parent?a.places[f.parent].title+' / ':'')+f.title]));
        d.innerHTML='<div class="line"><h2 id="accessTitle">[[t:Access control]]</h2>'+cmd('close','[[t:Close]]')+'</div>'+
            '<form><fieldset class="accessGroup"><legend>[[t:Groups]]</legend>'+pair(input('title','[[t:New group]]'),cmd('team','[[t:Create group]]'))+
            pair(select('team','[[t:Group]]',a.teams),select('name','[[t:User]]',users))+
            '<div class="line">'+cmd('join','[[t:Add member]]')+cmd('leave','[[t:Exclude]]')+cmd('removeTeam','[[t:Delete group]]')+'</div>'+
            entries(a.teams).map(([id,title])=>hint(title+' · '+a.members.filter(([k])=>id===k).map(([,n])=>n).join(', '))).join('')+
            '</fieldset><fieldset class="accessGroup"><legend>[[t:Standards]]</legend>'+select('folder','[[t:Shared folder]]',places)+
            cmd('descendants','[[t:Select current standards in this branch]]')+entries(a.projects).map(([key,title])=>'<label><input type="checkbox" name="project" value="'+esc(key)+'" '+(current?.id===key?'checked':'')+'>'+esc(title)+'</label>').join('')+
            select('subject','[[t:User or group]]',{'':'[[t:Choose a recipient]]',...subjects},'',true)+pair(select('right','[[t:Permission]]',captions),select('decision','[[t:Action]]',decisions))+
            cmd('permission','[[t:Apply to selected]]')+
            '</fieldset><fieldset class="accessGroup"><legend>[[t:Folder and shortcut permissions]]</legend>'+
            hint('[[t:Allow limits visibility or organisation to selected recipients. Deny takes priority. Standard access is separate.]]')+
            pair(select('shortcut','[[t:Location]]',{}),select('placeRight','[[t:Permission]]',placeRights))+
            cmd('placePermission','[[t:Apply to location]]')+'</fieldset><output role="status">'+esc(message)+'</output></form>'+
            tableView(['[[t:Location]]','[[t:Recipient]]','[[t:Permission]]','[[t:Decision]]','[[t:Author]] · UTC'],
                a.placeRights.map(([f,k,s,r,v,u,t])=>[places[f]+(k?' / '+a.projects[k]:''),subjects[s],
                    placeRights[r],decisions[v],u+' · '+t.slice(0,16)].map(esc)))+
            tableView(['[[t:Standard]]','[[t:Recipient]]','[[t:Permission]]','[[t:Decision]]','[[t:Author]] · UTC'],a.rights.map(([k,s,r,v,u,t])=>
                [a.projects[k],subjects[s],captions[r],decisions[v],u+' · '+t.slice(0,16)].map(esc)));
        if(!d.open)d.showModal();
        const controls=d.querySelector('form').elements;
        const setLocation=()=>{
            const key=controls.folder.value;
            controls.shortcut.innerHTML=options({'':places[key],...Object.fromEntries(
                a.links.filter(([f])=>f===key).map(([,k])=>[k,places[key]+' / '+a.projects[k]]))},'');
        };
        controls.folder.onchange=setLocation;
        setLocation();
        d.querySelector('form').onsubmit=e=>e.preventDefault();
        d.onclick=async e=>{
            const op=e.target.dataset.command;
            if(!op)return;
            if(op==='close'){d.close();return run(()=>refresh())();}
            if(op==='removeTeam'&&!confirm('[[t:Delete this group and its access rules]]?'))return;
            const form=new FormData(d.querySelector('form'));
            if(op==='descendants'){
                const root=form.get('folder');
                const ids=new Set(a.links.filter(([f])=>f===root||a.places[f].parent===root).map(([,k])=>k));
                for(const box of d.querySelectorAll('input[name=project]'))box.checked=ids.has(box.value);
                return;
            }
            if(op==='permission'&&(!form.get('subject')||!form.get('project'))){
                d.querySelector('output').textContent='[[t:Select a recipient and at least one standard]].';return;
            }
            try{
                await api({...Object.fromEntries(form),op,projects:form.getAll('project').join(',')});
                await rights('[[t:Access updated]]');
            }catch(err){d.querySelector('output').textContent=err.message;}
        };
    }
    el('manageAccess').onclick=run(rights);
    const utc = time => time.slice(0,19).replace('T',' ')+' UTC';
    function versions(p) {
        const host=el('versions'), v=p.versions;
        host.replaceChildren();
        if (!v) return;
        const row=(name,value)=>'<div><dt>'+name+'</dt><dd>'+esc(value||'—')+'</dd></div>';
        host.innerHTML='<dl class="passport">'+row('ID',p.id)+row('[[t:Name]]',p.name)+
            row('[[t:Version]]',v.version)+row('UTC',utc(v.modified))+
            row('[[t:Checked out]]',actorLabel(p.lock?.owner))+row('[[t:Status]]',v.retired?'[[t:Retired]]':p.state)+
            row('[[t:Description]]',p.description)+row('[[t:Profiles]]',Object.keys(p.model.profiles||{}).map(profileLabel).join(', '))+'</dl>'+
            (v.canTag?'<form id="tagRelease" class="line">'+['[[t:Major]]','[[t:Minor]]','[[t:Revision]]'].map((title,i)=>
                '<label>'+title+'<input required type="number" min="0" max="999999999" name="part" value="'+
                (i===0?Number(v.version.split('.')[0])+1:0)+'"></label>').join('')+
                '<button class="primary">[[t:Tag release]]</button></form>':'')+
            (v.canRetire?cmd('retireStandard','[[t:Retire standard]]'):'')+
            (v.tags.length?tableView(['[[t:Version]]','[[t:Publication]]','[[t:Author]]','UTC','[[t:Checksum]]'],
                v.tags.map(t=>[t.version,t.revision,actorLabel(t.author),utc(t.time),t.checksum].map(esc))):'')+
            (v.archives.length?'<h2>[[t:Saved change sets]]</h2>'+v.archives.map(a=>
                '<p><button data-archive="'+esc(a.id)+'">'+esc(a.label==='Accepted'?'[[t:Accepted]]':a.label)+'</button> '+esc(actorLabel(a.owner)+' · '+utc(a.time))+'</p>').join('')+
                '<div id="archiveDetails"></div>':'');
        const request=data=>api({project:p.id,generation:p.generation,...data});
        if(p.role!=="reviewer"){
            if(registerRows('schema').length)host.insertAdjacentHTML('beforeend',
                heading('[[t:Configurations]]')+configurationManager());
            composition(host,p,request);
            compareFiles(host,p);
        }
        if(v.canTag)el('tagRelease').onsubmit=run(async ()=>{
            const version=new FormData(el('tagRelease')).getAll('part').join('.');
            await request({op:'tagRelease',version});
            await refresh(p.id);
        });
        host.onclick=e=>{
            if(!e.target.matches("[data-command],[data-archive]"))return;
            run(async ()=>{
                if(e.target.dataset.command==='retireStandard'){
                    const reason=prompt('[[t:Reason for retirement]]')?.trim();
                    if(!reason)return;
                    await request({op:'retireStandard',reason});
                    await refresh(p.id);
                    return;
                }
                const cell=value=>value===null?'—':esc(typeof value==='string'?value:JSON.stringify(value));
                const archive=e.target.dataset.archive;
                if(!archive)return;
                const out=el('archiveDetails');
                out.dataset.id=archive;
                out.textContent='[[t:Loading]]…';
                const data=await request({op:'archive',archive});
                if(p!==current||out.dataset.id!==archive)return;
                out.innerHTML='<h3>'+esc(data.name+' · '+data.code)+'</h3>'+hint(data.description)+
                    tableView(['[[t:Section and item]]','[[t:Field]]','[[t:Saved change set]]','[[t:Current]]'],
                        data.rows.flatMap(r=>r.fields.map(f=>[esc(r.title),esc(f.path.map(k=>Object.hasOwn(fieldTitles,k)?fieldTitles[k]:k).join(' / ')),
                            cell(f.before),cell(f.after)])),
                        '[[t:No model differences]]');
                out.append(details('[[t:View snapshot]]',data.snapshot));
            })();
        };
    }
    function compareFiles(host,p){
        const panel=document.createElement("details");
        host.append(panel);
        const choices={file:'[[t:Second package]]','':'[[t:Current]]'};
        for(const e of p.events)if(e.state==='published')choices[e.revision]=e.revision;
        const input=packageInput;
        panel.innerHTML='<summary>[[t:Compare packages]] · Excel / CSV</summary>'+
            packageInstructions()+
            '<div class="line">'+input('fileA','[[t:First package]]')+pick('otherSource','[[t:Compare to]]',choices,'file')+
            input('fileB','[[t:Second package]]')+'<button id="comparePackages">[[t:Compare]]</button></div><div id="fileDelta"></div>';
        const out=el('fileDelta'), a=bindPackageInput('fileA'), b=bindPackageInput('fileB'), select=el('otherSource');
        let sequence=0;
        a.onchange=b.onchange=select.onchange=()=>{
            el('fileBPicker').hidden=select.value!=='file';sequence++;out.replaceChildren();
        };
        const encode=async files=>JSON.stringify(await Promise.all([...files].map(file=>new Promise((resolve,reject)=>{
            const reader=new FileReader();
            reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});
            reader.onerror=()=>reject(Error('[[t:Cannot read file]].'));
            reader.readAsDataURL(file);
        }))));
        el('comparePackages').onclick=run(async()=>{
            const step=++sequence, against=select.value;
            const second=against==='file'?b.files:[];
            out.textContent='[[t:Loading]]…';
            try{
                if([...a.files,...second].reduce((n,f)=>n+f.size,0)>47*1024**2)
                    throw Error('[[t:Select a package up to]] 47 [[t:MiB]].');
                const result=await api({op:'compareFiles',project:p.id,generation:p.generation,
                    files:await encode(a.files),against,other:await encode(second)},'/files');
                if(sequence!==step||p!==current)return;
                const flags={added:'[[t:Added]]',removed:'[[t:Deleted]]',changed:'[[t:Modified]]',
                    rename:'[[t:Renamed]]',role:'[[t:Role changed]]',homonym:'[[t:Same name, different IDs]]'};
                out.innerHTML=hint(result.sources.map(s=>s.label+' · '+s.revision+' · '+profileLabel(s.profile)).join(' → '))+
                    pick('fileFlag','[[t:Changes]]',{'':'[[t:All changes]]',...flags})+
                    '<input id="fileSearch" type="search" aria-label="[[t:Search changes]]" placeholder="[[t:Code, field or value]]"><div id="fileChanges"></div>';
                function show(limit=100){
                    const flag=el('fileFlag').value,query=el('fileSearch').value.toLowerCase();
                    const filtered=result.rows.filter(r=>(!flag||r.flags.includes(flag))&&JSON.stringify(r).toLowerCase().includes(query));
                    const cell=v=>escdescribe(k,v);
                    el('fileChanges').innerHTML=hint('[[t:Records]] · '+filtered.length)+tableView(
                        ['[[t:Changes]]','[[t:Section and item]]','[[t:Field]]','A','B'],
                        filtered.slice(0,limit).flatMap(r=>r.fields.map(f=>[esc(r.flags.map(k=>flags[k]).join(' · ')),
                            esc(r.label??r.title),esc(f.label??f.path.join(' / ')),
                            cell(f.beforeLabel??f.before),cell(f.afterLabel??f.after)])),
                        '[[t:No matching changes]]')+(filtered.length>limit?'<button id="moreFiles">[[t:Show more]]</button>':'');
                    if(el('moreFiles'))el('moreFiles').onclick=()=>show(limit+100);
                }
                el('fileSearch').oninput=el('fileFlag').onchange=()=>show();
                show();
            }catch(error){if(sequence===step)out.textContent=error.message;}
        });
    }
    function composition(host,p,request){
        const panel=document.createElement("details");
        const saved=p.model.definitions?.composition;
        panel.innerHTML='<summary>[[t:Composition]] · '+(saved?.pins.length||0)+'</summary><section></section>';
        host.append(panel);
        let pins=(saved?.pins||[]).map(r=>({...r})), abstract=!!p.model.definitions?.abstract;
        const box=panel.querySelector('section');
        const edit=p.take&&ownsCheckout(p.lock);
        let items,choices={},sequence=0;
        panel.ontoggle=run(async()=>{
            if(!panel.open||items)return;
            const response=await request({op:'composition'});
            if(p!==current)return;
            items=new Map(response.items.map(r=>[r.id,r]));
            draw();
        });
        function draw(){
            sequence++;
            panel.querySelector('summary').textContent='[[t:Composition]] · '+pins.length;
            choices={};
            const available=Object.fromEntries([...items].filter(([id])=>!pins.some(r=>r.id===id))
                .map(([id,r])=>[id,r.name+' · '+id]));
            box.innerHTML=hint('[[t:Lower rows have higher priority. Project changes are compared separately.]]')+
                '<div class="line"><label><input id="abstractPart" type="checkbox" '+(abstract?'checked ':'')+
                (edit?'':'disabled')+'> [[t:Abstract fragment]]</label>'+
                (count(available)?pick('basePick','[[t:Standard]]',available)+'<button id="addBase">＋ [[t:Add]]</button>':'')+'</div>'+
                tableView(['[[t:Priority]]','[[t:Name]] · ID','[[t:Required version]]','[[t:Actual version]]',''],pins.map((r,i)=>{
                    const part=items.get(r.id);
                    return [String(i+1),esc(part?.name||r.name)+'<br>'+code(r.id)+(r.abstract?' · [[t:Abstract fragment]]':''),
                        part?pick('required'+i,'[[t:Required version]]',Object.fromEntries(entries(part.revisions)
                            .map(([k,v])=>[k,k+' · '+v])),r.revision):esc(r.revision+' · '+r.required),
                        esc(part?.actual||'[[t:Unavailable]]'),'<div class="line">'+
                        (i?'<button data-shift="-1" data-index="'+i+'">↑</button>':'')+
                        (i<pins.length-1?'<button data-shift="1" data-index="'+i+'">↓</button>':'')+
                        '<button data-shift="0" data-index="'+i+'">[[t:Remove]]</button></div>'];
                }))+'<button id="planBases">[[t:Preview composition]]</button><div id="baseResult"></div>';
            el('abstractPart').onchange=e=>{abstract=e.target.checked;draw();};
            if(el('addBase'))el('addBase').onclick=()=>{
                const id=el('basePick').value;
                pins.push({id,revision:Object.keys(items.get(id).revisions)[0]});
                draw();
            };
            pins.forEach((r,i)=>{
                const select=el('required'+i);
                if(select)select.onchange=()=>{r.revision=select.value;draw();};
            });
            box.querySelectorAll('[data-shift]').forEach(b=>b.onclick=()=>{
                const i=Number(b.dataset.index), shift=Number(b.dataset.shift);
                const [item]=pins.splice(i,1);
                if(shift)pins.splice(i+shift,0,item);
                draw();
            });
            el('planBases').onclick=run(preview);
        }
        async function preview(){
            const step=++sequence, out=el('baseResult');
            out.textContent='[[t:Loading]]…';
            const input={started:p.lock?.started||'',abstract:abstract?'yes':'no',
                pins:JSON.stringify(pins.map(({id,revision})=>({id,revision}))), choices:JSON.stringify(choices)};
            let report;
            try{report=await request({...input,op:'composePreview'});}
            catch(error){out.textContent=error.message;return;}
            if(step!==sequence||current!==p)return;
            const cell=value=>{
                if(value==null)return '—';
                if(typeof value!=='object')return esc(value);
                const name=value.original_name||value.ru||value.name||value.state||value.reason;
                return '<details><summary>'+esc(name||'[[t:Value]]')+'</summary>'+
                    entries(value).filter(([,v])=>v!=null&&v!=='').map(([k,v])=>
                        '<div><strong>'+esc(fieldTitles[k]||k)+'</strong> '+cell(v)+'</div>').join('')+'</details>';
            };
            const actions={'':'[[t:Choose]]',base:'[[t:New base]]',project:'[[t:Project]]'};
            const rows=report.rows.map((r,i)=>({...r,i})).sort((a,b)=>Number(b.conflict)-Number(a.conflict));
            out.innerHTML=hint('[[t:Unresolved conflicts]] · '+report.unresolved)+
                tableView(['[[t:Field]]','[[t:Previous base]]','[[t:New base]]','[[t:Project]]','[[t:Result]]','[[t:Origin]]'],
                rows.map(r=>[esc(r.path.map(k=>report.titles[k]||groupNames[k]||fieldTitles[k]||k).join(' / ')),
                    cell(r.old),cell(r.incoming),cell(r.local),r.conflict?pick('choice'+r.i,'[[t:Choose]]',actions,r.choice):cell(r.result),
                    r.conflict&&!r.choice?'—':esc(report.names[r.source]||'[[t:Project]]')]))+
                '<div class="line"><button id="saveDiff">[[t:Save differences]] · CSV</button>'+
                (edit&&!report.unresolved?'<button id="saveBases" class="primary">[[t:Apply]]</button>':'')+
                (canCreate&&!report.unresolved?'<button id="copyBases">[[t:Save copy]]</button>':'')+'</div>';
            out.prepend(out.lastElementChild);
            for(const r of rows)if(r.conflict)el('choice'+r.i).onchange=run(async()=>{
                choices[r.i]=el('choice'+r.i).value;
                await preview();
            });
            const save=op=>run(async()=>{
                if(!canLeaveForm())return;
                const name=op==='composeCopy'?prompt('[[t:New project name]]')?.trim():'';
                if(op==='composeCopy'&&!name)return;
                const reason=prompt('[[t:Reason]]')?.trim();
                if(!reason)return;
                const result=await request({...input,op,name,reason,fingerprint:report.fingerprint});
                await refresh(result.id);
            });
            if(el('saveBases'))el('saveBases').onclick=save('composeSave');
            if(el('copyBases'))el('copyBases').onclick=save('composeCopy');
            el('saveDiff').disabled=!!report.unresolved;
            el('saveDiff').onclick=()=>{
                const csv=[['project','generation','path','previous','incoming','local','result','source','decision','pins'],
                    ...rows.map(r=>[p.id,p.generation,r.path,r.old,r.incoming,r.local,r.result,r.source,r.choice,report.pins])]
                    .map((row,i)=>row.map((v,j)=>{
                        // Keep column names and fixed identifiers literal. Typed values use JSON.
                        const raw=i&&((j>=2&&j<=6)||j===9)?JSON.stringify(v):String(v);
                        const text=/^\s*[=+\-@]|^[\t\r\n]/.test(raw)?"'"+raw:raw;
                        return '"'+text.replaceAll('"','""')+'"';
                    }).join(',')).join('\r\n');
                const a=document.createElement('a');
                a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
                a.download='EDWall-differences.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
            };
        }
    }
    return {work,catalogue,versions};
})();

function leadingAggregateLines(l){
    const yn=v=>v?'[[t:Yes]]':'[[t:No]]';
    return [
        ['[[t:Project]]',l.project,'[[t:Module]]',l.module.id+' · '+l.module.name],
        ['[[t:Tag]]',l.tag,'[[t:Code]]',l.code,'[[t:Number in tag]]',l.number+(l.suffix?' · '+l.suffix:'')],
        ['[[t:Class]]',l.name+' · '+l.classId+' · '+l.discipline],
        ['PBS',l.pbs.prefix+' · '+l.pbs.area+' / '+l.pbs.unit+' / '+l.pbs.system+' · '+l.pbs.territory+' · '+l.pbs.purpose+' · '+l.pbs.technology],
        ['[[t:Plant]]',l.pbs.plant+' · [[t:Site belongs to the project]] · '+yn(l.checks.project)],
        ['RDL',l.rdl.file+' · '+l.rdl.revision+' · [[t:Mask]] · '+l.rdl.mask],
        ['[[t:Matches RDL]]','[[t:Code]] · '+yn(l.checks.code)+' · [[t:Number in tag]] · '+yn(l.checks.number)+' · [[t:Class]] · '+yn(l.checks.class)]
    ];
}
function leadingAggregateCard(l){
    const card=document.createElement('section');card.className='leadingCard';
    const heading=document.createElement('h3');heading.textContent='[[t:Leading aggregate card]] · '+l.tag;
    card.append(heading);
    for(const parts of leadingAggregateLines(l)){const p=document.createElement('p');p.textContent=parts.join(' · ');card.append(p);}
    return card;
}
let registerWatch;
function employeeTitle(code) {
    const titles = [
        ["Designer","Проектировщик"],
        ["Standards reviewer","Нормоконтролёр"],
        ["Information management specialist","Эксперт по управлению данными"],
        ["3D specialist","Эксперт по 3D"],
        ["Information manager","Менеджер по управлению данными"],
        ["Lead engineer","Ведущий инженер"],
        ["Reference data administrator","Администратор справочников"],
        ["Project manager","Руководитель проекта"],
        ["Procurement specialist","Специалист по закупкам"],
        ["Equipment supplier","Поставщик оборудования"],
        ["Design contractor","Проектный подрядчик"],
        ["Construction specialist","Специалист строительства"],
        ["Handover coordinator","Координатор передачи"],
        ["Customer representative","Представитель заказчика"],
        ["Asset owner","Владелец активов"],
        ["Contract manager","Менеджер договоров"],
        ["System administrator","Системный администратор"],
        ["Warehouse and logistics","Склад и логистика"],
        ["Construction contractor","Подрядчик по строительно-монтажным работам"],
        ["Construction inspector","Строительный контроль"],
        ["Design supervisor","Авторский надзор"],
        ["Commissioning lead","Руководитель пусконаладочных работ"],
        ["Document controller","Специалист по документообороту"],
        ["Technical client","Технический заказчик"]
    ];
    const title = /^R\d{2}$/.test(code) && titles[Number(code.slice(1))-1];
    return title ? title[Number(document.documentElement.lang==="ru")] : code;
}
function registerDisplay(caption) {
    const ru=document.documentElement.lang==='ru';
    const fields={
        actor:['Employee','Сотрудник'],at:['Time','Время'],version:['Version','Версия'],receipt:['Receipt','Квитанция'],
        complaint:['Review comment','Замечание'],source:['Source','Источник'],report:['Check results','Результаты проверки'],
        sha256:['SHA-256','SHA-256'],author:['Author','Автор'],checked:['Checked','Проверено'],
        collisions:['Overlaps','Пересечения'],count:['Count','Количество'],start:['First number','Первый номер'],
        end:['Last number','Последний номер'],left:['First range','Первый диапазон'],right:['Second range','Второй диапазон'],
        reason:['Reason','Основание'],record:['Record','Запись'],reviewer:['Reviewer','Проверяющий'],
        revision:['Revision','Редакция'],project:['Project','Проект'],sources:['Source checksums','Контрольные суммы источников'],
        proposal:['Proposal','Предложение'],changesApplied:['Changes applied','Изменения внесены'],
        rule:['Rule','Правило'],effective:['Effective from','Действует с'],classId:['Class','Класс'],code:['Code','Код'],
        slot:['Slot','Позиция'],propertyId:['Property','Свойство'],unit:['Unit','Единица измерения'],
        dn:['DN','DN'],ranges:['Number ranges','Диапазоны номеров'],sourceMask:['Original mask','Исходная маска'],
        id:['Identifier','Идентификатор'],prefix:['Prefix','Префикс'],recipient:['Recipient','Получатель'],
        status:['Status','Статус'],decision:['Decision','Решение'],decisionDate:['Decision date','Дата решения'],
        digest:['Checksum','Контрольная сумма'],boundary:['Effective dates','Даты применения'],
        date:['Date','Дата'],errors:['Findings','Замечания'],replacement:['Replacement range','Новый диапазон'],
        overlapsWithReplacement:['Overlaps after replacement','Пересечения после замены'],
        results:['Checked rows','Проверенные строки'],document:['Document','Документ'],
        documentRevision:['Document revision','Редакция документа'],projectId:['Project','Проект'],line:['Row','Строка'],
        delivery:['Delivery','Поставка'],tag:['Tag','Тег'],pbs:['Project breakdown','Структура объекта'],
        finalPassed:['Passed at recheck','Прошли повторную проверку'],parent:['Previous record','Предыдущая запись'],
        reply:['Reply','Ответ'],impact:['Affected records','Затронутые записи'],change:['Change request','Запрос на изменение'],
        kind:['Change type','Тип изменения'],owner:['Discipline','Дисциплина'],module:['Module','Модуль'],
        field:['Field','Поле'],value:['Value','Значение'],issue:['Assessment','Оценка'],owners:['Records per discipline and module','Записи по дисциплинам и модулям'],
        request:['Request','Заявка'],occupied:['Numbers already issued','Занятые номера'],events:['Events','События'],
        action:['Action','Действие'],detail:['Details','Подробности'],history:['History','История'],
        time:['Time','Время'],from:['Previous status','Предыдущий статус'],to:['New status','Новый статус']
    };
    const problems={
        MASK:'[[t:Invalid tag format]]',DN:'[[t:Missing or invalid DN]]',RANGE:'[[t:Number outside the issued range]]',
        PBS:'[[t:Unknown project prefix]]',RECIPIENT:'[[t:Different recipient]]',DUPLICATE:'[[t:Repeated tag]]',
        code:'[[t:Code mismatch]]',unit:'[[t:Unit mismatch]]',classId:'[[t:Class mismatch]]',
        projectId:'[[t:Different project]]',propertyId:'[[t:Different property]]',revision:'[[t:Different rule revision]]',
        NO_RULE:'[[t:No rule in effect on this date]]'
    };
    const values={
        hold:['Needs correction','Требуется исправление'],ok:['Passed','Проверка пройдена'],
        candidate:['Ready for review','К проверке'],issued:['Issued','Выдано'],proposed:['Proposed','Предложено'],
        review:['Needs review','Требуется проверка'],missing:['Missing value','Нет значения'],
        unit:['Unit change','Изменение единицы измерения'],class:['Class change','Изменение класса']
    };
    const word=(labels,key)=>Object.hasOwn(labels,key)?labels[key][Number(ru)]:key;
    function describe(key,value) {
        if(value==null||value==='')return '—';
        if(typeof value==='boolean')return value?(ru?'Да':'Yes'):(ru?'Нет':'No');
        if(Array.isArray(value)){
            if(!value.length)return ru?'Нет':'None';
            return value.map(v=>describe(key,v)).join(typeof value[0]==='object'?'\n':', ');
        }
        if(typeof value==='object'){
            const rows=Object.entries(value).map(([field,item])=>word(fields,field)+' · '+describe(field,item));
            return rows.join(['impact','results','ranges','collisions','boundary'].includes(key)?'  /  ':'\n');
        }
        if(key==='errors')return Object.hasOwn(problems,value)?problems[value]:value;
        if(['action','status'].includes(key)&&Object.hasOwn(caption,value))return caption[value];
        if(['status','kind','issue'].includes(key))return word(values,value);
        return String(value);
    }
    return describe;
}

async function renderRegister({epoch,roles,ranges=[]}){
    clearInterval(registerWatch);
    const host=el('personalRegister');
    const caption={
        check_ranges:'[[t:Recheck against original files]]',receive_return:'[[t:Receive review comment]]',
        propose_fix:'[[t:Create corrected proposal with reply]]',range_trace:'[[t:Checks and transfers]]',
        prepare:'[[t:Send for review]]',review:'[[t:Review]]',approve:'[[t:Approve]]',
        return:'[[t:Return for changes]]',publish_approved:'[[t:Publish]]',
        card:'[[t:Source record]]',attachment:'[[t:Attachment]]',history:'[[t:History]]',
        export:'[[t:Export]]',share:'[[t:Send to recipients]]',issue_range:'[[t:Issue number ranges to Audit]]',
        compare_contract:'[[t:Check contract conditions]]',
        inspect_return:'[[t:Check the return and field history]]',
        issue_technical:'[[t:Save technical response]]',
        answer_e24:'[[t:Save response to Handover]]',
        draft:'[[t:Draft]]',approved:'[[t:Approved]]',published:'[[t:Published]]',
        reviewed:'[[t:Reviewed]]',returned:'[[t:Returned]]'
    };
    const describe=registerDisplay(caption);
    const downloads={compare_contract:'Requirements',inspect_return:'E24-review',issue_technical:'DEV-04',answer_e24:'E24'};
    function showTraining(name,data){
        const doc=JSON.parse(data.document);
        const lines=['[[t:Training copy]] · '+doc.projectCode+' · '+doc.objectId+' · '+caption[name]];
        if(name==='compare_contract'){
            const d=doc.design,t=data.comparison,[first,last]=t.proposals;
            lines.push(doc.contract+' / '+doc.line+' · '+doc.supplier+' · '+doc.package,
                t.change+' · '+t.model+' · '+t.slot+' · '+t.approval,
                '[[t:Previous proposal]] · '+first.revision+' · '+first.value+' '+t.unit,
                '[[t:Agreed value]] · '+last.revision+' · '+last.value+' '+t.unit,
                '[[t:Reply deadline]] · '+t.replyDue,'',
                d.contract+' · '+d.zone+' · '+d.package+' → '+d.recipient,
                d.formats+' · '+d.frequency,d.key,d.sourceRule,d.response,d.exclusions,
                '[[t:Due date]] · '+d.planned,'','[[t:Conditions]]');
            for(const term of doc.terms){
                const active=doc.obligations.find(r=>r.termRow===term.row);
                lines.push([term.code+' / '+term.revision,term.document,term.format,term.effective,
                    active?'[[t:Due date]] '+active.due:term.dueRule].join(' · '),term.criterion,'');
            }
        }else if(name==='inspect_return'){
            lines.push(doc.request.packageId,doc.tag+' · '+doc.sourceCode+' · '+doc.classId,
                doc.parent.packageId+' → '+doc.current.packageId,
                '[[t:Withdrawn examples]] · '+doc.checks.removed.join(', '),'');
            for(const f of doc.history)lines.push(f.slot+' · '+f.propertyId+' · '+f.value+' '+(f.unit||''),
                f.document+' · [[t:Document revision]] '+f.revision+' · '+f.page+' · '+f.decisionId,'');
        }else if(name==='issue_technical'){
            lines.push(doc.contract+' · '+doc.line+' · '+doc.model,doc.tag+' · '+doc.slot,
                '[[t:Previous proposal]] · '+doc.proposals[0].revision+' · '+doc.proposals[0].value+' '+doc.unit,
                '[[t:Agreed value]] · '+doc.revision+' · '+doc.approvedValue+' '+doc.unit+' · '+doc.approval,
                '[[t:Reply deadline]] · '+doc.replyDue);
        }else{
            const route=doc.routes[0];
            lines.push(doc.ds+' · '+doc.edition,route.actor+' · '+route.at,route.reason,route.requestSha256,
                route.parentSha256+' → '+route.currentSha256);
        }
        lines.push('','SHA-256 · '+data.sha256);
        detail.textContent=lines.join('\n');detail.focus();
        status.textContent=data.duplicate?'[[t:Already recorded]]':'[[t:Saved]]';
    }
    const request=(action,data={})=>api({op:'standard',generation:epoch,action,...data});
    const operator=roles.includes('R17');
    const owner=roles.includes('R05');
    host.innerHTML='<h2 id="registerHeading" tabindex="-1">[[t:Assigned standards]] · '+roles.map(employeeTitle).join(' / ')+'</h2>'+
        '<div class="line"><label>[[t:Search]] <input id="regQuery" type="search"></label>'+
        '<button id="regSearch" class="primary">[[t:Search]]</button>'+
        '<button id="regSave">[[t:Save view]]</button><select id="regViews" aria-label="[[t:Saved views]]"></select>'+
        '<button id="regReopen">[[t:Reopen view]]</button><button id="regInbox">[[t:Received reports]]</button></div>'+
        '<div class="line"><label>[[t:Reason]] <input id="regReason"></label>'+
        '<label>[[t:Recipient accounts]] <input id="regGroup"></label></div>'+
        (operator||owner?'<div class="line"><label>[[t:Assignment ID]] <input id="regGrant"></label>'+
            (owner?'<button id="regAuthorize">[[t:Approve assignment]]</button>':'')+
            (operator?'<button id="regActivate">[[t:Activate]]</button><button id="regWithdraw">[[t:Withdraw access]]</button>':'')+'</div>':'')+
        '<div id="regCalculate"></div><div id="regReport"></div>'+
        '<p id="regStatus" role="status"></p><div id="regRows"></div><pre tabindex="0" id="regDetail"></pre>';
    const query=el('regQuery'),status=el('regStatus'),rows=el('regRows'),detail=el('regDetail');
    let view=0;
    function clear(){
        ++view;
        rows.replaceChildren();
        detail.textContent=status.textContent='';
        el('regReport').replaceChildren();
    }
    query.oninput=()=>{
        clear();
        for(const id of ['regReason','regGroup']){
            el(id).value='';
            el(id).parentElement.hidden=true;
        }
    };
    detail.onkeydown=event=>{
        if(event.key==='Escape'&&!operator){
            detail.textContent='';
            query.focus();
        }
    };
    const value=k=>el(k).value.trim();
    async function views(){
        const options=await request('views');
        el('regViews').replaceChildren(...options.titles.map(t=>new Option(t,t)));
        el('regReopen').disabled=!options.titles.length;
    }
    function showCalculation(result){
        const {dashboard:r,baseline:b,data,excel,print}=result;
        const report=el('regReport');
        report.replaceChildren();
        const overview=document.createElement('pre');
        overview.tabIndex=0;
        const rule=b.rule;
        overview.textContent=['[[t:Preflight only. Audit decides whether evidence is accepted.]]',
            [r.project,rule.revision,rule.effective,rule.code,rule.classId,rule.slot,rule.propertyId,rule.unit,'DN '+rule.dn.join(', ')].join(' · '),
            ...r.ranges.map(x=>[x.id,x.prefix,x.start+'–'+x.end,x.recipient,x.effective,x.decision].join(' · ')),
            ...data.collisions.map(c=>['[[t:Overlaps]]',c.left,c.right,c.start+'–'+c.end,c.count].join(' · ')),
            ...Object.entries(r.impacts).map(([cr,n])=>cr+' · [[t:Affected records]] '+n),
            '[[t:Mapped]] · '+r.mapped+' / '+r.tags+' · '+r.mappingPercent+'%',
            ...r.boundary.map(x=>['L14',x.date,x.revision,x.errors.length?describe('errors',x.errors):'[[t:Rule matched]]'].join(' · '))].join('\n');
        if(r.leading)overview.textContent+=['','[[t:Leading aggregate card]] · '+r.leading.tag,
            ...leadingAggregateLines(r.leading).map(parts=>parts.join(' · '))].join('\n');
        const chart=document.createElement('div');
        chart.className='range-overview';
        const measure=(label,value,max)=>{
            const card=document.createElement('label'),bar=document.createElement('meter');
            bar.min=0;bar.max=Math.max(1,max);bar.value=value;
            card.append(label+' · '+value+' / '+max,bar);
            chart.append(card);
        };
        measure('[[t:Mapped]]',r.mapped,r.tags);
        for(const [name,count] of Object.entries(r.impacts))measure(name+' · [[t:Affected records]]',count,r.tags);
        report.append(chart,overview);
        if(r.leading)report.append(leadingAggregateCard(r.leading));
        function download(title,ext,body){
            const button=document.createElement('button');button.textContent=title;
            button.onclick=()=>{
                const a=document.createElement('a');
                a.href=URL.createObjectURL(new Blob([body]));a.download=r.project+'-RDL-1.1.'+ext;
                a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
            };
            report.append(button);
        }
        const bytes=raw=>Uint8Array.from(atob(raw),v=>v.charCodeAt(0));
        download('Excel · [[t:Charts]]','xlsx',bytes(excel));
        download('[[t:Printable report]]','html',bytes(print));
        download('[[t:All results]]','json',JSON.stringify({dashboard:r,baseline:b,data},null,2));
        overview.focus();
    }
    for(const project of ranges){
        const button=document.createElement('button');
        button.textContent=project+' · [[t:Check RDL, PBS and number ranges]]';
        button.onclick=run(async()=>{
            button.disabled=true;
            status.textContent='[[t:Checking inventory and references]]…';
            try{
                const started=view;
                const report=await request('calculate_ranges',{project});
                if(view!==started||!button.isConnected)return;
                query.value='';if(await draw())showCalculation(report);
            }finally{button.disabled=false;}
        });
        el('regCalculate').append(button);
    }
    async function rangeAction(item,name,args){
        const reason=value('regReason');
        const input={...args,source:item.fields.source};
        if(['prepare','review','return','approve','publish_approved','propose_fix'].includes(name)){
            if(!reason){status.textContent='[[t:Enter the reason for this decision.]]';el('regReason').focus();return;}
            input.reason=reason;
        }
        if(name==='approve')input.decisionDate=item.fields.decisionDate;
        if(name==='propose_fix')input.receipt=item.receipt;
        const started=view;
        const data=await request(name,input);
        if(view!==started||!host.contains(rows))return;
        if(name==='issue_range'){
            const link=document.createElement('a');
            link.href=URL.createObjectURL(new Blob([data.document],{type:'application/json'}));
            link.download='E02-'+item.id+'.json';link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),1000);
            detail.textContent=data.recipient+' · SHA-256 · '+data.sha256;
        }else{
            if(data.record&&name==='propose_fix')query.value='';
            if(input.reason)el('regReason').value='';
            if(!await draw())return;
            const summary=[caption[name]+' · '+item.id];
            const r=data.report||data.complaint;
            if(r){
                if(r.rule)summary.push([r.rule.revision,r.rule.code,r.rule.classId,r.rule.slot,
                    r.rule.propertyId,r.rule.unit,'DN '+r.rule.dn.join(', ')].join(' · '));
                if(r.count)summary.push('[[t:Affected records]] · '+r.count);
                if(r.reason)summary.push(r.reviewer+' · '+r.reason);
                if(r.reply)summary.push('[[t:Response to review]] · '+r.reply);
                for(const c of r.collisions||[])summary.push([c.left,c.right,c.start+'–'+c.end,c.count].join(' · '));
                if(r.replacement)summary.push([r.replacement.id,r.replacement.recipient,r.replacement.start+'–'+r.replacement.end,
                    r.decision,r.decisionDate,'[[t:Effective date]] '+r.effective].join(' · '));
                for(const x of r.boundary||[])summary.push(['L14',x.date,x.revision,x.errors.length?describe('errors',x.errors):'[[t:Rule matched]]'].join(' · '));
                if(r.finalPassed)summary.push('8101 / 02 · [[t:Rule matched]] · '+r.finalPassed);
            }
            if(data.saved)summary.push('[[t:Saved]] · '+(data.record||item.id)+' · '+caption[data.status]);
            else summary.push('',describe('details',data));
            detail.textContent=summary.join('\n');
        }
        detail.focus();
    }
    async function draw(action='search'){
        clear();
        if(operator){
            const {events}=await request('technical');
            if(!detail.isConnected)return;
            const actions={configure:'[[t:Access configured]]',authorize:'[[t:Assignment approved]]',
                activate:'[[t:Access activated]]',withdraw:'[[t:Access withdrawn]]'};
            detail.textContent=events.map(([account,operation,time])=>{
                const title=Object.hasOwn(actions,operation)?actions[operation]:
                    operation.startsWith('register-ranges ')?'[[t:Number ranges registered]] · '+operation.slice(16):
                    '[[t:Access control]]';
                return [account==='offline'?'[[t:Local setup]]':account,title,time].join(' · ');
            }).join('\n');
            return;
        }
        const active=view;
        const result=await request(action,{query:query.value,title:value('regViews')});
        if(active!==view||!host.contains(rows))return false;
        if(action==='reopen')query.value=result.query;
        status.textContent='[[t:Records in scope]] · '+result.count;
        el('regReason').parentElement.hidden=!result.rows.some(r=>r.actions?.some(a=>['prepare','approve','review','return','publish_approved','propose_fix'].includes(a)));
        el('regGroup').parentElement.hidden=!result.rows.some(r=>r.actions?.includes('share'));
        for(const item of result.rows){
            const div=document.createElement('section'),head=document.createElement('h3');
            head.textContent=[item.id,item.revision,caption[item.status]||item.status].join(' · ');
            div.append(head);
            div.dataset.record=item.id;
            if(item.rangeKind&&item.actions?.includes('share')){
                const hint=document.createElement('p');
                const prefix=item.id.split('-')[0].toLowerCase();
                hint.textContent='[[t:Recipient accounts]] · '+prefix+'-r01, '+prefix+'-r02';
                div.append(hint);
            }
            const fieldNames={title:'[[t:Name]]',source:'[[t:Source]]',attachment:caption.attachment,
                count:'[[t:Affected records]]',decisionDate:'[[t:Decision date]]',effective:'[[t:Effective date]]',
                author:'[[t:Author]]',created:'[[t:Created]]'};
            for(const [field,content] of Object.entries(item.fields)){
                const line=document.createElement('p');
                line.textContent=(fieldNames[field]||field)+' · '+describe(field,content);
                div.append(line);
            }
            for(const name of item.actions||[]){
                if(!caption[name])continue;
                const button=document.createElement('button');
                button.textContent=item.rangeKind&&name==='share'?'[[t:Send title to readers]]':caption[name];
                button.dataset.action=name;
                button.onclick=run(async()=>{
                    if(active!==view||!button.isConnected)return;
                    const args={record:item.id,version:String(item.version)};
                    if(item.rangeKind&&!['card','export','history','share'].includes(name))return rangeAction(item,name,args);
                    const data=await request(name,downloads[name]?{...args,source:item.fields.source}:
                        {...args,reason:value('regReason'),recipients:JSON.stringify(value('regGroup').split(',').map(v=>v.trim()).filter(Boolean))});
                    if(active!==view||!button.isConnected)return;
                    if(data.saved){
                        if(!await draw())return;
                        status.textContent=caption[name]+' · [[t:Saved]]';el('registerHeading').focus();
                    }else if(name==='export'||name==='issue_range'||downloads[name]){
                        if(downloads[name])showTraining(name,data);
                        const link=document.createElement('a');
                        const body=data.document??JSON.stringify(data.rows,null,2);
                        link.href=URL.createObjectURL(new Blob([body],{type:'application/json'}));
                        link.download=(downloads[name]|| (name==='issue_range'?'E02':'Standard'))+'-'+item.id+'.json';link.click();
                        setTimeout(()=>URL.revokeObjectURL(link.href),1000);
                    }else{
                        detail.textContent=data.rows.map(r=>[r.id+' · '+r.revision+' · '+(caption[r.status]||r.status),
                            ...Object.entries(r.fields).map(([k,v])=>k==='history'?v.map(e=>
                                [e.time,e.actor,caption[e.action]||e.action,caption[e.status]||e.status,e.reason].join(' · ')).join('\n'):
                                (fieldNames[k]||k)+' · '+describe(k,v))].join('\n')).join('\n\n');
                        detail.focus();
                    }
                });
                div.append(button);
            }
            rows.append(div);
        }
        return true;
    }
    el('regSearch').onclick=run(()=>draw());
    query.onkeydown=event=>{if(event.key==='Enter')el('regSearch').click();};
    el('regSave').onclick=run(async()=>{
        const title=query.value.trim()||'[[t:All assigned records]]';
        await request('save',{title,query:query.value});await views();el('regViews').value=title;
        status.textContent='[[t:Saved]]';
    });
    el('regReopen').onclick=run(()=>draw('reopen'));
    el('regInbox').onclick=run(()=>draw('inbox'));
    if(operator)for(const bar of host.querySelectorAll('.line:not(:has(#regGrant))'))bar.hidden=true;
    for(const [id,op] of [['regAuthorize','authorize'],['regActivate','activate'],['regWithdraw','withdraw']]){
        if(el(id))el(id).onclick=run(async()=>{
            await api({op,generation:epoch,assignment:value('regGrant')});
            if(op==='withdraw'){
                epoch=(await api({op:'list'})).register.epoch;
                el('regGrant').value='';
            }
            await draw();status.textContent='[[t:Saved]]';
        });
    }
    await views();await draw();
    registerWatch=setInterval(async()=>{
        try{
            if((await api({op:'list'})).register?.epoch===epoch)return;
        }catch{}
        clearInterval(registerWatch);host.replaceChildren();location.reload();
    },1200);
}
